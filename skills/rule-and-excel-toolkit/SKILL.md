---
name: rule-and-excel-toolkit
description: 解析规则批处理与 Excel 日志数据加工的执行型工具集。当用户要处理 Base64/JSON 解析规则（层级编号、normalize 字段置空/删除、UUID 替换与引用同步、入口/子规则克隆、conditionMatch 规则链组装），或日志 Excel（预检、字段提取、筛选、去重、拆 Sheet、IP 关联、生成标准映射表、标准字段比对与厂商自定义字段字典）时使用；仅用于这两类任务。
---

# 解析规则与 Excel 日志加工工具集

## 1. Skill 定位

这是一个**执行型 Skill**。触发后应优先调用 `scripts/` 下已有能力完成任务，并返回最终结果文件，而不是只给用户脚本、伪代码或手工操作说明。

核心原则：

- **统一入口优先**：跨 Agent 调用统一使用 `scripts/toolkit.py`；独立脚本只是兼容入口和业务实现层，不要让宿主依赖其自然语言 stdout 判断业务结果。
- **优先复用**：已有脚本能完成时，不重新实现同类逻辑。
- **参数适配优先**：字段名、前后缀、输出路径等差异优先通过 CLI 参数解决，不修改源码。
- **执行后验证**：任务完成前必须读取统一结果或脚本验证结果，确认输出可信。
- **保护原始数据**：除非用户明确要求，不覆盖原始输入文件；输出使用新文件名。
- **宿主无关**：宿主只决定「如何执行命令」，不决定「执行哪个业务逻辑」。

不使用场景：与解析规则、日志 Excel 无关的普通编程；普通文档、PPT、网页、图片生成；已有专用 Skill 明显更匹配的任务。

新增正式能力必须注册到 `scripts/common/registry.py` 并遵循 `references/cli-contract.md`；禁止以 `_new`、`_v2`、`_final`、客户名后缀等复制变体长期存在。若必须临时应急实现，应明确告知用户它不是标准能力，后续收敛回正式脚本。

## 2. 标准执行流程

1. 识别输入类型：Base64 解析规则，或 Excel 文件。不确定时先检查文件或解码内容——Base64 解码后若为 JSON 数组且元素含 `id`、`name`、`normalize`、`parser` 等解析规则结构，则按解析规则处理。
2. 识别用户意图，从「选型表」选择统一 CLI command；用户表达有歧义时按「歧义处理」解读。
3. Excel 的提取、去重、拆分类任务先执行 `excel inspect` 预检。
4. 通过统一入口执行：`python scripts/toolkit.py <rule|excel> <command> --input <path> [--output <path>] [业务参数...]`。
5. 优先读取 `--format json` 的结构化结果；需要先确认调用计划时用 `--dry-run`；支持验证的命令优先带 `--verify`。
6. 验证通过后返回最终文件路径，并按「输出要求」向用户报告。

命令专属语义、默认行为与坑见 `references/rule-scripts.md` 与 `references/excel-scripts.md`；参数语法以 `--help` / `--dry-run` 为准。

## 3. 运行环境

解析规则类脚本仅依赖 Python 标准库；Excel 类脚本需要 `pandas` + `openpyxl`。Excel 任务先探测当前 Python：

```bash
python -c "import sys, pandas, openpyxl; print(sys.executable)"
```

- 当前 Python 可用直接复用；不可用时探测现有 conda/venv 环境；宿主支持环境缓存时可复用已验证的 Python。
- 未经用户明确同意，不新建虚拟环境、不安装依赖。

**宿主无关原则**：业务逻辑、脚本选择、验证标准不绑定任何 Agent——Skill 内只依赖 Python、输入文件和脚本参数；不把 `.dsh/`、PowerShell、Bash 或任一宿主专属机制作为强制依赖；平台专属接入说明放仓库级文档或宿主配置，不写入核心业务逻辑。

## 4. 选型表

| 输入 | 用户需求 | 统一命令 |
|---|---|---|
| Base64 txt | 加层级编号（`01_`、`0101_`） | `rule hierarchy` |
| Base64 txt | 清空/删除 normalize field | `rule clear-field` |
| Base64 txt | 换 UUID / 复制整批规则 / 改 name 前后缀 | `rule reuuid` |
| Base64 txt | 只克隆入口规则 N 份（子规则共享） | `rule clone-entry` |
| Base64 txt | 复制某一条子规则 N 份（独立副本） | `rule clone-rule` |
| Base64 txt | 入口规则 + 子规则组装规则链 | `rule link` |
| .xlsx | 提取/去重/拆分前预检 | `excel inspect` |
| 设备清单 + 日志 xlsx | 按 IP 关联汇总 | `excel join` |
| .xlsx 含日志列 | 提取多个字段 | `excel extract` |
| .xlsx 含日志列 | 关键词筛选 | `excel filter` |
| .xlsx 含日志列 | 按字段值拆多个 Sheet | `excel split` |
| .xlsx 含日志列 | 按指定列分别去重 | `excel dedup` |
| CSV/TSV 数据表 | 按 spec 生成标准映射 Excel（多 Sheet） | `excel gen-mapping` |
| 字段清单 CSV/TSV + 标准字段目录 | 字段清单查重（哪些标准命中、哪些全新） | `excel dict-diff` |
| 判定后字段清单 CSV/TSV | 生成厂商自定义字段字典 Excel（批次编号+厂商后缀） | `excel gen-dict` |

