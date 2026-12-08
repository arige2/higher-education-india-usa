"""v3 clean + enrich: silver/institutions_india.csv -> silver/institutions_india_v3.csv (old file kept).
Sources added: Wikidata (AISHE code P6392 join: email P968, phone P1329, website P856) and the linked English
Wikipedia article infobox (head of institution, enrolment) - harvested 2026-11-25 (enrich/wikidata_wikipedia_raw_2026-11-25.json)."""
import re, json, pathlib, html
import pandas as pd
B = pathlib.Path(__file__).resolve().parent.parent
ACC = "2026-11-25"
s = pd.read_csv(B / "silver/institutions_india.csv", dtype=str, keep_default_na=False)
n0 = len(s)
flags = {i: [] for i in s.index}
def flag(i, f): flags[i].append(f)

# ---------- names ----------
ACR = re.compile(r"^(?:[A-Z]\.?){2,}$")
STOP = {"of", "and", "the", "for", "in", "at", "to", "by", "cum", "with", "under", "near", "on", "da", "de"}
POSS_WORDS = {"girl", "boy", "men", "ram", "shiv", "sai", "guru", "mata", "devi", "baba", "john", "mary", "peter", "paul",
              "child", "king", "god", "lady", "joan", "anne", "mark", "luke", "jude", "xavi", "pius", "tom"}
def fix_word(w, addr=False):
    lead = re.match(r"^[(\[\"']*", w).group(0)
    if lead and len(lead) < len(w): return lead + fix_word(w[len(lead):], addr)
    # dotted initials: J.d.m.v.p. -> J.D.M.V.P. ; S.s.maniyar -> S.S. Maniyar ; H.j.thim -> H.J. Thim
    m = re.match(r"^((?:[A-Za-z]\.){2,})([A-Za-z][A-Za-z'’]+.*)?$", w)
    if m:
        ini = m.group(1).upper(); rest = m.group(2) or ""
        return ini + (" " + rest[:1].upper() + rest[1:] if rest else "")
    # acronym possessives: Kces's -> KCES's, Ssbt's -> SSBT's (common words exempt)
    m = re.match(r"^([A-Za-z]{2,5})(['’][sS])([,.]?)$", w)
    if m and m.group(1).lower() not in POSS_WORDS and not m.group(1).isupper() and len(re.findall(r"[aeiou]", m.group(1).lower())) <= 1:
        return m.group(1).upper() + "'s" + m.group(3)
    w = re.sub(r"(['’])S\b", r"\1s", w)                     # Society'S -> Society's
    core = re.sub(r"[^A-Za-z]", "", re.sub(r"['’]s$", "", w))
    if addr and core.lower() in STOP and core.isupper(): return w.lower()
    if len(core) >= (3 if addr else 5) and core.isupper() and re.search(r"[AEIOU]", core):   # JALGAON -> Jalgaon
        return w[:1] + w[1:].lower() if w[:1].isalpha() else w.capitalize()
    if core.islower() and len(core) >= 3 and core not in STOP and w[:1].isalpha():
        return w[:1].upper() + w[1:]
    return w
def clean_name(n):
    o = n
    n = html.unescape(n).replace("\u00a0", " ").strip()
    for _ in range(2):
        n = re.sub(r"^\s*[\(\[]?\s*[A-Z]?-?\d{1,7}\s*[\)\]]?\s*[-–—.:)]+\s*", "", n)   # 061- / 100002- / 1. / (12)
        n = re.sub(r"^\s*\d{3,7}\s*(?=[A-Za-z]{3})", "", n)                          # bare code "100009 Iqra"
    n = n.strip("\"'`:;.,-_ ").strip()
    n = n.replace("''", "'").replace('"', "")
    n = re.sub(r"\s*&\s*", " & ", n)
    n = re.sub(r"\s*,\s*", ", ", n); n = re.sub(r"\s+", " ", n)
    n = re.sub(r"\b(Govt|Dr|St|Smt|Shri|Sri|Pt|Mt|Late|Prof)\.(?=[A-Za-z])", r"\1. ", n)
    n = re.sub(r"([a-z]{2,})\.([A-Za-z][a-z]{2,})", r"\1. \2", n)
    if n.isupper() and len(n) > 12:   # shouting names -> title case, keep acronyms
        n = " ".join(w if ACR.match(w) or len(w) <= 3 and w.isalpha() and w not in ("OF","AND","THE","FOR") else w.capitalize() for w in n.split())
        n = re.sub(r"\b(Of|And|The|For|In|At)\b", lambda m: m.group(0).lower(), n)
    n = " ".join(fix_word(w) for w in n.split(" "))
    n = re.sub(r"\s+", " ", n).strip(" ,.;-")
    n = re.sub(r",\s*,", ",", n)
    n = ", ".join(x[:1].upper() + x[1:] for x in n.split(", ") if x.strip())
    return n or o
