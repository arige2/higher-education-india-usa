import pandas as pd, re
from urllib.parse import urlparse
d=pd.read_csv('silver/institutions_india_v6.csv',dtype=str).fillna('')
NA='Not Publicly Available'
def root(u):
    try: h=(urlparse(u if '//' in u else '//'+u).hostname or '').lower()
    except: h=''
    p=re.sub(r'^www\d?\.','',h).split('.')
    if len(p)>=3 and p[-2] in ('ac','edu','gov','nic','org','co','res','net') and p[-1]=='in': return '.'.join(p[-3:])
    return '.'.join(p[-2:])
d['root']=d['Official website'].map(root)
m=d['Phone number'].ne('')&~d['Phone number'].str.startswith(NA)
p=d[m][['Phone number','root']].copy(); p['ph']=p['Phone number'].str.split(';'); p=p.explode('ph'); p['ph']=p.ph.str.strip()
g=p.groupby('ph').agg(n=('root','size'),roots=('root','nunique'))
def placeholder(ph):
    dg=re.sub(r'\D','',ph)[2:]
    return (len(dg)!=10 or bool(re.search(r'(\d)\1{5,}',dg)) or any(s in dg for s in ['123456','234567','345678','987654','876543','456789']))
bad=set(g[(g.n>3)&(g.roots>1)].index)|{ph for ph in g.index if placeholder(ph)}
rem=[];before=m.sum()
for i in d[m].index:
    keep=[x.strip() for x in d.at[i,'Phone number'].split(';') if x.strip() not in bad]
    dropped=[x.strip() for x in d.at[i,'Phone number'].split(';') if x.strip() in bad]
    if dropped: rem.append((d.at[i,'aishe_code'],d.at[i,'Official institution name'],'; '.join(dropped)))
    if keep: d.at[i,'Phone number']='; '.join(keep)
    elif dropped:
        d.at[i,'Phone number']=NA+' - listed number failed checks (placeholder or shared by unrelated institutions)'; d.at[i,'Phone source']=''
pd.DataFrame(rem,columns=['aishe_code','name','phones_removed']).to_csv('gold/audit_phones_removed_v6.csv',index=False)
after=(d['Phone number'].ne('')&~d['Phone number'].str.startswith(NA)).sum()
print('bad numbers',len(bad),'rows touched',len(rem),'phones before',before,'after',after)
d.drop(columns=['root']).to_csv('silver/institutions_india_v6.csv',index=False)
