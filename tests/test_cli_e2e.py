from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "rule-and-excel-toolkit" / "scripts"
TOOLKIT = SCRIPTS / "toolkit.py"


def write_rule_fixture(path: Path) -> None:
    child_id = "11111111-1111-4111-8111-111111111111"
    entry_id = "22222222-2222-4222-8222-222222222222"
    rules = [
        {
            "id": child_id,
            "name": "子规则",
            "subResolver": 1,
            "normalize": [{"field": "location_country", "result": ["CN"], "info": []}],
            "properties": [],
            "parser": {"filter": []},
        },
        {
            "id": entry_id,
            "name": "入口规则",
            "subResolver": 0,
            "normalize": [{"field": "original_log", "result": ["sample"], "info": []}],
            "properties": [],
            "parser": {
                "filter": [
                    {
                        "name": "redirect",
                        "ref": [child_id],
                        "cases": [
                            {
                                "rule": {
                                    "id": "33333333-3333-4333-8333-333333333333",
                                    "ref": [child_id],
                                }
                            }
                        ],
                    }
                ]
            },
        },
    ]
    raw = json.dumps(rules, ensure_ascii=False).encode("utf-8")
    path.write_text(base64.b64encode(raw).decode("ascii"), encoding="utf-8")


def write_unwired_rule_fixture(path: Path) -> None:
    """1 个入口规则 + 3 条未接线子规则（无任何 ref）。"""
    rules = [
        {
            "id": "44444444-4444-4444-8444-444444444444",
            "name": "入口规则",
            "subResolver": 0,
            "normalize": [{"field": "original_log", "result": ["sample"], "info": []}],
            "properties": [],
            "parser": {"filter": []},
        },
    ]
    for i in range(1, 4):
        rules.append({
            "id": f"55555555-5555-4555-8555-55555555555{i}",
            "name": f"子规则{i}",
            "subResolver": 1,
            "normalize": [{"field": "log_msg", "result": ["x"], "info": []}],
            "properties": [],
            "parser": {"filter": []},
        })
    raw = json.dumps(rules, ensure_ascii=False).encode("utf-8")
    path.write_text(base64.b64encode(raw).decode("ascii"), encoding="utf-8")


def write_multi_entry_rule_fixture(path: Path) -> None:
    """2 个入口规则 + 1 条未接线子规则（无任何 ref）。"""
    rules = []
    for i in range(2):
        rules.append({
            "id": f"66666666-6666-4666-8666-66666666666{i}",
            "name": f"入口规则{i}",
            "subResolver": 0,
            "normalize": [],
            "properties": [],
            "parser": {"filter": []},
        })
    rules.append({
        "id": "77777777-7777-4777-8777-777777777777",
        "name": "子规则1",
        "subResolver": 1,
        "normalize": [],
        "properties": [],
        "parser": {"filter": []},
    })
    raw = json.dumps(rules, ensure_ascii=False).encode("utf-8")
    path.write_text(base64.b64encode(raw).decode("ascii"), encoding="utf-8")


