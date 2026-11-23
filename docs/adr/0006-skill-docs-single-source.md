# 6. 技能文档单一事实源收敛

- 状态：已接受
- 日期：2026-11-23

## 背景

SKILL.md、README.md、references/ 之间存在系统性重复：Python 探测块出现 3 处（SKILL.md、platform-compatibility.md、README）、验证清单出现 2 处且粒度已分叉、命令表在 SKILL.md 与 README 各维护一份。重复已产生实际漂移：README 声称「12 个独立脚本」，实际 14 个业务脚本（缺 `excel_gen_mapping.py`）。20 行的 `platform-compatibility.md` 一半是原则宣言、一半与 SKILL.md 重复。SKILL.md frontmatter description（常驻每个会话的系统提示）含实现说明句与负向排除清单，属常驻上下文冗余。

## 决策

1. **SKILL.md 是面向 agent 的唯一事实源**：选型表、验证需求、运行环境探测以它为准；README 瘦身为「定位 + 安装 + 指针」，不再复述命令表与脚本表；命令→兼容脚本映射不再写入任何文档，以 `scripts/common/registry.py` 为准（环境即事实源）。
2. **验证清单归一**：`references/cli-contract.md`「验证规则」承载完整清单（统一层 `--verify` 自动检查 + Agent 任务级核对）；SKILL.md「验证标准」只保留需求级表述与指针。
3. **platform-compatibility.md 并入 SKILL.md「运行环境」**（宿主无关原则 + 唯一一份探测块），文件删除；技能内文档 5 → 4 个 md。
4. **description 只保留触发身份与能力枚举**：删除实现说明句，负向排除清单改为正向收口（「仅用于这两类任务」）。
5. **分发卫生**：技能目录内不保留打包产物（zip）与 `__pycache__`——本仓库即 bundle（ADR-0005），技能目录里的任何杂物都会随 `dsh plugin add` 分发。

明确不做：不合并 `rule-scripts.md` 与 `excel-scripts.md`（两域任务互斥，按官方渐进披露指引保持分离）；不合并业务脚本（破坏 E2E 测试粒度与 diff 可读性）。

## 后果

- ✅ 同一含义一处权威；新增能力的文档同步面从 SKILL.md+README+CHANGELOG 收窄为 SKILL.md+CHANGELOG（README 只在新增域时才动）。
- ✅ 常驻上下文（description）与触发加载成本（SKILL.md 141 → 约 120 行）下降。
- ⚠️ 纯人类访客看命令表需跳转 SKILL.md；命令→脚本映射的唯一查询处变为 `registry.py`。
