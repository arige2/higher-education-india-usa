"""
India + USA Higher Education MCP server
---------------------------------------
Lets Claude (or any MCP client) query the centralized India + USA
institutions dataset: 76,618 institutions with 11 fields each.

Fields: Institution, Affiliation, Address, Phone, Email, Website, Head,
        Enrollment, Level (University / College / Standalone), Type, Courses
        (+ Country, State, City)

Run:   python server.py            (stdio, for Claude Desktop / Claude Code)
Data:  data/Centralized_Institutions_India_USA.csv.gz (next to this file),
       or set EDU_DATA_PATH to another .csv / .csv.gz path.
"""
from __future__ import annotations

import csv
import gzip
import io
import os
import re
from collections import Counter
from difflib import get_close_matches
from pathlib import Path

# Works with the MCP Python SDK v2 (MCPServer) and v1 (FastMCP).
try:
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp < 2
    from mcp.server.fastmcp import FastMCP as _Server

# ----------------------------------------------------------------------------
# Data loading
# ----------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
DATA_PATH = Path(os.environ.get(
    "EDU_DATA_PATH", HERE / "data" / "Centralized_Institutions_India_USA.csv.gz"))

FIELDS = ["Institution", "Affiliation", "Address", "Phone", "Email", "Website",
          "Head", "Enrollment", "Level", "Type", "Courses"]
FILTERABLE = ["Country", "State", "City", "Level", "Type"]


def _open(path: Path):
    raw = gzip.open(path, "rb") if path.suffix == ".gz" else open(path, "rb")
    return io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")


def _load() -> list[dict]:
    with _open(DATA_PATH) as f:
        return list(csv.DictReader(f))


ROWS: list[dict] = _load()

# Common spelling variants people type.
ALIASES = {
    "bangalore": "bengaluru", "bombay": "mumbai", "madras": "chennai",
    "calcutta": "kolkata", "satya": "sathya", "mysore": "mysuru",
    "gurgaon": "gurugram", "poona": "pune", "univ": "university",
    "uni": "university", "govt": "government",
}


def _norm(text: str) -> str:
    text = re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower())
    return " ".join(ALIASES.get(w, w) for w in text.split())


# Well-known abbreviations -> the words used in the official names.
ACRONYMS = {
    "iit": "indian institute of technology",
    "iiit": "indian institute of information technology",
    "nit": "national institute of technology",
    "iim": "indian institute of management",
    "iisc": "indian institute of science",
    "iiser": "indian institute of science education and research",
    "aiims": "all india institute of medical sciences",
    "vtu": "visvesvaraya technological university",
    "rguhs": "rajiv gandhi university of health sciences",
    "jntu": "jawaharlal nehru technological university",
    "jnu": "jawaharlal nehru university",
    "bhu": "banaras hindu university",
    "amu": "aligarh muslim university",
    "ignou": "indira gandhi national open university",
    "nmims": "narsee monjee institute of management studies",
    "njit": "new jersey institute of technology",
    "mit": "massachusetts institute of technology",
    "nyu": "new york university",
    "ucla": "university of california los angeles",
    "usc": "university of southern california",
    "cmu": "carnegie mellon university",
}

US_STATES = {
    "alabama": "al", "alaska": "ak", "arizona": "az", "arkansas": "ar", "california": "ca",
    "colorado": "co", "connecticut": "ct", "delaware": "de", "district of columbia": "dc",
    "washington dc": "dc", "florida": "fl", "georgia": "ga", "hawaii": "hi", "idaho": "id",
    "illinois": "il", "indiana": "in", "iowa": "ia", "kansas": "ks", "kentucky": "ky",
    "louisiana": "la", "maine": "me", "maryland": "md", "massachusetts": "ma",
    "michigan": "mi", "minnesota": "mn", "mississippi": "ms", "missouri": "mo",
    "montana": "mt", "nebraska": "ne", "nevada": "nv", "new hampshire": "nh",
    "new jersey": "nj", "new mexico": "nm", "new york": "ny", "north carolina": "nc",
    "north dakota": "nd", "ohio": "oh", "oklahoma": "ok", "oregon": "or",
    "pennsylvania": "pa", "rhode island": "ri", "south carolina": "sc",
    "south dakota": "sd", "tennessee": "tn", "texas": "tx", "utah": "ut", "vermont": "vt",
    "virginia": "va", "washington": "wa", "west virginia": "wv", "wisconsin": "wi",
    "wyoming": "wy",
}
COUNTRY_ALIASES = {"us": "usa", "u s": "usa", "u s a": "usa", "united states": "usa",
                   "united states of america": "usa", "america": "usa",
                   "bharat": "india", "ind": "india"}


