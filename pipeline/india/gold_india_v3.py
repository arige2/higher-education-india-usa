"""Gold v3 aggregates + completeness from silver/institutions_india_v3.csv."""
import pathlib, pandas as pd
B = pathlib.Path(__file__).resolve().parent.parent
old = pd.read_csv(B / "silver/institutions_india.csv", dtype=str, keep_default_na=False)
s = pd.read_csv(B / "silver/institutions_india_v3.csv", dtype=str, keep_default_na=False)
G = B / "gold"
def pct(d, c, extra=None):
    x = d[c] != "" if c else pd.Series(False, index=d.index)
    if extra is not None: x &= extra
    return round(100 * x.mean(), 1)
col = s.level == "College"; colo = old.level == "College"
rows = [
    ("Official name (cleaned)", 100.0, 100.0),
    ("Affiliation (affiliated colleges)", pct(old[colo], "affiliation"), pct(s[col], "affiliation")),
    ("Complete address", pct(old, "address"), pct(s, "address")),
    ("Pincode", pct(old, "pincode"), pct(s, "pincode")),
    ("Phone number", pct(old, "phone"), pct(s, "phone")),
    ("Official email (role-based)", pct(old, "email"), pct(s, "email")),
    ("Official website", pct(old, "website"), pct(s, "website")),
    ("Head of institution - all", 0.0, pct(s, "head_of_institution")),
    ("Head of institution - universities", 0.0, pct(s[s.level == "University"], "head_of_institution")),
    ("Enrolment, reported count", round(100 * (old.enrolled_students_basis.str.startswith("Reported")).mean(), 2), round(100 * s.students_status.eq("Reported").mean(), 2)),
    ("Enrolment, reported - universities", round(100 * old[old.level == "University"].enrolled_students_basis.str.startswith("Reported").mean(), 1), round(100 * s[s.level == "University"].students_status.eq("Reported").mean(), 1)),
    ("Level of education", 100.0, 100.0),
    ("Gender split (institution level)", 0.0, 0.0),
    ("Gender split (state level, AISHE 2023-24)", 100.0, 100.0),
    ("Institution type", 100.0, 100.0),
    ("Courses / programmes", pct(old, "courses"), pct(s, "courses")),
]
pd.DataFrame(rows, columns=["field", "pct_complete_before", "pct_complete_after"]).to_csv(G / "data_completeness_v3.csv", index=False)
s["_stu"] = pd.to_numeric(s.total_enrolled_students.where(s.students_status == "Reported"), errors="coerce")
agg = lambda g: pd.Series({"institutions": len(g), "universities": (g.level == "University").sum(), "colleges": (g.level == "College").sum(), "standalone": (g.level == "Standalone").sum(),
                          "with_website": (g.website != "").sum(), "with_email": (g.email != "").sum(), "with_phone": (g.phone != "").sum(), "with_head": (g.head_of_institution != "").sum()})
s.groupby("state").apply(agg, include_groups=False).reset_index().to_csv(G / "by_state_v3.csv", index=False)
s.groupby(["state", "district"]).apply(agg, include_groups=False).reset_index().to_csv(G / "by_district_v3.csv", index=False)
s.groupby(["level", "category"]).size().reset_index(name="institutions").to_csv(G / "by_category_v3.csv", index=False)
s.groupby(["state", "ownership"]).size().reset_index(name="institutions").to_csv(G / "by_ownership_v3.csv", index=False)
s[s.level == "College"].groupby("affiliation").size().reset_index(name="colleges").sort_values("colleges", ascending=False).to_csv(G / "by_affiliating_university_v3.csv", index=False)
print(pd.read_csv(G / "data_completeness_v3.csv").to_string())
