"""Silver -> gold, MCP data and dashboard, in one run.

    python pipeline/build.py            # build everything into gold/ and mcp_server/data/
    python pipeline/build.py --check    # build into a temp folder and compare with committed gold

Inputs (committed, gzipped):
    silver/india_institutions_clean.csv.gz   72,876 Indian institutions
    silver/usa_institutions_all_5828.csv.gz  5,828 US institutions before the email rule
    bronze/india/aishe_colleges_india.psv.gz college -> affiliating university links (dashboard only)
    pipeline/config/usa_excluded_emails.csv  US emails judged personal, not an office address
"""
from __future__ import annotations

import argparse
import base64
import csv
import gzip
import json
import re
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NA = "Not Publicly Available"
COLUMNS = ["Country", "State", "City", "Institution", "Affiliation", "Address", "Phone",
           "Email", "Website", "Head", "Enrollment", "Level", "Type", "Courses"]
FIELDS = ["Name", "Affiliation", "Address", "Phone", "Email", "Website", "Head",
          "Enrollment", "Level", "Type", "Courses"]

INDIA_MAP = {
    "State": "State", "City": "District", "Institution": "Official institution name",
    "Affiliation": "Affiliation", "Address": "Complete address", "Phone": "Phone number",
    "Email": "Contact Email", "Website": "Official website", "Head": "Head of the institution",
    "Enrollment": "Total student enrollment", "Level": "Level of education",
    "Type": "Institution type", "Courses": "Courses and programs offered",
}
USA_MAP = {
    "State": "State", "City": "City", "Institution": "Official institution name",
    "Affiliation": "Affiliation", "Address": "Complete address", "Phone": "Phone number",
    "Email": "Official email address", "Website": "Official website",
    "Head": "Head of the institution", "Enrollment": "Total student enrollment",
    "Level": "Level of education", "Type": "Institution type",
    "Courses": "Courses and programs offered",
}
USA_REQUIRED = ["Total student enrollment", "Courses and programs offered"]
REASON_EMAIL = ("No official office email found on its website (2 passes) "
                "and fewer than 1,000 students")


def read(path: Path, **kw) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, **kw)


def missing(s: pd.Series) -> pd.Series:
    return s.eq("") | s.str.startswith(NA)


