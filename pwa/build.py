#!/usr/bin/env python3
"""Baut die GitHub-Pages-Fassung (Handy-App) aus der normalen DartsArena.html.

  python pwa/build.py App/DartsArena.html _site
  python pwa/build.py App/DartsArena.html _apk --apk <Inhalts-Version>   (Android-App, siehe android-app/)

Läuft automatisch über GitHub Actions (.github/workflows/handy-app.yml) bei jeder Änderung.

Mit --apk entsteht die Fassung für die Android-App (android-app/): kein Manifest/Service Worker,
Autodarts verbindet sich direkt mit dem PC (http://PC:8780 → adUrl) statt die PC-Seite zu öffnen,
Inhalte aktualisieren sich selbst (Live-Update über GitHub Pages /apk/version.json).

Die Original-HTML bleibt unverändert. In der Kopie:
  - Manifest + Service Worker (installierbar, offline)
  - Spiegelung aus (gibt es nur mit darts_server.py am PC)
  - Update-Prüfung und Handy-Adresse auf den Unterordner von GitHub Pages angepasst
  - Handy-Zurücktaste = Seite zurück, kein erzwungenes Vollbild in der installierten App
  - Startseite: Autodarts = zum PC wechseln (PC-Adresse wird auf dem Gerät gemerkt), Manuell = hier auf dem Gerät
"""
import shutil, sys, os, json

args = sys.argv[1:]
APK = None
if '--apk' in args:
    i = args.index('--apk'); APK = args[i + 1]; del args[i:i + 2]
src, out = args[0], args[1]
PAGES = 'https://captainkeksxx.github.io/dartsarena/apk/'
s = open(src, encoding='utf-8').read()

HEAD = ('<link rel="manifest" href="manifest.webmanifest">\n'
        '<script>if(\'serviceWorker\' in navigator)addEventListener(\'load\',()=>navigator.serviceWorker.register(\'sw.js\').catch(()=>{}))</script>\n'
        '</head>')



