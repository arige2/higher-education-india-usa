"""Merge the Colab website research (bronze/web_research) into the India dataset -> silver v4.

Rules (user's): no invented values; all emails in one Contact Email field (semicolon-separated);
anything not found after research = "Not Publicly Available" with the reason; student counts never 0.
"""
import re, pandas as pd, numpy as np
from pathlib import Path

B = Path(__file__).resolve().parents[1]
CHECKED = '2026-11-25'
s = pd.read_csv(B / 'silver/institutions_india_v3.csv', low_memory=False, dtype={'institution_id': str})
w = pd.read_csv(B / 'bronze/web_research/india_web_research_results_2026-11-26_with_retry.csv', dtype=str, keep_default_na=False)
w['n_share'] = pd.to_numeric(w.institutions_sharing_site, errors='coerce').fillna(1).astype(int)
w['host'] = w.final_url.str.extract(r'https?://(?:www\.)?([^/:]+)')[0].fillna('').str.lower()

# websites that are not the institution's own site (search engines, parked/expired domains, portals, aggregators)
NOT_OWN = re.compile(r'^(google\.com|expireddomains\.com|org\.com|aishe\.gov\.in|facebook\.com|m\.facebook\.com|'
                     r'.*wikipedia\.org|justdial\.com|shiksha\.com|collegedunia\.com|collegedekho\.com|careers360\.com|'
                     r'sedo\.com|.*godaddy\.com|hugedomains\.com|dan\.com|afternic\.com|bodis\.com|parkingcrew\.net|'
                     r'linkedin\.com|instagram\.com|youtube\.com|twitter\.com|x\.com|indiamart\.com)$')
w['own_site'] = (w.status == 'ok') & ~w.host.str.match(NOT_OWN)

ROLE = re.compile(r'^(info|contact|office|admin|admission|admissions|principal|registrar|vc|vcoffice|director|dean|enquir|inquir|'
                  r'help|support|pro|college|exam|coe|registry|academic|accounts|tpo|placement|naac|iqac|mail|hod|head|secretary|'
                  r'chairman|president|reception|desk|institute|school|campus|office)', re.I)
JUNK = re.compile(r'example|sample|xyz@|abc@|test@|aishe-helpdesk|support-aishe|@(info|example|domain|email|test|sentry)\.|@.*\.(png|jpg|js)$|'
                  r'webmaster|wordpress|w3\.org|schema\.org|@s\.h\.m|^we@|user@|name@|youremail|your\.?email', re.I)
WEBMAIL = ('gmail.com', 'yahoo.com', 'yahoo.co.in', 'rediffmail.com', 'hotmail.com', 'outlook.com', 'ymail.com')
INST_WORDS = re.compile(r'college|vidyalaya|mahavid|institut|school|univ|academy|polytech|nursing|pharm|edu|iti|hospital|'
                        r'principal|office|admission|trust|samiti|sanstha|society|campus|tech|law|bed|dmc|gdc|gc', re.I)
STOP = set('the of and for in at college institute university school education government govt degree women girls arts science '
           'commerce technology engineering management nursing pharmacy medical sciences research centre center memorial '
           'shri sri smt dr mahavidyalaya vidyalaya academy higher studies polytechnic training'.split())

def tokens(*texts):
    t = set()
    for x in texts:
        for wd in re.findall(r'[a-z]{4,}', str(x).lower()):
            if wd not in STOP: t.add(wd)
    return t

def keep_email(e, typ, name, host):
    if '@' not in e or JUNK.search(e): return False
    local, dom = e.split('@', 1)
    if re.search(r'\d{5,}', local): return False                     # looks personal / phone-number based
    toks = tokens(name, host.split('.')[0])
    rel = any(t in local or t in dom for t in toks) or bool(INST_WORDS.search(local))
    if typ.startswith('official domain'): return bool(ROLE.search(local)) or rel or local.isalpha() and len(local) <= 6
    if typ == 'government domain': return bool(ROLE.search(local)) or rel
    if dom in WEBMAIL: return rel or bool(ROLE.search(local))
    return (bool(ROLE.search(local)) and re.search(r'\.(ac|edu|gov|nic|res|org)\.in$|\.edu$', dom) is not None) or \
           any(t in dom for t in toks)