命令与兼容脚本的映射以 `scripts/common/registry.py` 为准。

### 日志列保留契约（硬约束）

凡从日志 Excel 提取/去重/拆分字段的命令（`excel extract` / `excel dedup` / `excel split`），输出中**默认必须保留原始日志列，且固定置于最后一列**；该契约由脚本实现保证，Agent 不得在标准命令之外另做筛列、重排或后处理导致日志列丢失或挪位。仅当用户明确要求去除日志列时，才用 `--drop-log-column`（`excel split` 无此需求时用 `--keep-columns` 不含日志列即可）。生成枚举值清单、映射表等交付物时同样遵守：需要可追溯性就保留日志列置末，用户没要求去除就不要去。

## 5. 歧义处理

### 用户表达 → 能力选择

| 用户表达 | 实际含义 | 处理方式 |
|---|---|---|
| 加前缀 / 加后缀 | 只改顶层 name | `rule reuuid --prefix-only` |
| 加层级编号 / 01_ / 0101_ | 按 ref 生成编号 | `rule hierarchy` |
| 换 UUID / 重新出规则 ID / 复制整批规则 | 顶层 UUID 全换并同步引用 | `rule reuuid` |
| 只复制入口规则 | 子规则共享不变 | `rule clone-entry` |
| 复制某一条子规则 N 条 | 独立副本，新 UUID + `_copyN`，不接线 | `rule clone-rule` |

### 「删除字段」的两种语义（rule clear-field）

| 用户原话 | 默认解释 | mode |
|---|---|---|
| 清空 / 置空 / 让字段失效 | field 值改为空字符串，条目保留 | `clear` |
| 删掉 / 去掉 / 删除字段（未强调条目） | 默认仍按置空理解 | `clear` |
| 删除整个条目 / 移除归一化项 | 条目从 normalize 消失 | `remove` |

### 克隆类能力对比

| 能力 | 选中对象 | 副本数量 | 接线 |
|---|---|---|---|
| `rule clone-entry` | 所有入口规则 | 按 `--suffixes` 列表 | 副本继续 `case.rule.ref` 引用原子规则 |
| `rule clone-rule` | 指定 `--rule-id` 的一条规则 | 按 `--count` 整数 | 不接线，独立副本 |
| `rule reuuid` | 整批规则 | 1:1（不增数量） | 同步全量引用 |

### 「新增自定义字段」与解析规则加字段的边界

| 用户表达 | 处理方式 |
|---|---|
| 新增自定义字段 / 字段字典 / 和标准字段去重出字典 | `excel dict-diff` 查重 → 宿主与用户语义判定 → `excel gen-dict` 生成字典 Excel |
| 往解析规则里加字段（塞值 / 事件名称等） | 不属于本能力——那是 parser-skills 的 field-adjust |

缺少真正阻塞执行的关键参数时只问一次；能通过预检、脚本默认值或现有文件结构推断的，不重复询问。

## 6. 验证标准

不能只因为脚本退出码为 0 就认定业务结果正确；支持验证的命令优先带 `--verify`，统一层验证与旧脚本内建验证并列执行，任一失败则总体验证失败。解析规则的核心不变量：处理后**不得新增未知引用**（`new_unknown_refs = unknown_refs_after - unknown_refs_before` 必须为空）。

统一层 `--verify` 自动检查与 Agent 任务级核对（规则数量/UUID 替换数/引用指向；Excel 行数/非空率/Sheet 唯一值/诊断码/抽查/截断风险）的完整清单见 `references/cli-contract.md`「验证规则」。

## 7. 输出要求

统一 CLI 模式下优先读取结构化结果（`status` / `stats` / `verification` / `warnings` 等，字段清单见 `references/cli-contract.md`）。

任务完成后至少告诉用户：

1. 做了什么处理；
2. 输入/输出的关键统计；
3. 验证是否通过；
4. 是否存在截断、未匹配、外部引用或其他风险；
5. 最终结果文件路径；
6. 是否仍有手工项，例如 `conditionMatch` 中尚未替换的 `'xxx'`。
