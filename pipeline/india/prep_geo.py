"""Match AISHE districts to the simplified map shapes (Survey of India based district boundaries, 820 districts)."""
import json, re, os, difflib
import pandas as pd
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
g = json.load(open(os.path.join(BASE, "bronze", "india_geo_svg.json")))
GEO_STATE = {"Andaman & Nicobar": "Andaman and Nicobar Islands", "Jammu & Kashmir": "Jammu and Kashmir",
             "Dadra & Nagar Haveli": "Dadra & Nagar Haveli and Daman & Diu", "Daman & Diu": "Dadra & Nagar Haveli and Daman & Diu"}
def up2state(x):
    x = (x or "").title().replace(" And ", " and ").replace("&", "and")
    fix = {"Andaman and Nicobar Islands": "Andaman and Nicobar Islands", "Dadra and Nagar Haveli and Daman and Diu": "Dadra & Nagar Haveli and Daman & Diu",
           "Gujarat and Dnh and Dd Islands": "Dadra & Nagar Haveli and Daman & Diu"}
    return fix.get(x, x)
def parse(p):
    rings = []
    for part in p.split("M")[1:]:
        pts = [tuple(map(float, q.split())) for q in part.rstrip("Z").split("L")]
        rings.append(pts)
    return rings
def inside(pt, rings):
    x, y = pt; c = False
    for r in rings:
        for i in range(len(r)):
            (x1, y1), (x2, y2) = r[i], r[i - 1]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
    return c
srings = {GEO_STATE.get(k, k): parse(v["p"]) for k, v in g["states"].items()}
# merge the two DNH/DD shapes
states = {}
for k, v in g["states"].items():
    kk = GEO_STATE.get(k, k)
    states.setdefault(kk, {"p": "", "c": v["c"]})
    states[kk]["p"] += v["p"]
for d in g["dists"]:
    st = up2state(d["s"]) if d["s"] else ""
    if not st or st not in states:
        hit = [k for k, r in srings.items() if inside(tuple(d["c"]), r)]
        st = hit[0] if hit else st
    d["state"] = st
s = pd.read_csv(os.path.join(BASE, "silver", "institutions_india.csv"), dtype=str, keep_default_na=False)
ALIAS = {"bangalore": "bengaluru", "gulbarga": "kalaburagi", "belgaum": "belagavi", "mysore": "mysuru", "bellary": "ballari",
         "bijapur": "vijayapura", "shimoga": "shivamogga", "tumkur": "tumakuru", "chikmagalur": "chikkamagaluru", "gurgaon": "gurugram",
         "allahabad": "prayagraj", "faizabad": "ayodhya", "nellore": "spsrnellore", "kadapa": "ysrkadapa", "ysr": "ysrkadapa",
         "ahmednagar": "ahilyanagar", "aurangabad": "chhatrapatisambhajinagar", "osmanabad": "dharashiv", "ramanagara": "bengalurusouth",
         "hoshangabad": "narmadapuram", "badgam": "budgam", "leh": "lehladakh", "southandamans": "southandaman", "nicobars": "nicobar"}
def nk(x):
    x = re.sub(r"[^a-z]", "", (x or "").lower().replace("district", ""))
    return ALIAS.get(x, x)
match = {}
by_state = {}
for i, d in enumerate(g["dists"]):
    by_state.setdefault(d["state"], {})[nk(d["n"])] = i
miss = []
for (st, di), n in s.groupby(["state", "district"]).size().items():
    cand = by_state.get(st, {})
    k = nk(di)
    if k in cand:
        match[f"{st}|{di}"] = cand[k]; continue
    best = difflib.get_close_matches(k, list(cand), n=1, cutoff=0.82)
    if best:
        match[f"{st}|{di}"] = cand[best[0]]
    else:
        miss.append((st, di, n))
