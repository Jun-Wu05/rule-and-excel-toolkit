#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import exit_codes
from common.output import emit_result
from common.registry import CommandSpec, get_command, iter_commands
from common.result import CommandResult, VerificationResult
from common.result_inspection import checks_pass, inspect_excel, inspect_rule_transition


def _dest(flag: str) -> str:
    return flag.lstrip("-").replace("-", "_")


def _default_output(spec: CommandSpec, input_path: str) -> str | None:
    if not spec.output_suffix:
        return None
    base, ext = os.path.splitext(input_path)
    return f"{base}{spec.output_suffix}{spec.output_ext or ext}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="toolkit.py", description="rule-and-excel-toolkit unified CLI")
    domains = parser.add_subparsers(dest="domain")
    for domain in ("rule", "excel"):
        dp = domains.add_parser(domain, help=f"{domain} commands")
        commands = dp.add_subparsers(dest="command")
        for spec in iter_commands(domain):
            cp = commands.add_parser(spec.name, aliases=list(spec.aliases), help=spec.description, description=spec.description)
            cp.set_defaults(_spec=spec)
            cp.add_argument("--input", required=True, help="输入文件路径")
            if spec.supports_output:
                cp.add_argument("--output", help="输出文件路径；省略时使用统一默认命名")
            cp.add_argument("--format", choices=("human", "json"), default="human")
            if spec.supports_verify:
                cp.add_argument("--verify", action="store_true")
            if spec.supports_dry_run:
                cp.add_argument("--dry-run", action="store_true")
            for opt in spec.options:
                cp.add_argument(opt.flag, **dict(opt.kwargs))
    return parser


def build_legacy_argv(spec: CommandSpec, args: argparse.Namespace, output_path: str | None) -> list[str]:
    cmd = [sys.executable, str(SCRIPT_DIR / spec.script)]
    if spec.command_id == "excel.join":
        cmd.append(args.input)
        cmd.append(output_path or "")
        cmd.extend(args.log_files)
    else:
        cmd.append(args.input)
        if spec.supports_output:
            cmd.append(output_path or "")

    for opt in spec.options:
        dest = _dest(opt.flag)
        value = getattr(args, dest, None)
        if spec.command_id == "excel.join" and opt.flag == "--log-files":
            continue
        legacy_flag = opt.legacy_flag or opt.flag
        action = opt.kwargs.get("action")
        if action == "store_true":
            if value:
                cmd.append(legacy_flag)
        elif isinstance(value, list):
            for item in value:
                cmd.extend([legacy_flag, str(item)])
        elif value is not None:
            cmd.extend([legacy_flag, str(value)])

    if getattr(args, "verify", False):
        if spec.command_id in ("rule.reuuid", "excel.gen-mapping", "excel.dict-diff", "excel.gen-dict"):
            cmd.append("--verify")
        elif spec.command_id == "excel.extract" and getattr(args, "verify_sample", 0) <= 0:
            cmd.extend(["--verify-sample", "20"])
    return cmd


def _legacy_verification(spec: CommandSpec, args: argparse.Namespace, stdout: str, returncode: int) -> VerificationResult:
    if returncode != 0:
        return VerificationResult(status="fail", details={"returncode": returncode})
    if spec.command_id == "excel.extract" and (getattr(args, "verify", False) or getattr(args, "verify_sample", 0) > 0):
        if "抽查存在不一致" in stdout or "不一致的" in stdout:
            return VerificationResult(status="fail", details={"source": "verify-sample"})
        if "抽查回对" in stdout:
            return VerificationResult(status="pass", details={"source": "verify-sample"})
    return VerificationResult(status="not_run")


def _parse_standard_stats(stdout: str) -> dict:
    stats: dict = {}
    for line in stdout.splitlines():
        if not line.startswith("[STATS] ") or "=" not in line:
            continue
        key, raw = line[len("[STATS] "):].split("=", 1)
        key = key.strip().lower()
        raw = raw.strip()
        try:
            value = json.loads(raw)
        except Exception:
            value = raw
        stats[key] = value
    return stats


