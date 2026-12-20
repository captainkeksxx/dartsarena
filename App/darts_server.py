#!/usr/bin/env python3
"""Darts Arena – lokaler Server mit Autodarts-Weiterleitung (HTTP + WebSocket).

Nutzen:
  1. Diese Datei in denselben Ordner wie die Darts-HTML legen.
  2. Starten:  python darts_server.py      (Windows: Doppelklick auf Darts-Starten.bat)
  3. Im Browser öffnen:  http://localhost:8780
     Tablet/Handy im selben WLAN: die Adresse, die beim Start angezeigt wird
     (steht auch in der Seite unter „Auf Handy / Tablet öffnen“).

Was der Server macht:
  - liefert die neueste *Dart*.html im Ordner aus (z. B. DartsArena.html oder …_DartArena.html)
  - leitet /api/*  (HTTP)       an Autodarts Desktop weiter  (z. B. /api/state)
  - leitet /api/*  (WebSocket)  an Autodarts Desktop weiter  (z. B. /api/events)
  - /sync: Spiegelung – alle Geräte (PC, Tablet, Handy) zeigen denselben Bildschirm und dasselbe Spiel
  - /screen: Monitor am PC per Handy umschalten (DartsArena ⇄ play.autodarts.io) + Fernbedienung
    Dafür startet der Server Chrome/Edge/Chromium selbst im Vollbild (Kiosk) mit eigenem Profil
    (Ordner .browser) und steuert ihn über die DevTools-Schnittstelle (nur 127.0.0.1).
  Seite und Autodarts kommen so von derselben Adresse – keine CORS-Sperre,
  und Handys brauchen nur die Adresse dieses PCs.

Einstellungen über Umgebungsvariablen:
  DARTS_PORT=8780                         Port der Seite
  AUTODARTS_URL=http://localhost:3180     Adresse von Autodarts Desktop
  DARTS_NO_BROWSER=1                      Browser beim Start nicht öffnen
  DARTS_BROWSER=pfad|default              Browser für den Monitor (default = Standardbrowser, ohne Umschalten)
  DARTS_KIOSK=0                           Browser im normalen Fenster statt Vollbild
  AUTODARTS_WEB=https://play.autodarts.io Autodarts-Webseite für den Monitor
Es wird nur die Python-Standardbibliothek verwendet.
"""
import base64
import glob
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import time
import webbrowser

PORT = int(os.environ.get("DARTS_PORT", "8780"))
AUTODARTS = os.environ.get("AUTODARTS_URL", "http://localhost:3180").rstrip("/")
FOLDER = os.path.dirname(os.path.abspath(__file__))
_AD = urllib.parse.urlsplit(AUTODARTS)
AD_HOST, AD_PORT = _AD.hostname or "localhost", _AD.port or 80
AD_WEB = os.environ.get("AUTODARTS_WEB", "https://play.autodarts.io").rstrip("/") + "/"
CDP_PORT = int(os.environ.get("DARTS_CDP_PORT", "9333"))
PROFILE = os.path.join(os.path.dirname(FOLDER), ".browser")  # eigenes Browser-Profil (Autodarts-Anmeldung bleibt)
NO_BROWSER = bool(os.environ.get("DARTS_NO_BROWSER"))
AD_HOME_FILE = os.path.join(os.path.dirname(FOLDER), ".autodarts-url")  # gemerkte Autodarts-Seite (z. B. angepinntes Board)


def ad_home():
    """Autodarts-Seite für den Monitor: gemerkte Adresse, sonst AUTODARTS_WEB."""
    try:
        with open(AD_HOME_FILE, encoding="utf-8") as f:
            u = f.read().strip()
        if u.startswith(("http://", "https://")):
            return u
    except OSError:
        pass
    return AD_WEB


