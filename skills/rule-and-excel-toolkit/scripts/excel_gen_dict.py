#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
厂商自定义字段字典生成器（执行型）

按 spec 声明把判定后的字段清单（CSV/TSV，UTF-8，通常来自 excel dict-diff 的
「全新字段清单」经宿主 agent 与用户语义判定后整理）生成为 10 列厂商自定义
字段字典工作簿（属性编号 / 扩展属性编号 / 系统属性名称* / 属性分类* /
字段名称* / 属性类型* / 描述 / 是否系统预置 / 是否为数组 / 枚举值）。

判定环节（哪些映射标准字段、中英文命名、取舍）由宿主 agent 与用户完成并
体现在输入清单与 spec 中，本脚本只做确定性生成与结构验证，不做任何语义判断。

编号规律（对齐既有厂商字典批次）：
- 批次前缀：--id-mode fixed 显式给定，或 random 随机生成（8 位、字母开头、
  内嵌一位数字，风格对齐 OK5WZZTD 一类既有批次）；
- 批内顺序号：--id-start 起、--id-width 位补零、逐行连续递增；
- 厂商后缀：spec.vendor_suffix（如 _thr / _sl）统一追加到字段名称；
  输入已自带该后缀的行只告警不重复追加。

spec JSON 结构：
    {
      "vendor_suffix": "_thr",
      "id": {"mode": "fixed", "prefix": "EIG8VARJ", "width": 4, "start": 1},
      "defaults": {"category": "基础属性", "type": "字符",
                   "preset": "否", "array": "否"},
      "sheet_name": "系统属性"
    }
- id.mode=random 时忽略 prefix 由脚本随机生成；fixed 时 prefix 必填
- defaults.type 为属性类型缺省值；行内「属性类型」列可逐行覆盖

输入契约：必需列「系统属性名称」「字段名称」；可选列「属性分类」「属性类型」
「描述」「枚举值」（存在即读取，缺省回落 spec.defaults）。多余列忽略。

命令行用法：
    python excel_gen_dict.py <输入.csv|.tsv> <输出.xlsx> --spec spec.json [--verify]
