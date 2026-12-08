# 2. Download IPEDS files and build the USA table (about 5 minutes)
import io, re, zipfile, requests, pandas as pd, numpy as np
BASEURL = 'https://nces.ed.gov/ipeds/datacenter/data/'
HDRS = {'User-Agent': 'Mozilla/5.0 (research; IPEDS complete data files)'}
def fetch(name, dict_=False):
    url = BASEURL + name + ('_Dict' if dict_ else '') + '.zip'
    r = requests.get(url, headers=HDRS, timeout=120)
    if r.status_code != 200: return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    if dict_:
        x = [n for n in z.namelist() if n.lower().endswith(('.xlsx', '.xls'))][0]
        f = pd.read_excel(z.open(x), sheet_name='Frequencies', dtype=str); f.columns = [c.lower() for c in f.columns]
        return {v: dict(zip(g.codevalue, g.valuelabel)) for v, g in f.groupby('varname')}
    csvs = [n for n in z.namelist() if n.lower().endswith('.csv')]
    pick = [n for n in csvs if '_rv' in n.lower()] or csvs          # use the revised file when NCES provides one
    raw = z.read(pick[0])
    try: txt = raw.decode('utf-8-sig')
    except UnicodeDecodeError: txt = raw.decode('latin-1')
    df = pd.read_csv(io.StringIO(txt), dtype=str, keep_default_na=False)
    df.columns = [re.sub(r'^[^A-Z0-9]+', '', c.strip().upper()) for c in df.columns]   # drop the hidden BOM before UNITID
    print('downloaded', name, len(df), 'rows'); return df
def first(names, dict_=False):
    for n in names:
        d = fetch(n, dict_)
        if d is not None: return n, d
    raise RuntimeError('none available: ' + ', '.join(names))
num = lambda s: pd.to_numeric(s.replace({'.': None, '': None}), errors='coerce')

hd_name, hd = first(['HD2024', 'HD2023'])
_, HDF = first([hd_name], dict_=True)
ef_name, ef = first(['DRVEF2024', 'DRVEF2023'])
c_name, cfile = first(['C2024_A', 'C2023_A'])
_, CF = first([c_name], dict_=True)

TERR = {'PR', 'GU', 'VI', 'AS', 'MP', 'FM', 'MH', 'PW'}
s = hd[(hd.POSTSEC == '1') & ~hd.STABBR.isin(TERR) & (hd.CYACTIVE != '3')].copy()
lab = lambda v: s[v].map(HDF.get(v, {})).fillna('')

# address / phone / website / head
s['address'] = (s.ADDR.str.strip() + ', ' + s.CITY.str.strip() + ', ' + s.STABBR + ' ' + s.ZIP.str[:5])
def phone(p):
    d = re.sub(r'\D', '', p or '')
    if len(d) >= 10: return f'({d[:3]}) {d[3:6]}-{d[6:10]}' + (f' ext. {d[10:]}' if len(d) > 10 else '')
    return ''
s['phone'] = s.GENTELE.map(phone)
def web(u):
    u = (u or '').strip().rstrip('/')
    if not u: return ''
    return u if u.lower().startswith('http') else 'https://' + u
s['website'] = s.WEBADDR.map(web)
s['head'] = np.where(s.CHFNM.str.strip() != '', s.CHFNM.str.strip() + ' (' + s.CHFTITLE.str.strip() + ')', '')

# enrollment (fall, all students)
e = ef.set_index('UNITID')
s['enrollment'] = s.UNITID.map(num(e['ENRTOT'])) if 'ENRTOT' in e else np.nan
ef_year = re.sub(r'\D', '', ef_name)

