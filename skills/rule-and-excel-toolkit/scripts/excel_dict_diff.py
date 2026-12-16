#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字段清单与标准字段目录比对器（执行型）

输入一份来源字段清单（CSV/TSV，来自 API 文档/日志样例/现成字段表整理），
与标准字段目录（TSV，资产随 parser-skills 分发，路径经 --catalog 显式传入，
本脚本不绑定任何技能目录）做精确比对，产出三档结论的比对报告：

- 标准命中-英文：字段名称与目录「字段名称」列一致（忽略大小写与首尾空白）
- 标准命中-中文：系统属性名称与目录「系统属性名称」列一致
- 全新：两者皆未命中，进入新增自定义字段的候选

语义近似的判断不属于本脚本——脚本只交出「全新」清单和目录词表，
由宿主 agent 与用户做近似映射决策。

输入契约：必需列「字段名称」；可选列「系统属性名称」「描述」「属性类型」「枚举值」
（存在即读取，缺失按空处理）。多余列忽略。

输出：比对报告 xlsx，两个 Sheet：
- 比对结果：字段名称 / 系统属性名称(输入) / 比对结论 / 命中标准字段(中文) /
  命中标准字段(英文) / 输入描述
- 全新字段清单：仅「全新」行，列 = 系统属性名称 / 字段名称 / 描述 / 属性类型 / 枚举值，
  可直接作为 excel gen-dict 的输入继续加工

命令行用法：
    python excel_dict_diff.py <输入.csv|.tsv> <输出.xlsx> --catalog 标准字段.txt [--verify]