def write_log_fixture(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet0"
    ws.append(["原始日志", "其他列"])
    ws.append([json.dumps({"deviceName": "dev-a", "deviceAddress": "10.0.0.1", "name": "evt-a", "log_msg": "m1", "alarmExtendFieldsStrategyName": "yes"}, ensure_ascii=False), "x"])
    ws.append([json.dumps({"deviceName": "dev-b", "deviceAddress": "10.0.0.2", "name": "evt-b", "log_msg": "m2"}, ensure_ascii=False), "y"])
    ws.append(["dev_ip=10.0.0.3;raw_data=hello;inner=1", "z"])
    wb.save(path)


def write_device_fixture(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.append(["设备IP", "设备名称", "设备厂商"])
    ws.append(["10.0.0.1", "device-1", "vendor-1"])
    wb.save(path)


def write_join_log_fixture(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.append(["设备描述", "原始保留", "原始日志"])
    ws.append(["10.0.0.1", "keep", "hello"])
    wb.save(path)


def write_mapping_csv_fixture(path: Path) -> None:
    """威胁分类体系样例：1 条一级、2 条二级、3 条三级。"""
    lines = [
        "攻击类型,级别,所属类别,取值",
        "Web攻击,一级,,webattack",
        "注入攻击,二级,Web 攻击,Inject Attack",
        "跨站请求伪造,二级,Web 攻击,CSRF Attack",
        "命令注入,三级,注入攻击,CMD Inject",
        "SQL注入,三级,注入攻击,SQL Inject",
        "跨站请求伪造,三级,跨站请求伪造,CSRF",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


GEN_MAPPING_SPEC = {
    "columns": [
        {"name": "mappingType", "const": "EQUAL"},
        {"name": "orgValue", "source": "取值"},
        {"name": "mappingValue", "source": "攻击类型"},
    ],
    "sheets": [
        {"names": ["威胁名称"], "filter": {"field": "级别", "equals": "二级"}},
        {"names": ["威胁信息", "威胁类型"], "filter": {"field": "级别", "equals": "三级"}},
    ],
}


class CliE2ETests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.rule = self.dir / "rules.txt"
        self.log = self.dir / "logs.xlsx"
        self.device = self.dir / "devices.xlsx"
        self.join_log = self.dir / "join-log.xlsx"
        write_rule_fixture(self.rule)
        write_log_fixture(self.log)
        write_device_fixture(self.device)
        write_join_log_fixture(self.join_log)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args: str):
        result = subprocess.run(
            [sys.executable, str(TOOLKIT), *args, "--format", "json"],
            capture_output=True,
            text=True,
        )
        try:
            payload = json.loads(result.stdout)
        except Exception as exc:
            self.fail(f"invalid JSON output: {exc}\nstdout={result.stdout}\nstderr={result.stderr}")
        self.assertEqual(result.returncode, 0, f"payload={payload}\nstderr={result.stderr}")
        self.assertEqual(payload["status"], "success", payload)
        return payload

    def assert_output_exists(self, payload):
        output = payload.get("output")
        self.assertTrue(output, payload)
        self.assertTrue(Path(output).exists(), output)

    def test_rule_hierarchy(self):
        p = self.run_cli("rule", "hierarchy", "--input", str(self.rule), "--prefix", "T_", "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_rule_hierarchy_root_code(self):
        p = self.run_cli(
            "rule", "hierarchy", "--input", str(self.rule),
            "--prefix", "T_", "--root-code", "0101", "--verify",
        )
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")
        raw = Path(p["output"]).read_text(encoding="utf-8")
        clean = "".join(raw.split())
        rules = json.loads(base64.b64decode(clean))
        names = {r["name"] for r in rules}
        self.assertEqual(names, {"0101_T_入口规则", "010101_T_子规则"})

    def test_rule_hierarchy_orphan_subs_attach(self):
        """单入口 + 未接线子规则：attach 模式按数组顺序编号 0101、0102…"""
        unwired = self.dir / "unwired.txt"
        write_unwired_rule_fixture(unwired)
        p = self.run_cli(
            "rule", "hierarchy", "--input", str(unwired),
            "--prefix", "T_", "--orphan-subs", "attach",
        )
        self.assert_output_exists(p)
        raw = Path(p["output"]).read_text(encoding="utf-8")
        rules = json.loads(base64.b64decode("".join(raw.split())))
        entry = [r["name"] for r in rules if r["subResolver"] == 0]
        subs = [r["name"] for r in rules if r["subResolver"] == 1]
        self.assertEqual(entry, ["01_T_入口规则"])
        self.assertEqual(subs, ["0101_T_子规则1", "0102_T_子规则2", "0103_T_子规则3"])
        self.assertEqual(len(rules), 4)

    def test_rule_hierarchy_orphan_subs_multi_entry_rejected(self):
        """多入口时 --orphan-subs attach 应报错退出，不产生输出。"""
        multi = self.dir / "multi.txt"
        write_multi_entry_rule_fixture(multi)
        result = subprocess.run(
            [sys.executable, str(TOOLKIT), "rule", "hierarchy", "--input", str(multi),
             "--prefix", "T_", "--orphan-subs", "attach", "--format", "json"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_rule_hierarchy_orphan_subs_default_no_attach(self):
        """不传 --orphan-subs 时保持原有行为：无 ref 则所有规则各自为根节点编号。"""
        unwired = self.dir / "unwired_default.txt"
        write_unwired_rule_fixture(unwired)
        p = self.run_cli(
            "rule", "hierarchy", "--input", str(unwired), "--prefix", "T_",
        )
        self.assert_output_exists(p)
        raw = Path(p["output"]).read_text(encoding="utf-8")
        rules = json.loads(base64.b64decode("".join(raw.split())))
        names = sorted(r["name"] for r in rules)
        self.assertEqual(names, ["01_T_入口规则", "02_T_子规则1", "03_T_子规则2", "04_T_子规则3"])

    def test_rule_clear_field(self):
        p = self.run_cli("rule", "clear-field", "--input", str(self.rule), "--fields", "location_country", "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_rule_reuuid(self):
        p = self.run_cli("rule", "reuuid", "--input", str(self.rule), "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")
        self.assertEqual(p["stats"]["new_unknown_refs"], 0)

    def test_rule_reuuid_name_options(self):
        """--strip-prefix / --entry-suffix / --target-suffix 组合改写顶层 name。"""
        src = self.dir / "rules_names.txt"
        rules = [
            {"id": "88888888-8888-4888-8888-888888888888", "name": "旧前缀_入口规则", "subResolver": 0,
             "normalize": [], "properties": [], "parser": {"filter": []}},
            {"id": "99999999-9999-4999-8999-999999999999", "name": "旧前缀_子规则A", "subResolver": 1,
             "normalize": [], "properties": [], "parser": {"filter": []}},
        ]
        raw = json.dumps(rules, ensure_ascii=False).encode("utf-8")
        src.write_text(base64.b64encode(raw).decode("ascii"), encoding="utf-8")
        p = self.run_cli(
            "rule", "reuuid", "--input", str(src),
            "--strip-prefix", "旧前缀_",
            "--suffix", "_S",
            "--entry-suffix", "_E",
            "--target-suffix", "子规则A:_T",
            "--verify",
        )
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")
        self.assertEqual(p["stats"]["names_changed"], 2)
        out = Path(p["output"]).read_text(encoding="utf-8")
        result = json.loads(base64.b64decode("".join(out.split())))
        names = sorted(r["name"] for r in result)
        # 入口：去前缀 + 统一后缀 _S + 入口后缀 _E；子规则A：命中 target-suffix 只加 _T
        self.assertEqual(names, ["入口规则_S_E", "子规则A_T"])

    def test_rule_clone_entry(self):
        p = self.run_cli("rule", "clone-entry", "--input", str(self.rule), "--suffixes", "_copy", "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_rule_clone_rule(self):
        child_id = "11111111-1111-4111-8111-111111111111"
        p = self.run_cli(
            "rule", "clone-rule", "--input", str(self.rule),
            "--rule-id", child_id, "--count", "3", "--verify",
        )
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")
        self.assertEqual(p["stats"]["output_rule_count"], 5)
        self.assertEqual(p["stats"]["new_unknown_refs"], 0)

        raw = Path(p["output"]).read_text(encoding="utf-8")
        clean = "".join(raw.split())
        rules = json.loads(base64.b64decode(clean))
        names = [r["name"] for r in rules]
        ids = [r["id"] for r in rules]
        for i in range(1, 4):
            self.assertIn(f"子规则_copy{i}", names)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn(child_id, [r["id"] for r in rules if r["name"].startswith("子规则_copy")])

    def test_rule_link(self):
        p = self.run_cli("rule", "link", "--input", str(self.rule), "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_excel_inspect(self):
        p = self.run_cli("excel", "inspect", "--input", str(self.log), "--fields", "deviceName,deviceAddress")
        self.assertEqual(p["command"], "excel.inspect")

    def test_excel_extract(self):
        p = self.run_cli("excel", "extract", "--input", str(self.log), "--fields", "deviceName,deviceAddress,name", "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_excel_filter(self):
        p = self.run_cli("excel", "filter", "--input", str(self.log), "--keyword", "alarmExtendFieldsStrategyName", "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_excel_split(self):
        p = self.run_cli(
            "excel", "split", "--input", str(self.log),
            "--fields", "deviceName,deviceAddress,name",
            "--split-field", "deviceAddress",
            "--keep-columns", "原始日志",
            "--no-full-sheet",
            "--verify",
        )
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")
        wb = load_workbook(p["output"], read_only=True)
        self.assertIn("deviceAddress去重", wb.sheetnames)
        wb.close()

    def test_excel_split_default_keeps_only_log_column(self):
        p = self.run_cli(
            "excel", "split", "--input", str(self.log),
            "--fields", "deviceName,deviceAddress,name",
            "--split-field", "deviceAddress",
            "--no-full-sheet",
            "--verify",
        )
        self.assert_output_exists(p)
        wb = load_workbook(p["output"], read_only=True)
        header = [c.value for c in next(wb["deviceAddress去重"].iter_rows(min_row=1, max_row=1))]
        self.assertEqual(header, ["deviceName", "deviceAddress", "name", "原始日志"])
        wb.close()

    def test_excel_split_keep_all_columns(self):
        p = self.run_cli(
            "excel", "split", "--input", str(self.log),
            "--fields", "deviceName,deviceAddress,name",
            "--split-field", "deviceAddress",
            "--keep-all-columns",
            "--no-full-sheet",
            "--verify",
        )
        self.assert_output_exists(p)
        wb = load_workbook(p["output"], read_only=True)
        header = [c.value for c in next(wb["deviceAddress去重"].iter_rows(min_row=1, max_row=1))]
        self.assertEqual(header, ["deviceName", "deviceAddress", "name", "原始日志", "其他列"])
        wb.close()

    def test_excel_dedup(self):
        p = self.run_cli("excel", "dedup", "--input", str(self.log), "--fields", "log_msg", "--dedup-cols", "log_msg", "--verify")
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_excel_join(self):
        p = self.run_cli(
            "excel", "join", "--input", str(self.device),
            "--log-files", str(self.join_log),
            "--verify",
        )
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")

    def test_excel_gen_mapping(self):
        data = self.dir / "threat.csv"
        spec = self.dir / "spec.json"
        write_mapping_csv_fixture(data)
        spec.write_text(json.dumps(GEN_MAPPING_SPEC, ensure_ascii=False), encoding="utf-8")
        p = self.run_cli(
            "excel", "gen-mapping", "--input", str(data), "--spec", str(spec),
            "--output", str(self.dir / "mapping.xlsx"), "--verify",
        )
        self.assert_output_exists(p)
        self.assertEqual(p["verification"]["status"], "pass")
        self.assertEqual(p["stats"]["sheet_count"], 3)
        self.assertEqual(p["stats"]["sheet_rows"], {"威胁名称": 2, "威胁信息": 3, "威胁类型": 3})
        wb = load_workbook(p["output"], read_only=True)
        self.assertEqual(wb.sheetnames, ["威胁名称", "威胁信息", "威胁类型"])
        rows = list(wb["威胁名称"].iter_rows(values_only=True))
        self.assertEqual(rows[0], ("mappingType", "orgValue", "mappingValue"))
        self.assertEqual(rows[1], ("EQUAL", "Inject Attack", "注入攻击"))
        self.assertEqual(rows[2], ("EQUAL", "CSRF Attack", "跨站请求伪造"))
        info = list(wb["威胁信息"].iter_rows(values_only=True))
        self.assertEqual([r[1] for r in info[1:]], ["CMD Inject", "SQL Inject", "CSRF"])
        self.assertEqual(info, list(wb["威胁类型"].iter_rows(values_only=True)))
        wb.close()

    def test_excel_gen_mapping_default_output(self):
        """省略 --output 时默认输出 <输入名>_映射.xlsx（扩展名替换为 .xlsx）。"""
        data = self.dir / "threat2.csv"
        spec = self.dir / "spec2.json"
        write_mapping_csv_fixture(data)
        spec.write_text(json.dumps(GEN_MAPPING_SPEC, ensure_ascii=False), encoding="utf-8")
        p = self.run_cli("excel", "gen-mapping", "--input", str(data), "--spec", str(spec))
        self.assertTrue(p["output"].endswith("threat2_映射.xlsx"), p["output"])
        self.assertTrue(Path(p["output"]).exists())

    def test_excel_gen_mapping_empty_filter_rejected(self):
        """过滤后无数据的 sheet 组应报错退出，不产出半成品。"""
        data = self.dir / "threat3.csv"
        spec_path = self.dir / "spec3.json"
        write_mapping_csv_fixture(data)
        bad = json.loads(json.dumps(GEN_MAPPING_SPEC, ensure_ascii=False))
        bad["sheets"][1]["filter"]["equals"] = "四级"
        spec_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(TOOLKIT), "excel", "gen-mapping",
             "--input", str(data), "--spec", str(spec_path),
             "--output", str(self.dir / "bad.xlsx"), "--format", "json"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_excel_gen_mapping_contract_columns_enforced(self):
        """spec.columns 列名与顺序规定死为契约三列：自定义列名应报错退出，不产出文件。"""
        data = self.dir / "threat4.csv"
        spec_path = self.dir / "spec4.json"
        write_mapping_csv_fixture(data)
        bad = {
            "columns": [
                {"name": "r_type", "source": "取值"},
                {"name": "r_type_name", "source": "攻击类型"},
                {"name": "描述", "source": "级别"},
            ],
            "sheets": [{"names": ["威胁名称"], "filter": {"field": "级别", "equals": "二级"}}],
        }
        spec_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(TOOLKIT), "excel", "gen-mapping",
             "--input", str(data), "--spec", str(spec_path),
             "--output", str(self.dir / "bad2.xlsx"), "--format", "json"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("契约", result.stdout)
        self.assertFalse((self.dir / "bad2.xlsx").exists())


if __name__ == "__main__":
    unittest.main()
