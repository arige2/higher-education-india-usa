import sys, time, json, csv, gzip, io, re
from collections import Counter
import pathlib; SERVER_DIR = str(pathlib.Path(__file__).resolve().parents[1]); sys.path.insert(0, SERVER_DIR)
import server as S
# ---------- independent ground truth from raw CSV ----------
R=list(csv.DictReader(io.TextIOWrapper(gzip.open(SERVER_DIR+'/data/Centralized_Institutions_India_USA.csv.gz'),encoding='utf-8-sig')))
low=lambda s:(s or '').lower()
cnt=lambda **f: sum(all(r[k]==v for k,v in f.items()) for r in R)
def aff(name): return sum(r['Level']!='University' and r['Affiliation']==name for r in R)
def course(c, **f): return sum(bool(all(r[k]==v for k,v in f.items()) and c.lower() in low(r['Courses']) and not low(r['Courses']).startswith('not publicly') and r['Courses'].strip()) for r in R)
def enr(r):
    v=r['Enrollment'].replace(',','').strip(); return int(v) if v.isdigit() else None
usa_total=sum(enr(r) or 0 for r in R if r['Country']=='USA')
iit=sum(low(r['Institution']).startswith('indian institute of technology') and r['Level']=='University' for r in R)
iim=sum(low(r['Institution']).startswith('indian institute of management') for r in R)
nitc=sum(bool(re.search(r'\bnational institute of technology\b', re.sub(r'[^a-z0-9 ]+',' ',low(r['Institution'])))) for r in R)
def head_pct(country):
    rows=[r for r in R if r['Country']==country]
    return round(100*sum(bool(r['Head'].strip()) and not low(r['Head']).startswith('not publicly') for r in rows)/len(rows),1)
names=lambda res,k="results":[r["Institution"] for r in res.get(k,[])]
T=[]
def case(group,label,fn,check):
    t=time.time()
    try: res=fn(); ok=bool(check(res))
    except Exception as e: res={"exception":repr(e)}; ok=False
    T.append((group,ok,label,round(time.time()-t,2),res))
N="normal"; X="tricky"
gi=lambda n,**k: S.get_institution(n,**k)
bm=lambda r: r["best_match"]["Institution"]
# ================= 50 NORMAL =================
case(N,"total institutions",S.dataset_overview,lambda r:r["total_institutions"]==len(R))
case(N,"India count",S.dataset_overview,lambda r:r["by_country"]["India"]==cnt(Country="India"))
case(N,"USA count",S.dataset_overview,lambda r:r["by_country"]["USA"]==cnt(Country="USA"))
for c in ["India","USA"]:
    for l in ["University","College","Standalone"]:
        case(N,f"{c} {l} count",lambda c=c,l=l:S.count_institutions("Level",country=c),lambda r,c=c,l=l:r["counts"].get(l)==cnt(Country=c,Level=l))
for st in ["Karnataka","Tamil Nadu"]:
    case(N,f"count {st}",lambda st=st:S.count_institutions("Level",state=st),lambda r,st=st:r["total"]==cnt(State=st))
for st in ["NY","NJ"]:
    case(N,f"count {st}",lambda st=st:S.count_institutions("Level",state=st),lambda r,st=st:r["total"]==cnt(State=st))
case(N,"top India state",lambda:S.count_institutions("State",country="India",top=1),lambda r:list(r["counts"])[0]==Counter(x['State'] for x in R if x['Country']=='India').most_common(1)[0][0])
case(N,"top USA state CA",lambda:S.count_institutions("State",country="USA",top=1),lambda r:list(r["counts"])==["CA"])
for n,exp in [("Stevens Institute of Technology","Stevens Institute of Technology"),("Indian Institute of Science","Indian Institute of Science"),
              ("Indian Institute of Technology, Bombay","Indian Institute of Technology, Bombay"),("Rutgers University-New Brunswick","Rutgers University-New Brunswick"),
              ("Westcliff University","Westcliff University"),("Malla Reddy University","Malla Reddy University"),
              ("The University of Texas at Austin","The University of Texas at Austin"),("Texas A&M University-College Station","Texas A&M University-College Station"),
              ("Bangalore University","Bangalore University"),("Massachusetts Institute of Technology","Massachusetts Institute of Technology")]:
    case(N,f"get {n}",lambda n=n:gi(n),lambda r,exp=exp:r.get("found") and bm(r)==exp)
