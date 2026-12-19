#!/usr/bin/env python3
"""Baut die GitHub-Pages-Fassung (Handy-App) aus der normalen DartsArena.html.

  python pwa/build.py App/DartsArena.html _site

Läuft automatisch über GitHub Actions (.github/workflows/handy-app.yml) bei jeder Änderung.

Die Original-HTML bleibt unverändert. In der Kopie:
  - Manifest + Service Worker (installierbar, offline)
  - Spiegelung aus (gibt es nur mit darts_server.py am PC)
  - Update-Prüfung und Handy-Adresse auf den Unterordner von GitHub Pages angepasst
  - Handy-Zurücktaste = Seite zurück, kein erzwungenes Vollbild in der installierten App
  - Startseite: Autodarts = zum PC wechseln (PC-Adresse wird auf dem Gerät gemerkt), Manuell = hier auf dem Gerät
"""
import shutil, sys, os

src, out = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()

HEAD = ('<link rel="manifest" href="manifest.webmanifest">\n'
        '<script>if(\'serviceWorker\' in navigator)addEventListener(\'load\',()=>navigator.serviceWorker.register(\'sw.js\').catch(()=>{}))</script>\n'
        '</head>')


BACK = """<script>
// Handy-Zurücktaste = eine Seite zurück (nur Handy-App)
(function(){
 const vis=id=>{const e=document.getElementById(id);return e&&!e.classList.contains('hidden')};
 const cur=()=>['scrGame','scrFinished','scrSetup','scrStart'].find(vis)||'scrStart';
 const dlg=()=>[...document.querySelectorAll('.dialog:not(.hidden)')].filter(d=>d.id!=='legDialog');
 const atRoot=()=>cur()==='scrStart'&&!dlg().length&&!vis('sheet');
 let armed=false;
 function arm(){if(!armed&&!atRoot()){history.pushState({da:1},'');armed=true}}
 function back(){
  const d=dlg();if(d.length){const x=d[d.length-1];if(x.id==='confirmDialog')$('confirmNo').click();else x.classList.add('hidden');return}
  if(vis('sheet')){closeSheet();return}
  const s=cur();
  if(s==='scrGame'){if(vis('legDialog'))return;$('gMenu').click();return}
  if(s==='scrFinished'){$('finModes').click();return}
  if(s==='scrSetup'){if(isDesk()&&setupStage==='conf')setStage('pick');else show('scrStart')}
 }
 addEventListener('popstate',()=>{armed=false;back();setTimeout(arm,0)});
 const _show=show;show=function(){const r=_show.apply(this,arguments);setTimeout(arm,0);return r};
 document.addEventListener('click',()=>setTimeout(arm,0),true);
 history.replaceState({da:0},'');arm();
})();
</script>
</body>"""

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
 const url=a=>'http://'+a.host+':'+(a.port||8780)+'/';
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
 bA.onclick=()=>{const a=get();if(a)location.href=url(a);else edit()};
 let lp=null;bA.addEventListener('pointerdown',()=>{lp=setTimeout(()=>{lp='x';edit()},650)});
 ['pointerup','pointerleave','pointercancel'].forEach(t=>bA.addEventListener(t,()=>{if(lp&&lp!=='x')clearTimeout(lp)}));
 bA.addEventListener('click',e=>{if(lp==='x'){lp=null;e.stopImmediatePropagation();e.preventDefault()}},true);
 document.getElementById('pcCancel').onclick=()=>{box.classList.add('hidden');grp.classList.remove('open');label()};
 document.getElementById('pcGo').onclick=()=>{
  let h=document.getElementById('pcHost').value.trim().replace(/^[a-z]+:\\/\\//i,'').replace(/\\/.*$/,''),pt=document.getElementById('pcPort').value.trim();
  const m=h.match(/^(.*):(\\d+)$/);if(m){h=m[1];pt=pt||m[2]}
  if(!h){document.getElementById('pcHost').focus();return}
  connect(h,pt)};
 function connect(h,pt){const a={host:h,port:+pt||8780};localStorage.setItem(K,JSON.stringify(a));box.classList.add('hidden');grp.classList.remove('open');label();location.href=url(a)}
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

REPL = [
    ('</head>', HEAD),
    # Update-Prüfung: relativ statt Server-Wurzel
    ("fetch('/',{method:'HEAD',cache:'no-store'})", "fetch('./',{method:'HEAD',cache:'no-store'})"),
    # Spiegelung nur mit darts_server.py
    ("const want=()=>location.protocol.startsWith('http')&&store.get('mirror',true);", "const want=()=>false;"),
    ("if(!location.protocol.startsWith('http')){$('mirrorOn').disabled=true;mirrorInfo('Nur wenn die Seite über darts_server.py geöffnet ist.')}",
     "if(true){$('mirrorOn').disabled=true;$('mirrorOn').checked=false;mirrorInfo('Nur am PC über darts_server.py.')}"),
    # Adresse zum Teilen = diese Seite
    ("let url=location.origin+'/';", "let url=location.href.split(/[?#]/)[0];"),
    # App-Name auf dem iPad-Startbildschirm
    ('<meta name="apple-mobile-web-app-title" content="Darts">', '<meta name="apple-mobile-web-app-title" content="DartsArena">'),
    # Erzwungenes Vollbild nicht in der installierten App (dort gibt es schon keine Adressleiste)
    ("if(!handyOn()||d.fullscreenElement", "if(!handyOn()||matchMedia('(display-mode: standalone)').matches||d.fullscreenElement"),
]
# Zurücktaste: Skript als Letztes vor </body>
i = s.rfind('</body>')
if i < 0:
    sys.exit('</body> fehlt')
s = s[:i] + PCLINK + BACK + s[i + len('</body>'):]

for a, b in REPL:
    n = s.count(a)
    if n != 1:
        sys.exit('Stelle nicht eindeutig gefunden (%d×): %s' % (n, a[:70]))
    s = s.replace(a, b)

os.makedirs(out, exist_ok=True)
open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(s)
here = os.path.dirname(os.path.abspath(__file__))  # pwa/: Manifest, sw.js, Icons
for f in ('manifest.webmanifest', 'sw.js', 'icon-192.png', 'icon-512.png', 'jsqr.js'):
    a, b = os.path.join(here, f), os.path.join(out, f)
    if os.path.abspath(a) != os.path.abspath(b):
        shutil.copy(a, b)
open(os.path.join(out, '.nojekyll'), 'w').close()
print('Fertig:', out)
