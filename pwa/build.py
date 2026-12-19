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
  - Seitenmenü (☰): Kasten „PC mit DartsArena“ (Adresse/QR-Scan); Autodarts = zum PC wechseln (Adresse wird gemerkt), Manuell = hier auf dem Gerät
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
#pcBox .pc-now{font-weight:700;color:var(--muted);font-size:.85rem;margin:-2px 0 6px}
#pcBox .pc-now b{color:var(--acc,#3fb68b)}
#pcBox button{width:100%;margin-top:8px}
#pcBox .row{display:flex;gap:6px;align-items:center;margin-top:8px}
#pcBox input{min-width:0}
#pcBox .pc-host{flex:3}#pcBox .pc-port{flex:1;min-width:72px;max-width:92px}
#pcBox .pc-err{color:#ff8a80;font-weight:700}
#pcBox.need{border-color:#ff8a80}
#pcBox .pc-qr{display:flex;gap:12px;align-items:center;margin-top:12px;padding-top:12px;border-top:1px solid var(--line)}
#pcBox .pc-qr[hidden]{display:none}
#pcBox .pc-mir{margin-top:10px}
#pcBox .pc-mir .check{margin:0}
#pcQrImg{background:#fff;border-radius:12px;padding:6px;line-height:0;flex:none}
#pcQrImg img{width:116px;height:116px;display:block}
#pcBox .pc-qr .help{margin:0}
#pcBox .pc-qr b.u{color:var(--acc,#3fb68b);word-break:break-all}
.qrscan{position:fixed;inset:0;z-index:300;background:#000;display:flex;flex-direction:column;align-items:center;justify-content:center}
.qrscan video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.qrscan .qrf{position:relative;width:min(70vw,70vh);aspect-ratio:1;border:3px solid #3fe0b4;border-radius:22px;box-shadow:0 0 0 100vmax rgba(0,0,0,.45)}
.qrscan p{position:relative;color:#fff;font-weight:700;text-align:center;margin:18px 20px 14px;text-shadow:0 1px 4px #000}
.qrscan button{position:relative}
</style>
<script>
// Handy-App: Autodarts läuft über den PC → Seitenmenü bekommt den Kasten „PC mit DartsArena“ (Adresse, QR-Scan).
// Handy-App (Pages): „Autodarts“ wechselt zur PC-Seite. Android-App: Würfe direkt vom PC-Server (adUrl), bleibt hier.
(function(){
 const K='darts.pcAddr',APK=!!window.DA_APK,$i=id=>document.getElementById(id);
 const get=()=>{try{return JSON.parse(localStorage.getItem(K)||'null')}catch(e){return null}};
 const url=a=>'http://'+a.host+':'+(a.port||8780)+'/?app=1';
 ['adBox','shareBox'].concat(APK?[]:['mirrorBox']).forEach(id=>{const e=$i(id);if(e)e.style.display='none'});
 const sw=$i('inputSw'),sec=$i('inputSec');if(!sw||!sec)return;
 const bA=sw.querySelector('[data-v="autodarts"]'),bM=sw.querySelector('[data-v="manual"]');
 bA.querySelector('small').textContent='über den PC';
 const box=document.createElement('div');box.className='sn-sec';box.id='pcBox';
 box.innerHTML='<div class="sn-h">🖥️ PC mit DartsArena</div><div class="pc-now" id="pcNow"></div>'+
  '<button type="button" class="pcscan" id="pcScan">📷 QR-Code vom PC scannen</button>'+
  '<div class="row"><input class="pc-host" id="pcHost" placeholder="192.168.178.20" inputmode="url" autocapitalize="off" spellcheck="false" autocomplete="off" aria-label="IP-Adresse"><span>:</span><input class="pc-port" id="pcPort" placeholder="8780" inputmode="numeric" aria-label="Port"></div>'+
  '<button type="button" class="secondary" id="pcGo">Speichern &amp; verbinden</button><div class="help pc-err" id="pcErr" hidden></div>'+
  '<div class="pc-qr" id="pcQr" hidden><div id="pcQrImg"></div><div class="help"><b>Für andere Geräte:</b> scannen öffnet die PC-Seite, dort zeigen alle dasselbe Spiel (Geräte spiegeln).<br><b class="u" id="pcQrUrl"></b></div></div>'+
  '<div class="help">Am PC im Spielmenü oben links ☰ antippen – unter „📲 Auf Handy / Tablet öffnen“ stehen QR-Code und Adresse. Am PC muss DartsArena laufen (Darts-Starten-Sync.bat bzw. Autostart), Handy/Tablet im selben WLAN.</div>';
 sec.after(box);
 // Android-App: „Geräte spiegeln“ direkt unter dem PC-Kasten (läuft über den PC-Server)
 const mb=$i('mirrorBox');if(APK&&mb){mb.className='pc-mir';mb.querySelector('.sn-h').remove();box.insertBefore(mb,$i('pcQr'));
  $i('mirrorOn').addEventListener('change',()=>{if($i('mirrorOn').checked)err('')})}
 const err=t=>{const e=$i('pcErr');e.hidden=!t;e.textContent=t?'⚠️ '+t:'';box.classList.toggle('need',!!t)};
 // QR-Code der PC-Seite für andere Geräte (qrcode.js liegt in der App, geht auch ohne Internet)
 let qrFor='';const loadQR=()=>window.qrcode?Promise.resolve():new Promise((ok,no)=>{const e=document.createElement('script');e.src='qrcode.js';e.onload=ok;e.onerror=no;document.head.appendChild(e)});
 function showQR(a){const q=$i('pcQr');if(!a){q.hidden=true;qrFor='';return}
  const u='http://'+a.host+':'+(a.port||8780)+'/';$i('pcQrUrl').textContent=u;if(u===qrFor){q.hidden=false;return}
  qrFor=u;loadQR().then(()=>{if(qrFor!==u)return;const c=qrcode(0,'M');c.addData(u);c.make();$i('pcQrImg').innerHTML=c.createImgTag(4,8);q.hidden=false}).catch(()=>{q.hidden=true})}
 function label(){const a=get();showQR(a);
  $i('pcNow').innerHTML=a?'Gespeichert: <b>'+a.host+(a.port&&a.port!=8780?':'+a.port:'')+'</b>'+(APK&&inputMode==='autodarts'?' · verbunden':''):'Noch keine PC-Adresse – einmal scannen oder eintragen.';
  if(a&&document.activeElement!==$i('pcHost')&&document.activeElement!==$i('pcPort')){$i('pcHost').value=a.host;$i('pcPort').value=a.port&&a.port!=8780?a.port:''}}
 const orig=bA.onclick;
 // Android-App: vorher kurz prüfen, ob der PC antwortet – sonst Fehler im Kasten statt stummem „nicht erreichbar“ im Spiel
 async function go(a){err('');if(!APK){location.href=url(a);return}
  const u='http://'+a.host+':'+(a.port||8780),sm=bA.querySelector('small');
  sm.textContent='verbinde …';let e='';
  const t=async(opt)=>{const c=new AbortController(),tm=setTimeout(()=>c.abort(),4000);try{return await fetch(u+'/api/state',{cache:'no-store',signal:c.signal,...opt})}finally{clearTimeout(tm)}};
  try{const r=await t({});if(r.status===502)e='PC antwortet, aber Autodarts (Board Manager) dort nicht.'}
  catch(x){try{await t({mode:'no-cors'});e='PC antwortet, aber der Server dort ist zu alt. Am Dart-PC die Startdatei mit Auto-Update (…-sync…) neu starten.'}
   catch(x2){e='PC '+a.host+':'+(a.port||8780)+' nicht erreichbar. Läuft DartsArena am PC, gleiches WLAN, Adresse richtig? Android: App-Info → Berechtigungen → „Geräte in der Nähe“ erlauben. ('+(x2&&x2.message||x2)+')'}}
  sm.textContent='über den PC';
  if(e){err(e);if(inputMode==='autodarts')bM.click();label();return}
  $('adUrl').value=u;store.set('adUrl',u);AD.url=null;orig.call(bA);label()}
 bA.onclick=()=>{const a=get();if(a)go(a);else{err('Erst die PC-Adresse scannen oder eintragen.');$i('pcHost').focus()}};
 $i('pcGo').onclick=()=>{
  let h=$i('pcHost').value.trim().replace(/^[a-z]+:\\/\\//i,'').replace(/\\/.*$/,''),pt=$i('pcPort').value.trim();
  const m=h.match(/^(.*):(\\d+)$/);if(m){h=m[1];pt=pt||m[2]}
  if(!h){$i('pcHost').focus();return}
  connect(h,pt)};
 function connect(h,pt,scan){const a={host:h,port:+pt||8780};localStorage.setItem(K,JSON.stringify(a));
  if(APK){const u='http://'+a.host+':'+a.port;$('adUrl').value=u;store.set('adUrl',u);AD.url=null;
   // Android-App: QR-Code gescannt → Spiegelung gleich an; von Hand eingetragen → Schalter freigeben
   const m=$i('mirrorOn');m.disabled=false;if(scan){m.checked=true;localStorage.setItem('darts.mirror','true')}
   if(m.checked){Sync.restart();label();return}}   // gespiegelt: Eingabe kommt vom Spiel der anderen
  label();go(a)}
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
   if(txt){const a=parse(txt);if(a){stop();if(navigator.vibrate)navigator.vibrate(60);$i('pcHost').value=a.h;$i('pcPort').value=a.p&&a.p!=='8780'?a.p:'';connect(a.h,a.p,true);return}
    msg.textContent='Das ist kein DartsArena-QR-Code. Bitte den Code vom PC (☰ → Auf Handy / Tablet öffnen) scannen.'}
   await new Promise(r=>setTimeout(r,200));
  }
 }
 $i('pcScan').onclick=scan;
 // Handy-App (Pages): hier gibt es kein Autodarts – das läuft auf der PC-Seite
 if(!APK&&inputMode==='autodarts')bM.click();
 bM.addEventListener('click',label);
 label();
})();
</script>
"""

APKHEAD = r"""<script>
// Android-App (android-app/): Kennung + Inhalts-Version; kein erzwungenes Vollbild (wie aus der Handy-App geöffnet)
window.DA_APK={web:%s,pages:%s};try{sessionStorage.setItem('darts.fromApp','1')}catch(e){}
// Spiegelung läuft über den PC-Server (darts_server.py /sync) an der gespeicherten PC-Adresse
window.DA_SYNC_BASE=()=>{try{const a=JSON.parse(localStorage.getItem('darts.pcAddr')||'null');return a&&a.host?'http://'+a.host+':'+(a.port||8780):''}catch(e){return ''}};
// Anfragen an den PC im WLAN (http://<IP>…) laufen nativ über Android (CapacitorHttp) statt über die WebView:
// die WebView sperrt Anfragen ins Heimnetz (Local Network Access), die App selbst darf es.
(function(){const C=window.Capacitor;if(!C||!C.nativePromise)return;const wf=window.fetch.bind(window);
 const lan=u=>/^http:\/\/(?!localhost[:/])/i.test(u);
 window.fetch=function(res,opt){const url=typeof res==='string'?res:(res&&res.url)||String(res);if(!lan(url))return wf(res,opt);opt=opt||{};
  return new Promise((ok,no)=>{const sig=opt.signal,ab=()=>no(new DOMException('Aborted','AbortError'));if(sig){if(sig.aborted)return ab();sig.addEventListener('abort',ab)}
   const h={};if(opt.headers)new Headers(opt.headers).forEach((v,k)=>h[k]=v);
   let data=opt.body||undefined;if(typeof data==='string'&&/json/i.test(h['content-type']||''))try{data=JSON.parse(data)}catch(e){}
   const lp=/\/sync\?/.test(url);   // Spiegelung: Long-Poll wartet bis 25 s
   C.nativePromise('CapacitorHttp','request',{url,method:(opt.method||'GET').toUpperCase(),headers:h,data,connectTimeout:4000,readTimeout:lp?40000:10000,responseType:'text'})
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
// Android-App: Zurücktaste im Spielmenü (ohne offenes Fenster/Seitenmenü) beendet die App, sonst wie gehabt eine Seite zurück
(function(){
 const C=window.Capacitor;if(!C||!C.addListener||!C.nativeCallback)return;
 const vis=id=>{const e=document.getElementById(id);return e&&!e.classList.contains('hidden')};
 const root=()=>(window.daAtRoot?window.daAtRoot():!['scrGame','scrFinished'].some(vis))&&!document.querySelector('.dialog:not(.hidden),.qrscan')&&!vis('sheet');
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
    # Spiegelung nur mit darts_server.py; Android-App: über den gespeicherten PC (DA_SYNC_BASE), Standard aus
    ("const want=()=>location.protocol.startsWith('http')&&store.get('mirror',true);",
     "const want=()=>false;" if not APK else "const want=()=>!!syncBase()&&store.get('mirror',false);"),
    ("$('mirrorOn').checked=store.get('mirror',true);", "$('mirrorOn').checked=store.get('mirror',false);"),
    ("if(!location.protocol.startsWith('http')){$('mirrorOn').disabled=true;mirrorInfo('Nur wenn die Seite über darts_server.py geöffnet ist.')}",
     "if(true){$('mirrorOn').disabled=true;$('mirrorOn').checked=false;mirrorInfo('Nur am PC über darts_server.py.')}" if not APK else
     "if(!syncBase()){$('mirrorOn').disabled=true;$('mirrorOn').checked=false;mirrorInfo('Erst die PC-Adresse speichern (QR-Code scannen oder eintragen).')}"),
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
files = ('icon-192.png', 'icon-512.png', 'jsqr.js', 'qrcode.js') if APK else ('manifest.webmanifest', 'sw.js', 'icon-192.png', 'icon-512.png', 'jsqr.js', 'qrcode.js')
for f in files:
    a, b = os.path.join(here, f), os.path.join(out, f)
    if os.path.abspath(a) != os.path.abspath(b):
        shutil.copy(a, b)
if not APK:
    open(os.path.join(out, '.nojekyll'), 'w').close()
print('Fertig:', out)
