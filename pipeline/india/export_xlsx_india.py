"""Write the India workbook from silver/institutions_india.csv. Summary sheets use live COUNTIFS formulas."""
import os, sys
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import validate_india as V
from build_india import REGIONS

OUT = os.path.join(BASE, "out", "India_Universities_Colleges_Dataset.xlsx")
s = pd.read_csv(os.path.join(BASE, "silver", "institutions_india.csv"), dtype=str, keep_default_na=False)
iss, summ, vflags = V.validate(s)
s["validation_flags"] = s.institution_id.map(vflags).fillna("")

COLS = [("institution_id", "Institution ID", 11), ("aishe_code", "AISHE code", 10), ("name", "Name", 46),
        ("region", "Region", 10), ("state", "State / UT", 18), ("district", "District", 17), ("level", "Level", 11),
        ("category", "Category", 24), ("aishe_institution_type", "AISHE institution type", 24), ("ownership", "Ownership", 22),
        ("affiliation", "Affiliating university", 36), ("affiliation_type", "Affiliation type", 22),
        ("affiliating_university_code", "Affiliating university AISHE code", 12),
        ("affiliated_colleges", "Affiliated colleges (universities only)", 12), ("affiliated_states", "States its colleges are in", 10),
        ("location", "Urban / rural", 10), ("address", "Address", 42), ("pincode", "PIN code", 9), ("phone", "Phone", 18),
        ("email", "Email", 26), ("website", "Website", 30), ("year_established", "Year established", 10),
        ("courses", "Courses offered", 36), ("total_enrolled_students", "Total enrolled students", 12),
        ("enrolled_students_basis", "Enrolled students basis", 24), ("source", "Source", 22),
        ("dq_flags", "Data-quality flags", 22), ("validation_flags", "Validation flags", 30)]
F = "Arial"
H = Font(name=F, bold=True, color="FFFFFF")
HF = PatternFill("solid", fgColor="1F4E78")
B = Font(name=F, size=10)
BB = Font(name=F, size=10, bold=True)
TOT = PatternFill("solid", fgColor="DDEBF7")


def header(ws, names, widths):
    for j, (n, w) in enumerate(zip(names, widths), 1):
        c = ws.cell(1, j, n); c.font = H; c.fill = HF; c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "A2"


wb = Workbook()
r = wb.active; r.title = "README"
n_u, n_c, n_s = (s.level == "University").sum(), (s.level == "College").sum(), (s.level == "Standalone").sum()
lines = [("India universities & colleges, by state and district", True),
         ("Built 2026-11-24. One row per institution, sorted by state, district, level, category and name.", False), ("", False),
         ("Sources", True),
         (f"AISHE Higher Education Institution Directory (Ministry of Education), all 36 states and UTs: {n_u:,} universities, "
          f"{n_c:,} colleges and {n_s:,} standalone institutions. https://dashboard.aishe.gov.in/hedirectory/ (fetched 2026-11-24).", False),
         ("Karnataka rows carry the extra enrichment built earlier (phones, emails, courses, students, researched campuses); "
          "Karnataka rows not in AISHE are kept and flagged not_in_aishe_directory.", False), ("", False),
         ("Notes", True),
         ("Region groups states for overview only: North, Central, East, North-East, West, South.", False),
         ("Level: University; College (affiliated / constituent / autonomous / recognised centre / off-campus); Standalone (diploma-level "
          "institutions not affiliated to a university).", False),
         ("Category is derived from the institution's name, AISHE type and affiliating university. It is a best guess, not an AISHE field.", False),
         ("Outside Karnataka, AISHE publishes no phone, email, course or enrolment data in its directory, so those columns are mostly blank.", False),
         ("Summary sheets use live COUNTIFS formulas over the Institutions sheet, so they update if rows are edited.", False),
         ("Validation flags: see the Validation summary sheet; 'warning' marks a likely error, 'info' something to review.", False)]
for i, (t, b) in enumerate(lines, 1):
    c = r.cell(i, 1, t); c.font = Font(name=F, bold=b, size=12 if i == 1 else 10); c.alignment = Alignment(wrap_text=True)
r.column_dimensions["A"].width = 130

ws = wb.create_sheet("Institutions")
header(ws, [c[1] for c in COLS], [c[2] for c in COLS])
keys = [c[0] for c in COLS]
for i, row in enumerate(s[keys].itertuples(index=False), 2):
    for j, v in enumerate(row, 1):
        if v != "":
            ws.cell(i, j, int(v) if keys[j - 1] in ("year_established", "total_enrolled_students", "affiliated_colleges", "affiliated_states") and v.isdigit() else v)
N = len(s) + 1
ws.auto_filter.ref = f"A1:{get_column_letter(len(COLS))}{N}"
col = {k: get_column_letter(i) for i, k in enumerate(keys, 1)}
rng = lambda k: f"Institutions!${col[k]}$2:${col[k]}${N}"

