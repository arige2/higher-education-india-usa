import csv,pandas as pd
raw=open('enrich/raw.txt').read().strip()
fix={'A & N Islands':'Andaman and Nicobar Islands','D & N Haveli and Daman & Diu':'Dadra & Nagar Haveli and Daman & Diu'}
n=lambda x:int(x.replace(',',''))
rows=[];tt=0
for l in raw.split('\n'):
    s,m,f,t,g=l.split('|'); gm,gf,gt=g.split(); m,f,t=n(m),n(f),n(t)
    assert abs(m+f-t)<=2,(s,m,f,t); tt+=t
    rows.append([fix.get(s,s),m,f,t,gm,gf,gt])
print('total',tt,tt==45001123)
with open('enrich/aishe_2023_24_state_students.csv','w',newline='') as fh:
    w=csv.writer(fh); w.writerow(['state','students_male','students_female','students_total','ger_male','ger_female','ger_total','source'])
    for r in rows: w.writerow(r+['AISHE 2023-24 Final Report, Ministry of Education (July 2026): Table 9a enrolment, Table 19 GER'])
s=pd.read_csv('silver/institutions_india.csv',dtype=str,keep_default_na=False,usecols=['state'])
print('unmatched silver states:',set(s.state)-set(r[0] for r in rows))
