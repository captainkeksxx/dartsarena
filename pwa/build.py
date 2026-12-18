#!/usr/bin/env python3
"""Baut die GitHub-Pages-Fassung (Handy-App) aus der normalen DartsArena.html.

  python pwa/build.py App/DartsArena.html _site

Läuft automatisch über GitHub Actions (.github/workflows/handy-app.yml) bei jeder Änderung.

Die Original-HTML bleibt unverändert. In der Kopie:
  - Manifest + Service Worker (installierbar, offline)
  - Spiegelung aus (gibt es nur mit darts_server.py am PC)
  - Update-Prüfung und Handy-Adresse auf den Unterordner von GitHub Pages angepasst
  - Handy-Zurücktaste = Seite zurück, kein erzwungenes Vollbild in der installierten App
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
s = s[:i] + BACK + s[i + len('</body>'):]

for a, b in REPL:
    n = s.count(a)
    if n != 1:
        sys.exit('Stelle nicht eindeutig gefunden (%d×): %s' % (n, a[:70]))
    s = s.replace(a, b)

os.makedirs(out, exist_ok=True)
open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(s)
here = os.path.dirname(os.path.abspath(__file__))  # pwa/: Manifest, sw.js, Icons
for f in ('manifest.webmanifest', 'sw.js', 'icon-192.png', 'icon-512.png'):
    a, b = os.path.join(here, f), os.path.join(out, f)
    if os.path.abspath(a) != os.path.abspath(b):
        shutil.copy(a, b)
open(os.path.join(out, '.nojekyll'), 'w').close()
print('Fertig:', out)
