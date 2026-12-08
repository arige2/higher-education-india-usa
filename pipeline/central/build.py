import pandas as pd, json, gzip, base64
NA='Not Publicly Available'
d=pd.read_csv('../Centralized_Institutions_India_USA.csv',dtype=str).fillna('')
import csv
v=pd.read_csv('/home/claude/india/silver/institutions_india_v7.csv',dtype=str).fillna('')
u=pd.read_csv('/home/claude/usa/usa_institutions_v3.csv',dtype=str).fillna('')
assert (d.Country.iloc[:len(v)]=='India').all() and len(d)==len(v)+len(u)
d['Code']=list(v.aishe_code)+['US-'+x for x in u.unitid]
c=pd.read_csv('/home/claude/india/bronze/aishe_colleges_india.psv',sep='|',dtype=str,quoting=csv.QUOTE_NONE).fillna('').drop_duplicates('aisheCode').set_index('aisheCode')
d['Uni']=d.Code.map(c.universityId).fillna('')
d.loc[~d.Uni.isin(set(d.Code)),'Uni']=''
st=(d.Country=='India')&(d.Level=='Standalone')
d.loc[st,'Affiliation']='Standalone institution, not affiliated to a university ('+d.loc[st,'Affiliation']+')'
d.loc[(d.Country=='India')&(d.Level=='University'),'Affiliation']=''
d=d.sort_values(['Country','Institution']).reset_index(drop=True)
def clean(s): return s.where(~s.str.startswith(NA),'')
for c in ['Phone','Email','Website','Head','Enrollment','Courses','Address','Affiliation']: d[c]=clean(d[c])
cols={}; dicts={}
for c in ['Country','State','City','Level','Type','Affiliation','Courses']:
    cat=pd.Categorical(d[c]); dicts[c]=list(cat.categories); cols[c]=cat.codes.tolist()
for c in ['Institution','Address','Phone','Email','Website','Head','Enrollment','Code','Uni']: cols[c]=d[c].tolist()
payload=json.dumps({'n':len(d),'dicts':dicts,'cols':cols},separators=(',',':'))
b=base64.b64encode(gzip.compress(payload.encode(),9)).decode()
html=open('template.html').read().replace('__PAYLOAD__',b)
open('India_USA_Higher_Education_Dashboard.html','w').write(html)
print(len(payload)//1024,'KB raw', len(b)//1024,'KB b64', len(html)//1024,'KB html')