corr = []
s.insert(s.columns.get_loc("name") + 1, "name_original", s.name)
for i, n in s.name.items():
    c = clean_name(n)
    if c != n: corr.append((s.at[i, "aishe_code"], n, c)); s.at[i, "name"] = c

# ---------- website ----------
JUNKW = re.compile(r"^(https?://)?(www\.)?(na|nil|none|n/?a|not ?available|no|www|-+|0|xyz|test)\.?(com|in)?/?$", re.I)
def clean_web(w):
    w = w.strip().strip(",; ")
    if not w or JUNKW.match(w) or "@" in w or "." not in w: return ""
    w = re.sub(r"^(https?:)?/*", "", w, flags=re.I)
    host, _, path = w.partition("/")
    host = host.lower().rstrip(".")
    if not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", host): return ""
    return "https://" + host + ("/" + path if path else "")
for i, w in s.website.items():
    c = clean_web(w)
    if w and not c: flag(i, "website_invalid_removed")
    s.at[i, "website"] = c

# ---------- email (role-based only) ----------
ROLE = re.compile(r"principal|info|office|admin|admission|college|school|inst|univ|registrar|director|dean|contact|enquir|academic|degree|polytech|nursing|nsg|pharm|edu|mahavid|vidya|vidyal|campus|exam|iqac|naac|tpo|hod|^[a-z]{2,8}\d*@|gdc|govt|gov", re.I)
PERSONAL = re.compile(r"^[a-z]{3,}[._][a-z]{3,}\d*@(gmail|yahoo|rediffmail|hotmail|outlook)\.", re.I)
def clean_email(e):
    out = []
    for x in re.split(r"[;,/\s]+", e.lower().replace("[at]", "@").replace("(at)", "@").replace("[dot]", ".").replace("(dot)", ".")):
        x = x.strip(".")
        if not re.match(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$", x): continue
        if PERSONAL.match(x) and not ROLE.search(x.split("@")[0]): continue
        out.append(x)
    return "; ".join(dict.fromkeys(out))
for i, e in s.email.items():
    if not e: continue
    c = clean_email(e)
    if c != e: flag(i, "email_cleaned" if c else "email_removed_personal_or_invalid")
    s.at[i, "email"] = c
    if not c: s.at[i, "email_source"] = ""

# ---------- phone ----------
def clean_phone(p):
    out = []
    for part in re.split(r"[;,/]| or ", p):
        dg = re.sub(r"\D", "", part)
        if dg.startswith("91") and len(dg) == 12: dg = dg[2:]
        if dg.startswith("0"): dg = dg[1:]
        if len(dg) == 10: out.append("+91 " + (dg[:5] + " " + dg[5:] if dg[0] in "6789" else dg))
        elif out and 6 <= len(dg) <= 8: pass   # extension of previous STD number, dropped
    return "; ".join(dict.fromkeys(out))
for i, p in s.phone.items():
    if not p: continue
    c = clean_phone(p)
    if not c: flag(i, "phone_unparseable_kept_raw"); continue
    s.at[i, "phone"] = c

# ---------- address ----------
JUNKSEG = re.compile(r"^(null|none|nil|n/?a|na|-+|0+|\.+|not available)$", re.I)
def clean_addr(a, pin, dist):
    if not a: return a
    a = html.unescape(a).replace("\u00a0", " ")
    parts = [re.sub(r"\s+", " ", x).strip(" .-") for x in a.split(",")]
    keep, keys = [], []
    for p in parts:
        if not p or JUNKSEG.match(p): continue
        p = re.sub(r"\bNULL\b", "", p, flags=re.I).strip(" .-")
        dg = re.sub(r"\D", "", p)
        if re.fullmatch(r"[\d\s+()/-]{6,}", p) and dg != pin: continue        # stray phone / code digits
        if not p: continue
        k = re.sub(r"[^a-z0-9]", "", p.lower())
        if not k or any(k in kk for kk in keys): continue                         # repeated / contained segment
        keys = [kk for kk in keys if kk not in k]; keep = [q for q in keep if re.sub(r"[^a-z0-9]", "", q.lower()) in keys]
        keys.append(k); keep.append(p)
    a = ", ".join(keep)
    a = " ".join(fix_word(w, True) if not re.search(r"\d", w) else w for w in a.split(" "))
    a = re.sub(r"\s+", " ", a).strip(" ,.")
    if pin and pin not in a: a += f" - {pin}"
    return a
s["address"] = [clean_addr(a, p, d) for a, p, d in zip(s.address, s.pincode, s.district)]

# ---------- master checks ----------
dm = pd.read_csv(B / "bronze/aishe_districts_master.psv", sep="|", dtype=str, keep_default_na=False)
okd = set(zip(dm.stateName, dm.districtName))
for i, (st, di) in enumerate(zip(s.state, s.district)):
    if (st, di) not in okd: flag(s.index[i], "district_not_in_aishe_master")

# ---------- dedupe ----------
s["_k"] = s.name.str.lower().str.replace(r"[^a-z0-9]", "", regex=True) + "|" + s.state + "|" + s.district
def tok(a): return set(re.findall(r"[a-z]{3,}", a.lower()))
def host(w): return re.sub(r"^https://(www\.)?", "", w).split("/")[0]
drop, log = set(), []
rank = lambda r: (r.level == "University", r.aishe_code.startswith("C-"), sum(bool(getattr(r, c)) for c in ["website", "email", "phone", "address", "year_established", "affiliation"]))
for k, g in s[s._k.duplicated(keep=False)].groupby("_k"):
    rows = sorted(g.itertuples(), key=rank, reverse=True)
    keep = rows[0]
    for r in rows[1:]:
        ta, tb = tok(keep.address), tok(r.address)
        jac = len(ta & tb) / max(1, len(ta | tb))
        same_web = keep.website and host(keep.website) == host(r.website)
        same_pin = keep.pincode and keep.pincode == r.pincode
        if same_pin or jac >= 0.5 or same_web and jac >= 0.25 or not r.address:
            drop.add(r.Index)
            log.append(dict(removed_aishe_code=r.aishe_code, kept_aishe_code=keep.aishe_code, name=r.name, state=r.state, district=r.district,
                            removed_address=r.address, kept_address=keep.address,
                            reason="same name+district and " + ("same pincode" if same_pin else "same website" if same_web and jac < .5 else "matching address" if r.address else "no address on removed record")))
            for c in ["website", "email", "phone", "address", "year_established", "courses", "pincode"]:
                if not s.at[keep.Index, c] and getattr(r, c): s.at[keep.Index, c] = getattr(r, c)
        else:
            flag(keep.Index, "same_name_other_campus_in_district"); flag(r.Index, "same_name_other_campus_in_district")
s = s.drop(index=list(drop)).drop(columns="_k")
s = s[s.aishe_code.eq("") | ~s.aishe_code.duplicated()]

# ---------- enrichment: Wikidata + Wikipedia ----------
raw = json.load(open(B / "enrich/wikidata_wikipedia_raw_2026-11-25.json"))
def wclean(v):
    v = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<ref.*$", "", v, flags=re.S)
    v = re.sub(r"\{\{(small|nowrap|nobr)\|([^{}]*)\}\}", r"\2", v, flags=re.I)
    v = re.sub(r"\[\[([^|\]]*\|)?([^\]]*)\]\]", r"\2", v)
    v = re.sub(r"<br\s*/?>", "; ", v); v = re.sub(r"<[^>]+>", "", v); v = re.sub(r"'''?", "", v)
    return re.sub(r"\s+", " ", html.unescape(v)).strip(" ;,")
HEADK = [("vice_chancellor", "Vice-Chancellor"), ("director", "Director"), ("principal", "Principal"), ("president", "President"), ("rector", "Rector"), ("dean", "Dean")]
BAD = re.compile(r"\{\{|\}\}|governor|president of india|chief minister|minister|vacant|^n/?a$|^-$|^tba|^none|^\?", re.I)
def num(v):
    m = re.match(r"^~?\s*([\d,]{2,9})", v)
    if not m: return None, ""
    y = re.search(r"\(([^)]*?(19|20)\d\d[^)]*)\)", v)
    return int(m.group(1).replace(",", "")), (y.group(1).strip() if y else "")
wd = {}
for r in raw:
    c = r["c"].strip().upper()
    o = r["o"] or {}
    url = "https://en.wikipedia.org/wiki/" + r["t"].replace(" ", "_")
    e = {"wiki_url": url}
    for k, lab in HEADK:
        if k in o:
            v = wclean(o[k])
            if v and not BAD.search(v) and len(v) < 80 and not re.search(r"\d{3,}", v):
                e["head"], e["head_title"] = v, lab; break
    if "students" in o:
        n, y = num(wclean(o["students"]))
        if n: e["students"], e["students_year"], e["students_how"] = n, y, "total"
    if "students" not in e:
        parts = [num(wclean(o[k])) for k in ("undergrad", "postgrad", "doctoral") if k in o]
        parts = [p for p in parts if p[0]]
        if len(parts) >= 2: e["students"], e["students_year"], e["students_how"] = sum(p[0] for p in parts), parts[0][1], "sum of undergraduate/postgraduate/doctoral"
    if r["e"]: e["email"] = r["e"].replace("mailto:", "").lower()
    if r["ph"]: e["phone"] = r["ph"]
    if r["w"]: e["website"] = r["w"]
    wd.setdefault(c, e)
for col in ["head_of_institution", "head_title", "head_source", "students_source", "website_source", "wikipedia_url"]:
    s[col] = ""
s.loc[s.website != "", "website_source"] = "AISHE directory"
s.loc[s.total_enrolled_students != "", "students_source"] = s.enrolled_students_basis
filled = {"head": 0, "students": 0, "email": 0, "phone": 0, "website": 0}
for i, c in s.aishe_code.items():
    e = wd.get(c.upper())
    if not e: continue
    s.at[i, "wikipedia_url"] = e["wiki_url"]
    src = f"Wikipedia infobox ({e['wiki_url']}), accessed {ACC}"
    if e.get("head"):
        s.at[i, "head_of_institution"], s.at[i, "head_title"], s.at[i, "head_source"] = e["head"], e["head_title"], src; filled["head"] += 1
    if e.get("students") and (not s.at[i, "total_enrolled_students"] or s.at[i, "enrolled_students_basis"].startswith("Estimated")):
        s.at[i, "total_enrolled_students"] = str(e["students"])
        s.at[i, "students_source"] = src + (f"; figure for {e['students_year']}" if e["students_year"] else "; year not stated") + ("" if e["students_how"] == "total" else f"; {e['students_how']}")
        filled["students"] += 1
    if e.get("email") and not s.at[i, "email"]:
        s.at[i, "email"], s.at[i, "email_source"] = e["email"], f"Wikidata (P968), accessed {ACC}"; filled["email"] += 1
    if e.get("phone") and not s.at[i, "phone"]:
        p = clean_phone(e["phone"])
        if p: s.at[i, "phone"], s.at[i, "phone_source"] = p, f"Wikidata (P1329), accessed {ACC}"; filled["phone"] += 1
    if e.get("website") and not s.at[i, "website"]:
        w = clean_web(e["website"])
        if w: s.at[i, "website"], s.at[i, "website_source"] = w, f"Wikidata (P856), accessed {ACC}"; filled["website"] += 1
# estimates stay labelled as estimates
est = s.students_source.str.startswith("Estimated")
s.loc[est, "students_source"] = "ESTIMATE (not a reported count): " + s.loc[est, "students_source"].str.replace(r"^Estimated:\s*", "", regex=True)
s["students_status"] = "Not available"
s.loc[s.total_enrolled_students != "", "students_status"] = "Reported"
s.loc[est & (s.total_enrolled_students != ""), "students_status"] = "Estimate"
s["gender_split"] = "Not available at institution level (AISHE publishes state totals only)"
s["courses_status"] = s.courses.ne("").map({True: "Partial list from listed source", False: "Not available"})
s["head_status"] = s.head_of_institution.ne("").map({True: "From Wikipedia (verify on official site)", False: "Not available"})

# flags
fl = s.index.map(lambda i: flags.get(i, []))
s["dq_flags_v3"] = ["; ".join(sorted(set(f + ([x for x in old.split(";") if x] if old else [])))) for f, old in zip(fl, s.dq_flags)]
s = s.reset_index(drop=True)
for c in s.columns: s[c] = s[c].map(html.unescape)
# web-verified heads (bronze/web_verified_heads_india.csv) override older infobox values
wv = pd.read_csv(B / "bronze/web_verified_heads_india.csv", dtype=str, keep_default_na=False)
for r in wv.itertuples():
    m = s.aishe_code == r.aishe_code
    s.loc[m, ["head_of_institution", "head_title", "head_source", "head_status"]] = [r.verified_value, r.verified_title, f"Web-verified {r.checked_on}: {r.source}", "Verified"]
s.to_csv(B / "silver/institutions_india_v3.csv", index=False)
pd.DataFrame(log).to_csv(B / "gold/duplicates_removed_v3.csv", index=False)
pd.DataFrame(corr, columns=["aishe_code", "name_before", "name_after"]).to_csv(B / "gold/name_corrections_v3.csv", index=False)
json.dump({"rows_in": n0, "rows_out": len(s), "duplicates_removed": len(log), "names_corrected": len(corr), "filled": filled, "wikidata_aishe_matches": int(s.wikipedia_url.ne("").sum())},
          open(B / "gold/clean_summary_v3.json", "w"), indent=1)
print(open(B / "gold/clean_summary_v3.json").read())
