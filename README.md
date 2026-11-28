# FinOps with Claude: Skill Pack

A practical repo for cloud architects and FinOps practitioners to use Claude for cost analysis, optimization, governance, and reporting.

## Structure
| Folder | Purpose |
|---|---|
| `skills/` | 5 Claude skills (each a folder with `SKILL.md`) |
| `recipes/` | Copy-paste prompts for common FinOps tasks |
| `course/` | Lesson outline to teach others |
| `cases/` | Real case studies (template included, add yours here) |
| `docs/` | Data safety and verification rules |
| `mcp-server/` | Production-style MCP server that gives Claude live, read-only cost data, plus a design guide ([ARCHITECTURE.md](mcp-server/ARCHITECTURE.md)) |

## How to use
1. Add the skills in Claude (Settings > Capabilities/Skills), or upload each skill folder as a zip.
2. Start from a recipe in `recipes/` and replace the [brackets].
3. After every real use, write a case in `cases/` and improve the skill.

## Principles
- Claude analyzes and drafts. The architect decides.
- Never trust prices from memory: verify on the provider pricing page.
- Remove sensitive data before uploading (see `docs/data-safety.md`).

## Roadmap
- [ ] Test each skill on 1 real (anonymized) case
- [ ] Add AWS / Azure / GCP reference files per skill
- [ ] Add a Kubernetes cost skill
- [ ] Add a unit economics skill (cost per customer / per transaction)
