import pandas as pd, re
m=pd.read_csv('bronze/nirf/nirf_matches_review.csv',dtype=str)
m['score']=m.score.astype(float)
OVR={'IR-C-I-1385':'C-41431','IR-C-I-1373':'C-29440','IR-O-N-10':'U-0319','IR-O-I-1357':'U-0462',
     'IR-N-N-73':'C-30603','IR-M-I-1048':'S-198','IR-D-I-1409':'C-6430','IR-N-N-238':'C-63267','IR-P-I-1276':'C-41628'}
ACCEPT_LOW={'Maharshi Dayanand University','Indian Institute of Management Calcutta','Indian Institute of Management','Institute of Management Technology'}
REJECT={'IR-P-I-1276','IR-N-N-238','IR-M-C-56616','IR-D-I-1409','IR-C-I-1322','IR-D-N-17','IR-M-S-92','IR-M-S-220','IR-L-N-18','IR-P-I-1243','IR-N-C-29701','IR-P-I-1289','IR-P-I-1450','IR-N-N-352','IR-M-I-1048','IR-O-I-1357','IR-N-N-73','IR-O-N-10','IR-C-I-1385','IR-C-I-1373'}
keep=[]
for _,r in m.iterrows():
    if r.nirf_id in OVR: r=r.copy(); r['aishe_code']=OVR[r.nirf_id]; r['match_method']='name+state (manually verified)'; keep.append(r); continue
    if r.match_method=='aishe_code': keep.append(r); continue
    if r.nirf_id in REJECT: continue
    if r.score>=0.89 or (r.nirf_name in ACCEPT_LOW and r.score>=0.85): keep.append(r)
k=pd.DataFrame(keep)
d=pd.read_csv('silver/institutions_india_v4.csv',dtype=str)
k=k.drop(columns=['Official institution name','Institution type'],errors='ignore').merge(d[['aishe_code','Official institution name','Institution type']],on='aishe_code',how='left')
DISC={'Engineering':r'engineer|technolog|technical|polytechnic|iit|nit\b','Management':r'manage|business|\bimi\b|mica|xlri|rural|bank','Pharmacy':r'pharm','Medical':r'medic|health|cancer|aiims|pgimer|liver','Dental':r'dent','Law':r'\blaw\b|legal|juridical','Architecture':r'architect|planning','Agriculture':r'agri|food|veterin|horticult'}
INST_CATS={'Overall','University','College','STATEPUBLICUNIVERSITY','OPENUNIVERSITY','SKILLUNIVERSITY','Research'}
def scope(r):
    if r.category in INST_CATS: return 'whole'
    if re.search(DISC.get(r.category,'$^'),str(r['Official institution name']),re.I) and not r.code.startswith('U-'): return 'whole'
    return 'whole_cat' if re.search(DISC.get(r.category,'$^'),str(r['Official institution name']),re.I) else 'dept'
k['scope']=k.apply(scope,axis=1)
pri={'Overall':0,'University':1,'College':1,'STATEPUBLICUNIVERSITY':1,'OPENUNIVERSITY':1,'SKILLUNIVERSITY':1,'Research':2}
k['p']=k.category.map(pri).fillna(5)+(k.scope=='dept')*10-(k.year.astype(int)-2023)*0.1
k=k.sort_values('p').drop_duplicates('aishe_code')
for c in ['male','female','total','phd_ft','phd_pt']: k[c]=pd.to_numeric(k[c],errors='coerce')
k['phd']=k.phd_ft.fillna(0)+k.phd_pt.fillna(0)
k['grand']=(k.total+k.phd).astype(int)
k['acad']=k.year.astype(int).map(lambda y:f'{y-2}-{str(y-1)[2:]}')
k['url']='https://www.nirfindia.org/nirfpdfcdn/'+k.year+'/pdf/'+k.category+'/'+k.nirf_id+'.pdf'
k.to_csv('bronze/nirf/nirf_enrollment_matched.csv',index=False)
print(k.scope.value_counts(), k.match_method.value_counts())
# apply
d=d.set_index('aishe_code')
for c in ['Male students (NIRF)','Female students (NIRF)','Enrollment note']:
    if c not in d.columns: d[c]=''
before=d['Total student enrollment'].str.match(r'^[\d,]+$',na=False).sum()
upd=0;notes=0
for _,r in k.iterrows():
    if r.aishe_code not in d.index: continue
    phd=f' + {int(r.phd):,} PhD' if r.phd>0 else ''
    if r.scope in ('whole','whole_cat'):
        d.at[r.aishe_code,'Total student enrollment']=f'{r.grand:,}'
        d.at[r.aishe_code,'Enrollment source']=(f'Reported by the institution to NIRF {r.year} (academic year {r.acad}): '
            f'{int(r.total):,} degree students{phd}'+(f' (counted under NIRF {r.category} category; programmes outside it, if any, are not included)' if r.scope=='whole_cat' else '')+f'; data file {r.url}')
        d.at[r.aishe_code,'Male students (NIRF)']=f'{int(r.male):,}'
        d.at[r.aishe_code,'Female students (NIRF)']=f'{int(r.female):,}'
        d.at[r.aishe_code,'Enrollment note']='Male/female split covers degree programmes only (PhD split not reported)' if r.phd>0 else ''
        upd+=1
    else:
        d.at[r.aishe_code,'Enrollment note']=(f'Partial count only: {r.grand:,} students in its {r.category} programmes (NIRF {r.year}, {r.url}); whole-institution total not published')
        notes+=1
after=d['Total student enrollment'].str.match(r'^[\d,]+$',na=False).sum()
print('updated whole',upd,'partial notes',notes,'numeric before',before,'after',after)
d.reset_index().to_csv('silver/institutions_india_v5.csv',index=False)