def _expand(q: str) -> tuple[str, bool]:
    """Expand a known abbreviation (whole query or one word). Returns (query, expanded?)."""
    words = q.split()
    if any(w in ACRONYMS for w in words):
        return " ".join(ACRONYMS.get(w, w) for w in words), True
    return q, False


def _state_key(value: str) -> str:
    v = _norm(value)
    return US_STATES.get(v, v)


class BadInput(ValueError):
    pass


def _check_n(value, name: str, hi: int) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise BadInput(f"{name} must be a whole number between 1 and {hi}.")
    if n < 1 or n > hi:
        raise BadInput(f"{name} must be between 1 and {hi} (got {n}).")
    return n


# Pre-computed search keys (name + city + state) for speed.
for r in ROWS:
    r["_name"] = _norm(r["Institution"])
    r["_key"] = _norm(f'{r["Institution"]} {r["City"]} {r["State"]}')
    r["_aff"] = _norm(r["Affiliation"])
    r["_kw"] = set(r["_key"].split())

VOCAB = sorted({w for r in ROWS for w in r["_kw"]})
_VOCAB_BY_LETTER: dict[str, list[str]] = {}
for _w in VOCAB:
    _VOCAB_BY_LETTER.setdefault(_w[0], []).append(_w)


def _fix_typos(q: str) -> str:
    """Replace words that appear nowhere in the data with the closest known word."""
    out = []
    for w in q.split():
        if len(w) <= 3 or any(v.startswith(w) for v in _VOCAB_BY_LETTER.get(w[0], [])):
            out.append(w)
            continue
        m = get_close_matches(w, _VOCAB_BY_LETTER.get(w[0], VOCAB), n=1, cutoff=0.85)
        out.append(m[0] if m else w)
    return " ".join(out)


def _is_missing(value: str) -> bool:
    v = (value or "").strip()
    return not v or v.lower().startswith("not publicly available")


def _clean(r: dict, full: bool = True) -> dict:
    """Public view of a row (no internal keys). Missing values stay labelled."""
    keys = (["Country", "State", "City"] + FIELDS) if full else \
           ["Institution", "City", "State", "Country", "Level", "Type", "Affiliation"]
    return {k: (r[k] if r[k].strip() else "Not Publicly Available") for k in keys}


def _filter(rows, country=None, state=None, city=None, level=None, type=None):
    want = {"Country": country, "State": state, "City": city,
            "Level": level, "Type": type}
    for col, val in want.items():
        if val:
            v = _norm(val)
            if col == "State":                          # exact; "New Jersey" -> "nj"
                v = _state_key(val)
                rows = [r for r in rows if _norm(r[col]) == v]
            elif col == "Country":
                v = COUNTRY_ALIASES.get(v, v)
                rows = [r for r in rows if _norm(r[col]) == v]
            elif col == "Level":                          # exact: "NJ" must not match "Punjab"
                rows = [r for r in rows if _norm(r[col]) == v]
            else:                                       # partial: "Bengaluru" matches "Bengaluru Urban"
                rows = [r for r in rows if v in _norm(r[col])]
    return rows


def _rank_once(rows, q: str, phrase_only: bool = False):
    words = q.split()
    pad_q = f" {q} "
    scored = []
    for r in rows:
        name = r["_name"]
        if name == q:
            s = 0
        elif name.startswith(q + " ") :
            s = 1
        elif pad_q in f" {name} ":                       # whole words only: IIT != NIIT
            s = 2
        elif not phrase_only and all(any(k.startswith(w) for k in r["_kw"]) for w in words):
            s = 3                                        # every word starts some word: "tech" -> technology
        else:
            continue
        scored.append((s, len(name), r))
    scored.sort(key=lambda t: (t[0], t[1]))
    return [r for _, _, r in scored]


