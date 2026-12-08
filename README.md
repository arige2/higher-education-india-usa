# Higher education institutions: India + USA

![CI](https://github.com/arige2/higher-education-india-usa/actions/workflows/ci.yml/badge.svg)

**Live dashboard:** [open the dashboard](https://arige2.github.io/higher-education-india-usa/gold/India_USA_Higher_Education_Dashboard.html)

![Dashboard](dashboard.png)

One clean dataset of **76,618 higher-education institutions** (72,876 in India, 3,742 in the USA),
11 fields each, built in a bronze → silver → gold layout, plus an **MCP server** that lets Claude
answer questions about it and an **offline HTML dashboard**.

Missing values are labelled **"Not Publicly Available"** with the reason. Nothing is guessed.

## Quick start

```bash
make install   # pandas + mcp
make build     # silver -> gold CSVs, MCP data, dashboard
make check     # fresh rebuild must match the committed outputs exactly
make test      # 10 data-quality tests + 110 MCP server tests
```

(No `make`? Run `python3 pipeline/build.py`, `python3 pipeline/build.py --check`,
`python3 -m unittest discover tests`.)

## Architecture

```mermaid
flowchart LR
  A[AISHE, NIRF, IPEDS<br/>+ official websites] --> B[Bronze<br/>raw files]
  B --> C[Silver<br/>cleaned and validated]
  C --> D[Gold<br/>76,618 institutions]
  D --> E[HTML dashboard]
  D --> F[MCP server for Claude]
  D --> G[Summary tables]
```

## Results

| | India | USA |
|---|---|---|
| Institutions | 72,876 | 3,742 (2,086 removed, with reasons) |
| Website | 86.7% | 100% |
| Phone | 34.1% | 100% |
| Email | 31.7% | 82.0% |
| Enrollment | 1,223 institutions (NIRF and official sources) | 100% |

- One command rebuilds everything (`make build`), and `make check` proves the rebuild is identical.
- 120 automated tests: 10 data-quality tests plus 110 MCP server tests.

## Layout

```
bronze/   raw source data, untouched (large files stored as .gz)
  india/  AISHE directory extracts, website crawl results (2026-11-25 + retry), NIRF extracts
  usa/    IPEDS-based table built in Colab, website email passes 1-2, NJ verified emails

silver/   cleaned, one row per institution
  india_institutions_clean.csv.gz   72,876 rows (names fixed, duplicates removed, contacts validated, NIRF enrollment)
  usa_institutions_all_5828.csv.gz  all 5,828 US institutions (50 states + DC) before the email rule

gold/     business-ready outputs, rebuilt by `make build`
  centralized_institutions_india_usa.csv   76,618 rows    (built locally, not committed: 44 MB)
  india_institutions_final.csv             72,876 rows    (built locally, not committed: 42 MB)
  usa_institutions_final.csv               3,742 rows
  usa_removed_institutions_with_reason.csv 2,086 US schools left out, with the reason
  by_state.csv, by_type.csv, by_level.csv, completeness.csv
  India_USA_Higher_Education_Dashboard.html   shareable, works offline
  india_quality_audit_changes.xlsx, india_nirf_enrollment_matches.csv   audit trail from the silver build

pipeline/     build.py (current) + the historical bronze → silver scripts; see pipeline/README.md
mcp_server/   MCP server for Claude, its data and its tests; see mcp_server/README.md
tests/        data-quality tests on gold
```

## Fields

Country, State, City, Institution, Affiliation, Address, Phone, Email, Website, Head,
Enrollment, Level (University / College / Standalone), Type, Courses.

## Rules applied in silver → gold

- **India**: every institution in the AISHE directory is kept.
- **USA**: a school is kept if it has an official office email **or** at least 1,000 students,
  and has enrollment and courses data. 2,086 schools fail this and are listed with the reason.
- Personal staff mailboxes listed in `pipeline/config/usa_excluded_emails.csv` are not counted as
  office emails.
- US names: repeated spaces collapsed, a final "Inc." written "Inc".

## Use it from Claude

```bash
claude mcp add india-usa-education -- python3 "$(pwd)/mcp_server/server.py"
```

Claude Desktop setup and the tool list are in [mcp_server/README.md](mcp_server/README.md).

## Sources

India: AISHE directory 2023-24, NIRF data files, official institution websites.
USA: IPEDS (HD2024, DRVEF2023, C2024_A), official institution websites. Checked November 2026.

## Known data issue

8 Indian colleges carry what looks like their parent university's total enrollment
(e.g. 665,121), picked up from websites. The MCP server excludes them from rankings and warns
when you look them up. Fixing them belongs in the silver layer.
