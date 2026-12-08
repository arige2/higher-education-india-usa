import pandas as pd, re, sys
sys.argv=['x']; exec(open('pipeline/audit_v5.py').read().split("print(em.verdict.value_counts())")[0].replace('print(','(lambda *a,**k:None)('))
def rel2(r):
    return r.rel or related(r['loc'],r['Official institution name'],r.wdom)
def verdict2(r):
    if not r.valid or r.email in JUNK or re.search(r'yourwebsite|example|domain\.com|abc\.edu|xyz\.',r.email): return 'drop_invalid'
    if re.search(r'domainabuse|abuse@|hostmaster|webmaster@|noreply|no-reply',r.email): return 'drop_invalid'
    if r.shared and not rel2(r): return 'drop_shared_parent'
    if r.kind=='other_domain' and not rel2(r): return 'drop_unrelated_domain'
    return 'keep'
em['verdict']=em.apply(verdict2,axis=1)
print(em.verdict.value_counts())
em[em.verdict!='keep'][['i','email','verdict','Official institution name','wdom']].assign(aishe_code=lambda x:d.loc[x.i,'aishe_code'].values).to_csv('gold/audit_emails_removed_v6.csv',index=False)
keep=em[em.verdict=='keep'].groupby('i').email.apply(lambda s:'; '.join(dict.fromkeys(s)))
touched=set(em.i)
before=has('Contact Email').sum()
for i in touched:
    if i in keep.index: d.at[i,'Contact Email']=keep[i]
    else:
        d.at[i,'Contact Email']=NA+' - no verified official email found (listed address failed checks: invalid, unrelated or parent-organisation)'
        d.at[i,'Email source']=''
print('emails before',before,'after',has('Contact Email').sum())
d.drop(columns=['wdom']).to_csv('silver/institutions_india_v6.csv',index=False)
