#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
标准映射 Excel 生成器（执行型）

按 spec 声明把结构化数据（CSV/TSV，UTF-8）生成为消费端契约的标准映射工作簿。

契约（与消费端 read_enum_mappings_from_excel 对齐）：
- 表头三列固定为 mappingType / orgValue / mappingValue，列名与顺序规定死，
  spec 不允许自定义其他列名；mappingType 必须为 const，orgValue / mappingValue
  必须为 source；
- Sheet 名 = 目标字段名；
- mappingType 取值仅 EQUAL / REGULAR；REGULAR 写裸值，通配符由消费端包装；
- orgValue 为空的行会被消费端跳过、mappingValue 为空回落 orgValue，因此生成端
  必须保证两列非空；空 Sheet 在消费端是错误，生成端直接拒绝产出。

spec JSON 结构：
    {
      "columns": [
        {"name": "mappingType", "const": "EQUAL"},
        {"name": "orgValue", "source": "取值"},
        {"name": "mappingValue", "source": "攻击类型"}
      ],
      "sheets": [
        {"names": ["威胁名称"], "filter": {"field": "级别", "equals": "二级"}},
        {"names": ["威胁信息", "威胁类型"], "filter": {"field": "级别", "equals": "三级"}}
      ]
    }

命令行用法：
    python excel_gen_mapping.py <输入.csv|.tsv> <输出.xlsx> --spec spec.json [--verify]
