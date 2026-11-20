# 解析规则脚本参考（rule 域）

本文件是 `rule` 域六个能力的语义参考，供兼容入口调用、排障与行为理解使用。

- 跨 Agent 正常执行优先走统一 CLI：`python scripts/toolkit.py rule <command> ...`。
- 参数语法以 `--help` / `--dry-run` 为准，本文件不重复参数清单，只记录 `--help` 查不到的约定、语义与坑。
- 用户表达层面的歧义（选哪个命令、clear 还是 remove）见 SKILL.md「歧义处理」。

## rule hierarchy（`scripts/rule_hierarchy_number.py`）

按递归 `ref` 关系还原层级，为 name 加多级编号（`01_`、`0101_`，深度不限）；自动清洗旧编号与旧前缀，避免重复叠加。输出默认加 `_层级编号` 后缀。

- 根节点编号不指定时按 `01`、`02`… 依次编号；`--root-code` 可指定（如 `0101`）。
- `--orphan-subs attach`：当 ref 树中恰好只有 1 个入口规则（`subResolver=0`）时，把未被引用的子规则（`subResolver=1`）按数组顺序挂到该入口下编号 `0101`、`0102`…；多入口时报错退出。不传时保持原有行为（无 ref 时所有规则各自作为根节点顺序编号）。适用于入口与子规则尚未接线、但需先按「入口+子规则」语义编号的场景。

## rule clear-field（`scripts/rule_clear_field.py`）

处理 `normalize` 数组中 `field` 完全匹配的条目。用户原话「清空/删掉」到 `clear` / `remove` 的映射见 SKILL.md「歧义处理」。

注意：同名字段还可能出现在 `parser.filter[].fields` 中。本脚本只处理 `normalize`。若用户明确要求同时处理其他位置，应先确认范围。

## rule reuuid（`scripts/rule_replace_uuid.py`）

替换每条顶层规则 `id`，并递归同步所有指向旧 UUID 的引用；可同时修改顶层 name。不会修改 `deviceType.id`、`filter.id`、`deviceType.name`、`parser.name` 等非顶层对象。

- 只加 name 前后缀且 UUID 不动：使用 `--prefix-only`。
- 「复制/克隆整批规则」默认走 UUID 替换模式。
- `--target-suffix 规则名:后缀` 可重复传多个，仅给命中 name 的规则加不同后缀（命中规则跳过 `--suffix` 统一后缀）。
- 重要任务建议带 `--verify`。

## rule clone-entry（`scripts/rule_clone_entry.py`）

仅克隆入口规则（`subResolver=0`）N 份；子规则原样保留、UUID 不变。副本顶层 `id` 与 redirect 内嵌 analyzer `rule.id` 会重新生成，`case.rule.ref` 继续引用原子规则。

## rule clone-rule（`scripts/rule_clone_rule.py`）

按顶层 `id` 精确选中一条规则（通常是自包含的「子规则」），深拷贝 N 份追加到数组末尾。每份副本：顶层 `id` 换成新 UUID，`name` 尾部加后缀 `_copy1`…`_copyN`。不接线：入口规则与其他规则原样不动，副本为独立规则、未被任何规则引用。

与 clone-entry / reuuid 的选型对比见 SKILL.md「克隆类能力对比」。

## rule link（`scripts/rule_link_conditionmatch.py`）

识别入口规则（`subResolver=0`）和子规则（`subResolver=1`），在入口规则 `parser.filter` 中构建 `conditionMatch`，把子规则 UUID 写入 `cases[].rule.ref`。

当前脚本默认生成 `original_log like 'xxx'` 占位条件。若用户已提供具体匹配值，不应把 `'xxx'` 当作最终交付；应明确剩余手工项，或在脚本能力支持后传入真实条件。