"""

import argparse
import csv
import json
import os
import random
import re
import string
import sys

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

VALID_TYPES = ("字符", "整型", "长整型", "浮点数", "IP", "枚举")
DICT_COLUMNS = ["属性编号", "扩展属性编号", "系统属性名称*", "属性分类*", "字段名称*",
                "属性类型*", "描述", "是否系统预置", "是否为数组", "枚举值"]
COLUMN_WIDTHS = {"A": 14, "B": 14, "C": 16, "D": 10, "E": 20, "F": 10, "G": 36, "H": 12, "I": 12, "J": 12}
PREFIX_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]{3,15}$")
ID_RE_TEMPLATE = r"^{prefix}\d{{{width}}}$"


def read_table(input_file: str):
    """读 CSV/TSV：按首行制表符/逗号频次判定分隔符，返回 (表头, 行字典列表)。"""
    with open(input_file, "r", encoding="utf-8-sig", newline="") as fh:
        first = fh.readline()
        if not first.strip():
            raise ValueError("输入文件为空或首行无内容")
        delimiter = "\t" if first.count("\t") > first.count(",") else ","
        fh.seek(0)
        rows = list(csv.reader(fh, delimiter=delimiter))
    if not rows:
        raise ValueError("输入文件为空")
    header = [str(c).strip() for c in rows[0]]
    if not header or any(not c for c in header):
        raise ValueError(f"表头存在空列名: {header}")
    for required in ("系统属性名称", "字段名称"):
        if required not in header:
            raise ValueError(f"输入缺少必需列「{required}」，实际表头: {header}")
    records = []
    for line_no, row in enumerate(rows[1:], start=2):
        if not any(str(c).strip() for c in row):
            continue
        padded = list(row) + [""] * (len(header) - len(row))
        record = {"_line": line_no}
        for i, name in enumerate(header):
            record[name] = str(padded[i]).strip()
        records.append(record)
    return header, records


def load_spec(spec_path: str) -> dict:
    with open(spec_path, "r", encoding="utf-8-sig") as fh:
        spec = json.load(fh)
    if not isinstance(spec, dict):
        raise ValueError("spec 必须是 JSON 对象")
    return spec


def build_id_config(spec: dict) -> dict:
    """校验 spec.id，返回 {mode, prefix, width, start}。"""
    raw = spec.get("id") or {}
    if not isinstance(raw, dict):
        raise ValueError("spec.id 必须是对象")
    mode = str(raw.get("mode") or "fixed").strip().lower()
    if mode not in ("fixed", "random"):
        raise ValueError(f"spec.id.mode 只支持 fixed / random，当前: {mode}")
    prefix = str(raw.get("prefix") or "").strip()
    if mode == "fixed":
        if not prefix:
            raise ValueError("spec.id.mode=fixed 时 prefix 必填（或改用 random）")
        if not PREFIX_RE.match(prefix):
            raise ValueError(
                f"spec.id.prefix 非法: {prefix}（要求 4-16 位、字母开头，仅字母与数字）"
            )
    width = int(raw.get("width", 4))
    if not 1 <= width <= 8:
        raise ValueError(f"spec.id.width 必须在 1-8 之间，当前: {width}")
    start = int(raw.get("start", 1))
    if start < 0:
        raise ValueError(f"spec.id.start 不能为负，当前: {start}")
    return {"mode": mode, "prefix": prefix, "width": width, "start": start}


def make_random_prefix() -> str:
    """仿既有批次风格的随机前缀：8 位、字母开头、内嵌一位数字。"""
    letters = random.choices(string.ascii_uppercase, k=7)
    digit = random.choice(string.digits[1:])
    pos = random.randint(1, 6)
    return "".join(letters[:pos]) + digit + "".join(letters[pos:])


def build_defaults(spec: dict) -> dict:
    raw = spec.get("defaults") or {}
    if not isinstance(raw, dict):
        raise ValueError("spec.defaults 必须是对象")
    category = str(raw.get("category") or "基础属性").strip()
    dtype = str(raw.get("type") or "字符").strip()
    preset = str(raw.get("preset") or "否").strip()
    array = str(raw.get("array") or "否").strip()
    if dtype not in VALID_TYPES:
        raise ValueError(f"spec.defaults.type 非法: {dtype}（允许 {list(VALID_TYPES)}）")
    return {"category": category, "type": dtype, "preset": preset, "array": array}


def normalize_rows(records, suffix: str, defaults: dict):
    """整理行：补缺省、追加厂商后缀，返回 (rows, warnings)。
    rows 元素: {cn, en, en_raw, category, type, desc, preset, array, enum}。"""
    rows, warnings = [], []
    seen_cn: dict[str, int] = {}
    seen_en: dict[str, int] = {}
    for rec in records:
        line = rec["_line"]
        cn = rec.get("系统属性名称", "")
        en_raw = rec.get("字段名称", "")
        if not cn:
            raise ValueError(f"输入第 {line} 行「系统属性名称」为空")
        if not en_raw:
            raise ValueError(f"输入第 {line} 行「字段名称」为空")
        if cn in seen_cn:
            raise ValueError(
                f"输入第 {line} 行系统属性名称重复: {cn}（与第 {seen_cn[cn]} 行；字典要求一对一）"
            )
        seen_cn[cn] = line
        en_key = en_raw.lower()
        if en_key in seen_en:
            raise ValueError(
                f"输入第 {line} 行字段名称重复: {en_raw}（与第 {seen_en[en_key]} 行，忽略大小写；字典要求一对一）"
            )
        seen_en[en_key] = line
        en = en_raw
        if suffix and en.lower().endswith(suffix.lower()):
            warnings.append(f"第 {line} 行字段名称已自带后缀 {suffix}: {en}（不重复追加）")
        else:
            en = en + suffix
        dtype = rec.get("属性类型", "") or defaults["type"]
        if dtype not in VALID_TYPES:
            raise ValueError(f"输入第 {line} 行属性类型非法: {dtype}（允许 {list(VALID_TYPES)}）")
        enum = rec.get("枚举值", "")
        if enum and dtype != "枚举":
            warnings.append(f"第 {line} 行属性类型为 {dtype} 但填写了枚举值（已保留，请确认）")
        rows.append({
            "cn": cn,
            "en": en,
            "category": rec.get("属性分类", "") or defaults["category"],
            "type": dtype,
            "desc": rec.get("描述", ""),
            "preset": rec.get("是否系统预置", "") or defaults["preset"],
            "array": rec.get("是否为数组", "") or defaults["array"],
            "enum": enum,
        })
    return rows, warnings


def generate(input_file: str, output_file: str, spec_path: str):
    """生成字典工作簿，返回 (rows, id 配置, 前缀, warnings) 供验证使用。"""
    header, records = read_table(input_file)
    spec = load_spec(spec_path)
    id_cfg = build_id_config(spec)
    defaults = build_defaults(spec)
    suffix = str(spec.get("vendor_suffix") or "").strip()
    if suffix and not suffix.startswith("_"):
        raise ValueError(f"spec.vendor_suffix 应以 _ 开头（如 _thr），当前: {suffix}")
    sheet_name = str(spec.get("sheet_name") or "系统属性").strip() or "系统属性"
    if len(sheet_name) > 31 or set('[]:*?/\\') & set(sheet_name):
        raise ValueError(f"spec.sheet_name 非法或超过 31 字符: {sheet_name}")

    rows, warnings = normalize_rows(records, suffix, defaults)
    if id_cfg["mode"] == "fixed" and 10 ** id_cfg["width"] - id_cfg["start"] < len(rows):
        raise ValueError(
            f"序号空间不足: width={id_cfg['width']} start={id_cfg['start']} "
            f"容纳不下 {len(rows)} 行（可用 {10 ** id_cfg['width'] - id_cfg['start']} 个号）"
        )
    prefix = id_cfg["prefix"] if id_cfg["mode"] == "fixed" else make_random_prefix()
    id_re = re.compile(ID_RE_TEMPLATE.format(prefix=re.escape(prefix), width=id_cfg["width"]))

    wb = Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet(title=sheet_name)
    ws.append(DICT_COLUMNS)
    assigned = []
    for i, row in enumerate(rows):
        attr_id = f"{prefix}{id_cfg['start'] + i:0{id_cfg['width']}d}"
        assigned.append(attr_id)
        ws.append([attr_id, "", row["cn"], row["category"], row["en"], row["type"],
                   row["desc"], row["preset"], row["array"], row["enum"]])
    for col, width in COLUMN_WIDTHS.items():
        ws.column_dimensions[col].width = width
    ws.cell(row=1, column=1).font = Font(bold=True)
    wb.save(output_file)

    print(f"✅ 生成完成: {len(rows)} 个字段, 批次前缀 {prefix}, 编号 {assigned[0]}-{assigned[-1]}")
    print(f"💾 结果已保存至: {output_file}")
    print(f"[STATS] field_count={len(rows)}")
    print(f"[STATS] id_prefix={prefix}")
    print(f"[STATS] id_start={assigned[0]}")
    print(f"[STATS] id_end={assigned[-1]}")
    print(f"[STATS] vendor_suffix={suffix}")
    print(f"[STATS] sheet_name={sheet_name}")
    return rows, id_cfg, prefix, assigned, warnings, sheet_name


def verify_output(output_file: str, rows, id_cfg, prefix, assigned, sheet_name) -> list:
    """回读字典工作簿，返回问题列表（空列表 = 通过）。"""
    problems = []
    id_re = re.compile(ID_RE_TEMPLATE.format(prefix=re.escape(prefix), width=id_cfg["width"]))
    wb = load_workbook(output_file, read_only=True, data_only=True)
    try:
        if wb.sheetnames != [sheet_name]:
            problems.append(f"Sheet 名单不符: 预期 [{sheet_name}]，实际 {wb.sheetnames}")
            return problems
        actual = [tuple("" if v is None else str(v).strip() for v in r)
                  for r in wb[sheet_name].iter_rows(values_only=True)]
        actual = [r for r in actual if any(r)]
        if not actual:
            problems.append("字典为空")
            return problems
        if list(actual[0]) != DICT_COLUMNS:
            problems.append(f"表头不符契约十列: {list(actual[0])}")
            return problems
        body = actual[1:]
        if len(body) != len(rows):
            problems.append(f"行数不符: 预期 {len(rows)}，实际 {len(body)}")
            return problems
        seen_ids, seen_cn, seen_en = set(), set(), set()
        for i, (row, expect) in enumerate(zip(body, rows), start=2):
            attr_id, _, cn, category, en, dtype, desc, preset, array, enum = row
            if not id_re.match(attr_id):
                problems.append(f"第 {i} 行属性编号格式不符: {attr_id}（预期前缀 {prefix} + {id_cfg['width']} 位序号）")
            if attr_id in seen_ids:
                problems.append(f"第 {i} 行属性编号重复: {attr_id}")
            seen_ids.add(attr_id)
            if attr_id not in assigned:
                problems.append(f"第 {i} 行属性编号不在分配序列中: {attr_id}")
            if not cn or cn in seen_cn:
                problems.append(f"第 {i} 行系统属性名称为空或重复: {cn}")
            seen_cn.add(cn)
            if not en or en.lower() in seen_en:
                problems.append(f"第 {i} 行字段名称为空或重复: {en}")
            seen_en.add(en.lower())
            if dtype not in VALID_TYPES:
                problems.append(f"第 {i} 行属性类型非法: {dtype}")
    finally:
        wb.close()
    return problems


def main():
    p = argparse.ArgumentParser(description="按 spec 生成厂商自定义字段字典 Excel")
    p.add_argument("input", help="输入判定后字段清单（CSV/TSV，UTF-8）")
    p.add_argument("output", nargs="?", default=None, help="输出 xlsx，默认输入同名加 _字典")
    p.add_argument("--spec", required=True, help="生成规则 spec JSON 文件路径")
    p.add_argument("--verify", action="store_true", help="生成后回读校验")
    args = p.parse_args(sys.argv[1:])

    output_path = args.output
    if output_path is None:
        base, _ = os.path.splitext(args.input)
        output_path = f"{base}_字典.xlsx"

    try:
        rows, id_cfg, prefix, assigned, warnings, sheet_name = generate(args.input, output_path, args.spec)
    except Exception as e:
        print(f"❌ 执行出错: {e}")
        sys.exit(1)

    for item in warnings:
        print(f"[WARN] {item}")

    if args.verify:
        problems = verify_output(output_path, rows, id_cfg, prefix, assigned, sheet_name)
        if problems:
            for item in problems:
                print(f"❌ 验证失败: {item}")
            sys.exit(1)
        print(f"✅ 验证通过: {len(rows)} 个字段回读与预期一致")
        print("[STATS] verify=pass")


if __name__ == "__main__":
    main()
