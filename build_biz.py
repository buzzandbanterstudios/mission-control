import datetime as d,collections as c,json,re
from zoneinfo import ZoneInfo
import sys,os
# usage: python3 build_biz.py ledger.json biz.js [YYYY-MM-DD]
# settings come from the ledger's "settings" object: tz, crm, monthGoal, products {code:name}, packages [[keyword,value]], affiliatePrograms
LP,OUT=sys.argv[1],sys.argv[2]
SET=json.load(open(LP)).get('settings',{})
tz=ZoneInfo(SET.get('tz','America/New_York'))
CRM=SET.get('crm','your CRM')
TODAY=d.date.fromisoformat(sys.argv[3]) if len(sys.argv)>3 else d.datetime.now(tz).date()
L=json.load(open(LP)); D=d.date.fromisoformat
seen=set();uniq=lambda rows:[r for r in rows if not (r['id'] in seen or seen.add(r['id']))]
pay=[(D(r['date']),r['amount'],r['client'],r['project']) for r in uniq(L['payments'])]
tc=[(D(r['date']),r['product'],r['kind'],r['amount'],r.get('note','')) for r in uniq(L.get('products',L.get('thrivecart',[])))]
aff=[(D(r['date']),r['source'],r['amount'],r.get('label','')) for r in uniq(L.get('affiliates',[]))]
leads=[(D(r['date']),r['name'],r['form']) for r in uniq(L['leads'])]
ev=[(D(r['date']),r['type'],r['name'],r['detail']) for r in uniq(L['events'])]
callAt={}  # appointment times read from CRM confirmations, keyed by row
for r in L['events']:
  if r['type'] in ('A','R') and r.get('when'): callAt[(D(r['date']),r['type'],r['name'])]=r['when']
Y=TODAY.year; ys=d.date(Y,1,1); ms=TODAY.replace(day=1); d90=TODAY-d.timedelta(days=90)
M=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
months=[]
for m in range(1,13):
  cl=sum(a for t,a,*_ in pay if t.year==Y and t.month==m)
  co=sum(a for t,_,_,a,_ in tc if t.year==Y and t.month==m)
  af=sum(a for t,_,a,_ in aff if t.year==Y and t.month==m)
  months.append(dict(m=M[m-1],client=round(cl,2),courses=round(co,2),affiliate=round(af,2),total=round(cl+co+af,2),partial=m==TODAY.month))
tot=lambda f:sum(x['total'] for x in months if f(x))
ytd=round(tot(lambda x:True),2); mtd=months[TODAY.month-1]['total']
full=[x for x in months[:TODAY.month-1]] or months[:1]
avg=round(sum(x['total'] for x in full)/len(full),2)
best=max(full,key=lambda x:x['total'])
split=dict(client=round(sum(x['client'] for x in months),2),courses=round(sum(x['courses'] for x in months),2),affiliate=round(sum(x['affiliate'] for x in months),2))
lastyear_dec=round(sum(a for t,a,*_ in pay if t.year==Y-1 and t.month==12),2)
def fun(since):
  return dict(leads=sum(1 for t,*_ in leads if t>=since),
    calls=sum(1 for t,k,*_ in ev if t>=since and k=='A'),
    proposals=sum(1 for t,k,*_ in ev if t>=since and k=='P'),
    contracts=sum(1 for t,k,*_ in ev if t>=since and k=='C'))
funnel=dict(ytd=fun(ys),d90=fun(d90),mtd=fun(ms))
forms=c.defaultdict(lambda:[0,0])
for t,n,f in leads:
  if t>=ys: forms[f][0]+=1
  if t>=d90: forms[f][1]+=1
forms=[dict(name=k,ytd=v[0],d90=v[1]) for k,v in sorted(forms.items(),key=lambda kv:-kv[1][0])]
# pipeline
byn=c.defaultdict(list)
for t,k,n,x in ev: byn[n].append((t,k,x))
open_props=[];calls_open=[]
for n,v in byn.items():
  ks={k for _,k,_ in v}
  if 'C' in ks or 'X' in ks: continue
  last=max(t for t,_,_ in v)
  if 'P' in ks:
    p=[x for t,k,x in v if k=='P'][0]
    open_props.append(dict(name=n,what=p,date=str(last),days=(TODAY-last).days))
  elif 'A' in ks and (TODAY-last).days<=90:
    calls_open.append(dict(name=n,date=str(last),days=(TODAY-last).days))