PCLINK = """<style>
#inputSw{align-items:start}
#inputSw .pcbox b{font:inherit;font-weight:800;letter-spacing:0;display:inline;color:var(--text)}
.adgrp{display:flex;flex-direction:column;min-width:0}
.adgrp>button{width:100%}
.adgrp.open>button{border-bottom-left-radius:0;border-bottom-right-radius:0;border-bottom-color:transparent}
.pcbox{background:var(--glass);border:1px solid var(--line2);border-top:0;border-radius:0 0 24px 24px;padding:4px 16px 16px;margin:0}
.adgrp .pcchg{align-self:center;margin:8px 0 0;font-size:.85rem}
#inputSw .pcbox button,#inputSw .adgrp .pcchg{display:inline-flex;justify-content:center;align-items:center;gap:6px;text-align:center;border-radius:14px;padding:13px 14px;font-weight:800;border:0;background:var(--grad);color:#05211b}
#inputSw .pcbox button.secondary{background:var(--glass2);color:var(--text);border:1px solid var(--line2)}
#inputSw .adgrp .pcchg{background:none;color:var(--muted);padding:6px 8px;font-weight:700}
#inputSw .pcbox button.pcscan{width:100%;margin-top:10px}
.qrscan{position:fixed;inset:0;z-index:300;background:#000;display:flex;flex-direction:column;align-items:center;justify-content:center}
.qrscan video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.qrscan .qrf{position:relative;width:min(70vw,70vh);aspect-ratio:1;border:3px solid #3fe0b4;border-radius:22px;box-shadow:0 0 0 100vmax rgba(0,0,0,.45)}
.qrscan p{position:relative;color:#fff;font-weight:700;text-align:center;margin:18px 20px 14px;text-shadow:0 1px 4px #000}
.qrscan button{position:relative}
.pcbox h3{margin:0 0 4px;font-size:1rem}
.pcbox .row{display:flex;gap:8px;align-items:center;margin-top:8px}
.pcbox input{min-width:0}
.pcbox .pc-host{flex:3}.pcbox .pc-port{flex:1;max-width:90px}
.pcbox .help{margin-top:8px}
.startpick button.pcset small b{color:var(--acc,#3fb68b);font-size:inherit;font-family:inherit}
</style>
<script>
// Handy-App: Autodarts läuft über den PC → PC-Adresse merken und dorthin wechseln
(function(){
 const K='darts.pcAddr';
 const get=()=>{try{return JSON.parse(localStorage.getItem(K)||'null')}catch(e){return null}};
 const url=a=>'http://'+a.host+':'+(a.port||8780)+'/?app=1';
 ['adBox','shareBox'].forEach(id=>{const e=document.getElementById(id);if(e)e.style.display='none'});
 const sw=document.getElementById('inputSw');if(!sw)return;
 const bA=sw.querySelector('[data-v="autodarts"]'),bM=sw.querySelector('[data-v="manual"]');
 bM.querySelector('small').textContent='Tastenfeld direkt auf diesem Gerät – geht auch ohne PC und Internet';
 const box=document.createElement('div');box.className='pcbox hidden';box.id='pcBox';
 box.innerHTML='<h3>🖥️ PC mit DartsArena</h3><div class="help">Am PC auf der Startseite „📱 Auf Handy / Tablet öffnen“ aufklappen – dort stehen QR-Code und Adresse, z. B. <b>192.168.178.20</b>.</div>'+
  '<button type="button" class="pcscan" id="pcScan">📷 QR-Code vom PC scannen</button><div class="help" style="text-align:center">oder von Hand eintragen:</div>'+
  '<div class="row"><input class="pc-host" id="pcHost" placeholder="192.168.178.20" inputmode="url" autocapitalize="off" spellcheck="false" autocomplete="off"><span>:</span><input class="pc-port" id="pcPort" placeholder="8780" inputmode="numeric"></div>'+
  '<div class="row"><button class="secondary" id="pcCancel" style="flex:1">Abbrechen</button><button id="pcGo" style="flex:2">Speichern &amp; verbinden</button></div>'+
  '<div class="help">Am PC muss DartsArena laufen (Darts-Starten-Sync.bat bzw. Autostart). Handy/Tablet im selben WLAN.</div>';
 sw.insertBefore(bM,bA);
 const grp=document.createElement('div');grp.className='adgrp';sw.insertBefore(grp,bA);grp.appendChild(bA);grp.appendChild(box);
 const ad=document.createElement('button');ad.type='button';ad.className='ghost pcchg';ad.textContent='🖥️ PC-Adresse ändern';ad.onclick=edit;
 grp.appendChild(ad);
 function label(){const a=get();bA.classList.toggle('pcset',!!a);
  bA.querySelector('b').textContent='Autodarts';
  bA.querySelector('small').innerHTML=a?'Über deinen PC <b>'+a.host+(a.port&&a.port!=8780?':'+a.port:'')+'</b>':'Über deinen PC im WLAN – Adresse einmal eintragen';
  ad.style.display=a&&box.classList.contains('hidden')?'':'none'}
 function edit(){const a=get()||{};document.getElementById('pcHost').value=a.host||'';document.getElementById('pcPort').value=a.port&&a.port!=8780?a.port:'';box.classList.remove('hidden');grp.classList.add('open');label()}
 const APK=!!window.DA_APK,orig=bA.onclick;
 // Android-App: kein Seitenwechsel – Würfe direkt vom PC-Server holen (adUrl), dann normal ins Spielmenü
 // Android-App: vorher kurz prüfen, ob der PC antwortet – sonst Fehler im Kasten statt stummem „nicht erreichbar“ im Spiel
 async function go(a){if(!APK){location.href=url(a);return}
  const u='http://'+a.host+':'+(a.port||8780),sm=bA.querySelector('small'),old=sm.innerHTML;
  sm.textContent='Verbinde mit '+a.host+' …';let err='';
  const t=async(opt)=>{const c=new AbortController(),tm=setTimeout(()=>c.abort(),4000);try{return await fetch(u+'/api/state',{cache:'no-store',signal:c.signal,...opt})}finally{clearTimeout(tm)}};
  try{const r=await t({});if(r.status===502)err='PC antwortet, aber Autodarts (Board Manager) dort nicht.'}
  catch(e){try{await t({mode:'no-cors'});err='PC antwortet, aber der Server dort ist zu alt. Am Dart-PC die Startdatei mit Auto-Update (…-sync…) neu starten.'}
   catch(e2){err='PC '+a.host+':'+(a.port||8780)+' nicht erreichbar. Läuft DartsArena am PC, gleiches WLAN, Adresse richtig? Android: App-Info → Berechtigungen → „Geräte in der Nähe“ erlauben. ('+(e2&&e2.message||e2)+')'}}
  sm.innerHTML=old;
  if(err){edit();let el=document.getElementById('pcErr');if(!el){el=document.createElement('div');el.id='pcErr';el.className='help';el.style.cssText='color:#ff8a80;font-weight:700';box.insertBefore(el,box.children[1])}el.textContent='⚠️ '+err;return}
  const el=document.getElementById('pcErr');if(el)el.remove();
  $('adUrl').value=u;store.set('adUrl',u);AD.url=null;orig.call(bA)}
 bA.onclick=()=>{const a=get();if(a)go(a);else edit()};
 let lp=null;bA.addEventListener('pointerdown',()=>{lp=setTimeout(()=>{lp='x';edit()},650)});
 ['pointerup','pointerleave','pointercancel'].forEach(t=>bA.addEventListener(t,()=>{if(lp&&lp!=='x')clearTimeout(lp)}));
 bA.addEventListener('click',e=>{if(lp==='x'){lp=null;e.stopImmediatePropagation();e.preventDefault()}},true);
 document.getElementById('pcCancel').onclick=()=>{box.classList.add('hidden');grp.classList.remove('open');label()};
 document.getElementById('pcGo').onclick=()=>{
  let h=document.getElementById('pcHost').value.trim().replace(/^[a-z]+:\\/\\//i,'').replace(/\\/.*$/,''),pt=document.getElementById('pcPort').value.trim();
  const m=h.match(/^(.*):(\\d+)$/);if(m){h=m[1];pt=pt||m[2]}
  if(!h){document.getElementById('pcHost').focus();return}
  connect(h,pt)};
 function connect(h,pt){const a={host:h,port:+pt||8780};localStorage.setItem(K,JSON.stringify(a));box.classList.add('hidden');grp.classList.remove('open');label();go(a)}
 // QR-Code scannen: eingebauter BarcodeDetector (Android/Chrome), sonst jsqr.js (z. B. iPad)
 function parse(t){t=(t||'').trim();try{const u=new URL(t);if(/^https?:$/.test(u.protocol)&&u.hostname)return {h:u.hostname,p:u.port||(u.protocol==='http:'?'80':'443')}}catch(e){}
  const m=t.match(/^([\\w.-]+)(?::(\\d+))?\\/?$/);return m?{h:m[1],p:m[2]||''}:null}
 const loadJsQR=()=>window.jsQR?Promise.resolve():new Promise((ok,no)=>{const e=document.createElement('script');e.src='jsqr.js';e.onload=ok;e.onerror=no;document.head.appendChild(e)});
 async function scan(){
  const ov=document.createElement('div');ov.className='qrscan';ov.innerHTML='<video playsinline muted autoplay></video><div class="qrf"></div><p>QR-Code vom PC-Bildschirm in den Rahmen halten</p><button class="secondary" type="button">Abbrechen</button>';
  document.body.appendChild(ov);const v=ov.querySelector('video'),msg=ov.querySelector('p');let stream=null,run=true,det=null,cv=null;
  const stop=()=>{run=false;if(stream)stream.getTracks().forEach(t=>t.stop());ov.remove()};
  ov.querySelector('button').onclick=stop;
  try{stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'},audio:false})}
  catch(e){msg.textContent='Kamera nicht verfügbar oder nicht erlaubt. Bitte die Adresse von Hand eintragen.';return}
  v.srcObject=stream;try{await v.play()}catch(e){}
  try{if('BarcodeDetector' in window&&(await BarcodeDetector.getSupportedFormats()).includes('qr_code'))det=new BarcodeDetector({formats:['qr_code']})}catch(e){}
  if(!det){try{await loadJsQR();cv=document.createElement('canvas')}catch(e){msg.textContent='QR-Scanner konnte nicht geladen werden. Bitte die Adresse von Hand eintragen.';return}}
  while(run){
   let txt=null;
   try{if(v.readyState>=2){
    if(det){const r=await det.detect(v);if(r.length)txt=r[0].rawValue}
    else{const w=v.videoWidth,h=v.videoHeight,k=Math.min(1,640/Math.max(w,h));cv.width=w*k|0;cv.height=h*k|0;const c=cv.getContext('2d',{willReadFrequently:true});c.drawImage(v,0,0,cv.width,cv.height);
     const r=jsQR(c.getImageData(0,0,cv.width,cv.height).data,cv.width,cv.height,{inversionAttempts:'dontInvert'});if(r)txt=r.data}}}catch(e){}
   if(txt){const a=parse(txt);if(a){stop();if(navigator.vibrate)navigator.vibrate(60);document.getElementById('pcHost').value=a.h;document.getElementById('pcPort').value=a.p&&a.p!=='8780'?a.p:'';connect(a.h,a.p);return}
    msg.textContent='Das ist kein DartsArena-QR-Code. Bitte den Code von der PC-Startseite scannen.'}
   await new Promise(r=>setTimeout(r,200));
  }
 }
 document.getElementById('pcScan').onclick=scan;
 label();
})();
</script>
"""