def _rank(rows, query: str, info: dict | None = None):
    """Exact name > starts with query > whole phrase > all words present.
    Expands abbreviations (IIT, VTU...) and corrects typos as a fallback."""
    q = _norm(query)
    if not q:
        return list(rows)
    eq, expanded = _expand(q)
    if expanded:
        res = _rank_once(rows, eq, phrase_only=True)
        if res:
            if info is not None:
                info["interpreted_as"] = eq
            return res
    res = _rank_once(rows, q)
    if res:
        return res
    # Typo fallback: each word may match itself or any close spelling in the data.
    cands = [_candidates(w) for w in q.split()]
    scored = []
    for r in rows:
        exact = 0
        for w, cs in zip(q.split(), cands):
            hit = next((c for c in cs if any(k.startswith(c) for k in r["_kw"])), None)
            if hit is None:
                break
            exact += hit == w
        else:
            scored.append((-exact, len(r["_name"]), r))
    scored.sort(key=lambda t: (t[0], t[1]))
    res = [r for _, _, r in scored]
    if res and info is not None:
        info["did_you_mean"] = res[0]["Institution"]
        info["note"] = "No exact match; showing closest spellings."
    return res


def _candidates(w: str) -> list[str]:
    if len(w) <= 3:
        return [w]
    pool = _VOCAB_BY_LETTER.get(w[0], VOCAB)
    return [w] + [m for m in get_close_matches(w, pool, n=5, cutoff=0.85) if m != w]


# ----------------------------------------------------------------------------
# MCP server + tools
# ----------------------------------------------------------------------------
mcp = _Server(
    "india-usa-higher-education",
    instructions=(
        "Directory of 76,618 higher-education institutions in India (AISHE, NIRF) "
        "and the USA (IPEDS). Use search_institutions to find names, "
        "get_institution for full details, affiliated_colleges for a university's "
        "colleges, count_institutions for totals, field_completeness for data "
        "quality, find_by_course for programs, largest_by_enrollment for "
        "rankings, compare_states for side-by-side comparisons.Values marked 'Not Publicly Available' are genuinely unpublished; "
        "never guess them. USA states can be given as codes (NJ) or names (New Jersey). "
        "Abbreviations like IIT, NIT, VTU are expanded automatically. "
        "IMPORTANT: for ANY question about a specific institution in India or the USA "
        "(contact details, phone, email, address, website, principal/president/head, "
        "enrollment, courses, affiliation), call these tools FIRST: get_contact_details "
        "for contacts, get_institution for the full record. Use web search only if the "
        "tool finds nothing or the value is 'Not Publicly Available', and then say clearly "
        "that the extra information came from the web, not from this dataset."
    ),
)


@mcp.tool()
def dataset_overview() -> dict:
    """Totals by country and by level (University / College / Standalone),
    plus what each level means and where the data came from."""
    by_country = Counter(r["Country"] for r in ROWS)
    by_level = Counter((r["Country"], r["Level"]) for r in ROWS)
    return {
        "total_institutions": len(ROWS),
        "by_country": dict(by_country),
        "by_country_and_level": {f"{c} / {l}": n for (c, l), n in sorted(by_level.items())},
        "level_meaning": {
            "University": "Degree-awarding body; may have colleges affiliated to it.",
            "College": "Teaches courses; in India most are affiliated to a university that awards the degree.",
            "Standalone": "Independent institute (diploma, nursing, polytechnic, PGDM, etc.), not under a university.",
        },
        "sources": {
            "India": "AISHE directory, NIRF data, official websites (checked Nov 2026)",
            "USA": "IPEDS 2023-24 (HD, DRVEF, C_A, IC) + official websites",
        },
    }


@mcp.tool()
def search_institutions(query: str = "", country: str | None = None,
                        state: str | None = None, city: str | None = None,
                        level: str | None = None, type: str | None = None,
                        limit: int = 20) -> dict:
    """Find institutions by (part of) name, optionally filtered.

    query:   name words, e.g. "sri sathya sai", "IIT", "rutgers" (may be empty)
    country: "India" or "USA"
    state:   e.g. "Karnataka", "NJ" or "New Jersey"
    city:    e.g. "Bengaluru" (Bangalore also works)
    level:   "University", "College" or "Standalone"
    type:    e.g. "Autonomous College", "Private not-for-profit"
    limit:   max results (1-100)
    """
    try:
        limit = _check_n(limit, "limit", 100)
    except BadInput as e:
        return {"error": str(e)}
    query = query or ""
    if len(query) > 200:
        return {"error": "query is too long (max 200 characters)."}
    if query.strip() and not _norm(query):
        return {"error": "query has no letters or numbers to search for."}
    info: dict = {}
    rows = _filter(ROWS, country, state, city, level, type)
    rows = _rank(rows, query, info) if query.strip() else rows
    return {**info, "total_matches": len(rows),
            "showing": min(limit, len(rows)),
            "results": [_clean(r, full=False) for r in rows[:limit]]}


