# Two-phone sync tests against a simulated Supabase. Run python3 -m http.server 8124 in the repo root, then python3 tests/sync_test.py
import json,glob,time
from urllib.parse import urlparse,parse_qs
from playwright.sync_api import sync_playwright
U='http://localhost:8124/'; DB={}; st={'race':None,'down':False,'log':[]}
H={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'}
def shuffle(o): # jsonb gives keys back in its own order
  if isinstance(o,dict): return {k:shuffle(o[k]) for k in sorted(o,key=lambda k:(len(k),k))}
  return [shuffle(x) for x in o] if isinstance(o,list) else o
def h(rt):
  q=rt.request; u=urlparse(q.url); qs={k:v[0] for k,v in parse_qs(u.query).items()}
  if st['down']: return rt.abort()
  if q.method=='OPTIONS': return rt.fulfill(status=200,headers=H)
  j=lambda o,c=200: rt.fulfill(status=c,headers=H,content_type='application/json',body=json.dumps(o))
  who=(q.headers.get('authorization','').replace('Bearer ',''))
  if u.path.endswith('/settings'): return j({'external':{'google':True}})
  if u.path.endswith('/authorize'): return rt.fulfill(status=200,content_type='text/html',body='<script>location.replace(%s)</script>'%json.dumps(qs['redirect_to']+'?code=abc'))
  if '/auth/v1/token' in u.path:
    b=json.loads(q.post_data); w=st.get('user','alex')
    return j({'access_token':w,'refresh_token':'r','expires_in':3600,'user':{'id':w,'email':w+'@example.com','user_metadata':{'given_name':w.title()}}})
  if u.path.endswith('/training'):
    st['log'].append(q.method)
    if q.method=='GET':
      r=DB.get(who); return j([shuffle({k:r[k] for k in qs['select'].split(',')})] if r else [])
    b=json.loads(q.post_data)
    if q.method=='POST':
      if who in DB: return j({'message':'duplicate'},409)
      DB[who]=b; return rt.fulfill(status=201,headers=H,body='')
    if st['race']: f=st['race']; st['race']=None; f(DB[who])
    if DB[who]['rev']!=int(qs['rev'][3:]): return j([])
    DB[who]=b; return j([{'rev':b['rev']}])
  if u.path.endswith('/meals'):
    if q.method=='POST': m={**json.loads(q.post_data),'id':'m%d'%(len(st['log'])+1000)}; st['log'].append('meal'); MEALS.append(m); return j([m],201)
    if q.method=='DELETE': MEALS[:]=[m for m in MEALS if m['id']!=qs['id'][3:]]; return j([])
    return j([{'carbs_g':None,'fat_g':None,**m} for m in MEALS])
  return j([])
MEALS=[]; fails=[]
def ok(n,c,x=''):
  print('PASS' if c else 'FAIL',n,x if not c else ''); (c or fails.append(n))
LOG='''(d,w)=>{S.sessions=S.sessions.filter(x=>x.date!==d);S.sessions.push({id:uid(),date:d,type:"lift",label:"T",savedAt:d,items:[{ex:"squats",name:"Squats",sets:3,reps:5,setReps:[5,5,5],targets:[5,5,5],min:3,max:5,tag:"solid",weight:w,done:true}]});saveState()}'''
with sync_playwright() as p:
  try: b=p.chromium.launch()
  except Exception: b=p.chromium.launch(executable_path=(glob.glob('/opt/**/chrome',recursive=True)+glob.glob('/root/.cache/ms-playwright/**/chrome',recursive=True))[0])
  def phone(w=390):
    c=b.new_context(viewport={'width':w,'height':844},device_scale_factor=2,service_workers='block'); c.route('https://*.supabase.co/**',h); g=c.new_page(); g.on('pageerror',lambda e:(print('ERR',e),fails.append('jserror'))); g.goto(U); g.wait_for_timeout(300); return g
  W=lambda g,t=400:g.wait_for_timeout(t)
  sync=lambda g:(g.evaluate("syncTraining(true)"),W(g))
  log=lambda g,d,w:g.evaluate(f"([d,w])=>({LOG})(d,w)",[d,w])
  days=lambda g:g.evaluate("S.sessions.map(x=>x.date).sort()")
  def google(g): g.click('#cl-google'); W(g,1200)
  # 1 new account, first phone
  A=phone(); google(A); ok('welcome after sign-in','Start with my plan' in A.inner_text('#app'),A.inner_text('#app'))
  A.click('text=Start with my plan'); W(A,800); ok('first upload',DB['alex']['rev']==1 and len(DB['alex']['doc']['programs'])==1)
  log(A,'2026-12-14',60); W(A,2200); ok('log uploads by itself','2026-12-14' in DB['alex']['doc']['sessions'] and DB['alex']['rev']==2,DB['alex']['rev'])
  n=len(st['log']); A.evaluate("saveState();saveState()"); W(A,2000); ok('no traffic when nothing changed',len(st['log'])==n)
  A.goto(U+'#/me'); W(A); ok('draft/meals/sign-in not uploaded',not ({'draft','cloud','meals','sync'}&set(DB['alex']['doc'])))
  # 2 second phone
  B=phone(); google(B); W(B,600); ok('second phone opens account',B.evaluate("location.hash")=='#/home' and days(B)==['2026-12-14'] and B.evaluate("S.settings.name")=='Alex',B.inner_text('#app')[:80])
  B.screenshot(path='/tmp/s1.png')
  # 3 both change offline
  log(A,'2026-12-16',62.5); log(B,'2026-12-17',65); A.evaluate("S.settings.kcal=2700;saveState()"); B.evaluate("S.weight['2026-12-17']=80.1;saveState()")
  sync(A); sync(B); sync(A)
  ok('both logs on both',days(A)==days(B)==['2026-12-14','2026-12-16','2026-12-17'],(days(A),days(B)))
  ok('settings + weigh-in merged',A.evaluate("S.weight['2026-12-17']")==80.1 and B.evaluate("S.settings.kcal")==2700)
  ok('same data',A.evaluate("canon(makeDoc(S))")==B.evaluate("canon(makeDoc(S))"))
  # 4 deletes travel, don't come back
  A.evaluate("S.sessions=S.sessions.filter(x=>x.date!=='2026-12-14');saveState()"); sync(A); sync(B); sync(A); ok('delete travels',days(A)==days(B)==['2026-12-16','2026-12-17'],(days(A),days(B)))
  # 5 same day on both: missed vs real, edit vs edit
  A.evaluate("S.sessions.push({id:uid(),date:'2026-12-18',type:'missed',label:'',savedAt:'2026-12-18'});saveState()"); log(B,'2026-12-18',70); sync(B); sync(A); sync(B)
  ok('real log beats missed',A.evaluate("S.sessions.find(x=>x.date==='2026-12-18').type")=='lift'==B.evaluate("S.sessions.find(x=>x.date==='2026-12-18').type"))
  # 6 someone saves between read and write
  def race(r): r['rev']+=1; r['doc']['weight']['2026-12-19']=79.9
  st['race']=race; log(A,'2026-12-19',71); sync(A); ok('race: nothing lost',DB['alex']['doc']['weight'].get('2026-12-19')==79.9 and '2026-12-19' in DB['alex']['doc']['sessions'] and A.evaluate("S.weight['2026-12-19']")==79.9)
  # 7 offline then back
  st['down']=True; log(A,'2026-12-20',72); W(A,2000); A.goto(U+'#/me'); W(A); ok('offline says safe',"safe on this phone" in A.inner_text('#app'),A.inner_text('#app')[-400:])
  A.reload(); W(A); ok('offline log survives reload','2026-12-20' in days(A)); st['down']=False; A.evaluate("window.dispatchEvent(new Event('online'))"); W(A,600); ok('back online uploads','2026-12-20' in DB['alex']['doc']['sessions'])
  # 8 workout in progress not touched by a pull
  A.goto(U+'#/home'); A.reload(); W(A); A.evaluate("S.draft={date:'2026-12-22',type:'lift',items:[],label:'x'};saveState()"); log(B,'2026-12-13',50); sync(B); sync(A); ok('draft kept on pull',A.evaluate("S.draft&&S.draft.date")=='2026-12-22' and '2026-12-13' in days(A)); A.evaluate("S.draft=null;saveState()")
  # 9 erase phone: account untouched, comes back
  n=len(DB['alex']['doc']['sessions']); A.evaluate("A.confirmClear();A._doConfirm()"); W(A,2200); ok('erase leaves account',len(DB['alex']['doc']['sessions'])==n and A.evaluate("S")is None)
  google(A); W(A,600); ok('sign in again restores',len(days(A))==n)
  # 10 demo while signed in
  A.evaluate("A.confirmDemo();A._doConfirm()"); W(A,2200); ok('demo never uploads',len(DB['alex']['doc']['sessions'])==n and A.evaluate("!!S.demo&&!cloudOn()"))
  A.goto(U+'#/me'); W(A); google(A); W(A,700); ok('sign in from demo loads account',not A.evaluate("!!S.demo") and len(days(A))==n)
  # 11 sign out / in same user, edits meanwhile
  A.evaluate("A.signOut();A._doConfirm()"); log(A,'2026-12-12',48); W(A,1800); ok('signed out: no upload','2026-12-12' not in DB['alex']['doc']['sessions'])
  A.goto(U+'#/me'); W(A); google(A); W(A,700); ok('sign back in merges, no question','2026-12-12' in DB['alex']['doc']['sessions'] and A.evaluate("!SYNC.ask"))
  # 12 phone with its own training signs in to an account with training
  C=phone(); C.click('text=Start without an account'); W(C); log(C,'2026-12-21',99); r0=DB['alex']['rev']; C.goto(U+'#/me'); W(C); google(C); W(C,700)
  ok('asks which',"Which training do you want to keep?" in C.inner_text('#sheet-root') and DB['alex']['rev']==r0); C.screenshot(path='/tmp/s2.png')
  C.click('text=Decide later'); W(C); log(C,'2026-12-11',90); W(C,1900); ok('later: nothing overwritten',DB['alex']['rev']==r0 and 'Choose which training' in C.inner_text('#app') ,C.inner_text('#app')[-500:]); C.screenshot(path='/tmp/s3.png')
  C.click('text=Choose which training to keep'); C.click("text=Keep my account's"); W(C,700); ok('account wins',days(C)==sorted(DB['alex']['doc']['sessions']) and DB['alex']['rev']==r0)
  D=phone(320); D.click('text=Start without an account'); W(D); log(D,'2026-12-21',99); D.goto(U+'#/me'); W(D); google(D); W(D,700); ok('320 no overflow',D.evaluate("document.documentElement.scrollWidth")==320); D.click("text=Keep this phone's"); W(D,700); ok('phone wins',list(DB['alex']['doc']['sessions'])==['2026-12-21'],list(DB['alex']['doc']['sessions']))
  sync(C); ok('other phone follows',days(C)==['2026-12-21'])
  # 13 restore a backup while signed in
  bk=D.evaluate("JSON.stringify({state:{...S,draft:null,cloud:null,sync:undefined,sessions:[]}})"); r0=DB['alex']['rev']; D.evaluate("t=>A.restoreFrom(t)",bk); W(D,800); ok('restore asks first',DB['alex']['rev']==r0 and 'Which training' in D.inner_text('#sheet-root'))
  # 14 another person on the same phone
  D.click("text=Keep my account's"); W(D,600); D.evaluate("A.signOut();A._doConfirm()"); st['user']='marta'; D.goto(U+'#/me'); W(D); google(D); W(D,700); ok("other person: asks, doesn't copy",'marta' not in DB and 'another account' in D.inner_text('#sheet-root'),D.inner_text('#sheet-root'))
  D.click('button:has-text("Start empty")'); W(D,700); ok('starts empty',DB['marta']['doc']['sessions']=={} and D.evaluate("S.programs.length")==0 and list(DB['alex']['doc']['sessions'])==['2026-12-21']); st['user']='alex'
  # 15 two tabs of the same browser
  T=C.context.new_page(); T.goto(U); W(T); log(T,'2026-12-10',40); sync(T); W(C,300); C.evaluate("saveState()"); sync(C); ok('old tab keeps new log','2026-12-10' in DB['alex']['doc']['sessions'] and '2026-12-10' in days(C))
  # 16 expired sign-in: one refresh for both
  C.evaluate("S.cloud.exp=0;writeState();syncAll(true)"); W(C,600); ok('refresh works',C.evaluate("S.cloud.exp>Date.now()&&!SYNC.error&&!CLOUD.error"))
  # 17 no account at all
  E=phone(); E.click('text=Start without an account'); n=len(st['log']); log(E,'2026-12-21',1); W(E,1900); ok('no account: no traffic',len(st['log'])==n)
  # 18 a program written straight into the account (from a chat) reaches a phone that has unsent changes
  st['user']='nora'; N=phone(); google(N); N.click('text=Start with my plan'); W(N,900); sync(N)
  old=DB['nora']['doc']['order'][0]; today=N.evaluate("D.todayIso()"); r0=DB['nora']['rev']
  day=lambda **k:{'label':'Rest','type':'rest','items':[],**k}; IT=[{'ex':'hammer-curls','sets':3,'min':10,'reps':15}]
  st['down']=True; N.evaluate("S.weight[D.todayIso()]=80;saveState()"); W(N,300)
  doc=DB['nora']['doc']; doc['programs'][old].update(start=N.evaluate("D.addIso(D.todayIso(),5)"),end=N.evaluate("D.addIso(D.todayIso(),4)"))
  doc['programs']['chat123']={'id':'chat123','name':'Mixed','start':today,'weeks':0,'createdAt':today,'days':[day(label='Run + Arms',type='lift',sport={'ex':'run','km':5},items=IT) for _ in range(7)]}
  doc['order']=[old,'chat123']; DB['nora']['rev']=r0+1; st['down']=False; sync(N); N.evaluate("location.hash='#/home'"); W(N)
  ok('program from the account is on the phone',N.evaluate("programFor(D.todayIso())?.id")=='chat123' and 'Run + Arms' in N.inner_text('#app'),N.inner_text('#app')[:200])
  ok('the parked one stays parked',N.evaluate("[7,60].every(n=>programFor(D.addIso(D.todayIso(),n)).id==='chat123')"))
  ok('and the unsent change went up',DB['nora']['doc']['weight'].get(today)==80 and 'chat123' in DB['nora']['doc']['programs'] and DB['nora']['rev']==r0+2,DB['nora']['rev'])
  # 19 meals: a wrong tap can be undone, also in the account
  MEALS.append({'id':'c1','eaten_on':today,'meal':'lunch','description':'Lentils','kcal':620,'protein_g':38,'source':'claude'}); N.evaluate("syncMeals(true)"); W(N,500); N.evaluate("location.hash='#/fuel'"); W(N)
  ok('meal from the account is there','Lentils' in N.inner_text('main'),N.inner_text('main')[:200])
  N.click('text=+500'); W(N,500); ok('quick add goes up',[m['kcal'] for m in MEALS]==[620,500],MEALS); N.click('#toast button'); W(N,500)
  ok('undo takes it out of the account',[m['kcal'] for m in MEALS]==[620] and N.evaluate("S.food[D.todayIso()].kcal")==620,(MEALS,N.evaluate("S.food[D.todayIso()]")))
  N.click('[aria-label="Delete Lentils"]'); W(N,500); ok('meal deleted',MEALS==[] and 'Lentils' not in N.inner_text('.meals') if N.locator('.meals').count() else MEALS==[],MEALS)
  N.click('#toast button'); W(N,900); ok('and back with undo',len(MEALS)==1 and {k:MEALS[0].get(k) for k in ('description','kcal','protein_g','source','eaten_on','meal')}=={'description':'Lentils','kcal':620,'protein_g':38,'source':'claude','eaten_on':today,'meal':'lunch'} and 'Lentils' in N.inner_text('main'),MEALS)
print('FAILED' if fails else 'ALL PASS',fails)
