import pandas as pd, re
from urllib.parse import urlparse
d=pd.read_csv('silver/institutions_india_v5.csv',dtype=str).fillna('')
NA='Not Publicly Available'
has=lambda c: d[c].ne('')&~d[c].str.startswith(NA)
def dom(u):
    try: h=urlparse(u if '//' in u else '//'+u).hostname or ''
    except: return ''
    return re.sub(r'^www\d?\.','',h.lower())
def root(h):
    p=h.split('.')
    if len(p)>=3 and p[-2] in ('ac','edu','gov','nic','org','co','res','net') and p[-1]=='in': return '.'.join(p[-3:])
    return '.'.join(p[-2:])
WEBMAIL=r'(gmail|yahoo|rediffmail|hotmail|outlook|ymail|live|icloud|rocketmail|aol|zoho)\.'
d['wdom']=d['Official website'].map(dom)
rows=[]
for i,r in d[has('Contact Email')].iterrows():
    for e in r['Contact Email'].split(';'):
        e=e.strip().lower()
        if '@' not in e: rows.append((i,e,'malformed')); continue
        ed=e.split('@')[1]
        if re.search(WEBMAIL,ed): k='webmail'
        elif r.wdom and root(ed)==root(r.wdom): k='own_domain'
        elif re.search(r'(gov|nic)\.in$',ed): k='gov'
        elif not r.wdom: k='other_no_site'
        else: k='other_domain'
        rows.append((i,e,k))
em=pd.DataFrame(rows,columns=['i','email','kind'])
print(em.kind.value_counts())
# same email on many institutions
cnt=em.groupby('email').i.nunique().sort_values(ascending=False)
print('emails used by >3 institutions:',(cnt>3).sum(),'rows affected',em[em.email.isin(cnt[cnt>3].index)].i.nunique())
print(cnt.head(15))
print(em[em.kind=='other_domain'].merge(d[['Official institution name','Official website']],left_on='i',right_index=True).sample(15,random_state=1).to_string())

import difflib
TLD_OK=set('in com org net edu info co ac res gov nic online edu.in org.in net.in co.in ac.in res.in gov.in nic.in college school academy university institute global world education int'.split())
STOP=set('the of and for college institute institution university school education sciences science technology arts commerce degree women govt government mahavidyalaya vidyalaya shri sri smt dr research management engineering pharmacy nursing law medical studies center centre trust society memorial'.split())
def initials(name):
    w=[x for x in re.findall(r'[A-Za-z]+',name.lower()) if x not in ('of','and','the','for','&')]
    return ''.join(x[0] for x in w)
def related(label,name,site):
    label=re.sub(r'[^a-z0-9]','',label.lower())
    if len(label)<3: return False
    sl=re.sub(r'[^a-z0-9]','',(site.split('.')[0] if site else ''))
    if sl and (difflib.SequenceMatcher(None,label,sl).ratio()>=0.6 or label in sl or sl in label): return True
    ini=initials(name)
    if len(ini)>=3 and (ini[:4] in label or label[:4] in ini): return True
    for w in re.findall(r'[a-z]{4,}',name.lower()):
        if w not in STOP and w in label: return True
    return False
def valid(e):
    if not re.fullmatch(r'[a-z0-9._%+\-]+@[a-z0-9\-]+(\.[a-z0-9\-]+)+',e): return False
    loc,dm=e.split('@'); tld=dm.split('.')[-1]
    if loc.endswith('.') or loc.startswith('.') or '..' in e: return False
    return tld in TLD_OK or len(tld)==2
em=em.merge(d[['Official institution name','wdom']],left_on='i',right_index=True)
em['valid']=em.email.map(valid)
em['label']=em.email.str.split('@').str[1].str.split('.').str[0]
em['loc']=em.email.str.split('@').str[0]
em['rel']=[related(l if k!='webmail' else lo,n,w) for l,lo,k,n,w in zip(em.label,em['loc'],em.kind,em['Official institution name'],em.wdom)]
JUNK={'info@gmail.com','support@gmail.com','admin@gmail.com','contact@gmail.com','email@gmail.com','abc@gmail.com','xyz@gmail.com','test@gmail.com'}
em['shared']=em.email.map(cnt)>3
def verdict(r):
    if not r.valid or r.email in JUNK: return 'drop_invalid'
    if r.shared and not (r.kind=='own_domain' and related(r.label,r['Official institution name'],r.wdom)): return 'drop_shared_parent'
    if r.kind=='other_domain' and not r.rel: return 'drop_unrelated_domain'
    if r.kind=='webmail' and not r.rel: return 'review_webmail'
    return 'keep'
em['verdict']=em.apply(verdict,axis=1)
print(em.verdict.value_counts())
for v in ['drop_unrelated_domain','review_webmail','drop_shared_parent']:
    print('##',v); print(em[em.verdict==v][['email','Official institution name','wdom']].sample(12,random_state=2).to_string())
em.to_pickle('/tmp/em.pkl')
