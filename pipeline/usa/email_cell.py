# 5. Pick official emails and save the final table
r = pd.read_csv(OUT_SITES, dtype=str, keep_default_na=False).drop_duplicates('site_key', keep='last').set_index('site_key')
ROLE = re.compile(r'^(info|admissions?|admit|contact|office|registrar|president|enroll|enrollment|inquir|hello|general|ask|webmaster|frontdesk|reception|student|studentservices|financialaid|finaid|records|help|questions|apply|director|campus)', re.I)
def pick(key, site):
    if key not in r.index: return '', ''
    row = r.loc[key]
    if not row.emails: return '', ''
    host = re.sub(r'^www\.', '', urlparse(row.final_url or site).netloc.lower())
    rootd = '.'.join(host.split('.')[-2:])
    good = [m for m in row.emails.split('; ') if m.lower().split('@')[-1].endswith(rootd) and ROLE.match(m)]
    good = list(dict.fromkeys(m.lower() for m in good))[:4]
    return ('; '.join(good), f'Official website ({row.final_url or site}), checked {row.checked_at}') if good else ('', '')
s['site_key'] = s.website.map(lambda u: site_key(u) if u else '')
pe = s.apply(lambda x: pick(x.site_key, x.website), axis=1, result_type='expand'); s['email'], s['email_src'] = pe[0], pe[1]
NA = 'Not Publicly Available'
out = pd.DataFrame({
  'unitid': s.UNITID, 'Country': 'United States', 'State': s.STABBR, 'City': s.CITY.str.strip(),
  'Official institution name': s.INSTNM.str.strip(), 'Affiliation': s.affiliation,
  'Complete address': s.address, 'Phone number': s.phone.replace('', NA),
  'Official email address': s.email.replace('', NA + ' - no role-based email on the official website'), 'Email source': s.email_src,
  'Official website': s.website.replace('', NA),
  'Head of the institution': s['head'].replace('', NA), 'Head source': f'IPEDS {hd_name} (chief administrator)',
  'Total student enrollment': s.enrollment.map(lambda v: f'{int(v):,}' if pd.notna(v) else NA),
  'Enrollment source': f'IPEDS {ef_name} (fall {ef_year} total headcount)',
  'Level of education': s.level, 'Institution type': s.type,
  'Courses and programs offered': s.programs.replace('', NA + ' - no awards reported'),
  'Courses source': f'IPEDS {c_name} (programs with awards conferred, top 15 by awards)', 'Number of programs': s.n_programs})
OUT_FINAL = f'{FOLDER}/usa_institutions.csv'
out.to_csv(OUT_FINAL, index=False)
for col in ['Phone number', 'Official email address', 'Official website', 'Head of the institution', 'Total student enrollment', 'Courses and programs offered']:
    print(f"{col}: {(~out[col].str.startswith(NA)).mean():.1%}")
from google.colab import files
files.download(OUT_FINAL)