def india_gold(silver: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({"Country": "India", **{k: silver[v] for k, v in INDIA_MAP.items()}})
    return out[COLUMNS]


NO_ROLE_EMAIL = f"{NA} - no role-based email on the official website"


def drop_emails(cell: str, excluded: set[str]) -> str:
    """Remove excluded (personal) addresses from a '; '-separated email cell."""
    if missing(pd.Series([cell])).iloc[0]:
        return cell
    kept = [e for e in cell.split("; ") if e.strip().lower() not in excluded]
    return "; ".join(kept) if kept else NO_ROLE_EMAIL


def tidy_name(name: str) -> str:
    """Collapse repeated spaces; drop the trailing period of a final 'Inc.'."""
    name = re.sub(r"\s{2,}", " ", name).strip()
    return re.sub(r"\bInc\.$", "Inc", name)


def usa_split(silver: pd.DataFrame, excluded_emails: set[str]):
    """Apply the inclusion rule. Returns (kept gold rows, removed silver rows with reason)."""
    silver = silver.copy()
    silver["Official email address"] = silver["Official email address"].map(
        lambda c: drop_emails(c, excluded_emails))
    raw = silver.copy()  # removed list keeps names as published
    silver["Official institution name"] = silver["Official institution name"].map(tidy_name)
    email = silver["Official email address"]
    no_email = missing(email)
    students = pd.to_numeric(silver["Total student enrollment"].str.replace(",", ""), errors="coerce")
    small_no_email = no_email & ~(students >= 1000)

    gaps = silver[USA_REQUIRED].apply(
        lambda r: ", ".join(c for c in USA_REQUIRED if missing(pd.Series([r[c]])).iloc[0]), axis=1)
    reason = pd.Series("", index=silver.index)
    reason[gaps != ""] = "Missing other required field(s): " + gaps[gaps != ""]
    reason[small_no_email] = REASON_EMAIL

    removed = raw[reason != ""].assign(**{"Reason removed": reason[reason != ""]})
    kept = silver[reason == ""]
    gold = pd.DataFrame({"Country": "USA", **{k: kept[v].values for k, v in USA_MAP.items()}})
    gold["Level"] = gold["Level"].str.split(" - ").str[0]
    gold["Type"] = gold["Type"].str.split(" | ", regex=False).str[0]
    return gold[COLUMNS], removed, kept


def aggregates(d: pd.DataFrame) -> dict[str, pd.DataFrame]:
    has = {c: ~missing(d[c]) for c in ["Email", "Phone", "Head", "Website"]}
    by_state = (d.assign(**{f"with_{c.lower()}": v for c, v in has.items()})
                .groupby(["Country", "State"])
                .agg(institutions=("Institution", "size"), with_email=("with_email", "sum"),
                     with_phone=("with_phone", "sum"), with_head=("with_head", "sum"),
                     with_website=("with_website", "sum"))
                .reset_index().rename(columns={"Country": "country", "State": "state"}))
    by_type = (d.groupby(["Country", "Type"]).size().reset_index(name="institutions")
               .rename(columns={"Country": "country", "Type": "type"}))
    by_level = (d.groupby(["Country", "Level"]).size().reset_index(name="institutions")
                .rename(columns={"Country": "country", "Level": "level"}))
    rows = []
    for country, g in d.groupby("Country", sort=False):
        for f in FIELDS:
            col = "Institution" if f == "Name" else f
            rows.append((country, f, int((~missing(g[col])).sum()), len(g)))
    completeness = pd.DataFrame(rows, columns=["country", "field", "filled", "total"])
    return {"by_state": by_state, "by_type": by_type, "by_level": by_level,
            "completeness": completeness}


def dashboard(d: pd.DataFrame, codes: list[str], college_uni: pd.Series, out: Path) -> None:
    d = d.copy()
    d["Code"] = codes
    d["Uni"] = d["Code"].map(college_uni).fillna("")
    d.loc[~d["Uni"].isin(set(d["Code"])), "Uni"] = ""
    india = d["Country"] == "India"
    st = india & (d["Level"] == "Standalone")
    d.loc[st, "Affiliation"] = ("Standalone institution, not affiliated to a university ("
                                + d.loc[st, "Affiliation"] + ")")
    d.loc[india & (d["Level"] == "University"), "Affiliation"] = ""
    d = d.sort_values(["Country", "Institution"]).reset_index(drop=True)
    for c in ["Phone", "Email", "Website", "Head", "Enrollment", "Courses", "Address", "Affiliation"]:
        d[c] = d[c].where(~d[c].str.startswith(NA), "")
    cols, dicts = {}, {}
    for c in ["Country", "State", "City", "Level", "Type", "Affiliation", "Courses"]:
        cat = pd.Categorical(d[c])
        dicts[c] = list(cat.categories)
        cols[c] = cat.codes.tolist()
    for c in ["Institution", "Address", "Phone", "Email", "Website", "Head", "Enrollment", "Code", "Uni"]:
        cols[c] = d[c].tolist()
    payload = json.dumps({"n": len(d), "dicts": dicts, "cols": cols}, separators=(",", ":"))
    b64 = base64.b64encode(gzip.compress(payload.encode(), 9, mtime=0)).decode()
    template = (ROOT / "pipeline/central/template.html").read_text(encoding="utf-8")
    out.write_text(template.replace("__PAYLOAD__", b64), encoding="utf-8")


def build(gold_dir: Path, mcp_data: Path) -> None:
    gold_dir.mkdir(parents=True, exist_ok=True)
    mcp_data.parent.mkdir(parents=True, exist_ok=True)

    s_in = read(ROOT / "silver/india_institutions_clean.csv.gz")
    s_us = read(ROOT / "silver/usa_institutions_all_5828.csv.gz")
    excluded = set(read(ROOT / "pipeline/config/usa_excluded_emails.csv")["email"].str.lower())

    india = india_gold(s_in)
    usa, removed, kept = usa_split(s_us, excluded)
    central = pd.concat([india, usa], ignore_index=True)

    india.to_csv(gold_dir / "india_institutions_final.csv", index=False)
    usa.to_csv(gold_dir / "usa_institutions_final.csv", index=False)
    central.to_csv(gold_dir / "centralized_institutions_india_usa.csv", index=False)
    removed.to_csv(gold_dir / "usa_removed_institutions_with_reason.csv", index=False)
    for name, df in aggregates(central).items():
        df.to_csv(gold_dir / f"{name}.csv", index=False)

    with gzip.open(mcp_data, "wt", encoding="utf-8", newline="", compresslevel=9) as f:
        central.to_csv(f, index=False)

    colleges = read(ROOT / "bronze/india/aishe_colleges_india.psv.gz", sep="|", quoting=csv.QUOTE_NONE)
    college_uni = colleges.drop_duplicates("aisheCode").set_index("aisheCode")["universityId"]
    codes = list(s_in["aishe_code"]) + ["US-" + x for x in kept["unitid"]]
    dashboard(central, codes, college_uni, gold_dir / "India_USA_Higher_Education_Dashboard.html")

    print(f"India {len(india):,} | USA kept {len(usa):,}, removed {len(removed):,} "
          f"| total {len(central):,} -> {gold_dir}")


def check() -> int:
    """Rebuild in a temp folder and compare every regenerated CSV with gold/."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        build(tmp, tmp / "mcp.csv.gz")
        bad = 0
        for new in sorted(tmp.glob("*.csv")):
            old = ROOT / "gold" / new.name
            if not old.exists():
                print(f"  skipped: {new.name} (not in gold/; large outputs are not committed)")
            elif not read(old).equals(read(new)):
                print(f"  DIFFERS: {new.name}")
                bad += 1
            else:
                print(f"  same:    {new.name}")
        mcp = ROOT / "mcp_server/data/Centralized_Institutions_India_USA.csv.gz"
        same = gzip.open(mcp).read() == gzip.open(tmp / "mcp.csv.gz").read()
        print(f"  {'same:   ' if same else 'DIFFERS:'} {mcp.relative_to(ROOT)}")
        bad += not same
        print("OK: build reproduces committed outputs" if not bad else f"FAILED: {bad} file(s) differ")
        return 1 if bad else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="compare a fresh build with committed gold/")
    a = p.parse_args()
    if a.check:
        sys.exit(check())
    build(ROOT / "gold", ROOT / "mcp_server/data/Centralized_Institutions_India_USA.csv.gz")