@mcp.tool()
def get_institution(name: str, country: str | None = None,
                    state: str | None = None) -> dict:
    """Full record for an institution: address, phone, email, website, head
    (principal / president / vice-chancellor), enrollment, courses, affiliation,
    level and type. Use this instead of web search for any question about one
    institution. Returns the best match and up to 4 close matches."""
    if not _norm(name) or len(name) > 200:
        return {"found": False, "message": "Give an institution name (letters or numbers, max 200 characters)."}
    info: dict = {}
    rows = _rank(_filter(ROWS, country, state), name, info)
    if not rows:
        return {"found": False, "message": f"No institution matching '{name}'."}
    best = _clean(rows[0])
    if rows[0]["_enr_flag"]:
        best["Enrollment_warning"] = ("This number looks like the parent university's "
                                      "total, not this institution's. Treat as unverified.")
    return {"found": True, **info,
            "best_match": best,
            "other_matches": [_clean(r, full=False) for r in rows[1:5]]}


@mcp.tool()
def affiliated_colleges(university: str, state: str | None = None,
                        limit: int = 50) -> dict:
    """List the colleges affiliated to a university (mainly India).
    Example: university="Bangalore University"."""
    try:
        limit = _check_n(limit, "limit", 200)
    except BadInput as e:
        return {"error": str(e)}
    q, _ = _expand(_norm(university))
    base = [r for r in _filter(ROWS, state=state) if r["Level"] != "University"]
    rows = [r for r in base if q and f" {q} " in f" {r['_aff']} "]
    note = {}
    if not rows and q:
        fixed = _fix_typos(q)
        rows = [r for r in base if f" {fixed} " in f" {r['_aff']} "]
        if rows:
            note["did_you_mean"] = fixed
    names = Counter(r["Affiliation"] for r in rows)
    return {**note, "university_names_matched": dict(names.most_common(5)),
            "total_colleges": len(rows),
            "showing": min(limit, len(rows)),
            "colleges": [_clean(r, full=False) for r in rows[:limit]]}


@mcp.tool()
def count_institutions(group_by: str = "Level", country: str | None = None,
                       state: str | None = None, level: str | None = None,
                       type: str | None = None, top: int = 25) -> dict:
    """Count institutions grouped by Country, State, City, Level or Type,
    with optional filters. Example: group_by="State", country="India"."""
    col = next((c for c in FILTERABLE if c.lower() == group_by.lower()), None)
    if not col:
        return {"error": f"group_by must be one of {FILTERABLE}"}
    try:
        top = _check_n(top, "top", 200)
    except BadInput as e:
        return {"error": str(e)}
    rows = _filter(ROWS, country, state, None, level, type)
    counts = Counter(r[col] or "Not Publicly Available" for r in rows)
    return {"total": len(rows), "group_by": col,
            "counts": dict(counts.most_common(top))}


@mcp.tool()
def field_completeness(country: str | None = None,
                       state: str | None = None) -> dict:
    """Data quality: % of institutions that have each field filled in."""
    rows = _filter(ROWS, country, state)
    if not rows:
        return {"error": "No rows for that filter."}
    pct = {f: round(100 * sum(not _is_missing(r[f]) for r in rows) / len(rows), 1)
           for f in FIELDS}
    return {"institutions": len(rows), "percent_filled": pct}


def _num(value: str) -> int | None:
    v = (value or "").replace(",", "").strip()
    return int(v) if v.isdigit() else None


# Data-quality guard: some Indian colleges carry their parent university's
# total enrollment (picked up from websites). Flag, don't rank, those values:
#   a non-university India row with >= 50,000 students, or with a large number
#   (>= 20,000) that 2+ institutions share.
_big_shared = Counter(_num(r["Enrollment"]) for r in ROWS
                      if r["Country"] == "India" and (_num(r["Enrollment"]) or 0) >= 20000)
for r in ROWS:
    n = _num(r["Enrollment"])
    r["_enr_flag"] = bool(
        n is not None and r["Country"] == "India" and r["Level"] != "University"
        and (n >= 50000 or _big_shared[n] > 1))