APKHEAD = r"""<script>
// Android-App (android-app/): Kennung + Inhalts-Version; kein erzwungenes Vollbild (wie aus der Handy-App geöffnet)
window.DA_APK={web:%s,pages:%s};try{sessionStorage.setItem('darts.fromApp','1')}catch(e){}
// Anfragen an den PC im WLAN (http://<IP>…) laufen nativ über Android (CapacitorHttp) statt über die WebView:
// die WebView sperrt Anfragen ins Heimnetz (Local Network Access), die App selbst darf es.
(function(){const C=window.Capacitor;if(!C||!C.nativePromise)return;const wf=window.fetch.bind(window);
 const lan=u=>/^http:\/\/(?!localhost[:/])/i.test(u);
 window.fetch=function(res,opt){const url=typeof res==='string'?res:(res&&res.url)||String(res);if(!lan(url))return wf(res,opt);opt=opt||{};
  return new Promise((ok,no)=>{const sig=opt.signal,ab=()=>no(new DOMException('Aborted','AbortError'));if(sig){if(sig.aborted)return ab();sig.addEventListener('abort',ab)}
   const h={};if(opt.headers)new Headers(opt.headers).forEach((v,k)=>h[k]=v);
   C.nativePromise('CapacitorHttp','request',{url,method:(opt.method||'GET').toUpperCase(),headers:h,data:opt.body||undefined,connectTimeout:4000,readTimeout:10000,responseType:'text'})
    .then(r=>{let d=r.data;if(d!=null&&typeof d!=='string')d=JSON.stringify(d);const st=r.status>=200&&r.status<=599?r.status:502;
     ok(new Response(st===204||st===304?null:d,{status:st,headers:r.headers||{}}))},e=>no(new TypeError('Android: '+(e&&e.message||e))))})};
 window.DA_APK.native=true})();
</script>
</head>"""

