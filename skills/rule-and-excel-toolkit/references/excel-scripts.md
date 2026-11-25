# Excel 脚本参考（excel 域）

本文件是 `excel` 域六个能力的语义参考。

- 跨 Agent 正常执行优先走统一 CLI：`python scripts/toolkit.py excel <command> ...`。
- 参数语法以 `--help` / `--dry-run` 为准，本文件不重复参数清单，只记录 `--help` 查不到的约定、默认行为与坑。
- 提取、去重、拆分类任务必须先跑 `excel inspect` 预检（预检只读，不修改文件）。

## excel inspect（`scripts/excel_inspect.py`）

预检 Sheet、列名、行列数、日志格式、目标字段出现率/非空率、空日志行和 32767 字符截断风险。后续任务用预检结果确认列名与字段分布，不要跳过。

## excel extract（`scripts/excel_extract_log_fields.py`）

支持 JSON 与键值对两类日志，保留原始列并追加提取列；包含 JSON 解析、正则兜底与诊断信息。重要任务建议使用 `--verify-sample N` 做独立回对。

诊断码语义：

- `OK`：正常。
- `EMPTY_INPUT`：日志为空。
- `REGEX_MISS(...)`：部分目标字段未匹配。
- `TRUNCATED_TAIL`：当前单元格达到 Excel 长度上限或表现出疑似截断，应视为**截断风险**，不能仅凭当前文件恢复缺失内容。

## excel filter（`scripts/excel_filter_logs.py`）

按指定列中的关键词筛选日志行。

## excel split（`scripts/excel_split_by_deviceaddress.py`）

按指定字段值分组拆 Sheet，同时输出原始全量数据和该字段去重 Sheet。

默认 `--split-field deviceAddress`，也可指定其他已存在或已提取字段。默认只保留日志列，提取字段在前、日志列放在最后一列；需要保留全部源列时用 `--keep-all-columns`（提取字段仍在前），或按需用 `--keep-columns` 指定保留列。

## excel dedup（`scripts/excel_dedup_sheets.py`）

按一个或多个指定列分别去重，每列生成一个 `<列名>去重` Sheet，同时保留全量数据。

与 split 的区别：split 是「每个字段值一个 Sheet」；dedup 是「每个指定列一个去重 Sheet」。

## excel join（`scripts/excel_device_log_join.py`）

按设备 IP 将一份设备清单与多份日志关联，输出汇总、全量明细和按 IP 拆分 Sheet。列名差异优先用现有 `--*-col` 参数适配，不修改源码。

## excel gen-mapping（`scripts/excel_gen_mapping.py`）

按 spec 声明把结构化数据（CSV/TSV，UTF-8）生成为消费端契约的标准映射工作簿。Agent 标准动作：把用户贴出的表格数据存成 UTF-8 CSV → 按用户规则写临时 spec JSON（用完即弃，不归档）→ 跑命令读 JSON 验证结果。

契约（与消费端映射表读取语义对齐）：

- 表头三列**固定为** `mappingType` / `orgValue` / `mappingValue`，列名与顺序规定死：spec 不允许自定义其他列名、增删列或调换顺序（`mappingType` 必须为 `const`，`orgValue` / `mappingValue` 必须为 `source`）；Sheet 名 = 目标字段名；
- `mappingType` 仅 `EQUAL` / `REGULAR`；REGULAR 写裸值，通配符由消费端包装；
- `orgValue` / `mappingValue` 必须非空（消费端跳过空 orgValue，空 Sheet 即错误）。

spec 结构：

```json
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
```

行为约定：

- 列来源规定死：`mappingType` 是 `const` 常量列，`orgValue` / `mappingValue` 是 `source` 源列映射；
- sheet 组 `names` 可含多个目标字段名，共享同一 filter，生成内容相同的多份 Sheet；
- filter 只支持 `equals` 精确匹配（去空白后比较）；
- 过滤后无命中行、列值生成为空、Sheet 名非法或重复，均直接报错退出，不产出半成品；
- 同组完全重复行仅告警不拦截（消费端会去重）；
- `--verify` 按消费端语义回读输出：Sheet 名顺序、表头、逐行内容、mappingType 合法性、两列非空。