def clean_emails(row):
    if not row.own_site or not row.emails: return ''
    es = [m.group(0) for x in row.emails.lower().replace('%20', ' ').split(';') for m in [re.search(r'[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9-]+(?:\.[a-z0-9-]+)+', x)] if m]
    ts = [x.strip() for x in row.email_types.split(';')] + [''] * len(es)
    kept = [(e, t) for e, t in zip(es, ts) if keep_email(e, t, row['name'], row.host)]
    kept.sort(key=lambda x: (not x[1].startswith('official'), not ROLE.search(x[0].split('@')[0]), x[0]))
    return '; '.join(dict.fromkeys(e for e, _ in kept[:4]))

def norm_phone(p):
    for x in str(p).split(';'):
        d = re.sub(r'\D', '', x)
        if d.startswith('91') and len(d) == 12: d = d[2:]
        if d.startswith('0'): d = d[1:]
        if len(d) == 10 and len(set(d)) > 2 and not d.startswith(('1234', '0000', '9999999')):
            return '+91 ' + (d[:5] + ' ' + d[5:] if d[0] in '6789' else d[:-6] + ' ' + d[-6:])
    return ''

BAD_HEAD = re.compile(r'college|institut|univers|school|vidyalaya|mahavid|campus|department|\d|@|www|http|message|desk|'
                      r'welcome|about|read more|click|office', re.I)
def clean_head(row):
    if not row.own_site or not row.head_name: return '', ''
    n = re.sub(r'\s+', ' ', row.head_name).strip(' .,-')
    n = re.sub(r'(?<=[a-z])\.(?=[A-Z])', '. ', n)
    if BAD_HEAD.search(n) or len(n) < 6 or len(n.split()) > 7: return '', ''
    if any(t in n.lower() for t in tokens(row['name']) if len(t) > 5): return '', ''   # name of the institution, not a person
    t = row.head_title.strip()
    t = re.sub(r"(?i)hon'?ble\s+", '', t).replace('Vice Chancellor', 'Vice-Chancellor')
    return n, t

w['email_clean'] = w.apply(clean_emails, axis=1)
w['phone_clean'] = w.apply(lambda r: norm_phone(r.phones) if r.own_site else '', axis=1)
w[['head_clean', 'head_title_clean']] = w.apply(lambda r: pd.Series(clean_head(r)), axis=1)
w['courses_clean'] = np.where(w.own_site, w.degrees, '')

# a website shared by more than 3 institutions belongs to a parent body (university, trust, state portal):
# its email/head/courses are not copied onto each institution as if they were its own
shared = w.n_share > 3
w['shared_note'] = np.where(shared & (w.email_clean != ''),
                            'Only a shared website of ' + w.n_share.astype(str) + ' institutions was found; it lists: ' + w.email_clean, '')
for c in ['email_clean', 'head_clean', 'head_title_clean', 'courses_clean']:
    w.loc[shared & ~w.level.eq('University'), c] = ''
w.loc[shared & ~w.level.eq('University'), 'phone_clean'] = ''

w = w.set_index('institution_id')
s = s.set_index('institution_id')
j = s.join(w[['status', 'own_site', 'final_url', 'email_clean', 'phone_clean', 'head_clean', 'head_title_clean',
              'courses_clean', 'shared_note', 'pages_visited', 'n_share']], how='left')
j['site_status'] = np.select([j.website.isna() | (j.website.astype(str).str.strip() == ''), j.status.isna(),
                              j.own_site.fillna(False).astype(bool)],
                             ['No website listed', 'No website listed', 'Website reached'],
                             'Website not reachable (' + j.status.fillna('') + ')')
j.loc[(j.status == 'ok') & ~j.own_site.fillna(False).astype(bool), 'site_status'] = 'Listed website is not the institution\'s own (portal / parked domain)'
NA = 'Not Publicly Available'
def reason(r):
    if r.site_status.startswith('No website'): return NA + ' - no official website listed'
    if r.site_status.startswith('Website not'): return NA + ' - official website not reachable on ' + CHECKED
    if r.site_status.startswith('Listed'): return NA + ' - listed website is not the institution\'s own'
    return NA + ' - not published on the official website (checked ' + CHECKED + ')'

def src(r): return 'Official website ' + str(r.final_url) + ' (checked ' + CHECKED + ')'