open_props.sort(key=lambda x:x['days']);calls_open.sort(key=lambda x:x['days'])
called={n for _,k,n,_ in ev if k in 'APCR'}
new_leads=[dict(name=n,form=f,date=str(t),days=(TODAY-t).days) for t,n,f in sorted(leads,reverse=True) if (TODAY-t).days<=30 and n not in called]
# payment plans (thirds pattern, est.)
plans=[]
pc=c.defaultdict(list)
for t,a,n,p in pay: pc[n].append((t,a))
for n,v in pc.items():
  v.sort(); recent=[x for x in v if (TODAY-x[0]).days<=75]
  thirds=[a for t,a in v if round(a*100)%100 in (33,34,66,67) and a>500]
  if not recent or not thirds: continue
  inst=max(set(round(a) for a in thirds),key=[round(a) for a in thirds].count)
  paid=sum(1 for a in thirds if abs(round(a)-inst)<=1)
  left=3-paid
  if left>0:
    last=max(t for t,a in v if abs(round(a)-inst)<=1)
    nxt=last+d.timedelta(days=30)
    amt=[a for t,a in v if abs(round(a)-inst)<=1][-1]
    plans.append(dict(name=n,installment=amt,paid=paid,left=left,owed=round(amt*left,2),next=str(nxt),late=nxt<TODAY))
plans.sort(key=lambda x:x['next'])
# other repeating payments (same amount about monthly) that might be plans or retainers; the owner confirms these on the dashboard
series=[]
_inplan={x['name'] for x in plans}
for n,v in pc.items():
  if n in _inplan: continue
  v=sorted(v)
  if (TODAY-v[-1][0]).days>45: continue
  amt=v[-1][1]; run=[v[-1]]
  if round(amt*100)%100 in (33,34,66,67): continue  # thirds plans are handled above
  for t,a in reversed(v[:-1]):
    if abs(a-amt)<=2 and 20<=(run[-1][0]-t).days<=45: run.append((t,a))
    elif abs(a-amt)<=2: continue
    else: break
  if len(run)>=2 and amt>=100:
    series.append(dict(name=n,installment=amt,paid=len(run),next=str(v[-1][0]+d.timedelta(days=30)),last=str(v[-1][0])))
series.sort(key=lambda x:x['next'])
owed=round(sum(p['owed'] for p in plans),2)
# courses
PNAME=SET.get('products',{})
codes=sorted({x[1] for x in tc})
courses=[]
for code in codes:
  xs=[x for x in tc if x[1]==code]
  courses.append(dict(code=code,name=PNAME.get(code,code),students=sum(1 for x in xs if x[2]=='new' and x[0].year==Y),revenue=round(sum(x[3] for x in xs if x[0].year==Y),2),
    oneTime=sum(1 for x in xs if x[2]=='new' and 'one-time' in x[4]),plans=sum(1 for x in xs if x[2]=='new' and 'plan' in x[4]),plansActive=0,last=str(max(x[0] for x in xs))))
affiliates=dict(ytd=round(sum(a for t,_,a,_ in aff if t.year==Y),2),items=[dict(source=s,amount=a,date=str(t),label=l) for t,s,a,l in sorted(aff,reverse=True)],
  programs=SET.get('affiliatePrograms',[]))
BIZ=dict(generatedAt=d.datetime.now(tz).isoformat(timespec='minutes'),asOf=str(TODAY),year=Y,
 revenue=dict(mtd=mtd,ytd=ytd,avg=avg,best=dict(m=best['m'],amt=best['total']),monthGoal=SET.get('monthGoal',10000),
   monthsOver=sum(1 for x in full if x['total']>=SET.get('monthGoal',10000)),monthsFull=len(full),split=split,months=months,lastYearDec=lastyear_dec),
 funnel=funnel,forms=forms,
 pipeline=dict(openProposals=open_props,callsNoProposal=calls_open,newLeads=new_leads,plans=plans,plansOwed=owed,series=series),
 courses=courses,affiliates=affiliates,
 notes=[f"Client revenue counts payments {CRM} emails you about. Cash, Venmo or anything marked paid by hand usually never sends an email, so it won't show here.",
        "Payment plans and open proposals are educated guesses from email patterns, not your CRM's own reports."])

