# Changelog

本项目显著变更的记录，按 [Keep a Changelog](https://keepachangelog.com/zh-CN/) 风格维护，版本号遵循 [SemVer](https://semver.org/lang/zh-CN/)。

## [0.10.0] - 2026-11-27

### Added

- 列序契约：`excel extract` / `excel dedup` / `excel split` 输出中原始日志列**默认保留且固定置于最后一列**（`split` 三种 keep 模式一致；此前 extract / dedup 仅保留不保证位置，split 的 `--keep-columns` / `--keep-all-columns` 模式下日志列位置随输入顺序漂移）。`excel extract` / `excel dedup` 新增 `--drop-log-column`（仅当用户明确要求去除时使用；dedup 中日志列同时是去重列时报错拒绝；extract 去除后 `--verify-sample` 自动跳过并告警）。两命令同步注册到统一 CLI；SKILL.md 新增「日志列保留契约（硬约束）」小节，禁止 Agent 在标准命令之外做导致日志列丢失或挪位的后处理。

### Changed

- `tests/test_cli_e2e.py`：`excel extract` / `excel dedup` E2E 补列序断言（日志列最后一列，dedup 对全部 Sheet 断言）；新增 `--drop-log-column` E2E；`split --keep-all-columns` 列序断言按新契约修正（日志列从输入位挪至末尾）。

## [0.9.0] - 2026-11-26

### Added

- 新增 `excel dict-diff` 与统一命令注册：字段清单（CSV/TSV，必需列「字段名称」）与标准字段目录（`--catalog` 显式传入 TSV）精确比对，产出三档结论（标准命中-英文 / 标准命中-中文 / 标准命中-中英 / 全新）；输出含「比对结果」与「全新字段清单」两个 Sheet 的报告 xlsx，后者可直接整理后作为 `excel gen-dict` 的输入。语义近似判断不在脚本内，由宿主 agent 与用户决策。
- 新增 `excel gen-dict` 与统一命令注册：按 spec（`vendor_suffix` / `id` / `defaults` / `sheet_name`）把判定后的字段清单生成为 10 列厂商自定义字段字典 Excel。编号对齐既有厂商批次规律（随机或指定批次前缀 + 批内补零连续序号），厂商后缀统一追加、已自带只告警不重复追加；系统属性名称与字段名称双向一对一、属性类型白名单等校验报错不产出半成品；类型非枚举但填枚举值仅告警。
- 统一 CLI 对 `excel.dict-diff` / `excel.gen-dict` 透传 `--verify`；两命令 `--verify` 均按契约回读输出文件校验（表头、行数、编号格式与连续性、一对一、结论合法性）。

### Changed

- `common/registry.py` 命令数 13 → 15；`tests/test_cli_contract.py` 命令数断言与两条新命令 help 契约同步；`tests/test_cli_e2e.py` 新增 5 条真实 E2E（比对命中统计与双 Sheet 内容、字典编号与后缀、随机前缀、一对一重复拒绝、后缀不重复追加）。
- SKILL.md：frontmatter description 增补「标准字段比对与厂商自定义字段字典」；选型表新增两行；歧义处理新增「新增自定义字段」与 parser-skills field-adjust 的边界说明；`references/excel-scripts.md` 新增 `excel dict-diff` / `excel gen-dict` 两节语义与坑说明。

## [0.8.2] - 2026-11-25

### Changed

- `excel gen-mapping` 契约列规定死：`spec.columns` 列名与顺序固定为 `mappingType` / `orgValue` / `mappingValue`，不再允许自定义列名、增删列或调换顺序（`mappingType` 必须为 `const`，`orgValue` / `mappingValue` 必须为 `source`）；非契约 spec 直接报错退出、不产出半成品。脚本契约注释、`references/excel-scripts.md` 同步；`tests/test_cli_e2e.py` 新增契约校验 E2E（非契约列名报错且不产出文件）。

## [0.8.1] - 2026-11-23

### Changed

- 技能文档单一事实源收敛（决策见 `docs/adr/0006`）：SKILL.md 为面向 agent 的唯一事实源；README 瘦身为「定位 + 安装 + 指针」，命令表与脚本表不再双处维护（修复 README「12 个脚本」漂移，实际 14 个业务脚本 / 13 个统一命令）；命令→兼容脚本映射改以 `scripts/common/registry.py` 为准，不再写入文档。
- `references/platform-compatibility.md` 并入 SKILL.md「运行环境」（宿主无关原则 + 唯一一份 Python 探测块），文件移除；技能内文档 5 → 4 个 md。
- 验证清单归一到 `references/cli-contract.md`「验证规则」（统一层 `--verify` 自动检查 + Agent 任务级核对）；SKILL.md「验证标准」只留需求级表述与指针。
- SKILL.md frontmatter description 简化（约 −50%）：删除实现说明句，负向排除改为正向收口；选型表移除「兼容脚本」列。

### Removed

- 清理技能目录内打包残留 `skills/rule-and-excel-toolkit/rule-and-excel-toolkit.zip` 与 `__pycache__` 目录。

## [0.8.0] - 2026-11-20

### Added
- `rule hierarchy` 新增 `--orphan-subs attach`：当 ref 树中恰好只有 1 个入口规则（`subResolver=0`）时，把未被引用的子规则（`subResolver=1`）按数组顺序挂到该入口下编号 `0101`、`0102`…（多入口报错退出）；不传时保持原有行为（无 ref 时所有规则各自作为根节点顺序编号）。适用于入口与子规则尚未接线、但需先按「入口+子规则」语义编号的场景。
- `rule reuuid` 新增三个 name 改写选项：`--strip-prefix`（移除顶层 name 指定前缀，逗号分隔多个，在加前缀之前执行）、`--entry-suffix`（仅给入口规则 `subResolver=0` 追加后缀）、`--target-suffix 规则名:后缀`（可重复传多个，命中规则只加该后缀并跳过统一 `--suffix`）；统一 CLI 支持可重复选项透传，脚本新增 `names_changed` / `uuid_replaced` / `rule_count` 等结构化 `[STATS]` 输出。
- 新增 `excel_gen_mapping.py` 与统一命令 `excel gen-mapping`：按 spec 声明把 CSV/TSV 数据生成为标准映射工作簿。三列契约 `mappingType`/`orgValue`/`mappingValue`（Sheet 名=目标字段名），列支持 `const` 常量与 `source` 源列映射，sheet 组可声明多个目标字段名共享同一 `equals` 过滤；过滤无命中、列值为空、Sheet 名非法均拒绝产出；`--verify` 按消费端读取语义回读输出逐行校验。

### Changed
- `common/registry.py` 为 `rule hierarchy` 登记 `--orphan-subs` 选项；脚本语义文档同步（现位于 `references/rule-scripts.md`）。
- `CommandSpec` 新增 `output_ext` 字段：输出扩展名与输入不同时（CSV → xlsx）默认输出名使用该扩展；`excel gen-mapping` 默认输出为 `<输入名>_映射.xlsx`。
- `inspect_excel` 对非 Excel 扩展名的输入（如 CSV）跳过输入工作簿读取，不再误报验证错误；统一 CLI 对 `excel gen-mapping` 透传 `--verify`。
- `tests/test_cli_contract.py` 命令数断言 12 → 13，新增 gen-mapping help 契约；`tests/test_cli_e2e.py` 新增 gen-mapping 三条真实 E2E（多 Sheet 内容断言、默认输出名、空过滤组拒绝），并修正 `test_rule_hierarchy_root_code` 断言（`sorted()` 顺序写反，改集合比较）。
- SKILL.md 重构为路由层（376 行 → 约 160 行）：统一命令表与选型表合并为一张「选型表」；逐脚本参数文档下推到新增的 `references/rule-scripts.md` 与 `references/excel-scripts.md`，参数语法以 `--help` / `--dry-run` 为准；扩展边界收敛为指向 `references/cli-contract.md` 的指针；触发范围清单与 frontmatter description 重复，不再在正文重复。
- SKILL.md 选型表与 `references/excel-scripts.md` 同步 `excel gen-mapping` 语义与 spec 结构。

## [0.7.0] - 2026-09-16

### Added
- 新增 `rule_clone_rule.py` 与统一命令 `rule clone-rule`：按顶层 `id` 精确选中一条规则（通常为自包含子规则），按 `--count N` 复制 N 份独立副本；每份换新 UUID、name 加 `_copy1`…`_copyN`（`--suffix` 可改前缀），入口规则与其他规则原样不动、副本不接线。区别于 `rule clone-entry`（克隆入口规则、子规则共享）与 `rule reuuid`（整批 1:1 换 ID、不增数量）。
- `rule hierarchy` 新增 `--root-code`：指定根节点编号（如 `0101`），不传则按 `01`、`02`… 依次编号。

### Changed
- `common/registry.py` 登记 `rule clone-rule`（命令总数 11 → 12）。
- `tests/test_cli_contract.py` 命令数断言同步为 12；`tests/test_cli_e2e.py` 新增 `test_rule_clone_rule` 真实 E2E。
- SKILL.md、README.md 同步命令表、触发范围、选型表与新旧脚本差异说明。
- `rule_hierarchy_number.py` 补 `--root-code` 参数，`SKILL.md` 6.1 与 `tests/test_cli_e2e.py`（新增 `test_rule_hierarchy_root_code`）同步。

## [0.6.0] - 2026-09-08

### Added
- `excel split` 新增 `--keep-all-columns`：显式保留全部源列，用于恢复「保留全部源列」的旧默认行为。

### Changed
- `excel_split_by_deviceaddress.py` 默认行为由「保留全部源列」改为「只保留日志列，再追加提取字段」；需要保留其他源列时用 `--keep-columns` 指定，需要保留全部源列时用 `--keep-all-columns`。
- `package.json` 版本同步到 `0.6.0`。

## [0.5.0] - 2026-09-07

### Added
- 新增统一入口 `scripts/toolkit.py`，以 `rule <command>` / `excel <command>` 方式统一调用现有 11 个业务脚本。
- 新增 `scripts/common/` 公共 CLI 基础设施：命令注册、统一 Result、human/json 输出、稳定退出码。
- 新增 `references/cli-contract.md`，定义公共参数、JSON schema、退出码与新增命令注册规则。
- 新增 repo 级 `tests/test_cli_contract.py`，检查命令注册、脚本存在性、输出后缀、参数唯一性、统一 help、JSON dry-run schema 与 parser 配置契约。
- 新增 `tests/test_cli_e2e.py`，在 CI 动态生成 Base64 规则与 Excel fixture，真实执行全部 11 个统一 CLI 命令。
- 新增结构化输出检查：规则类直接校验 Base64/JSON、顶层 ID 唯一性及处理前后未知引用差集；Excel 类直接读取输出工作簿统计 Sheet、行数与列名。
- 统一 CLI 支持 `--format human|json`；JSON 输出带 `schema_version: 1.0`。
- 支持 `--dry-run`，可在不执行旧脚本、不写输出文件的情况下检查最终调用计划。
- `excel split` 新增 `--keep-columns`、`--no-full-sheet`、`--tail-fields`，支持选择保留源列、控制全量 Sheet 与配置 plain KV 尾字段。

### Changed
- 现有独立脚本继续保留为兼容入口；跨 Agent 集成优先使用 `toolkit.py`，避免依赖各脚本不同的参数和自然语言 stdout。
- 所有产生输出文件的统一命令开放结构化 `--verify`；旧脚本专属验证与统一输出验证并列执行，任一失败则总体验证失败。
- JSON `stats` 优先合并标准 `[STATS]` 与真实输出文件检查结果，降低 Agent 对 `legacy_stdout` 的依赖。
- 公共日志字段解析器不再硬编码 `raw_data` 为尾字段，改由 `tail_fields` 显式配置。
- `excel_split_by_deviceaddress.py` 兼容 pandas 3.0 移除 `DataFrame.applymap()` 的变化，同时保留旧版 pandas 回退路径。
- `package.json` 版本同步到 `0.5.0`，项目描述改为跨 Agent Skill，同时保留 DSH provider bundle 兼容。
- CI 新增 Python 3.11、安装 `requirements.txt`，并运行 Node bundle 校验、CLI contract tests 与 11 命令 E2E。

## [0.4.0] - 2026-09-07

### Added
- 新增 `skills/rule-and-excel-toolkit/references/platform-compatibility.md`，记录跨 Agent 兼容原则与 Python 环境探测方式。
- SKILL.md 新增统一验证标准：解析规则任务比较处理前后未知引用集合，禁止产生新的未知 UUID 引用；Excel 任务统一检查行数、字段非空率、Sheet/唯一值数量、诊断码、抽查结果与截断风险。
- SKILL.md 新增代码扩展边界：禁止长期保留 `_new`、`_v2`、`_final`、客户名后缀等复制型变体脚本，优先通过 CLI 参数或公共策略扩展现有脚本。

### Changed
- SKILL.md 重构为单 Skill 的跨 Agent 执行协议，继续统一管理解析规则与 Excel 日志两类能力，不拆分 Skill。
- 移除 DSH/pwsh/`.dsh/python-env` 等宿主专属强绑定表述，改为使用当前 Agent 可用的命令执行能力；业务逻辑保持宿主无关。
- Python Excel 环境探测命令修复为 `python -c "import sys, pandas, openpyxl; print(sys.executable)"`，补齐缺失的 `import sys`。
- 精简重复的触发、脚本选型和执行说明，将 SKILL.md 定位为“意图识别 + 脚本选择 + 执行约束 + 验证标准”的决策中心。
- `TRUNCATED_TAIL` 描述由“确定源文件已截断”调整为“达到 Excel 长度上限或表现出疑似截断的风险提示”，避免把风险判断表述为绝对事实。
- `conditionMatch` 的 `'xxx'` 明确为占位条件：若用户已经提供真实匹配值，不应把占位符作为完整最终交付。
- 明确已有脚本能够覆盖时不得重新实现同功能逻辑，列名差异优先通过 CLI 参数适配。
- README.md 与当前跨 Agent 架构同步：项目定位改为宿主无关 Agent Skill，DSH 调整为兼容使用示例；运行环境、验证原则和 split field 描述与 SKILL.md 对齐。
- CONTEXT.md 与当前术语同步：区分“顶层规则”和“入口规则”，将“复制规则”明确为整批规则克隆；新增外部引用、宿主、环境缓存术语，并把 `TRUNCATED_TAIL` 统一为“截断风险”语义。

### Fixed
- 修正跨 Agent 示例中的平台名称笔误：`Hermars` → `Hermes`，同步 README.md 与 SKILL.md。

## [0.3.0] - 2026-09-07

### Added
- 新增 `rule_clone_entry.py`：只克隆入口规则（`subResolver=0`）N 份，子规则一字不改、UUID 不变；每份副本顶层 `id` 换新 UUID、顶层 `name` 加后缀（`--suffixes _new1,_new2`）、内嵌 redirect case 的 analyzer `rule.id` 重生成，`case.rule.ref` 继续引用同一批子规则。区别于 `rule_replace_uuid.py`：后者是整批规则全换 UUID。

### Changed
- SKILL.md：选型表登记 `rule_clone_entry.py`；新增「只克隆入口规则」小节；frontmatter `description` 补充触发场景。
- README.md：脚本一览表补充 `rule_clone_entry.py`。
- CONTEXT.md：新增「只克隆入口规则」术语。

## [0.2.0] - 2026-09-03

### Added
- `excel_extract_log_fields.py` 新增键值对日志格式支持（`key="value"|||` 管道分隔），与 JSON 体自动双格式适配；此前该格式会静默提取出全空列。
- `excel_extract_log_fields.py` 新增截断兜底：源文件被 Excel 32767 字符单元格上限截断、值有起始引号无闭合引号时，尽力提取到串尾并标记 `TRUNCATED_TAIL` 诊断。
- `excel_extract_log_fields.py` 新增 `--verify-sample N`：随机抽 N 行做「提取值 == 日志原文值」独立回对，捕获静默漏提。
- 新增 `excel_inspect.py`：只读预检工具——日志格式识别、目标字段出现率/非空率、截断风险行数、空日志行数。kv 识别覆盖 syslog 风格（带引号键 ≥1 个或不带引号键 ≥3 个）。
- 新增 `excel_dedup_sheets.py`：按指定列去重保留首条，每列一个 `<列名>去重` Sheet；提取逻辑复用主提取脚本。

### Changed
- `excel_extract_log_fields.py` 的 JSON 策略改为「仅在真正解析出 dict 时短路」，修复「日志含 `{` 但解析失败时带着空结果提前返回」的问题。
- 诊断码统一为 `OK` / `EMPTY_INPUT` / `TRUNCATED_TAIL` / `REGEX_MISS(matched=x/y)` / `RAW_EVENT_IS_NULL`，含义写入 SKILL.md。
- SKILL.md：「标准动作」新增 Excel 任务先预检一步；选型表登记两个新脚本；「重要边界」改为两级表述（列名不匹配用参数；格式不匹配允许工作区变体但须提醒登记回仓库）；新增 32767 截断失败模式说明。
- CONTEXT.md 补充 键值对日志 / 去重 Sheet / 预检 / 截断行 / 抽查回对 术语。

## [0.1.1] - 2026-09-01

### Fixed
- `excel_extract_log_fields.py`：提取字段时保留原始所有列（原实现只留日志列 + 提取列，漏掉原始数据列）。
- `excel_split_by_deviceaddress.py`：同样保留原始所有列。

### Added
- `rule_replace_uuid.py` 新增 `--prefix-only`：只给顶层 name 加前缀/后缀、跳过 UUID 替换（所有 ID 不动）。
- `excel_split_by_deviceaddress.py` 新增 `--split-field`：按任意字段去重并拆多 Sheet（默认 deviceAddress）。

### Changed
- SKILL.md 新增「前缀 / 编号 / 换 UUID（复制规则）」术语映射表，消除「加前缀 vs 加编号 vs 换 UUID」的歧义；把「复制/克隆规则」纳入换 UUID 触发词；拆分脚本改为「按某字段去重」。
- CONTEXT.md 补充 字面前缀 / 层级编号 / 复制规则 / 拆分字段 术语。

## [0.1.0] - 2026-09-01

### Added
- 将 `rule-and-excel-toolkit` skill 打包为 DSH 插件（provider bundle）：`SKILL.md` + 8 个脚本随包分发。
- 新增「运行环境」跑前序：先探测现有环境、缺失时征询用户新建虚拟环境并自动装依赖、把选中环境记 `.dsh/python-env` 复用。
- 补文档化第 8 个脚本 `excel_split_by_deviceaddress.py`。
- 新增 GitHub Actions CI 校验（`node verify.mjs`）。
- 新增 `README.md`、`LICENSE`（MIT）、`requirements.txt`、`CONTEXT.md` 与决策记录（`docs/adr/`）。
