# India + USA Higher Education — MCP Server

An MCP server that lets Claude answer questions about the centralized
India + USA institutions dataset: 76,618 institutions, 11 fields each.

## Tools
| Tool | What it does | Example question |
|---|---|---|
| `dataset_overview` | Totals by country and level, plus sources | "How many institutions are in the dataset?" |
| `search_institutions` | Find by name, with country/state/city/level/type filters | "Find Sri Sathya Sai colleges in Bangalore" |
| `get_institution` | Full record: address, phone, email, website, head, enrollment, courses | "Give me Rutgers Camden's details" |
| `affiliated_colleges` | Colleges under a university | "Which colleges are affiliated to Bangalore University?" |
| `count_institutions` | Counts grouped by Country/State/City/Level/Type | "Top 5 US states by number of schools" |
| `field_completeness` | % filled per field (data quality) | "How complete is the USA email data?" |
| `find_by_course` | Institutions offering a course | "Colleges offering MBA in Karnataka" |
| `largest_by_enrollment` | Ranking by students | "Top 10 largest universities in NJ" |
| `compare_states` | Side-by-side state comparison | "Compare Karnataka and Tamil Nadu" |

Values that are not published stay labelled **"Not Publicly Available"**. Nothing is guessed.

**Known data issue (flagged, not hidden):** 8 Indian colleges carry what looks like their
parent university's total enrollment (e.g. 665,121), picked up from websites. The server
excludes them from rankings and adds a warning when you look them up. They should be fixed
in the silver layer.

## Setup (Windows / Mac)
1. Install Python 3.10+ from python.org.
2. Clone the repo; this server is the `mcp_server` folder, e.g. `C:\code\higher-education-india-usa\mcp_server`.
3. In a terminal, from that folder, run:
   ```
   pip install -r requirements.txt
   ```
4. Open **Claude Desktop → Settings → Developer → Edit Config** and add:
   ```json
   {
     "mcpServers": {
       "india-usa-education": {
         "command": "python",
         "args": ["C:\\code\\higher-education-india-usa\\mcp_server\\server.py"]
       }
     }
   }
   ```
   On Mac use `python3` and a path like `/Users/you/code/higher-education-india-usa/mcp_server/server.py`.
5. Restart Claude Desktop. The tools appear under the 🔨 / connectors icon.

For Claude Code, run: `claude mcp add india-usa-education -- python /path/to/server.py`

## Files
- `server.py`: the MCP server (Python, official `mcp` SDK; works with v1 and v2)
- `data/Centralized_Institutions_India_USA.csv.gz`: dataset, written by `make build` (same rows as `gold/centralized_institutions_india_usa.csv`)
- `tests/uat_35.py`, `tests/uat_75.py`: 110 test questions, checked against the raw data. Run `make test` from the repo root.
- To use another copy of the data, set the environment variable `EDU_DATA_PATH` to a .csv or .csv.gz path.

## Data sources
India: AISHE directory, NIRF, official websites. USA: IPEDS 2023-24, official websites.
Checked November 2026.

## Possible next step
Host it on Azure (Container Apps or App Service) with the `streamable-http`
transport and read the data from the storage account's gold layer, so the
whole team can connect without a local copy.