case(N,"Stevens head",lambda:gi("Stevens Institute of Technology"),lambda r:"Farvardin" in r["best_match"]["Head"])
case(N,"search rutgers NJ",lambda:S.search_institutions("rutgers",state="NJ"),lambda r:r["total_matches"]==3)
case(N,"sri sathya sai Bengaluru",lambda:S.search_institutions("sri sathya sai",city="Bengaluru"),lambda r:r["total_matches"]==3)
case(N,"IIT universities",lambda:S.search_institutions("IIT",level="University",limit=50),lambda r:r["total_matches"]==iit)
case(N,"IIM search",lambda:S.search_institutions("IIM",limit=100),lambda r:r["total_matches"]==iim)
case(N,"NIT search",lambda:S.search_institutions("NIT",limit=100),lambda r:r["total_matches"]==nitc)
case(N,"Bangalore Univ affiliates",lambda:S.affiliated_colleges("Bangalore University"),lambda r:r["total_colleges"]==aff("Bangalore University"))
case(N,"VTU affiliates",lambda:S.affiliated_colleges("Visvesvaraya Technological University"),lambda r:r["total_colleges"]==aff("Visvesvaraya Technological University, Belagavi"))
case(N,"Anna Univ affiliates",lambda:S.affiliated_colleges("Anna University"),lambda r:r["university_names_matched"].get("Anna University, Chennai")==aff("Anna University, Chennai"))
case(N,"Univ of Mumbai affiliates",lambda:S.affiliated_colleges("University of Mumbai"),lambda r:r["university_names_matched"].get("University of Mumbai")==aff("University of Mumbai"))
case(N,"compare KA TN",lambda:S.compare_states(["Karnataka","Tamil Nadu"]),lambda r:r["Karnataka"]["total"]==cnt(State="Karnataka") and r["Tamil Nadu"]["total"]==cnt(State="Tamil Nadu"))
case(N,"compare NJ NY",lambda:S.compare_states(["NJ","NY"]),lambda r:r["NJ"]["total"]==111 and r["NY"]["total"]==247)
case(N,"nursing Karnataka",lambda:S.find_by_course("Nursing",state="Karnataka"),lambda r:r["total_matches"]==course("nursing",State="Karnataka"))
case(N,"MBA India",lambda:S.find_by_course("MBA",country="India"),lambda r:r["total_matches"]==course("mba",Country="India"))
case(N,"Computer Science NJ",lambda:S.find_by_course("Computer Science",state="NJ"),lambda r:r["total_matches"]==course("computer science",State="NJ"))
case(N,"Data Analytics USA",lambda:S.find_by_course("Data Analytics",country="USA"),lambda r:r["total_matches"]==course("data analytics",Country="USA"))
case(N,"largest TX",lambda:S.largest_by_enrollment(state="TX",top=1),lambda r:r["ranking"][0]["Institution"]=="Texas A&M University-College Station")
case(N,"largest NJ",lambda:S.largest_by_enrollment(state="NJ",top=1),lambda r:r["ranking"][0]["Institution"]=="Rutgers University-New Brunswick")
case(N,"largest USA = WGU",lambda:S.largest_by_enrollment(country="USA",top=1),lambda r:r["ranking"][0]["Institution"]=="Western Governors University")
case(N,"USA students total",lambda:S.largest_by_enrollment(country="USA",top=1),lambda r:r["total_students_in_these"]==usa_total)
case(N,"largest India = IGNOU",lambda:S.largest_by_enrollment(country="India",top=1),lambda r:"Indira Gandhi National Open" in r["ranking"][0]["Institution"])
case(N,"NJ students",lambda:S.largest_by_enrollment(state="NJ",top=1),lambda r:r["total_students_in_these"]==sum(enr(x) or 0 for x in R if x['State']=='NJ'))
case(N,"completeness India head",lambda:S.field_completeness(country="India"),lambda r:r["percent_filled"]["Head"]==head_pct("India"))
case(N,"universities in KA list",lambda:S.search_institutions("",state="Karnataka",level="University",limit=100),lambda r:r["total_matches"]==cnt(State="Karnataka",Level="University"))
case(N,"count by Type India top",lambda:S.count_institutions("Type",country="India",top=3),lambda r:list(r["counts"])[0]==Counter(x['Type'] for x in R if x['Country']=='India').most_common(1)[0][0])
assert sum(1 for g,*_ in T if g==N)==50, sum(1 for g,*_ in T if g==N)
# ================= 25 TRICKY =================
case(X,"typo 'stevns institue of tech'",lambda:gi("stevns institue of tech"),lambda r:r.get("found") and bm(r)=="Stevens Institute of Technology")
case(X,"typo 'westclif univercity'",lambda:gi("westclif univercity"),lambda r:r.get("found") and bm(r)=="Westcliff University")
case(X,"dotted 'I.I.T.' Bombay",lambda:S.search_institutions("I.I.T. Bombay"),lambda r:"Indian Institute of Technology, Bombay" in names(r))
case(X,"'IIT Bombay' acronym+word",lambda:S.search_institutions("IIT Bombay"),lambda r:names(r)[:1]==["Indian Institute of Technology, Bombay"])
case(X,"city alias Bombay",lambda:S.search_institutions("",city="Bombay",limit=3),lambda r:r["total_matches"]==sum('mumbai' in low(x['City']) for x in R))
case(X,"state 'new jersey ' padded/lower",lambda:S.count_institutions("Level",state="  new jersey "),lambda r:r["total"]==111)
case(X,"country 'U.S.A.'",lambda:S.count_institutions("Level",country="U.S.A."),lambda r:r["total"]==3742)
case(X,"NJ must not match Punjab",lambda:S.count_institutions("Country",state="NJ"),lambda r:r["counts"]=={"USA":111})
case(X,"Stevens in India -> none",lambda:S.search_institutions("Stevens",country="India"),lambda r:r["total_matches"]==0)
case(X,"Hoboken + India -> none",lambda:S.search_institutions("",city="Hoboken",country="India"),lambda r:r["total_matches"]==0)
case(X,"SQL injection",lambda:S.search_institutions("'; DROP TABLE x; --"),lambda r:r["total_matches"]==0)
case(X,"emoji query",lambda:S.search_institutions("🎓🎓"),lambda r:"error" in r or r["total_matches"]==0)
case(X,"5000-char query",lambda:S.search_institutions("a"*5000),lambda r:"error" in r or r["total_matches"]==0)
case(X,"top=-5",lambda:S.largest_by_enrollment(top=-5),lambda r:"error" in r)
case(X,"limit=0",lambda:S.search_institutions("iit",limit=0),lambda r:"error" in r)
case(X,"limit='ten'",lambda:S.search_institutions("iit",limit="ten"),lambda r:"error" in r)
case(X,"limit=1000",lambda:S.search_institutions("",limit=1000),lambda r:"error" in r)
case(X,"empty course",lambda:S.find_by_course(""),lambda r:"error" in r)
case(X,"bad group_by",lambda:S.count_institutions("Planet"),lambda r:"error" in r)
case(X,"compare empty list",lambda:S.compare_states([]),lambda r:"error" in r)
case(X,"compare fake state",lambda:S.compare_states(["NJ","Narnia"]),lambda r:isinstance(r["Narnia"],str))
case(X,"nonexistent university",lambda:S.affiliated_colleges("Hogwarts University"),lambda r:r["total_colleges"]==0)
case(X,"'New York' as city not state",lambda:S.search_institutions("",city="New York",limit=3),lambda r:r["total_matches"]==sum('new york' in low(x['City']) for x in R))
case(X,"course 'B.Ed' punctuation",lambda:S.find_by_course("B.Ed",country="India"),lambda r:r["total_matches"]>0)
case(X,"gibberish name",lambda:gi("zzqxv plmokn"),lambda r:r.get("found") is False)
assert sum(1 for g,*_ in T if g==X)==25
for g in [N,X]:
    sub=[t for t in T if t[0]==g]; p=sum(t[1] for t in sub)
    print(f"== {g}: {p}/{len(sub)}")
    for _,o,l,s,r in sub:
        if not o or s>1: print(("PASS" if o else "FAIL"),f"{s}s",l,"" if o else json.dumps(r,ensure_ascii=False)[:260])
p=sum(t[1] for t in T); print(f"\nTOTAL {p}/{len(T)} = {100*p/len(T):.1f}%  slowest {max(t[3] for t in T)}s")

sys.exit(0 if all(t[1] for t in T) else 1)