@mcp.tool()
def find_by_course(course: str, country: str | None = None,
                   state: str | None = None, city: str | None = None,
                   level: str | None = None, limit: int = 25) -> dict:
    """Institutions that offer a course/program, e.g. "Nursing", "MBA",
    "Computer Science", "B.Ed". Matches the Courses field."""
    try:
        limit = _check_n(limit, "limit", 100)
    except BadInput as e:
        return {"error": str(e)}
    q = _norm(course)
    if not q or len(course) > 200:
        return {"error": "course must be a name like \"Nursing\" or \"MBA\" (max 200 characters)."}
    rows = [r for r in _filter(ROWS, country, state, city, level)
            if not _is_missing(r["Courses"]) and q in _norm(r["Courses"])]
    return {"total_matches": len(rows),
            "showing": min(limit, len(rows)),
            "note": "Only institutions whose courses are published are searched.",
            "results": [{**_clean(r, full=False), "Courses": r["Courses"][:300]}
                        for r in rows[:limit]]}


@mcp.tool()
def largest_by_enrollment(country: str | None = None, state: str | None = None,
                          level: str | None = None, type: str | None = None,
                          top: int = 10) -> dict:
    """Institutions ranked by student enrollment (largest first).
    USA has enrollment for all schools; India only for ~1,200 (NIRF/official)."""
    try:
        top = _check_n(top, "top", 100)
    except BadInput as e:
        return {"error": str(e)}
    base = [r for r in _filter(ROWS, country, state, None, level, type)
            if _num(r["Enrollment"]) is not None]
    flagged = [r for r in base if r["_enr_flag"]]
    rows = [r for r in base if not r["_enr_flag"]]
    rows.sort(key=lambda r: _num(r["Enrollment"]), reverse=True)
    return {"institutions_with_enrollment": len(rows),
            "excluded_as_suspect": [
                {"Institution": r["Institution"], "Enrollment": r["Enrollment"],
                 "reason": "likely the parent university's total, not this institution's"}
                for r in flagged],
            "total_students_in_these": sum(_num(r["Enrollment"]) for r in rows),
            "ranking": [{"Institution": r["Institution"], "City": r["City"],
                         "State": r["State"], "Country": r["Country"],
                         "Level": r["Level"], "Enrollment": r["Enrollment"]}
                        for r in rows[:top]]}


@mcp.tool()
def compare_states(states: list[str], country: str | None = None) -> dict:
    """Side-by-side comparison of 2+ states: institution counts by level,
    and % with email / phone / head / enrollment published.
    Example: states=["Karnataka", "Tamil Nadu"] or ["NJ", "NY"]."""
    states = [s for s in (states or []) if s and s.strip()]
    if not states:
        return {"error": "Give at least one state, e.g. [\"Karnataka\", \"Tamil Nadu\"] or [\"NJ\", \"NY\"]."}
    out = {}
    for s in states:
        rows = _filter(ROWS, country=country, state=s)
        if not rows:
            out[s] = "No institutions found (USA uses 2-letter codes, e.g. NJ)."
            continue
        lv = Counter(r["Level"] for r in rows)
        out[s] = {"total": len(rows), **{{"University": "Universities", "College": "Colleges",
                                     "Standalone": "Standalone institutions"}.get(k, k): v
                                    for k, v in lv.items()},
                  **{f"% with {f.lower()}": round(100 * sum(not _is_missing(r[f]) for r in rows) / len(rows), 1)
                     for f in ["Email", "Phone", "Head", "Enrollment"]}}
    return out


@mcp.tool()
def get_contact_details(name: str, country: str | None = None,
                        state: str | None = None, city: str | None = None,
                        limit: int = 3) -> dict:
    """Contact details of a college or university: phone, email, address,
    website and head (principal / president / vice-chancellor).
    Use this FIRST for questions like "contact details of X", "phone number of X",
    "email of X university", "who is the principal of X" - before any web search.
    Returns the best match plus close matches if the name is ambiguous."""
    if not _norm(name) or len(name) > 200:
        return {"found": False, "message": "Give an institution name (letters or numbers, max 200 characters)."}
    limit = max(1, min(int(limit), 10))
    info: dict = {}
    rows = _rank(_filter(ROWS, country, state, city), name, info)
    if not rows:
        return {"found": False, "message": f"No institution matching '{name}' in the dataset."}
    keys = ["Institution", "City", "State", "Country", "Address", "Phone", "Email", "Website", "Head"]
    out = []
    for r in rows[:limit]:
        c = _clean(r)
        out.append({k: c[k] for k in keys})
    missing = [k for k in ["Phone", "Email", "Website", "Head"] if _is_missing(rows[0][k])]
    return {"found": True, **info, "source": "india-usa-education dataset",
            "best_match": out[0], "other_matches": out[1:],
            "not_published_for_best_match": missing}


if __name__ == "__main__":
    mcp.run()  # stdio transport