"""

import argparse
import csv
import json
import os
import sys

from openpyxl import Workbook, load_workbook

VALID_MAPPING_TYPES = {"EQUAL", "REGULAR"}
INVALID_SHEET_NAME_CHARS = set('[]:*?/\\')

# 消费端契约列：列名与顺序规定死，不允许自定义（与 read_enum_mappings_from_excel 对齐）。
# 元组元素为 (契约列名, 声明方式)：mappingType 为 const，其余两列为 source。
CONTRACT_COLUMNS = (
    ("mappingType", "const"),
    ("orgValue", "source"),
    ("mappingValue", "source"),
)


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


def build_columns(spec: dict, header: list):
    """校验列定义为契约三列（列名与顺序规定死），返回 [(列名, 'const'|'source', 取值)]。"""
    columns = spec.get("columns")
    if not isinstance(columns, list) or not columns:
        raise ValueError("spec.columns 必须是非空数组")
    if len(columns) != len(CONTRACT_COLUMNS):
        raise ValueError(
            f"spec.columns 必须且只能是契约三列 {list(CONTRACT_COLUMNS)}，当前 {len(columns)} 列"
        )
    result = []
    for idx, (contract_name, contract_kind) in enumerate(CONTRACT_COLUMNS):
        col = columns[idx]
        if not isinstance(col, dict):
            raise ValueError(f"columns[{idx}] 必须是对象")
        name = str(col.get("name") or "").strip()
        if name != contract_name:
            raise ValueError(
                f"columns[{idx}] 列名固定为 '{contract_name}'（契约列名与顺序不允许自定义），"
                f"当前: '{name}'"
            )
        if contract_kind == "const":
            if col.get("const") is None:
                raise ValueError(f"列 {name} 必须以 const 声明常量（如 \"EQUAL\"）")
            value = str(col["const"]).strip()
            if not value:
                raise ValueError(f"列 {name} 的 const 不能为空")
            if value not in VALID_MAPPING_TYPES:
                raise ValueError(
                    f"列 {name} 的 const 只支持 {sorted(VALID_MAPPING_TYPES)}，当前: {value}"
                )
            result.append((name, "const", value))
        else:
            source = col.get("source")
            if source is None:
                raise ValueError(f"列 {name} 必须以 source 声明来源列")
            src = str(source).strip()
            if not src:
                raise ValueError(f"列 {name} 的 source 不能为空")
            if src not in header:
                raise ValueError(f"列 {name} 的 source '{src}' 不在输入表头中: {header}")
            result.append((name, "source", src))
    return result


def build_sheet_groups(spec: dict, header: list):
    """校验 sheet 组定义，返回 [{names, field, equals}]。"""
    groups = spec.get("sheets")
    if not isinstance(groups, list) or not groups:
        raise ValueError("spec.sheets 必须是非空数组")
    seen_names = set()
    result = []
    for idx, group in enumerate(groups):
        if not isinstance(group, dict):
            raise ValueError(f"sheets[{idx}] 必须是对象")
        names = group.get("names")
        if not isinstance(names, list) or not names:
            raise ValueError(f"sheets[{idx}].names 必须是非空数组")
        clean_names = []
        for raw in names:
            name = str(raw).strip()
            if not name:
                raise ValueError(f"sheets[{idx}].names 存在空名称")
            if len(name) > 31:
                raise ValueError(f"Sheet 名超过 31 字符: {name}")
            if INVALID_SHEET_NAME_CHARS & set(name):
                raise ValueError(f"Sheet 名含非法字符 []:*?/\\ 之一: {name}")
            if name in seen_names:
                raise ValueError(f"Sheet 名重复: {name}")
            seen_names.add(name)
            clean_names.append(name)
        flt = group.get("filter")
        if not isinstance(flt, dict):
            raise ValueError(f"sheets[{idx}].filter 必须是对象")
        field = str(flt.get("field") or "").strip()
        equals = flt.get("equals")
        if not field:
            raise ValueError(f"sheets[{idx}].filter.field 不能为空")
        if equals is None or not str(equals).strip():
            raise ValueError(f"sheets[{idx}].filter.equals 不能为空")
        if field not in header:
            raise ValueError(f"sheets[{idx}].filter.field '{field}' 不在输入表头中: {header}")
        result.append({"names": clean_names, "field": field, "equals": str(equals).strip()})
    return result


def generate_rows(records, columns, field, equals):
    """按 equals 过滤并生成行；任何列值为空即报错（消费端不允许空值行）。"""
    rows = []
    for rec in records:
        if rec[field] != equals:
            continue
        row = []
        for name, kind, value in columns:
            cell = value if kind == "const" else rec[value]
            if not cell:
                raise ValueError(
                    f"输入第 {rec['_line']} 行生成的列 {name} 为空"
                    f"（{'常量' if kind == 'const' else '来源列 ' + value}）；映射表列值不能为空"
                )
            row.append(cell)
        rows.append(tuple(row))
    return rows


def warn_duplicates(names, rows) -> None:
    seen = set()
    dup_count = 0
    for row in rows:
        if row in seen:
            dup_count += 1
        seen.add(row)
    if dup_count:
        print(f"[WARN] sheet {names[0]} 存在 {dup_count} 条完全重复行（消费端会去重，已原样保留）")


def generate(input_file: str, output_file: str, spec_path: str):
    """生成工作簿，返回 (列名列表, [(sheet名, 预期行列表)]) 供验证使用。"""
    header, records = read_table(input_file)
    spec = load_spec(spec_path)
    columns = build_columns(spec, header)
    groups = build_sheet_groups(spec, header)

    column_names = [c[0] for c in columns]
    wb = Workbook()
    wb.remove(wb.active)
    expected = []
    sheet_rows = {}
    for group in groups:
        rows = generate_rows(records, columns, group["field"], group["equals"])
        if not rows:
            raise ValueError(
                f"sheet 组 {'/'.join(group['names'])} 过滤 {group['field']}={group['equals']} 无命中行；"
                f"消费端语义下空 Sheet 是错误，已拒绝生成"
            )
        warn_duplicates(group["names"], rows)
        for name in group["names"]:
            ws = wb.create_sheet(title=name)
            ws.append(column_names)
            for row in rows:
                ws.append(list(row))
            expected.append((name, rows))
            sheet_rows[name] = len(rows)

    wb.save(output_file)
    total = sum(sheet_rows.values())
    print(f"✅ 生成完成: {len(sheet_rows)} 个 Sheet / {total} 行")
    print(f"💾 结果已保存至: {output_file}")
    print(f"[STATS] input_rows={len(records)}")
    print(f"[STATS] sheet_count={len(sheet_rows)}")
    print(f"[STATS] total_rows={total}")
    print(f"[STATS] sheet_rows={json.dumps(sheet_rows, ensure_ascii=False)}")
    return column_names, expected


def verify_output(output_file: str, column_names, expected) -> list:
    """按消费端语义回读输出文件，返回问题列表（空列表 = 通过）。"""
    problems = []
    wb = load_workbook(output_file, read_only=True, data_only=True)
    try:
        expected_names = [name for name, _ in expected]
        if wb.sheetnames != expected_names:
            problems.append(f"Sheet 名单或顺序不符: 预期 {expected_names}，实际 {wb.sheetnames}")
            return problems
        mt_idx = column_names.index("mappingType") if "mappingType" in column_names else None
        ov_idx = column_names.index("orgValue") if "orgValue" in column_names else None
        mv_idx = column_names.index("mappingValue") if "mappingValue" in column_names else None
        for name, rows in expected:
            actual = [
                tuple("" if v is None else str(v).strip() for v in r)
                for r in wb[name].iter_rows(values_only=True)
            ]
            actual = [r for r in actual if any(r)]
            if not actual:
                problems.append(f"sheet {name} 为空")
                continue
            header_row, body = actual[0], actual[1:]
            if header_row != tuple(column_names):
                problems.append(f"sheet {name} 表头不符: {header_row}")
                continue
            if body != rows:
                problems.append(
                    f"sheet {name} 内容与预期不一致（预期 {len(rows)} 行，实际 {len(body)} 行）"
                )
                continue
            for i, row in enumerate(body, start=2):
                if mt_idx is not None and row[mt_idx] not in VALID_MAPPING_TYPES:
                    problems.append(f"sheet {name} 第 {i} 行 mappingType 非法: {row[mt_idx]}")
                if ov_idx is not None and not row[ov_idx]:
                    problems.append(f"sheet {name} 第 {i} 行 orgValue 为空")
                if mv_idx is not None and not row[mv_idx]:
                    problems.append(f"sheet {name} 第 {i} 行 mappingValue 为空")
    finally:
        wb.close()
    return problems


def main():
    p = argparse.ArgumentParser(description="按 spec 从 CSV/TSV 生成标准映射 Excel")
    p.add_argument("input", help="输入数据文件（CSV/TSV，UTF-8）")
    p.add_argument("output", nargs="?", default=None, help="输出 xlsx，默认输入同名加 _映射")
    p.add_argument("--spec", required=True, help="生成规则 spec JSON 文件路径")
    p.add_argument("--verify", action="store_true", help="生成后按消费端语义回读校验")
    args = p.parse_args(sys.argv[1:])

    output_path = args.output
    if output_path is None:
        base, _ = os.path.splitext(args.input)
        output_path = f"{base}_映射.xlsx"

    try:
        column_names, expected = generate(args.input, output_path, args.spec)
    except Exception as e:
        print(f"❌ 执行出错: {e}")
        sys.exit(1)

    if args.verify:
        problems = verify_output(output_path, column_names, expected)
        if problems:
            for item in problems:
                print(f"❌ 验证失败: {item}")
            sys.exit(1)
        print(f"✅ 验证通过: {len(expected)} 个 Sheet 回读与预期逐行一致")
        print("[STATS] verify=pass")


if __name__ == "__main__":
    main()