# programs from awards conferred
c = cfile.copy(); c['AWARDS'] = num(c.CTOTALT).fillna(0)
cm = c[(c.MAJORNUM == '1') & (c.CIPCODE != '99') & (c.AWARDS > 0)].copy()
cm['title'] = cm.CIPCODE.map(CF.get('CIPCODE', {})).fillna(cm.CIPCODE).str.strip()
top = cm.sort_values('AWARDS', ascending=False).drop_duplicates(['UNITID', 'CIPCODE'])
s['n_programs'] = s.UNITID.map(top.groupby('UNITID').CIPCODE.nunique()).fillna(0).astype(int)
s['programs'] = s.UNITID.map(top.groupby('UNITID').title.apply(lambda x: '; '.join(x.head(15)))).fillna('')
c_year = re.sub(r'\D', '', c_name)

# level and type
def level_group(r):
    if r.DEGGRANT != '1': return 'Standalone'
    return 'University' if r.HLOFFER in ('7', '8', '9') else 'College'
s['level'] = s.apply(level_group, axis=1) + ' - ' + lab('ICLEVEL') + ' (highest award: ' + lab('HLOFFER') + ')'
REL = re.compile(r'yeshiva|rabbinical|talmud|beth medrash|beis medrash|mesivta|seminary|theolog|bais|kollel|torah', re.I)
BEAUTY = re.compile(r'beauty|cosmetolog|hair|barber|esthetic|paul mitchell|aveda|nail|makeup|spa\b', re.I)
mainfam = top.assign(f=top.CIPCODE.str[:2]).groupby(['UNITID', 'f']).AWARDS.sum().reset_index().sort_values('AWARDS', ascending=False).drop_duplicates('UNITID').set_index('UNITID').f
s['mainfam'] = s.UNITID.map(mainfam).fillna('')
def kind(r):
    if r.SECTOR == '1': return 'Public university or college (4-year)'
    if r.SECTOR == '4': return 'Community college (public 2-year)'
    if r.SECTOR == '7': return 'Public trade or technical school'
    if REL.search(r.INSTNM) or r.mainfam in ('38', '39'): return 'Religious college or seminary'
    if r.SECTOR in ('2', '5', '8') and r.DEGGRANT == '1': return 'Private nonprofit college or university'
    if r.DEGGRANT == '1': return 'Private for-profit college'
    if BEAUTY.search(r.INSTNM) or r.mainfam == '12': return 'Beauty and cosmetology school'
    if r.mainfam == '51': return 'Health career school'
    return 'Trade and technical school'
s['type'] = s.apply(kind, axis=1) + ' | ' + lab('SECTOR')

# affiliation: university system, main campus (via federal aid ID), religious affiliation
s['op6'], s['opsfx'] = s.OPEID.str[:6], s.OPEID.str[6:8]
mains = hd[hd.OPEID.str[6:8] == '00'].copy()
mains['op6'] = mains.OPEID.str[:6]
allmain = mains.drop_duplicates('op6').set_index('op6')
try:
    ic_name, ic = first(['IC2024', 'IC2023']); _, ICF = first([ic_name], dict_=True)
    rel = s.UNITID.map(ic.set_index('UNITID').RELAFFIL.map(ICF.get('RELAFFIL', {}))).fillna('')
except Exception as ex:
    print('religious affiliation skipped:', ex); rel = pd.Series('', index=s.index)
def affil(r):
    parts = []
    sysn = (r.F1SYSNAM or '').strip()
    if sysn and sysn not in ('-2', '-1'): parts.append('Part of ' + sysn)
    if r.opsfx != '00' and r.op6 in allmain.index and allmain.loc[r.op6].UNITID != r.UNITID:
        m = allmain.loc[r.op6]; parts.append(f'Branch campus of {m.INSTNM.strip()} ({m.STABBR})')
    rl = rel.get(r.name, '')
    if rl and not rl.startswith(('Not applicable', '{')): parts.append('Religious affiliation: ' + rl)
    return '; '.join(parts) or 'Independent'
s['affiliation'] = s.apply(affil, axis=1)
print(len(s), 'institutions in 50 states + DC')
