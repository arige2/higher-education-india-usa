"""India higher-education dataset: bronze (AISHE HE directory, all states/UTs) -> silver -> gold.

Bronze (fetched 24 Nov 2026 from https://dashboard.aishe.gov.in/hedirectory/):
  aishe_university_directory_india.psv  1,439 universities (with website, address, type)
  aishe_colleges_india.psv              54,314 colleges
  aishe_standalone_india.psv            17,100 standalone institutions
  aishe_districts_master.psv            AISHE state/district master with LGD codes
  india_geo_svg.json                    simplified state + district shapes (for the dashboard)
Karnataka: the enriched Karnataka silver table (phones, emails, courses, students, researched campuses)
is merged in by AISHE code, and its non-AISHE rows are appended.
"""
import os, re, sys, csv, json
from collections import defaultdict
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(HERE, "lib"))
import build_ka as K  # reused helpers: display_name, split_web, pincode, CAT_RULES, OWN

B = lambda f: os.path.join(BASE, "bronze", f)
KA_SILVER = os.environ.get("KA_SILVER", "/home/claude/ka/silver/institutions.csv")
AISHE_URL = "https://dashboard.aishe.gov.in/hedirectory/"
R = lambda f: pd.read_csv(f, sep="|", dtype=str, keep_default_na=False, quoting=csv.QUOTE_NONE)