# ---------- Spiegelung: ein gemeinsamer Stand für alle Geräte ----------
class Mirror:
    def __init__(self):
        self.cond = threading.Condition()
        self.seq = 0
        self.author = None
        self.snap = None
        self.clients = {}  # id -> (zuletzt gesehen, lokal am Server-PC?)

    def seen(self, cid, local):
        if cid:
            self.clients[cid] = (time.time(), local)

    def leader(self):
        """Autodarts läuft nur auf einem Gerät: bevorzugt ein Browser direkt am Server-PC (localhost)."""
        now, best = time.time(), None
        for cid, (t, local) in list(self.clients.items()):
            if now - t > 40:
                del self.clients[cid]
            elif local and (best is None or t > best[0]):
                best = (t, cid)
        return best[1] if best else None

    def push(self, cid, snap):
        with self.cond:
            self.seq += 1
            self.author, self.snap = cid, snap
            self.cond.notify_all()
            return self.seq

    def wait(self, since, timeout=25):
        with self.cond:
            if self.seq <= since:
                self.cond.wait(timeout)
            return {"seq": self.seq, "author": self.author, "snap": self.snap, "leader": self.leader()}


MIRROR = Mirror()


def newest_html():
    files = glob.glob(os.path.join(FOLDER, "*Dart*.html")) or glob.glob(os.path.join(FOLDER, "*.html"))
    return os.path.basename(max(files, key=os.path.getmtime)) if files else None


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


# ---------- Monitor am PC: Browser über die DevTools-Schnittstelle (CDP) steuern ----------
def find_browser():
    """Chrome / Edge / Chromium / Brave suchen. None = keiner (dann Standardbrowser, ohne Umschalten)."""
    env = os.environ.get("DARTS_BROWSER", "").strip()
    if env:
        return None if env.lower() in ("0", "default", "standard", "aus") else env
    found = []
    if os.name == "nt":
        rel = (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe",
               r"Chromium\Application\chrome.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe")
        bases = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        found = [os.path.join(b, r) for r in rel for b in bases if b]
    elif sys.platform == "darwin":
        found = ["/Applications/%s.app/Contents/MacOS/%s" % (n, n) for n in
                 ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser")]
    else:
        found = [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium",
                                                  "chromium-browser", "microsoft-edge", "microsoft-edge-stable", "brave-browser")]
    return next((f for f in found if f and os.path.isfile(f)), None)


def cdp_http(path, timeout=2):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (CDP_PORT, path), timeout=timeout) as r:
        data = r.read()
    try:
        return json.loads(data or b"null")
    except ValueError:
        return data.decode("utf-8", "replace")  # z. B. /json/activate → „Target activated“


def cdp_alive():
    try:
        cdp_http("/json/version", 1)
        return True
    except Exception:
        return False


