#!/usr/bin/env python3
"""Passt das von Capacitor erzeugte Android-Projekt (android-app/android) an DartsArena an.

  python3 prepare.py <Ordner android-app>

Läuft im Workflow .github/workflows/android-app.yml nach `npx cap add android` und vor Gradle:
  - http im Heimnetz erlauben (usesCleartextTraffic) – die Seite fragt den PC (http://PC:8780) direkt ab
  - Kamera (QR-Code vom PC scannen), Bildschirm bleibt an (MainActivity)
  - Heimnetz-Berechtigung ACCESS_LOCAL_NETWORK (Android 17), wird beim Start abgefragt
  - Versionsnummer aus VERSION (versionCode), App-Symbol + Startbild aus pwa/icon-512.png
"""
import os, re, sys
from PIL import Image, ImageDraw

base = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(__file__))
andr = os.path.join(base, 'android')
main = os.path.join(andr, 'app', 'src', 'main')
res = os.path.join(main, 'res')
icon = Image.open(os.path.join(base, '..', 'pwa', 'icon-512.png')).convert('RGBA')
BG = '#06090f'


def rd(p):
    return open(p, encoding='utf-8').read()


def wr(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(s)


def must(s, a, b, what):
    if a not in s:
        sys.exit('prepare.py: Stelle nicht gefunden (%s): %s' % (what, a))
    return s.replace(a, b, 1)


# ---------- AndroidManifest ----------
mf = os.path.join(main, 'AndroidManifest.xml')
s = rd(mf)
if 'usesCleartextTraffic' not in s:  # setzt Capacitor bei server.cleartext meist schon selbst
    s = must(s, '<application', '<application\n        android:usesCleartextTraffic="true"', 'application')
s = must(s, '<uses-permission android:name="android.permission.INTERNET" />',
         '<uses-permission android:name="android.permission.INTERNET" />\n'
         '    <uses-permission android:name="android.permission.CAMERA" />\n'
         '    <uses-permission android:name="android.permission.ACCESS_LOCAL_NETWORK" />\n'
         '    <uses-feature android:name="android.hardware.camera" android:required="false" />', 'permissions')
wr(mf, s)

# ---------- Heimnetz (Android 17) ----------
# Android 17 sperrt den Zugriff aufs Heimnetz, bis der Nutzer „Geräte in der Nähe“ / lokales Netzwerk erlaubt
# (Berechtigung ACCESS_LOCAL_NETWORK, Gruppe NEARBY_DEVICES). Die App fragt beim Start danach (MainActivity).
# targetSdk bleibt wie von Capacitor vorgegeben.

# ---------- Version ----------
ver = int(open(os.path.join(base, 'VERSION')).read().strip())
gp = os.path.join(andr, 'app', 'build.gradle')
s = rd(gp)
s, n1 = re.subn(r'versionCode \d+', 'versionCode %d' % ver, s)
s, n2 = re.subn(r'versionName "[^"]*"', 'versionName "1.%d"' % ver, s)
if not (n1 and n2):
    sys.exit('prepare.py: versionCode/versionName nicht gefunden')
wr(gp, s)

# ---------- MainActivity: Bildschirm bleibt an ----------
act = None
for root, _, files in os.walk(os.path.join(main, 'java')):
    if 'MainActivity.java' in files:
        act = os.path.join(root, 'MainActivity.java')
if not act:
    sys.exit('prepare.py: MainActivity.java fehlt')
pkg = re.search(r'^package ([\w.]+);', rd(act), re.M).group(1)
wr(act, '''package %s;

import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.view.WindowManager;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private static final String LAN = "android.permission.ACCESS_LOCAL_NETWORK";

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // Darts: Bildschirm soll während des Spiels nicht ausgehen
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        // Android 17+: Zugriff aufs Heimnetz (PC mit Autodarts) erlauben lassen
        if (Build.VERSION.SDK_INT >= 37 && checkSelfPermission(LAN) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[] { LAN }, 4711);
        }
    }
}
''' % pkg)

# ---------- App-Symbol ----------
DENS = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
for d, k in DENS.items():
    folder = os.path.join(res, 'mipmap-' + d)
    os.makedirs(folder, exist_ok=True)
    leg = icon.resize((round(48 * k),) * 2, Image.LANCZOS)
    leg.save(os.path.join(folder, 'ic_launcher.png'))
    rnd = leg.copy()
    m = Image.new('L', rnd.size, 0)
    ImageDraw.Draw(m).ellipse((0, 0, rnd.size[0] - 1, rnd.size[1] - 1), fill=255)
    rnd.putalpha(m)
    rnd.save(os.path.join(folder, 'ic_launcher_round.png'))
    # Adaptives Symbol: Vordergrund 108 dp, das Bild füllt ihn ganz (Scheibe liegt in der sicheren Mitte)
    icon.resize((round(108 * k),) * 2, Image.LANCZOS).save(os.path.join(folder, 'ic_launcher_foreground.png'))
wr(os.path.join(res, 'values', 'ic_launcher_background.xml'),
   '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#1C3B22</color>\n</resources>\n')

# ---------- Startbild (dunkel, Symbol in der Mitte) ----------
for root, _, files in os.walk(res):
    if 'splash.png' in files:
        p = os.path.join(root, 'splash.png')
        w, h = Image.open(p).size
        img = Image.new('RGB', (w, h), BG)
        sz = round(min(w, h) * 0.32)
        ic = icon.resize((sz, sz), Image.LANCZOS)
        mk = Image.new('L', (sz, sz), 0)
        ImageDraw.Draw(mk).rounded_rectangle((0, 0, sz - 1, sz - 1), radius=sz // 5, fill=255)
        img.paste(ic, ((w - sz) // 2, (h - sz) // 2), mk)
        img.save(p)

print('prepare.py: fertig (versionCode %d, %s)' % (ver, pkg))