APKUPD = r"""<style>
#apkHint{position:fixed;left:50%;bottom:10px;transform:translateX(-50%);z-index:9999;background:#1f2a33;color:#fff;border:1px solid #3fb68b;border-radius:12px;padding:8px 12px;font:600 14px system-ui,sans-serif;display:flex;gap:10px;align-items:center;box-shadow:0 4px 16px rgba(0,0,0,.4);width:max-content;max-width:94vw}
#apkHint button{font:inherit;padding:6px 10px;border-radius:8px;border:0;background:#3fb68b;color:#08130e}
#apkHint button.x{background:none;color:#9aa;padding:6px 4px}
</style>
<script>
// Android-App: Live-Update der Inhalte (GitHub Pages /apk/version.json + bundle-<v>.zip, Plugin LiveUpdate)
// Neue Inhalte werden im Hintergrund geladen und übernommen, sobald gerade kein Spiel läuft (wie das Auto-Update am PC).
// Braucht die App selbst ein Update (neue native Teile), erscheint ein Hinweis mit Download-Knopf.
(function(){
 const C=window.Capacitor,A=window.DA_APK;if(!C||!C.nativePromise||!A)return;
 const P=(m,o)=>C.nativePromise('LiveUpdate',m,o||{});
 P('ready').catch(()=>{});
 const busy=()=>document.body.classList.contains('playing')||document.body.classList.contains('finished');
 let next=null,last=0,shown=false;
 function apply(){if(next&&!busy())P('reload').catch(()=>{})}
 function apkHint(j){if(shown)return;shown=true;const d=document.createElement('div');d.id='apkHint';
  d.innerHTML='📲 Neue App-Version <button type="button">Laden</button><button type="button" class="x">✕</button>';
  const [b,x]=d.querySelectorAll('button');b.onclick=()=>{location.href=j.apkUrl};x.onclick=()=>d.remove();document.body.appendChild(d)}
 async function check(){
  if(Date.now()-last<60000)return;last=Date.now();
  try{
   const j=await (await fetch(A.pages+'version.json?t='+Date.now(),{cache:'no-store'})).json();
   try{const v=await C.nativePromise('App','getInfo',{});if(j.apk&&j.apkUrl&&(+v.build||0)<j.apk)apkHint(j)}catch(e){}
   if(!j.web||!j.zip||j.web===A.web||j.web===next)return;
   if(j.minApk){try{const v=await C.nativePromise('App','getInfo',{});if((+v.build||0)<j.minApk)return}catch(e){return}}
   try{await P('downloadBundle',{url:A.pages+j.zip,bundleId:j.web})}
   catch(e){const b=await P('getBundles').catch(()=>null);if(!b||!(b.bundleIds||[]).includes(j.web))return}
   await P('setNextBundle',{bundleId:j.web});next=j.web;apply();
  }catch(e){}
 }
 new MutationObserver(apply).observe(document.body,{attributes:true,attributeFilter:['class']});
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')check()});
 setTimeout(check,1500);setInterval(check,10*60000);
})();
// Android-App: Knopf „Autodarts-Webseite“ unter der Autodarts-Kachel → https://play.autodarts.io
// Externe Adresse: Capacitor gibt sie an Android weiter (öffnet die installierte Autodarts-App, sonst den Browser)
(function(){
 const g=document.querySelector('#inputSw .adgrp');if(!g)return;
 const b=document.createElement('button');b.type='button';b.className='ghost pcchg adweb';b.textContent='🌐 Autodarts-Webseite (play.autodarts.io)';
 b.onclick=()=>{location.href='https://play.autodarts.io/'};g.appendChild(b);
})();
// Android-App: Zurücktaste auf der Startseite (ohne offenes Fenster) beendet die App, sonst wie gehabt eine Seite zurück
(function(){
 const C=window.Capacitor;if(!C||!C.addListener||!C.nativeCallback)return;
 const vis=id=>{const e=document.getElementById(id);return e&&!e.classList.contains('hidden')};
 const root=()=>!['scrGame','scrFinished','scrSetup'].some(vis)&&!document.querySelector('.dialog:not(.hidden),.qrscan')&&!vis('sheet');
 C.addListener('App','backButton',d=>{
  const q=document.querySelector('.qrscan');if(q){const b=q.querySelector('button');if(b)b.click();return}
  if(root()){C.nativeCallback('App','exitApp',{});return}
  if(d&&d.canGoBack)history.back();else dispatchEvent(new PopStateEvent('popstate',{state:null}));
 });
})();
</script>
"""