STATE_FIX = {"The Dadra and Nagar Haveli and Daman and Diu": "Dadra & Nagar Haveli and Daman & Diu"}
REGIONS = {
    "North": ["Jammu and Kashmir", "Ladakh", "Himachal Pradesh", "Punjab", "Chandigarh", "Haryana", "Delhi", "Rajasthan", "Uttarakhand"],
    "Central": ["Uttar Pradesh", "Madhya Pradesh", "Chhattisgarh"],
    "East": ["Bihar", "Jharkhand", "Odisha", "West Bengal", "Andaman and Nicobar Islands"],
    "North-East": ["Assam", "Arunachal Pradesh", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Tripura", "Sikkim"],
    "West": ["Gujarat", "Maharashtra", "Goa", "Dadra & Nagar Haveli and Daman & Diu"],
    "South": ["Andhra Pradesh", "Telangana", "Karnataka", "Kerala", "Tamil Nadu", "Puducherry", "Lakshadweep"],
}
REGION_OF = {s: r for r, ss in REGIONS.items() for s in ss}
UT = {"Andaman and Nicobar Islands", "Chandigarh", "Dadra & Nagar Haveli and Daman & Diu", "Delhi", "Jammu and Kashmir",
      "Ladakh", "Lakshadweep", "Puducherry"}

# PIN code first two digits -> states that use them (India Post circles)
PIN2 = {}
for pre, sts in [((11,), ["Delhi"]), ((12, 13), ["Haryana"]), ((14, 15), ["Punjab"]), ((16,), ["Punjab", "Chandigarh", "Haryana"]),
                 ((17,), ["Himachal Pradesh"]), ((18, 19), ["Jammu and Kashmir", "Ladakh"]),
                 ((20, 21, 22, 23, 27, 28), ["Uttar Pradesh"]), ((24, 25, 26), ["Uttar Pradesh", "Uttarakhand"]),
                 ((30, 31, 32, 33, 34), ["Rajasthan"]), ((36, 37, 38), ["Gujarat"]), ((39,), ["Gujarat", "Dadra & Nagar Haveli and Daman & Diu"]),
                 ((40, 41, 42, 43, 44), ["Maharashtra", "Goa"]), ((45, 46, 47, 48), ["Madhya Pradesh"]), ((49,), ["Chhattisgarh"]),
                 ((50,), ["Telangana", "Andhra Pradesh"]), ((51, 52, 53), ["Andhra Pradesh", "Telangana"]),
                 ((56, 57, 58, 59), ["Karnataka"]), ((60, 61, 62, 63, 64), ["Tamil Nadu", "Puducherry"]),
                 ((67, 68, 69), ["Kerala", "Lakshadweep", "Puducherry"]), ((70, 71, 72, 73, 74), ["West Bengal", "Sikkim", "Andaman and Nicobar Islands"]),
                 ((75, 76, 77), ["Odisha"]), ((78,), ["Assam"]),
                 ((79,), ["Arunachal Pradesh", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Tripura", "Assam"]),
                 ((80, 81, 82, 83, 84, 85), ["Bihar", "Jharkhand"])]:
    for p in pre:
        PIN2[p] = set(sts)

UNI_OWN = {"Central University": "Government (Central)", "Institute of National Importance": "Government (Central)",
           "Central Open University": "Government (Central)", "Deemed University-Government": "Government (Central)",
           "State Public University": "Government (State)", "State Open University": "Government (State)",
           "Institute under State Legislature Act": "Government (State)", "Deemed University-Government Aided": "Private (government-aided)",
           "State Private University": "Private (unaided)", "Deemed University-Private": "Private (unaided)"}
STANDALONE_CAT = dict(K.STANDALONE_CAT, **{"Ayurvedic Nursing (Diploma) Institution": "Nursing",
                                           "Institution under Rehabilitation Council of India": "Allied Health",
                                           "Medical Board": "Medical"})
# affiliating-university name -> field, for colleges whose own name gives no clue
UNIV_FIELD = [(r"health sciences|medical university|university of health", "Health Sciences (other)"),
              (r"technolog|technical university|engineering", "Engineering & Technology"),
              (r"\blaw\b|legal|juridical|judicial", "Law"), (r"sanskrit|vedic|oriental", "Sanskrit & Oriental Studies"),
              (r"agricult|horticult|veterinar|animal|fisher|krishi", "Agriculture & Veterinary"),
              (r"ayurved|ayush|homoeopath|unani", "AYUSH (Ayurveda, Unani, Yoga…)"), (r"nursing", "Nursing"),
              (r"music|fine art|kala|performing", "Design & Fine Arts"), (r"teacher|education university|shikshak", "Education (B.Ed / D.Ed)"),
              (r"pharmac", "Pharmacy")]


CAT_RULES = [(c, rx.replace("|agama", "|\\bagama\\b")) for c, rx in K.CAT_RULES]


def category(name, itype, univ, level):
    if level == "University":
        return "University"
    n = name.lower()
    if level == "Standalone":
        if itype == "Technical/Polytechnic" and re.search(r"pharmac", n):
            return "Pharmacy"
        return STANDALONE_CAT.get(itype, "Other / Research")
    if re.search(r"paramedical|para medical|para-medical|allied health|allied medical", n):
        return "Allied Health"
    if re.search(r"\b[bdm]\.?\s?ed\b|college of education|teacher", n):
        return "Education (B.Ed / D.Ed)"
    for cat, rx in CAT_RULES:
        if re.search(rx, n):
            return cat
    u = (univ or "").lower()
    for rx, cat in UNIV_FIELD:
        if re.search(rx, u):
            return cat
    return "Arts, Science & Commerce"


def own(raw, level, utype=""):
    if level == "University":
        return UNI_OWN.get(utype, "Not stated")
    return K.OWN.get(raw, raw or "Not stated")


PIN = re.compile(r"(?<![\d-])([1-8]\d{2})\s?-?\s?(\d{3})(?![\d-])")


def pincode(a):
    m = PIN.findall(str(a or ""))
    return (m[-1][0] + m[-1][1]) if m else ""


def uclean(s):
    s = re.sub(r"\s+,", ",", re.sub(r"\s+", " ", s or "")).strip(" ,")
    s = re.sub(r",(?=\S)", ", ", s)
    return re.sub(r"(,\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)


def uname(s):
    s = uclean(K.display_name(s, keep_tail=True))
    return re.sub(r"\s+", " ", s).replace(" ,", ",").strip(" ,")


def build():
    U = R(B("aishe_university_directory_india.psv"))
    C = R(B("aishe_colleges_india.psv"))
    S = R(B("aishe_standalone_india.psv"))
    rows = []
    for r in U.itertuples():
        rows.append(dict(aishe_code=r.aisheCode, name_raw=r.name, level="University", itype=r.institutionType, state=r.stateName,
                         district=r.districtName, location=r.location, own_raw="", univ_code="", univ_raw="", univ_type="",
                         address=r.address1, web=r.webSite, year=r.yearOfEstablishment))
    for df, lvl in [(C, "College"), (S, "Standalone")]:
        for r in df.itertuples():
            rows.append(dict(aishe_code=r.aisheCode, name_raw=r.name, level=lvl, itype=r.institutionType, state=r.stateName,
                             district=r.districtName, location=r.location, own_raw=r.manegement, univ_code=r.universityId,
                             univ_raw=r.universityName, univ_type=r.universityType, address=r.address1, web=r.webSite,
                             year=r.yearOfEstablishment))
    s = pd.DataFrame(rows).fillna("")
    s["state"] = s.state.replace(STATE_FIX)
    s["name"] = [K.display_name(n) for n in s.name_raw]
    s["district"] = s.district.str.strip()
    fixweb = lambda x: re.sub(r"^(https?)(?::?/*)(?=www\.|[a-z0-9-]+\.[a-z])", r"\1://", x.strip(), flags=re.I)
    w = [K.split_web(fixweb(x)) for x in s.web]
    s["website"] = [a for a, _ in w]
    s["email"] = [b for _, b in w]
    s["email_source"] = ["AISHE directory (website field held an email)" if b else "" for _, b in w]
    s["pincode"] = [pincode(a) for a in s.address]
    s["address"] = [K.tidy(a).replace(",,", ",") for a in s.address]
    s["year_established"] = [y if re.fullmatch(r"\d{4}", y or "") else "" for y in s.year]
    # university names and linking
    uname_by_code = {c: uname(n) for c, n in zip(U.aisheCode, U.name)}
    s["affiliation"] = [uname_by_code.get(c) or (uname(u) if u else "") for c, u in zip(s.univ_code, s.univ_raw)]
    s["affiliating_university_code"] = s.univ_code
    s["affiliating_university_type"] = s.univ_type
    s["category"] = [category(n, t, u, l) for n, t, u, l in zip(s.name, s.itype, s.affiliation, s.level)]
    s["ownership"] = [own(o, l, t) for o, l, t in zip(s.own_raw, s.level, s.itype)]
    s["aishe_institution_type"] = s.itype
    s["affiliation_type"] = [("University" if l == "University" else t) for l, t in zip(s.level, s.itype)]
    s["region"] = s.state.map(REGION_OF).fillna("")
    s["state_or_ut"] = ["Union Territory" if x in UT else "State" for x in s.state]
    for c in ["phone", "phone_source", "courses", "courses_source", "total_enrolled_students", "enrolled_students_basis"]:
        s[c] = ""
    s["source"] = "AISHE"
    s["source_url"] = AISHE_URL
    s["dq_flags"] = ""
    s = merge_karnataka(s)
    link_universities(s)
    s["dq_flags"] = [flags(r) for r in s.itertuples()]
    s["_l"] = s.level.map({"University": 0, "College": 1, "Standalone": 2})
    s = s.sort_values(["state", "district", "_l", "category", "name"]).drop(columns="_l").reset_index(drop=True)
    s.insert(0, "institution_id", [f"IN-{i + 1:05d}" for i in range(len(s))])
    cols = ["institution_id", "aishe_code", "name", "level", "category", "aishe_institution_type", "region", "state", "state_or_ut",
            "district", "location", "ownership", "affiliation", "affiliation_type", "affiliating_university_code",
            "affiliating_university_type", "address", "pincode", "phone", "phone_source", "email", "email_source", "website",
            "year_established", "courses", "courses_source", "total_enrolled_students", "enrolled_students_basis",
            "affiliated_colleges", "affiliated_districts", "affiliated_states", "university_group", "source", "source_url", "dq_flags"]
    return s[cols]


def merge_karnataka(s):
    """Bring in the enriched Karnataka records (contacts, courses, students, researched campuses)."""
    if not os.path.exists(KA_SILVER):
        print("Karnataka silver not found; skipping merge")
        return s
    ka = pd.read_csv(KA_SILVER, dtype=str, keep_default_na=False)
    kac = ka[ka.aishe_code != ""].set_index("aishe_code")
    fill = ["phone", "phone_source", "email", "email_source", "courses", "courses_source", "total_enrolled_students",
            "enrolled_students_basis"]
    n = 0
    idx = s.index[(s.state == "Karnataka") & s.aishe_code.isin(kac.index)]
    for i in idx:
        k = kac.loc[s.at[i, "aishe_code"]]
        if isinstance(k, pd.DataFrame):
            k = k.iloc[0]
        for c in fill:
            if k[c]:
                s.at[i, c] = k[c]
        for c in ["website", "address", "pincode", "category", "name"]:
            if k[c]:
                s.at[i, c] = k[c]
        s.at[i, "source"] = "AISHE + Karnataka enrichment"
        n += 1
    extra = ka[(ka.aishe_code == "") | ~ka.aishe_code.isin(set(s.aishe_code))]
    add = []
    for r in extra.itertuples():
        add.append(dict(aishe_code=r.aishe_code, name=r.name, level=r.level, category=r.category, aishe_institution_type=r.aishe_institution_type,
                        state="Karnataka", region="South", state_or_ut="State", district=r.district, location=r.location,
                        ownership=r.ownership, affiliation=r.affiliation, affiliation_type=r.affiliation_type,
                        affiliating_university_code=r.affiliating_university_code if r.affiliating_university_code.startswith("U-") else "",
                        affiliating_university_type=r.affiliating_university_type, address=r.address, pincode=r.pincode,
                        phone=r.phone, phone_source=r.phone_source, email=r.email, email_source=r.email_source, website=r.website,
                        year_established=r.year_established, courses=r.courses, courses_source=r.courses_source,
                        total_enrolled_students=r.total_enrolled_students, enrolled_students_basis=r.enrolled_students_basis,
                        source=r.source + " (Karnataka dataset)", source_url=r.source_url, dq_flags="not_in_aishe_directory"))
    if add:
        s = pd.concat([s, pd.DataFrame(add)], ignore_index=True).fillna("")
    print(f"Karnataka: {n} AISHE rows enriched, {len(add)} non-AISHE rows added")
    return s


def link_universities(s):
    key = lambda x: re.sub(r"[^a-z]", "", re.sub(r"\(.*?\)|,.*$", "", x.lower()))
    ukey = {key(n): c for c, n in zip(s.aishe_code, s.name) if c.startswith("U-")}
    for i in s.index[(s.affiliating_university_code == "") & (s.affiliation != "") & (s.level != "University")]:
        c = ukey.get(key(s.at[i, "affiliation"]))
        if c:
            s.at[i, "affiliating_university_code"] = c
    col = s[(s.level == "College") & (s.affiliating_university_code != "")]
    cnt = col.groupby("affiliating_university_code").size().to_dict()
    nd = col.groupby("affiliating_university_code").apply(lambda g: (g.state + "|" + g.district).nunique()).to_dict()
    ns = col.groupby("affiliating_university_code").state.nunique().to_dict()
    s["affiliated_colleges"] = ""
    s["affiliated_districts"] = ""
    s["affiliated_states"] = ""
    s["university_group"] = s.affiliation
    for i in s.index[s.level == "University"]:
        c = s.at[i, "aishe_code"]
        if c in cnt:
            s.at[i, "affiliated_colleges"] = str(cnt[c])
            s.at[i, "affiliated_districts"] = str(nd[c])
            s.at[i, "affiliated_states"] = str(ns[c])
        s.at[i, "university_group"] = uclean(K.display_name(s.at[i, "name"], keep_tail=True))
    # the college rows carry the affiliation label; make the university's own label identical
    lab = {c: uclean(K.display_name(n, keep_tail=True)) for c, n in zip(s.aishe_code, s.name) if c.startswith("U-")}
    m = s.affiliating_university_code.map(lab)
    s.loc[m.notna() & (s.level != "University"), "university_group"] = m[m.notna() & (s.level != "University")]
    s.loc[m.notna() & (s.level != "University"), "affiliation"] = m[m.notna() & (s.level != "University")]
    print(f"universities with affiliated colleges: {len(cnt)}; colleges linked: {int(col.shape[0])}")


def flags(r):
    f = [x for x in r.dq_flags.split(", ") if x]
    if not r.website and not r.email and not r.phone:
        f.append("no_contact")
    if r.level == "College" and not r.affiliation:
        f.append("affiliation_missing")
    if not r.district:
        f.append("district_missing")
    return ", ".join(dict.fromkeys(f))


def gold(s):
    g = {}
    t = s.pivot_table(index=["region", "state"], columns="level", values="institution_id", aggfunc="count", fill_value=0)
    t = t.reindex(columns=["University", "College", "Standalone"], fill_value=0)
    t["Total"] = t.sum(axis=1)
    g["by_state"] = t.sort_values("Total", ascending=False).reset_index()
    t = s.pivot_table(index=["state", "district"], columns="level", values="institution_id", aggfunc="count", fill_value=0)
    t = t.reindex(columns=["University", "College", "Standalone"], fill_value=0)
    t["Total"] = t.sum(axis=1)
    g["by_district"] = t.sort_values(["state", "Total"], ascending=[True, False]).reset_index()
    g["by_category"] = s.groupby(["level", "category"]).size().reset_index(name="institutions").sort_values(["level", "institutions"], ascending=[True, False])
    g["state_by_category"] = s.pivot_table(index="state", columns="category", values="institution_id", aggfunc="count", fill_value=0).reset_index()
    a = s[(s.level == "College") & (s.affiliation != "")]
    g["by_affiliating_university"] = (a.groupby("affiliation").agg(colleges=("institution_id", "count"), states=("state", "nunique"),
                                                                   districts=("district", "nunique"))
                                      .sort_values("colleges", ascending=False).reset_index())
    g["by_ownership"] = s.groupby(["state", "ownership"]).size().reset_index(name="institutions")
    comp = []
    for f in ["website", "email", "phone", "address", "pincode", "affiliation", "courses", "total_enrolled_students", "year_established"]:
        comp.append(dict(field=f, filled=int((s[f] != "").sum()), total=len(s), pct=round(100 * (s[f] != "").mean(), 1)))
    g["data_completeness"] = pd.DataFrame(comp)
    return g


if __name__ == "__main__":
    s = build()
    s.to_csv(os.path.join(BASE, "silver", "institutions_india.csv"), index=False)
    for k, v in gold(s).items():
        v.to_csv(os.path.join(BASE, "gold", f"{k}.csv"), index=False)
    print(len(s), "rows;", s.level.value_counts().to_dict())
    print(s.state.value_counts().head(8).to_dict())