"""

import argparse
import csv
import json
import os
import sys

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

DIFF_SHEET = "比对结果"
NEW_SHEET = "全新字段清单"
DIFF_COLUMNS = ["字段名称", "系统属性名称(输入)", "比对结论", "命中标准字段(中文)", "命中标准字段(英文)", "输入描述"]
NEW_COLUMNS = ["系统属性名称", "字段名称", "描述", "属性类型", "枚举值"]
CONCLUSION_EN = "标准命中-英文"
CONCLUSION_CN = "标准命中-中文"
CONCLUSION_BOTH = "标准命中-中英"
CONCLUSION_NEW = "全新"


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
    if "字段名称" not in header:
        raise ValueError(f"输入缺少必需列「字段名称」，实际表头: {header}")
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


def load_catalog(catalog_file: str) -> tuple[dict, dict]:
    """读标准字段目录 TSV（按表头定位「系统属性名称」「字段名称」列），
    返回 (en->cn 索引, cn->en 索引)。"""
    with open(catalog_file, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh, delimiter="\t"))
    if not rows:
        raise ValueError("标准字段目录为空")
    header = [str(c).strip() for c in rows[0]]
    for required in ("系统属性名称", "字段名称"):
        if required not in header:
            raise ValueError(f"标准字段目录缺少列「{required}」，实际表头: {header}")
    cn_idx, en_idx = header.index("系统属性名称"), header.index("字段名称")
    en_index: dict[str, str] = {}
    cn_index: dict[str, str] = {}
    for row in rows[1:]:
        if not any(str(c).strip() for c in row):
            continue
        padded = list(row) + [""] * (len(header) - len(row))
        cn = str(padded[cn_idx]).strip()
        en = str(padded[en_idx]).strip()
        if en:
            en_index.setdefault(en.lower(), cn)
        if cn:
            cn_index.setdefault(cn, en)
    if not en_index:
        raise ValueError("标准字段目录没有任何有效数据行")
    return en_index, cn_index


def diff_fields(records, en_index, cn_index):
    """逐字段比对，返回比对结果行与全新字段行。"""
    diff_rows, new_rows = [], []
    counts = {"hit_english": 0, "hit_chinese": 0, "hit_both": 0, "new": 0}
    seen = set()
    for rec in records:
        en = rec.get("字段名称", "")
        key = en.lower()
        if key in seen:
            raise ValueError(f"输入第 {rec['_line']} 行字段名称重复: {en}（比对要求输入内唯一）")
        seen.add(key)
        cn_input = rec.get("系统属性名称", "")
        desc = rec.get("描述", "")
        hit_en = en_index.get(key)
        hit_cn = cn_index.get(cn_input) if cn_input else None
        if hit_en and hit_cn:
            conclusion, hit_cn_out = CONCLUSION_BOTH, hit_cn
            counts["hit_both"] += 1
        elif hit_en:
            conclusion, hit_cn_out = CONCLUSION_EN, ""
            counts["hit_english"] += 1
        elif hit_cn:
            conclusion, hit_cn_out = CONCLUSION_CN, hit_cn
            counts["hit_chinese"] += 1
        else:
            conclusion, hit_cn_out = CONCLUSION_NEW, ""
            counts["new"] += 1
            new_rows.append([cn_input, en, desc, rec.get("属性类型", ""), rec.get("枚举值", "")])
        diff_rows.append([en, cn_input, conclusion, hit_cn_out, hit_en or "", desc])
    return diff_rows, new_rows, counts


def generate(input_file: str, output_file: str, catalog_file: str):
    """生成比对报告，返回 (输入字段数, 计数, 全新字段行) 供验证使用。"""
    header, records = read_table(input_file)
    en_index, cn_index = load_catalog(catalog_file)
    diff_rows, new_rows, counts = diff_fields(records, en_index, cn_index)

    wb = Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet(title=DIFF_SHEET)
    ws.append(DIFF_COLUMNS)
    for row in diff_rows:
        ws.append(row)
    ws2 = wb.create_sheet(title=NEW_SHEET)
    ws2.append(NEW_COLUMNS)
    for row in new_rows:
        ws2.append(row)
    for sheet in (ws, ws2):
        sheet.cell(row=1, column=1).font = Font(bold=True)
    wb.save(output_file)

    print(f"✅ 比对完成: 共 {len(records)} 个字段，全新 {counts['new']} 个")
    print(f"💾 结果已保存至: {output_file}")
    print(f"[STATS] total={len(records)}")
    print(f"[STATS] hit_english={counts['hit_english']}")
    print(f"[STATS] hit_chinese={counts['hit_chinese']}")
    print(f"[STATS] hit_both={counts['hit_both']}")
    print(f"[STATS] new_count={counts['new']}")
    print(f"[STATS] new_fields={json.dumps([r[1] for r in new_rows], ensure_ascii=False)}")
    return len(records), counts, new_rows


def verify_output(output_file: str, total: int, counts: dict, new_rows) -> list:
    """回读比对报告，返回问题列表（空列表 = 通过）。"""
    problems = []
    wb = load_workbook(output_file, read_only=True, data_only=True)
    try:
        if wb.sheetnames != [DIFF_SHEET, NEW_SHEET]:
            problems.append(f"Sheet 名单不符: 预期 {[DIFF_SHEET, NEW_SHEET]}，实际 {wb.sheetnames}")
            return problems
        diff = [tuple("" if v is None else str(v).strip() for v in r)
                for r in wb[DIFF_SHEET].iter_rows(values_only=True)]
        diff = [r for r in diff if any(r)]
        if len(diff) - 1 != total:
            problems.append(f"比对结果行数不符: 预期 {total}，实际 {len(diff) - 1}")
        valid_conclusions = {CONCLUSION_EN, CONCLUSION_CN, CONCLUSION_BOTH, CONCLUSION_NEW}
        for i, row in enumerate(diff[1:], start=2):
            if row[2] not in valid_conclusions:
                problems.append(f"第 {i} 行比对结论非法: {row[2]}")
        actual_new = sum(1 for row in diff[1:] if row[2] == CONCLUSION_NEW)
        if actual_new != counts["new"]:
            problems.append(f"全新计数不符: 预期 {counts['new']}，实际 {actual_new}")
        new_sheet = [tuple("" if v is None else str(v).strip() for v in r)
                     for r in wb[NEW_SHEET].iter_rows(values_only=True)]
        new_sheet = [r for r in new_sheet if any(r)]
        if len(new_sheet) - 1 != len(new_rows):
            problems.append(f"全新字段清单行数不符: 预期 {len(new_rows)}，实际 {len(new_sheet) - 1}")
    finally:
        wb.close()
    return problems


def main():
    p = argparse.ArgumentParser(description="字段清单与标准字段目录比对")
    p.add_argument("input", help="输入字段清单（CSV/TSV，UTF-8）")
    p.add_argument("output", nargs="?", default=None, help="输出 xlsx，默认输入同名加 _字段比对")
    p.add_argument("--catalog", required=True, help="标准字段目录 TSV（含「系统属性名称」「字段名称」列）")
    p.add_argument("--verify", action="store_true", help="生成后回读校验")
    args = p.parse_args(sys.argv[1:])

    output_path = args.output
    if output_path is None:
        base, _ = os.path.splitext(args.input)
        output_path = f"{base}_字段比对.xlsx"

    try:
        total, counts, new_rows = generate(args.input, output_path, args.catalog)
    except Exception as e:
        print(f"❌ 执行出错: {e}")
        sys.exit(1)

    if args.verify:
        problems = verify_output(output_path, total, counts, new_rows)
        if problems:
            for item in problems:
                print(f"❌ 验证失败: {item}")
            sys.exit(1)
        print(f"✅ 验证通过: {total} 个字段回读与预期一致")
        print("[STATS] verify=pass")


if __name__ == "__main__":
    main()
