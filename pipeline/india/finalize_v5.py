import pandas as pd
d=pd.read_csv('silver/institutions_india_v6.csv',dtype=str).fillna('')
NA='Not Publicly Available'
d['Enrollment note']=d['Enrollment note'].replace('', 'Not Applicable')
for c in ['Male students (NIRF)','Female students (NIRF)']:
    d[c]=d[c].replace('', NA+' - institution not in NIRF data files')
d.to_csv('silver/institutions_india_v6.csv',index=False)
d.drop(columns=['institution_id']).to_csv('out/India_Institutions_v6_complete.csv',index=False)
n=len(d); rows=[]
for c in ['Official institution name','Affiliation','Complete address','Phone number','Contact Email','Official website','Head of the institution','Total student enrollment','Male students (NIRF)','Level of education','Institution type','Courses and programs offered']:
    v=d[c].astype(str); real=(~v.str.startswith(NA)&(v.str.strip()!='')).sum()
    if c=='Complete address': real=(~v.str.contains('street address '+NA)).sum()
    rows.append({'field':c.replace(' (NIRF)',' / female split'),'with_value':int(real),'pct_with_value':round(100*real/n,1),'marked_not_publicly_available':int(n-real)})
c=pd.DataFrame(rows); c.to_csv('gold/data_completeness_v6.csv',index=False); print(c.to_string(index=False))
u=d[d['Institution type'].str.contains('Universit|Institute of National',na=False)]
print('universities-ish',len(u), (u['Total student enrollment'].str.match(r'^[\d,]+$')).sum())
src=d['Enrollment source']
print('NIRF',src.str.startswith('Reported by the institution to NIRF').sum(),'Wikipedia',src.str.startswith('Wikipedia').sum(),'ESTIMATE',src.str.startswith('ESTIMATE').sum())
print('partial notes',d['Enrollment note'].str.startswith('Partial').sum())
