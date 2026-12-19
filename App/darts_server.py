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
  Seite und Autodarts kommen so von derselben Adresse – keine CORS-Sperre,
  und Handys brauchen nur die Adresse dieses PCs.

Einstellungen über Umgebungsvariablen:
  DARTS_PORT=8780                         Port der Seite
  AUTODARTS_URL=http://localhost:3180     Adresse von Autodarts Desktop
  DARTS_NO_BROWSER=1                      Browser beim Start nicht öffnen
Es wird nur die Python-Standardbibliothek verwendet.
"""
import glob
import http.server
import json
import os
import socket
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
        if not self.path.startswith(("/api/", "/sync")):
            self.send_header("Cache-Control", "no-store")
        p = self.path.split("?")[0]
        if p.startswith("/api/") or p in ("/info.json", "/sync"):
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
        if not self.path.startswith(("/api/", "/sync")):  # Autodarts-Abfragen und Spiegelung nicht mitprotokollieren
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
    if not os.environ.get("DARTS_NO_BROWSER"):
        threading.Timer(0.8, lambda: webbrowser.open("http://localhost:%d" % PORT)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")