out = pd.DataFrame(index=j.index)
out['aishe_code'] = j.aishe_code
out['Official institution name'] = j.name
out['Affiliation'] = np.where(j.affiliation.notna() & (j.affiliation.astype(str) != ''), j.affiliation, j.affiliation_type)
addr = j.address.fillna('').astype(str).str.strip(' ,')
loc = j.district.fillna('') + ', ' + j.state.fillna('')
out['Complete address'] = np.where(addr != '', addr + ', ' + loc + np.where(j.pincode.notna(), ' - ' + j.pincode.astype(str).str.replace(r'\.0$', '', regex=True), ''), loc + ' (street address ' + NA + ')')
# phone: AISHE/Wikidata value first, then website
ph = j.phone.fillna('').astype(str)
out['Phone number'] = np.where(ph != '', ph, j.phone_clean.fillna(''))
out['Phone source'] = np.where(ph != '', j.phone_source.fillna(''), np.where(j.phone_clean.fillna('') != '', j.apply(src, axis=1), ''))
em_old = j.email.fillna('').astype(str)
em = [('; '.join(dict.fromkeys([x for x in (a.split('; ') if a else []) + (b.split('; ') if b else []) if x]))) for a, b in zip(em_old, j.email_clean.fillna(''))]
out['Contact Email'] = em
out['Email source'] = np.where(j.email_clean.fillna('') != '', j.apply(src, axis=1), j.email_source.fillna(''))
out['Official website'] = j.website.fillna('')
out['Website status'] = j.site_status
# head: website (current) first, then earlier Wikidata/Wikipedia value
hd_web = j.head_clean.fillna('')
out['Head of the institution'] = np.where(hd_web != '', hd_web, j.head_of_institution.fillna(''))
out['Head title'] = np.where(hd_web != '', j.head_title_clean.fillna(''), j.head_title.fillna(''))
out['Head source'] = np.where(hd_web != '', j.apply(src, axis=1), j.head_source.fillna(''))
st = pd.to_numeric(j.total_enrolled_students, errors='coerce')
st = st.where(st > 0)
out['Total student enrollment'] = st.map(lambda x: f'{int(x):,}' if pd.notna(x) else '')
out['Enrollment source'] = np.where(st.notna(), j.students_source.fillna(''), '')
out['Level of education'] = j.level
out['Institution type'] = j.aishe_institution_type.fillna(j.category)
co_old = j.courses.fillna('').astype(str)
out['Courses and programs offered'] = np.where(co_old != '', co_old, j.courses_clean.fillna('').map(lambda x: x + ' (degrees named on official website)' if x else ''))
out['Courses source'] = np.where(co_old != '', j.courses_source.fillna(''), np.where(j.courses_clean.fillna('') != '', j.apply(src, axis=1), ''))
out['State'] = j.state; out['District'] = j.district
out['Shared-website note'] = j.shared_note.fillna('')

FIELDS = ['Phone number', 'Contact Email', 'Head of the institution', 'Courses and programs offered']
found = {c: (out[c].astype(str).str.strip() != '').sum() for c in out.columns}
reasons = j.apply(reason, axis=1)
for c in FIELDS:
    m = out[c].astype(str).str.strip() == ''
    out.loc[m, c] = reasons[m]
out.loc[out['Official website'] == '', 'Official website'] = NA + ' - none listed in AISHE'
m = out['Total student enrollment'] == ''
out.loc[m, 'Total student enrollment'] = NA + ' - not published (AISHE does not release institution-level counts)'
out.loc[out['Head of the institution'].str.startswith(NA), 'Head title'] = ''

out.reset_index().to_csv(B / 'silver/institutions_india_v4.csv', index=False)
n = len(out)
rows = []
for c, lab in [('Official institution name', 'Official institution name'), ('Affiliation', 'Affiliation'),
               ('Complete address', 'Complete address'), ('Phone number', 'Phone number'), ('Contact Email', 'Official email (Contact Email)'),
               ('Official website', 'Official website'), ('Head of the institution', 'Head of the institution'),
               ('Total student enrollment', 'Total student enrollment'), ('Level of education', 'Level of education'),
               ('Institution type', 'Institution type'), ('Courses and programs offered', 'Courses and programs offered')]:
    v = out[c].astype(str)
    real = (~v.str.startswith(NA) & (v.str.strip() != '')).sum()
    if c == 'Complete address': real = (~v.str.contains('street address ' + NA)).sum()
    rows.append({'field': lab, 'with_value': int(real), 'pct_with_value': round(100 * real / n, 1),
                 'marked_not_publicly_available': int(n - real), 'pct_resolved': 100.0})
comp = pd.DataFrame(rows)
comp.to_csv(B / 'gold/data_completeness_v4.csv', index=False)
print(n, 'institutions'); print(comp.to_string(index=False))
print(out['Website status'].str.replace(r' \(.*', '', regex=True).value_counts().to_string())