def _inspect_output(spec: CommandSpec, args: argparse.Namespace, output_path: str | None) -> tuple[dict, VerificationResult]:
    if not output_path:
        return {}, VerificationResult(status="not_run")
    try:
        if spec.domain == "rule":
            stats, checks = inspect_rule_transition(args.input, output_path)
        elif spec.domain == "excel":
            stats, checks = inspect_excel(args.input, output_path)
        else:
            return {}, VerificationResult(status="not_run")
    except Exception as exc:
        return {}, VerificationResult(status="fail", details={"output_inspection_error": str(exc)})

    requested = getattr(args, "verify", False)
    if not requested:
        return stats, VerificationResult(status="not_run", details={"checks": checks})
    return stats, VerificationResult(status="pass" if checks_pass(checks) else "fail", details={"source": "output-inspection", "checks": checks})


def _combine_verification(legacy: VerificationResult, structured: VerificationResult, requested: bool) -> VerificationResult:
    details = {
        "legacy": {"status": legacy.status, **legacy.details},
        "structured": {"status": structured.status, **structured.details},
    }
    if legacy.status == "fail" or structured.status == "fail":
        return VerificationResult(status="fail", details=details)
    if requested:
        if structured.status == "pass" or legacy.status == "pass":
            return VerificationResult(status="pass", details=details)
        return VerificationResult(status="fail", details={**details, "reason": "verification requested but no check ran"})
    return VerificationResult(status="not_run", details=details)


def run_command(spec: CommandSpec, args: argparse.Namespace) -> tuple[CommandResult, int]:
    output_path = getattr(args, "output", None) if spec.supports_output else None
    if spec.supports_output and not output_path:
        output_path = _default_output(spec, args.input)
    argv = build_legacy_argv(spec, args, output_path)

    if getattr(args, "dry_run", False):
        return CommandResult(
            status="success",
            command=spec.command_id,
            input=args.input,
            output=output_path,
            stats={"dry_run": True, "legacy_argv": argv},
        ), exit_codes.SUCCESS

    try:
        completed = subprocess.run(argv, text=True, capture_output=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        return CommandResult(status="error", command=spec.command_id, input=args.input, output=output_path, error=str(exc)), exit_codes.EXECUTION_ERROR

    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    warnings = [line.strip() for line in stdout.splitlines() if "[WARN]" in line or "⚠" in line]

    stats: dict = {"legacy_returncode": completed.returncode}
    stats.update(_parse_standard_stats(stdout))
    legacy_verification = _legacy_verification(spec, args, stdout + "\n" + stderr, completed.returncode)
    structured_verification = VerificationResult(status="not_run")

    if completed.returncode == 0 and spec.supports_output:
        inspected_stats, structured_verification = _inspect_output(spec, args, output_path)
        stats.update(inspected_stats)

    verification = _combine_verification(
        legacy_verification,
        structured_verification,
        requested=getattr(args, "verify", False),
    )

    status = "success" if completed.returncode == 0 and verification.status != "fail" else "error"
    error = None if status == "success" else (stderr.strip() or "command failed or verification did not pass")
    result = CommandResult(
        status=status,
        command=spec.command_id,
        input=args.input,
        output=output_path,
        stats=stats,
        verification=verification,
        warnings=warnings,
        error=error,
        legacy_stdout=stdout.strip() or None,
    )
    if completed.returncode != 0:
        return result, exit_codes.EXECUTION_ERROR
    if verification.status == "fail":
        return result, exit_codes.VERIFY_FAILED
    return result, exit_codes.SUCCESS


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "domain", None):
        parser.print_help()
        return exit_codes.SUCCESS
    if not getattr(args, "command", None):
        parser.parse_args([args.domain, "--help"])
    spec = getattr(args, "_spec", None) or get_command(args.domain, args.command)
    if spec is None:
        parser.error("unknown command")
    result, code = run_command(spec, args)
    emit_result(result, args.format)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
