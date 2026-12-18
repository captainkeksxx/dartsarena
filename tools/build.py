#!/usr/bin/env python3
"""Baut die GitHub-Pages-Fassung (Handy-App) aus der normalen DartsArena.html.

  python build.py <DartsArena.html> <Zielordner>

Die Original-HTML bleibt unverändert. In der Kopie:
  - Manifest + Service Worker (installierbar, offline)
  - Spiegelung aus (gibt es nur mit darts_server.py am PC)
  - Update-Prüfung und Handy-Adresse auf den Unterordner von GitHub Pages angepasst
"""
import shutil, sys, os

src, out = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()

HEAD = ('<link rel="manifest" href="manifest.webmanifest">\n'
        '<script>if(\'serviceWorker\' in navigator)addEventListener(\'load\',()=>navigator.serviceWorker.register(\'sw.js\').catch(()=>{}))</script>\n'
        '</head>')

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
]
for a, b in REPL:
    n = s.count(a)
    if n != 1:
        sys.exit('Stelle nicht eindeutig gefunden (%d×): %s' % (n, a[:70]))
    s = s.replace(a, b)

os.makedirs(out, exist_ok=True)
open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(s)
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Repo-Wurzel: Manifest, sw.js, Icons
for f in ('manifest.webmanifest', 'sw.js', 'icon-192.png', 'icon-512.png'):
    a, b = os.path.join(here, f), os.path.join(out, f)
    if os.path.abspath(a) != os.path.abspath(b):
        shutil.copy(a, b)
open(os.path.join(out, '.nojekyll'), 'w').close()
print('Fertig:', out)