# ---- pipeline cards (auto) ----
import re as _re
def _key(n): return _re.sub(r'[^a-z0-9]+','-',n.lower()).strip('-')[:60]
def _val(p):
  p=(p or '').lower()
  for k,v in [tuple(x) for x in SET.get('packages',[])]+[('website',5000),('brand',4000)]:
    if k in p: return v
  return None
people={}
for t,n,f in leads:
  people.setdefault(_key(n),dict(name=n,events=[]))['events'].append((t,'L',f))
for t,k,n,x in ev:
  if k=='X': continue
  people.setdefault(_key(n),dict(name=n,events=[]))['events'].append((t,k,x))
cards=[]
for key,pp in people.items():
  es=sorted(pp['events']); last=es[-1][0]; callWhen=None
  if (TODAY-last).days>120: continue
  ks={e[1] for e in es}
  form=next((e[2] for e in es if e[1]=='L'),None)
  prop=next((e[2] for e in reversed(es) if e[1]=='P'),None)
  if 'C' in ks:
    lastC=max(e[0] for e in es if e[1]=='C')
    if (TODAY-lastC).days>45: continue
    stage='signed'
  elif 'P' in ks: stage='proposal'
  elif ks & {'A','R','N'}:
    lc=max((e for e in es if e[1] in ('A','R','N')),key=lambda e:e[0])
    if lc[1]=='N': stage='passed'
    else:
      w=callAt.get((lc[0],lc[1],pp['name']))
      try: wd=d.datetime.fromisoformat(w).astimezone(tz).date() if w else None
      except ValueError: wd=None
      # scheduled until the call date passes; with no time on file, until 7 days after booking
      upcoming=(wd>=TODAY) if wd else (TODAY-lc[0]).days<=7
      stage='booked' if upcoming else 'call'
      callWhen=w if upcoming else None
  else: stage='lead'
  if stage in ('lead','call') and (TODAY-last).days>60: stage='quiet'
  paid=round(sum(a for t,a,n,p in pay if _key(n)==key),2)
  cards.append(dict(key=key,name=pp['name'],stage=stage,form=form,proposal=prop,value=_val(prop),paid=paid,callAt=callWhen,last=str(last),days=(TODAY-last).days,
    history=[dict(date=str(t),type=k,detail=x) for t,k,x in es]))
cards.sort(key=lambda c:c['last'],reverse=True)
BIZ['pipelineCards']=cards
BIZ['recentPayments']=[dict(date=str(t),amount=a,client=n,project=p) for t,a,n,p in sorted(pay,reverse=True)[:30]]
BIZ['paidByClient']={_key(n):0 for t,a,n,p in pay}
for t,a,n,p in pay: BIZ['paidByClient'][_key(n)]=round(BIZ['paidByClient'][_key(n)]+a,2)

BIZ['txns']=sorted([[str(t),round(a,2),'c',n+(' · '+p if p else ''),''] for t,a,n,p in pay]+[[str(x[0]),round(x[3],2),'k',PNAME.get(x[1],x[1])+(' (installment)' if x[2]=='inst' else ''),x[1]] for x in tc]+[[str(t),round(a,2),'a',s0+(', '+l if l else ''),s0] for t,s0,a,l in aff])
# CRM contract and invoice links, keyed like paidByClient
_links={}
for r in L.get('events',[]):
  if r.get('type')=='C' and r.get('link','').startswith('https://'):
    e=_links.setdefault(_key(r['name']),{'contract':None,'invoices':[]})
    if not e['contract'] or r['date']>e['contract']['date']: e['contract']={'date':r['date'],'url':r['link'],'detail':r.get('detail','')}
for r in L.get('payments',[]):
  if r.get('link','').startswith('https://'):
    e=_links.setdefault(_key(r['client']),{'contract':None,'invoices':[]})
    if not any(i['url']==r['link'] for i in e['invoices']): e['invoices'].append({'date':r['date'],'url':r['link'],'amount':r['amount']})
for e in _links.values(): e['invoices']=sorted(e['invoices'],key=lambda i:i['date'],reverse=True)[:4]
BIZ['docLinks']=_links
BIZ['evs']=sorted([[str(t),'L'] for t,n,f in leads]+[[str(t),k] for t,k,n,x in ev if k in ('A','P','C')])
open(OUT,'w').write('window.BIZ='+json.dumps(BIZ,indent=1)+';\n')
print('ok', OUT, BIZ['revenue']['ytd'])
