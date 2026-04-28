# copilot-agent-to-codex

Convert GitHub Copilot custom agents (`.agent.md`) into Codex custom agents (`.toml`).

## What this does

- Reads source agents from `.github/agents/*.agent.md`
- Converts them into `.codex/agents/*.toml`
- Keeps existing target files safe by writing conflicts as `.new1`, `.new2`, ...

## Field mapping

- frontmatter `name` -> TOML `name`
- frontmatter `description` -> TOML `description` (required)
- markdown body -> TOML `developer_instructions` (required)
- frontmatter `tools` is ignored

Fallbacks and constraints:

- If `name` is missing, filename stem is used
- `description` missing -> failed
- empty body -> failed
