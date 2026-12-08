import pandas as pd, re, difflib
d=pd.read_csv('silver/institutions_india_v4.csv',dtype=str)
n=pd.read_csv('bronze/nirf/nirf_enrollment_raw.psv',sep='|',header=None,dtype=str,
  names=['nirf_id','nirf_name','city','state','year','category','male','female','total','phd_ft','phd_pt'])
n['code']=n.nirf_id.str.split('-').str[2:].str.join('-')
SMAP={'Pondicherry':'Puducherry'}
n['state_n']=n.state.replace(SMAP)
def norm(s):
    s=s.lower().replace('`',"'")
    s=re.sub(r'\(.*?\)','',s); s=re.sub(r'[^a-z ]',' ',s)
    s=re.sub(r'\b(the|of|and|for|autonomous|deemed|to|be|university|college|institute|inst)\b',' ',s)
    return ' '.join(s.split())
codes=set(d.aishe_code)
d['_n']=d['Official institution name'].fillna('').map(norm)
rows=[]
for _,r in n.iterrows():
    if r.code in codes:
        rows.append((r.nirf_id,r.code,'aishe_code',1.0)); continue
    cand=d[d.State==r.state_n]
    nn=norm(r.nirf_name); best=(0,None)
    for code,cn,city in zip(cand.aishe_code,cand._n,cand['Complete address'].fillna('')):
        sc=difflib.SequenceMatcher(None,nn,cn).ratio()
        if r.city.lower() in city.lower(): sc+=0.05
        if sc>best[0]: best=(sc,code)
    rows.append((r.nirf_id,best[1],'name+state',round(best[0],3)))
m=pd.DataFrame(rows,columns=['nirf_id','aishe_code','match_method','score']).merge(n,on='nirf_id')
m=m.merge(d[['aishe_code','Official institution name','Institution type']],on='aishe_code',how='left')
m.to_csv('bronze/nirf/nirf_matches_review.csv',index=False)
f=m[m.match_method!='aishe_code'].sort_values('score')
print(f[['nirf_name','state','Official institution name','score']].to_string())
