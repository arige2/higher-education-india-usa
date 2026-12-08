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
m=d['Head of the institution'].ne('')&~d['Head of the institution'].str.startswith(NA)
H='Head of the institution'
before=m.sum(); log=[]
STOPW=set('who which is was has have had took take became become served serves working works received receiving hoisting also dedicated sir madam as joined joins holds held completed appointed said with and his her the in at on of has been our principal director is'.split())
PART={'ji','bin','de','da','van','von','al','el'}
def clean(n):
    n=re.sub(r'https?://\S+','',n)
    n=re.split(r',\s*(PhD|Ph\.D|M\.|from)\b',n)[0]
    toks=n.split(); out=[]
    for t in toks:
        if t.lower().strip('.,') in STOPW: break
        if re.fullmatch(r'[a-z][a-z.]+',t) and t not in PART: t=t[0].upper()+t[1:]
        out.append(t)
    n=' '.join(out).strip(' ,;-')
    return n
JUNK=re.compile(r'(?i)\b(abc|xyz|maneging|managing|name|vacant|n/?a|tbd|coming soon)\b')
uni_types=re.compile(r'Universit|National Importance|Deemed|Open')
sh=d[m].groupby(H).agg(n=('root','size'),roots=('root','nunique'))
shared_bad=set(sh[(sh.n>3)&(sh.roots>1)].index)
for i in d[m].index:
    old=d.at[i,H]; new=clean(old); why=''
    if JUNK.search(new) or len(re.sub(r'(?i)\b(dr|prof|mr|mrs|ms|shri|sri|smt|kum)\.?','',new).strip(' .()'))<4: why='not a real name'
    elif d.at[i,'Head title']=='Vice-Chancellor' and not uni_types.search(d.at[i,'Institution type']): why="university's Vice-Chancellor, not this institution's head"
    elif old in shared_bad: why='same name listed for several unrelated institutions (likely a state or parent-body official)'
    elif ';' in new or len(new)>60: why='more than one person / unclear'
    if why:
        d.at[i,H]=NA+' - no verified head found ('+why+')'; d.at[i,'Head title']=''; d.at[i,'Head source']=''
        log.append((d.at[i,'aishe_code'],d.at[i,'Official institution name'],old,why))
    elif new!=old:
        d.at[i,H]=new; log.append((d.at[i,'aishe_code'],d.at[i,'Official institution name'],old,'cleaned to: '+new))
pd.DataFrame(log,columns=['aishe_code','name','old_head','action']).to_csv('gold/audit_heads_changed_v6.csv',index=False)
after=(d[H].ne('')&~d[H].str.startswith(NA)).sum()
print('heads before',before,'after',after,'changes',len(log))
print(pd.Series([l[3][:40] for l in log]).value_counts().head(8))
print([ (l[2],l[3]) for l in log if l[3].startswith('cleaned')][:15])
d.drop(columns=['root']).to_csv('silver/institutions_india_v6.csv',index=False)
