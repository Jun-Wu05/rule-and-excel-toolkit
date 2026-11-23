# rule-and-excel-toolkit

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![CI](https://github.com/Jun-Wu05/rule-and-excel-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/Jun-Wu05/rule-and-excel-toolkit/actions/workflows/ci.yml)

解析规则批处理 + Excel 日志加工的执行型 Agent Skill。核心业务逻辑保持宿主无关，可由具备文件访问与 Python/命令执行能力的 Agent 调用；DSH、Claude、Codex 等宿主只负责「如何加载与执行」，不改变 Skill 的业务规则。

## 安装

DSH（兼容宿主之一，不是强制运行环境）：

```sh
dsh plugin --profile web add github:Jun-Wu05/rule-and-excel-toolkit
```

其他 Agent：读取 `skills/rule-and-excel-toolkit/SKILL.md` 即可加载技能。

## 使用

Agent 加载技能后，优先通过统一入口执行任务：

```sh
python skills/rule-and-excel-toolkit/scripts/toolkit.py <rule|excel> <command> --input <path> [--output <path>] [业务参数...]
```

推荐使用机器输出与结构化验证：

```sh
python scripts/toolkit.py rule reuuid --input input.txt --format json --verify
python scripts/toolkit.py excel extract --input input.xlsx --fields deviceName,deviceAddress --format json --verify
```

- 全部 13 个统一命令（`rule` 域 6 个 + `excel` 域 7 个）、用户表达到命令的选型与歧义处理：见 `skills/rule-and-excel-toolkit/SKILL.md`。
- 各命令的语义、默认行为与坑：见 `skills/rule-and-excel-toolkit/references/rule-scripts.md` 与 `excel-scripts.md`；参数语法以 `--help` / `--dry-run` 为准。
- CLI 契约（公共参数、JSON 输出、验证规则、退出码、新增能力规则）：见 `references/cli-contract.md`。
- 命令与兼容脚本的映射以 `scripts/common/registry.py` 为准；独立脚本保留为兼容入口和业务实现层。

## 运行环境

- 解析规则类脚本只依赖 Python 标准库；Excel 类脚本需要 `pandas` + `openpyxl`，依赖见 [requirements.txt](requirements.txt)。
- 环境探测方式与「未经用户同意不装依赖」原则见 `skills/rule-and-excel-toolkit/SKILL.md`「运行环境」。

## 验证与迭代

- push 后 CI 执行 Node bundle 校验（`verify.mjs`）与 Python CLI contract / E2E 测试（安装 `requirements.txt` 后真实执行全部 13 个统一命令，不只检查 `--help` / `--dry-run`）。
- 新增正式能力必须注册 `common/registry.py`、增加至少一个真实 E2E，并同步 SKILL.md 与 CHANGELOG；不长期保留 `_new`、`_v2`、`_final`、客户名后缀等复制型变体脚本。

## 许可证

[MIT](LICENSE)