REPL = [
    ('</head>', HEAD if not APK else APKHEAD % (json.dumps(APK), json.dumps(PAGES))),
    # Update-Prüfung: relativ statt Server-Wurzel (Android-App: eigenes Live-Update, s. APKUPD)
    ("fetch('/',{method:'HEAD',cache:'no-store'})", "fetch('./',{method:'HEAD',cache:'no-store'})" if not APK else "Promise.reject(0)"),
    # Spiegelung nur mit darts_server.py
    ("const want=()=>location.protocol.startsWith('http')&&store.get('mirror',true);", "const want=()=>false;"),
    ("if(!location.protocol.startsWith('http')){$('mirrorOn').disabled=true;mirrorInfo('Nur wenn die Seite über darts_server.py geöffnet ist.')}",
     "if(true){$('mirrorOn').disabled=true;$('mirrorOn').checked=false;mirrorInfo('Nur am PC über darts_server.py.')}"),
    # Adresse zum Teilen = diese Seite
    ("let url=location.origin+'/';", "let url=location.href.split(/[?#]/)[0];"),
    # App-Name auf dem iPad-Startbildschirm
    ('<meta name="apple-mobile-web-app-title" content="Darts">', '<meta name="apple-mobile-web-app-title" content="DartsArena">'),
]
# Startseite (PC-Verbindung): Skript als Letztes vor </body>
i = s.rfind('</body>')
if i < 0:
    sys.exit('</body> fehlt')
s = s[:i] + PCLINK + (APKUPD if APK else '') + '</body>' + s[i + len('</body>'):]

for a, b in REPL:
    n = s.count(a)
    if n != 1:
        sys.exit('Stelle nicht eindeutig gefunden (%d×): %s' % (n, a[:70]))
    s = s.replace(a, b)

os.makedirs(out, exist_ok=True)
open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(s)
here = os.path.dirname(os.path.abspath(__file__))  # pwa/: Manifest, sw.js, Icons
files = ('icon-192.png', 'icon-512.png', 'jsqr.js') if APK else ('manifest.webmanifest', 'sw.js', 'icon-192.png', 'icon-512.png', 'jsqr.js')
for f in files:
    a, b = os.path.join(here, f), os.path.join(out, f)
    if os.path.abspath(a) != os.path.abspath(b):
        shutil.copy(a, b)
if not APK:
    open(os.path.join(out, '.nojekyll'), 'w').close()
print('Fertig:', out)
