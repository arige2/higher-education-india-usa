# pipeline/

| Path | Status | What it is |
|---|---|---|
| `build.py` | **current** | Silver → gold, MCP data and dashboard. Run with `make build`. |
| `config/usa_excluded_emails.csv` | **current** | Addresses judged personal (not an office mailbox); removed before the US email rule. |
| `central/template.html` | **current** | Dashboard template; `build.py` injects the data. |
| `india/*.py`, `usa/*`, `central/build.py` | history | The scripts and Colab notebooks that produced bronze → silver (Nov 2026). Kept for provenance. They use the paths of the original sandbox / Colab (`/home/claude/...`, Google Drive) and some intermediate inputs (`enrich/`, version files v3–v7) that are not in this repo, so they are not meant to be rerun as-is. |

The silver layer is the hand-verified output of that history (website crawls, NIRF matching,
quality audits), so the reproducible pipeline starts from silver.