# By state (formulas)
st = wb.create_sheet("By state")
header(st, ["Region", "State / UT", "Universities", "Colleges", "Standalone", "Total", "Share of India"], [12, 34, 13, 12, 12, 12, 12])
order = s.groupby(["region", "state"]).size().reset_index(name="n").sort_values("n", ascending=False)
for i, rr in enumerate(order.itertuples(), 2):
    st.cell(i, 1, rr.region).font = B; st.cell(i, 2, rr.state).font = BB
    for j, lv in enumerate(["University", "College", "Standalone"], 3):
        st.cell(i, j, f'=COUNTIFS({rng("state")},$B{i},{rng("level")},"{lv}")').font = B
    st.cell(i, 6, f"=SUM(C{i}:E{i})").font = BB
    c = st.cell(i, 7, f"=F{i}/$F${len(order) + 2}"); c.number_format = "0.0%"; c.font = B
t = len(order) + 2
st.cell(t, 2, "India total").font = BB
for j in range(3, 7):
    L = get_column_letter(j); c = st.cell(t, j, f"=SUM({L}2:{L}{t - 1})"); c.font = BB; c.fill = TOT
c = st.cell(t, 7, f"=F{t}/F{t}"); c.number_format = "0.0%"; c.fill = TOT

# By region
rg = wb.create_sheet("By region")
header(rg, ["Region", "States / UTs", "Universities", "Colleges", "Standalone", "Total"], [12, 90, 13, 12, 12, 12])
for i, (reg, sts) in enumerate(REGIONS.items(), 2):
    rg.cell(i, 1, reg).font = BB; rg.cell(i, 2, ", ".join(sts)).font = B
    for j, lv in enumerate(["University", "College", "Standalone"], 3):
        rg.cell(i, j, f'=COUNTIFS({rng("region")},$A{i},{rng("level")},"{lv}")').font = B
    rg.cell(i, 6, f"=SUM(C{i}:E{i})").font = BB
t = len(REGIONS) + 2
rg.cell(t, 1, "India total").font = BB
for j in range(3, 7):
    L = get_column_letter(j); c = rg.cell(t, j, f"=SUM({L}2:{L}{t - 1})"); c.font = BB; c.fill = TOT

# By district (values; one row per district)
bd = wb.create_sheet("By district")
header(bd, ["State / UT", "District", "Universities", "Colleges", "Standalone", "Total"], [30, 28, 13, 12, 12, 12])
d = pd.read_csv(os.path.join(BASE, "gold", "by_district.csv"), dtype=str, keep_default_na=False)
for i, rr in enumerate(d.itertuples(index=False), 2):
    bd.cell(i, 1, rr[0]).font = B; bd.cell(i, 2, rr[1]).font = BB
    for j in range(2, 6):
        bd.cell(i, j + 1, int(rr[j])).font = B
bd.cell(len(d) + 3, 1, "Counts per district from the pipeline (gold/by_district.csv); filter the Institutions sheet by State and District to see the rows.").font = Font(name=F, size=9, italic=True)
bd.auto_filter.ref = f"A1:F{len(d) + 1}"

# By affiliating university (formulas)
au = wb.create_sheet("By affiliating university")
header(au, ["Affiliating university", "AISHE code", "University's state", "University type", "Affiliated colleges", "States covered"], [52, 11, 22, 28, 12, 10])
uni = s[s.level == "University"].set_index("aishe_code")
a = s[(s.level == "College") & (s.affiliating_university_code != "")]
agg = a.groupby("affiliating_university_code").agg(n=("institution_id", "count"), ns=("state", "nunique")).sort_values("n", ascending=False)
for i, (code, rr) in enumerate(agg.iterrows(), 2):
    u = uni.loc[code] if code in uni.index else None
    nm = u["university_group"] if u is not None else a[a.affiliating_university_code == code].affiliation.iloc[0]
    au.cell(i, 1, nm).font = BB; au.cell(i, 2, code).font = B
    au.cell(i, 3, u["state"] if u is not None else "").font = B
    au.cell(i, 4, u["aishe_institution_type"] if u is not None else "").font = B
    au.cell(i, 5, f'=COUNTIFS({rng("affiliating_university_code")},$B{i},{rng("level")},"College")').font = B
    au.cell(i, 6, int(rr.ns)).font = B
t = len(agg) + 2
au.cell(t, 1, "Total affiliated colleges").font = BB
c = au.cell(t, 5, f"=SUM(E2:E{t - 1})"); c.font = BB; c.fill = TOT

# Data completeness (formulas)
dq = wb.create_sheet("Data completeness")
header(dq, ["Field", "Filled", "Total", "% filled"], [26, 12, 12, 10])
for i, f in enumerate(["website", "email", "phone", "address", "pincode", "affiliation", "year_established", "courses", "total_enrolled_students"], 2):
    dq.cell(i, 1, f).font = BB
    dq.cell(i, 2, f'=COUNTIF({rng(f)},"?*")').font = B
    dq.cell(i, 3, f'=COUNTA({rng("institution_id")})').font = B
    c = dq.cell(i, 4, f"=B{i}/C{i}"); c.number_format = "0.0%"; c.font = B

vs = wb.create_sheet("Validation summary")
header(vs, ["Check", "Severity", "Institutions", "What it means"], [30, 10, 12, 50])
for i, rr in enumerate(summ.itertuples(index=False), 2):
    vs.cell(i, 1, rr.check).font = BB; vs.cell(i, 2, rr.severity).font = B
    vs.cell(i, 3, f'=COUNTIF({rng("validation_flags")},"*{rr.check}*")').font = B
    vs.cell(i, 4, rr.description).font = B
wb.save(OUT)
print(OUT, len(s), "rows")