# second pass: renamed districts and shapes whose names were damaged in the source file
MANUAL = {("Odisha", "Baleshwar"): "balasore", ("Odisha", "Kataka"): "cuttack", ("Odisha", "Sundaragada"): "sundargarh",
          ("Odisha", "Kendujhar"): "keonjharkendujhar", ("Odisha", "Baragada"): "bargarh", ("Odisha", "Anugola"): "anugul",
          ("Odisha", "Nayagada"): "nayagarh", ("Odisha", "Nuapada"): "nuaparha", ("Odisha", "Debagada"): "deogarh",
          ("West Bengal", "Hooghly"): "hugli", ("West Bengal", "Howrah"): "hora", ("West Bengal", "Malda"): "mldah",
          ("West Bengal", "Darjeeling"): "drjiling", ("West Bengal", "Cooch Behar"): "kochbihr", ("Maharashtra", "Raigad"): "raigarh",
          ("Punjab", "S.A.S Nagar"): "sasnagarsahibzadaajitsinghnagar", ("Rajasthan", "Dholpur"): "dhaulpur",
          ("Assam", "Kamrup"): "kamruprural", ("Assam", "Sribhumi"): "karimganj", ("Madhya Pradesh", "Khargone (West Nimar)"): "khargone",
          ("Madhya Pradesh", "Khandwa (East Nimar)"): "khandwa", ("Madhya Pradesh", "Narsimhapur"): "narsinghpur", ("Bihar", "Kaimur (Bhabua)"): "kaimur",
          ("Chhattisgarh", "Kabeerdham"): "kawardhakabirdham", ("Chhattisgarh", "Balodabazar-Bhatapara"): "balodabazar",
          ("Chhattisgarh", "Balrampur-Ramanujganj"): "balrampur", ("Jammu and Kashmir", "Reasi"): "riasi", ("Telangana", "Wanaparthy"): "wanparti",
          ("Karnataka", "Belagavi"): "belag", ("Karnataka", "Ballari"): "ball", ("Karnataka", "Kolar"): "kol", ("Karnataka", "Yadgir"): "y",
          ("Karnataka", "Chikkaballapura"): "chikkaball", ("Karnataka", "Dharwad"): "dh", ("Karnataka", "Davanagere"): "d",
          ("Karnataka", "Bagalkote"): "b", ("Jammu and Kashmir", "Poonch"): "punch", ("Jammu and Kashmir", "Shopian"): "shupiyan", ("Mizoram", "Siaha"): "saiha", ("Telangana", "Kumuram Bheem Asifabad"): "komarrambheem", ("Karnataka", "Bengaluru South"): "r", ("Karnataka", "Chamarajanagar"): "ch"}
raw = lambda x: re.sub(r"[^a-z]", "", (x or "").lower())
rawidx = {}
for i, d in enumerate(g["dists"]):
    rawidx.setdefault((d["state"], raw(d["n"])), []).append(i)
still = []
for st, di, n in miss:
    key = MANUAL.get((st, di))
    ids = rawidx.get((st, key), []) if key else []
    if len(ids) == 1:
        match[f"{st}|{di}"] = ids[0]
    else:
        still.append((st, di, n))
# two Karnataka shapes are both labelled 'H': Haveri lies north of Hassan
hs = sorted(rawidx.get(("Karnataka", "h"), []), key=lambda i: g["dists"][i]["c"][1])
if len(hs) == 2:
    for st, di, n in list(still):
        if (st, di) == ("Karnataka", "Haveri"): match["Karnataka|Haveri"] = hs[0]; still.remove((st, di, n))
        if (st, di) == ("Karnataka", "Hassan"): match["Karnataka|Hassan"] = hs[1]; still.remove((st, di, n))
miss = still
# give matched shapes their AISHE district name
for k, i in match.items():
    g["dists"][i]["n"] = k.split("|", 1)[1]
tot = len(s); missed = sum(m[2] for m in miss)
print("district keys:", s.groupby(["state", "district"]).ngroups, "unmatched:", len(miss), "institutions in unmatched:", missed, f"({100*missed/tot:.1f}%)")
print(sorted(miss, key=lambda x: -x[2])[:40])
out = {"W": g["W"], "H": g["H"], "states": states, "dists": [{"n": (d["n"] or "") if f"{d['state']}|{d['n']}" in match else (d["n"] or "").title(), "s": d["state"], "c": d["c"], "p": d["p"]} for d in g["dists"]],
       "match": match}
json.dump(out, open(os.path.join(BASE, "html", "geo_india.json"), "w"), separators=(",", ":"))
print("states:", len(states), "unassigned geo districts:", sum(1 for d in g["dists"] if d["state"] not in states))
