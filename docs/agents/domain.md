# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

**Layout: single-context** — 本仓库为单上下文仓库：全仓库共用一份根目录的 `CONTEXT.md`，架构决定放 `docs/adr/`。

## Before exploring, read these

- **`CONTEXT.md`** at the repo root — the single shared domain glossary for this repo.
- **`docs/adr/`**: read ADRs that touch the area you're about to work in.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

## File structure

Single-context repo (本仓库)：

```
/
├── CONTEXT.md
├── docs/adr/
│   ├── 0001-skill-provider-bundle.md
│   └── ...
└── skills/
```

Multi-context（根目录出现 `CONTEXT-MAP.md` 指向各子上下文的 `CONTEXT.md`）不属于本仓库；如未来真拆出多上下文，再由 `/domain-modeling` 惰性创建 `CONTEXT-MAP.md` 与各子项目的 `CONTEXT.md`，本次初始化不创建它们。

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `CONTEXT.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-0007 (event-sourced orders), but worth reopening because…_