class CDP:
    """Minimaler WebSocket-Client für die DevTools-Schnittstelle (nur Standardbibliothek)."""

    def __init__(self, ws_url, timeout=8):
        u = urllib.parse.urlsplit(ws_url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n"
                           % (u.path or "/", u.hostname, u.port, key)).encode())
        self.buf, self.n = bytearray(), 0
        while b"\r\n\r\n" not in self.buf:
            self._more()
        i = self.buf.index(b"\r\n\r\n")
        status = bytes(self.buf[:i]).split(b"\r\n")[0]
        del self.buf[:i + 4]
        if b" 101" not in status:
            self.close()
            raise OSError("DevTools: %s" % status.decode("latin-1"))

    def _more(self):
        d = self.sock.recv(262144)
        if not d:
            raise OSError("DevTools: Verbindung getrennt")
        self.buf += d

    def _take(self, n):
        while len(self.buf) < n:
            self._more()
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def _message(self):
        msg = b""
        while True:
            b1, b2 = self._take(2)
            ln = b2 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._take(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._take(8))[0]
            mask = self._take(4) if b2 & 0x80 else None
            data = self._take(ln)
            if mask:
                data = bytes(c ^ mask[i % 4] for i, c in enumerate(data))
            op = b1 & 0x0F
            if op == 8:
                raise OSError("DevTools: Verbindung geschlossen")
            if op in (9, 10):
                continue
            msg += data
            if b1 & 0x80:
                return msg

    def call(self, method, **params):
        self.n += 1
        data = json.dumps({"id": self.n, "method": method, "params": params}).encode()
        head = bytearray([0x81])
        if len(data) < 126:
            head.append(0x80 | len(data))
        elif len(data) < 65536:
            head.append(0x80 | 126)
            head += struct.pack(">H", len(data))
        else:
            head.append(0x80 | 127)
            head += struct.pack(">Q", len(data))
        mask = os.urandom(4)
        head += mask
        self.sock.sendall(bytes(head) + bytes(c ^ mask[i % 4] for i, c in enumerate(data)))
        while True:
            m = json.loads(self._message())
            if m.get("id") == self.n:
                if "error" in m:
                    raise OSError("DevTools: %s" % m["error"].get("message"))
                return m.get("result") or {}

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class Screen:
    """Welche Seite zeigt der Monitor am PC? Umschalten zwischen DartsArena und Autodarts, Fernbedienung."""
    lock = threading.Lock()
    proc = None

    @staticmethod
    def kind(url, title=""):
        u = urllib.parse.urlsplit(url or "")
        host = (u.hostname or "").lower()
        if host in ("localhost", "127.0.0.1", "::1") and (u.port or 80) == PORT:
            return "arena"
        if "autodarts" in host or "autodarts" in (title or "").lower():
            return "autodarts"  # auch login.autodarts.io (Anmeldung) und Seiten mit Titel „Autodarts …“
        return "other"

    @classmethod
    def kp(cls, p):
        return cls.kind((p or {}).get("url"), (p or {}).get("title"))

    @classmethod
    def pages(cls):
        return [t for t in cdp_http("/json/list") if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]

    @classmethod
    def visible(cls, pages):
        """Sichtbaren Tab finden (document.visibilityState)."""
        for t in pages:
            try:
                with CDP(t["webSocketDebuggerUrl"], 2) as c:
                    r = c.call("Runtime.evaluate", expression="document.visibilityState", returnByValue=True)
                if (r.get("result") or {}).get("value") == "visible":
                    return t
            except Exception:
                pass
        return pages[0] if pages else None

    @classmethod
    def launch(cls):
        exe = find_browser()
        if not exe:
            return False
        args = [exe, "--remote-debugging-port=%d" % CDP_PORT, "--user-data-dir=" + PROFILE,
                "--no-first-run", "--no-default-browser-check", "--disable-session-crashed-bubble",
                "--hide-crash-restore-bubble", "--noerrdialogs", "--disable-features=Translate,TranslateUI",
                "--autoplay-policy=no-user-gesture-required", "--password-store=basic"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.append("--no-sandbox")  # Linux als root: Chromium startet sonst nicht
        if os.environ.get("DARTS_KIOSK", "1") != "0":
            args.append("--kiosk")
        args.append("http://localhost:%d/" % PORT)
        try:
            cls.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            print("Browser konnte nicht starten (%s): %s" % (exe, e))
            return False
        for _ in range(60):
            time.sleep(0.25)
            if cdp_alive():
                return True
        return False

    @classmethod
    def new_tab(cls, url, background):
        ws = cdp_http("/json/version").get("webSocketDebuggerUrl")
        with CDP(ws) as c:
            c.call("Target.createTarget", url=url, background=background)

    @classmethod
    def preload(cls):
        """Autodarts im Hintergrund-Tab vorladen, damit das Umschalten sofort geht."""
        try:
            with cls.lock:
                if not any(cls.kp(t) == "autodarts" for t in cls.pages()):
                    cls.new_tab(ad_home(), True)
        except Exception as e:
            print("Autodarts-Tab nicht vorgeladen: %s" % e)

    @classmethod
    def start(cls):
        """Beim Serverstart: laufenden Monitor-Browser weiter nutzen oder neu starten."""
        if cdp_alive():
            cls.switch("arena")
            threading.Thread(target=cls.preload, daemon=True).start()
            return True
        if NO_BROWSER:
            return True
        if cls.launch():
            print("  Monitor:      %s (Vollbild, per Handy umschaltbar)" % os.path.basename(find_browser() or ""))
            threading.Thread(target=cls.preload, daemon=True).start()
            return True
        return False

    @classmethod
    def state(cls):
        if not cdp_alive():
            return {"browser": False, "canStart": bool(find_browser()) and not NO_BROWSER}
        pages = cls.pages()
        t = cls.visible(pages)
        a = t if cls.kp(t) == "autodarts" else next((p for p in pages if cls.kp(p) == "autodarts"), None)
        home = ad_home()
        return {"browser": True, "active": cls.kp(t), "title": (t or {}).get("title", ""), "url": (t or {}).get("url", ""),
                "tabs": [cls.kp(p) for p in pages], "adUrl": (a or {}).get("url", ""), "adHome": home if home != AD_WEB else ""}

    @classmethod
    def switch(cls, to):
        with cls.lock:
            if not cdp_alive():
                if not cls.launch():
                    raise OSError("Kein Chrome/Edge/Chromium am PC gefunden bzw. Start fehlgeschlagen.")
                if to == "arena":
                    threading.Thread(target=cls.preload, daemon=True).start()
                    return
            pages = cls.pages()
            t = next((p for p in pages if cls.kp(p) == to), None)
            if t:
                cdp_http("/json/activate/" + t["id"])
                home = ad_home()
                url = t.get("url", "")
                # Autodarts: zurück zur gemerkten Seite (angepinntes Board) – außer ein Spiel/eine Lobby läuft gerade
                if to == "autodarts" and home != AD_WEB and url != home and not any(k in url for k in ("/matches/", "/lobbies/")):
                    with CDP(t["webSocketDebuggerUrl"]) as c:
                        c.call("Page.navigate", url=home)
            else:
                cls.new_tab(ad_home() if to == "autodarts" else "http://localhost:%d/" % PORT, False)

    @classmethod
    def pin(cls, on):
        """Aktuelle Adresse des Autodarts-Tabs als Autodarts-Seite merken (on=False: vergessen)."""
        if not on:
            try:
                os.remove(AD_HOME_FILE)
            except OSError:
                pass
            return
        pages = cls.pages()
        t = cls.visible(pages)  # bevorzugt den Autodarts-Tab, der gerade zu sehen ist
        if cls.kp(t) != "autodarts":
            t = next((p for p in pages if cls.kp(p) == "autodarts"), None)
        if not t:
            raise OSError("Kein Autodarts-Tab am PC offen.")
        with open(AD_HOME_FILE, "w", encoding="utf-8") as f:
            f.write(t["url"])

    @classmethod
    def target(cls):
        if not cdp_alive():
            raise OSError("Monitor-Browser läuft nicht.")
        t = cls.visible(cls.pages())
        if not t:
            raise OSError("Kein Tab offen.")
        return t

    @classmethod
    def shot(cls):
        with CDP(cls.target()["webSocketDebuggerUrl"]) as c:
            r = c.call("Page.captureScreenshot", format="jpeg", quality=50)
        return base64.b64decode(r.get("data", ""))

    KEYS = {"Enter": (13, "\r"), "Backspace": (8, ""), "Tab": (9, ""), "Escape": (27, ""),
            "ArrowLeft": (37, ""), "ArrowUp": (38, ""), "ArrowRight": (39, ""), "ArrowDown": (40, "")}

    @classmethod
    def input(cls, ev):
        with CDP(cls.target()["webSocketDebuggerUrl"]) as c:
            t = ev.get("t")
            if t in ("click", "wheel"):
                m = c.call("Page.getLayoutMetrics")
                vp = m.get("cssVisualViewport") or m.get("visualViewport") or {}
                x = max(0.0, min(1.0, float(ev.get("x", 0)))) * vp.get("clientWidth", 0)
                y = max(0.0, min(1.0, float(ev.get("y", 0)))) * vp.get("clientHeight", 0)
                if t == "click":
                    c.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
                    for typ in ("mousePressed", "mouseReleased"):
                        c.call("Input.dispatchMouseEvent", type=typ, x=x, y=y, button="left", buttons=1, clickCount=1)
                else:
                    c.call("Input.dispatchMouseEvent", type="mouseWheel", x=x, y=y, deltaX=0, deltaY=float(ev.get("dy", 0)) * vp.get("clientHeight", 0))
            elif t == "text":
                c.call("Input.insertText", text=str(ev.get("s", ""))[:500])
            elif t == "key" and ev.get("k") in cls.KEYS:
                k = ev["k"]
                code, txt = cls.KEYS[k]
                down = dict(type="keyDown" if txt else "rawKeyDown", key=k, code=k, windowsVirtualKeyCode=code, nativeVirtualKeyCode=code)
                if txt:
                    down.update(text=txt, unmodifiedText=txt)
                c.call("Input.dispatchKeyEvent", **down)
                c.call("Input.dispatchKeyEvent", type="keyUp", key=k, code=k, windowsVirtualKeyCode=code, nativeVirtualKeyCode=code)
            elif t == "reload":
                c.call("Page.reload")
            elif t == "back":
                c.call("Runtime.evaluate", expression="history.back()")


def pump(src, dst):
    """Bytes von src nach dst kopieren, bis eine Seite schließt."""
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FOLDER, **kwargs)

    # ---------- Routing ----------
    def do_GET(self):
        if self.path.startswith("/api/"):
            if self.headers.get("Upgrade", "").lower() == "websocket":
                return self.tunnel()
            return self.proxy("GET")
        if self.path.split("?")[0] == "/info.json":
            return self.info()
        if self.path.split("?")[0] == "/sync":
            return self.sync_get()
        if self.path.split("?")[0] == "/pc-sw.js":
            return self.old_sw()
        if self.path.split("?")[0] == "/screen":
            return self.screen_get()
        if self.path.split("?")[0] == "/screen/shot":
            return self.screen_shot()
        if not self.map_index():
            return
        return super().do_GET()

    def do_HEAD(self):
        # HEAD / liefert Last-Modified + Länge der aktuellen HTML (Auto-Update-Prüfung der Seite)
        if not self.map_index():
            return
        return super().do_HEAD()

    def map_index(self):
        """/ und /index.html → neueste Darts-HTML. False = Fehler schon gesendet."""
        if self.path.split("?")[0] in ("/", "/index.html"):
            page = newest_html()
            if not page:
                self.send_error(404, "Keine Darts-HTML im Ordner gefunden")
                return False
            self.path = "/" + urllib.parse.quote(page)
        return True

    def do_PUT(self):
        return self.proxy("PUT") if self.path.startswith("/api/") else self.send_error(405)

    def do_POST(self):
        if self.path.split("?")[0] == "/sync":
            return self.sync_post()
        if self.path.split("?")[0] in ("/screen", "/screen/input"):
            return self.screen_post()
        return self.proxy("POST") if self.path.startswith("/api/") else self.send_error(405)

    def do_OPTIONS(self):
        # CORS-Vorabfrage (Android-App: Seite läuft auf http://localhost, fragt den PC im WLAN direkt ab)
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, HEAD, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", self.headers.get("Access-Control-Request-Headers") or "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def end_headers(self):
        if not self.path.startswith(("/api/", "/sync", "/screen")):
            self.send_header("Cache-Control", "no-store")
        p = self.path.split("?")[0]
        if p.startswith(("/api/", "/screen")) or p in ("/info.json", "/sync"):
            # Android-App (andere Herkunft) darf Autodarts-Daten, PC-Infos und Spiegelung lesen
            if self.command == "OPTIONS" or not p.startswith("/api/"):  # /api/-Antworten: setzt proxy() selbst
                self.send_header("Access-Control-Allow-Origin", "*")
            if self.headers.get("Access-Control-Request-Private-Network"):
                self.send_header("Access-Control-Allow-Private-Network", "true")
        super().end_headers()

    # ---------- Altlast: Service Worker der verworfenen „DartsArena PC“-App entfernt sich selbst ----------
    def old_sw(self):
        data = b"self.addEventListener('install',()=>self.skipWaiting());self.addEventListener('activate',()=>self.registration.unregister());\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/javascript")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- Infos für die Seite (Handy-Adresse) ----------
    def info(self):
        data = json.dumps({"lan": "http://%s:%d" % (lan_ip(), PORT), "autodarts": AUTODARTS, "proxy": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- Spiegelung ----------
    def send_json(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def sync_get(self):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        cid = (q.get("id") or [""])[0][:64]
        local = (q.get("local") or ["0"])[0] == "1"
        try:
            since = int((q.get("since") or ["0"])[0])
        except ValueError:
            since = 0
        MIRROR.seen(cid, local)
        res = MIRROR.wait(since)
        MIRROR.seen(cid, local)
        res["leader"] = MIRROR.leader()
        self.send_json(res)

    def sync_post(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 8_000_000:
            return self.send_error(413)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self.send_error(400)
        cid = str(body.get("id", ""))[:64]
        MIRROR.seen(cid, bool(body.get("local")))
        self.send_json({"seq": MIRROR.push(cid, body.get("snap")), "leader": MIRROR.leader()})

    # ---------- Monitor am PC umschalten / fernbedienen ----------
    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 100_000:
            return None
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return None

    def screen_get(self):
        try:
            self.send_json(Screen.state())
        except Exception as e:
            self.send_json({"browser": False, "error": str(e)})

    def screen_post(self):
        body = self.read_json()
        if not isinstance(body, dict):
            return self.send_error(400)
        try:
            if self.path.split("?")[0] == "/screen":
                to = body.get("to")
                if "pin" in body:
                    Screen.pin(bool(body["pin"]))
                elif to in ("arena", "autodarts"):
                    Screen.switch(to)
                    time.sleep(0.15)
                else:
                    return self.send_error(400)
            else:
                Screen.input(body)
            res = Screen.state()
        except Exception as e:
            res = {"browser": cdp_alive(), "error": str(e)}
        self.send_json(res)

    def screen_shot(self):
        try:
            data = Screen.shot()
            if "b64=1" in self.path:  # Handy/Android-App: als JSON (Text), damit es überall gleich ankommt
                return self.send_json({"img": base64.b64encode(data).decode()})
        except Exception as e:
            if "b64=1" in self.path:
                return self.send_json({"error": str(e)})
            data = json.dumps({"error": str(e)}).encode()
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
        else:
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- HTTP-Weiterleitung ----------
    def proxy(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(AUTODARTS + self.path, data=body, method=method)
        if body:
            req.add_header("Content-Type", self.headers.get("Content-Type", "application/json"))
        try:
            with urllib.request.urlopen(req, timeout=3) as r:
                data, status, ctype = r.read(), r.status, r.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            data, status, ctype = e.read(), e.code, "application/json"
        except Exception as e:  # Autodarts nicht erreichbar
            data, status, ctype = json.dumps({"error": str(e)}).encode(), 502, "application/json"
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- WebSocket-Weiterleitung (reiner TCP-Tunnel) ----------
    def tunnel(self):
        try:
            up = socket.create_connection((AD_HOST, AD_PORT), timeout=4)
        except OSError as e:
            self.send_error(502, "Autodarts nicht erreichbar: %s" % e)
            return
        lines = ["%s %s HTTP/1.1" % (self.command, self.path)]
        for k, v in self.headers.items():
            kl = k.lower()
            if kl == "host":
                v = "%s:%d" % (AD_HOST, AD_PORT)
            elif kl == "origin":
                v = "http://%s:%d" % (AD_HOST, AD_PORT)
            lines.append("%s: %s" % (k, v))
        up.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("latin-1"))
        up.settimeout(None)
        client = self.connection
        client.settimeout(None)
        t = threading.Thread(target=pump, args=(up, client), daemon=True)
        t.start()
        pump(client, up)
        t.join(timeout=2)
        up.close()
        self.close_connection = True

    def log_message(self, fmt, *args):
        if not self.path.startswith(("/api/", "/sync", "/screen")):  # Autodarts-Abfragen und Spiegelung nicht mitprotokollieren
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return  # abgebrochene Verbindungen (Handy gesperrt usw.) nicht melden
        super().handle_error(request, client_address)


if __name__ == "__main__":
    page = newest_html()
    print("=" * 52)
    print("  DARTS ARENA")
    print("=" * 52)
    print("  Seite:        %s" % (page or "– keine Darts-HTML gefunden –"))
    print("  Dieser PC:    http://localhost:%d" % PORT)
    print("  Handy/Tablet: http://%s:%d   (gleiches WLAN)" % (lan_ip(), PORT))
    print("  Autodarts:    %s  (HTTP + WebSocket)" % AUTODARTS)
    print("  Beenden mit Strg+C")
    print("=" * 52)
    try:
        srv = Server(("0.0.0.0", PORT), Handler)
    except OSError as e:
        print("Port %d ist belegt (%s). Läuft der Server schon? Sonst DARTS_PORT ändern." % (PORT, e))
        sys.exit(3)  # 3 = Port belegt (Startdatei „ohne Monitor“ startet dann nicht endlos neu)
    def browser():
        # Monitor: eigener Chrome/Edge im Vollbild (per Handy umschaltbar); sonst wie früher der Standardbrowser
        if not Screen.start() and not NO_BROWSER:
            webbrowser.open("http://localhost:%d" % PORT)
    threading.Timer(0.8, browser).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")
