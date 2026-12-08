"""Automated checks on the India silver table. Each issue gets a check code; 'warning' = likely error, 'info' = review."""
import re
from collections import Counter
import pandas as pd
from build_india import PIN2

FREE_MAIL = re.compile(r"(^|\.)(gmail|yahoo|rediffmail|hotmail|outlook|ymail|live)\.(com|co\.in|in)$")
SOCIAL = re.compile(r"facebook\.com|instagram\.com|youtube\.com|blogspot\.|wordpress\.com|wixsite\.com|google\.com/site|sites\.google|linkedin\.com|twitter\.com")
CHECKS = {
    "pincode_state_mismatch": ("warning", "PIN code doesn't match state"),
    "website_malformed": ("warning", "Website address is broken"),
    "website_is_mail_domain": ("warning", "Mail domain entered as website"),
    "year_established_implausible": ("warning", "Implausible founding year"),
    "possible_duplicate": ("warning", "Possible duplicate entry"),
    "website_shared": ("info", "Website shared with other institutions"),
    "website_social_or_free_host": ("info", "Website is a social or free page"),
    "no_contact": ("info", "No website, email or phone"),
    "district_missing": ("warning", "District missing"),
}


def domain(w):
    m = re.match(r"https?://(www\.)?([^/:?#]+)", w or "", re.I)
    return m.group(2).lower() if m else ""


def validate(s):
    iss = []
    add = lambda r, c, d="": iss.append((r.institution_id, c, d))
    dom = s.website.map(domain)
    shared = {d for d, n in Counter(dom[dom != ""]).items() if n >= 3}
    key = s.name.str.lower().str.replace(r"[^a-z]", "", regex=True) + "|" + s.state + "|" + s.district + "|" + s.level
    dup = set(key[key.duplicated(keep=False)])
    for r, d, k in zip(s.itertuples(), dom, key):
        if r.pincode and len(r.pincode) == 6:
            ok = PIN2.get(int(r.pincode[:2]))
            if ok is not None and r.state not in ok:
                add(r, "pincode_state_mismatch", r.pincode)
        if r.website and (not d or "." not in d or re.search(r"[^a-z0-9.-]", d)):
            add(r, "website_malformed", r.website)
        if d and FREE_MAIL.search(d):
            add(r, "website_is_mail_domain", d)
        if r.website and SOCIAL.search(r.website):
            add(r, "website_social_or_free_host", d)
        if d in shared:
            add(r, "website_shared", d)
        if r.year_established and not (1800 <= int(r.year_established) <= 2026):
            add(r, "year_established_implausible", r.year_established)
        if k in dup:
            add(r, "possible_duplicate")
        if "no_contact" in r.dq_flags:
            add(r, "no_contact")
        if not r.district:
            add(r, "district_missing")
    iss = pd.DataFrame(iss, columns=["institution_id", "check", "detail"])
    iss["severity"] = iss.check.map(lambda c: CHECKS[c][0])
    summ = iss.groupby(["check", "severity"]).size().reset_index(name="institutions").sort_values(["severity", "institutions"], ascending=[False, False])
    summ["description"] = summ.check.map(lambda c: CHECKS[c][1])
    flags = iss.groupby("institution_id").check.agg(lambda x: ", ".join(dict.fromkeys(x))).to_dict()
    return iss, summ, flags


if __name__ == "__main__":
    import os
    BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    s = pd.read_csv(os.path.join(BASE, "silver", "institutions_india.csv"), dtype=str, keep_default_na=False)
    iss, summ, flags = validate(s)
    iss.to_csv(os.path.join(BASE, "gold", "validation_issues.csv"), index=False)
    summ.to_csv(os.path.join(BASE, "gold", "validation_summary.csv"), index=False)
    print(summ.to_string(index=False))
