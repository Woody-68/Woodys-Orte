"""Ariadne Datenbank im Browser bearbeiten. Läuft nur auf dem eigenen Rechner, lädt nichts hoch.

Aufruf: python werkzeuge/bearbeiten.py [--ordner PFAD] [--port 8770] [--still]
"""
import argparse, copy, datetime, hashlib, http.server, json, pathlib, re, threading, traceback, webbrowser
from urllib.parse import parse_qs, urlsplit
import ariadne as a

HIER = pathlib.Path(__file__).resolve().parent
LISTEN, EINZELN = ("namen", "oberorte"), ("art", "besteht", "lage")
FELDER = {"namen": ("name", "sprache", "von", "bis"), "oberorte": ("id", "von", "bis"), "art": ("wert",),
          "besteht": ("von", "bis"), "lage": ("breite", "laenge")}
WORT = {"namen": "Name", "oberorte": "Gehört zu", "art": "Art", "besteht": "Bestand", "lage": "Lage"}


class Meldung(Exception):
    """Fehler, den der Benutzer lesen soll."""


def lies_datum(text):
    """28.10.1918, 10.1918 oder 1918 (auch 1918-10-28) wird 1918-10-28, 1918-10, 1918."""
    text = str(text or "").strip()
    if not text:
        return None
    m = re.fullmatch(r"(?:(?:(\d{1,2})\.\s*)?(\d{1,2})\.\s*)?(\d{1,4})", text)
    teile = (m.group(3), m.group(2), m.group(1)) if m else re.fullmatch(r"(\d{4})(?:-(\d\d))?(?:-(\d\d))?", text)
    if not teile:
        raise Meldung("„%s“ ist kein Datum. Schreib es so: 28.10.1918, 10.1918 oder 1918." % text)
    j, mo, t = (int(x) if x else None for x in (teile if m else teile.groups()))
    try:
        datetime.date(j, mo or 1, t or 1)
    except ValueError:
        raise Meldung("Das Datum „%s“ gibt es nicht." % text)
    if j > datetime.date.today().year:
        raise Meldung("„%s“ liegt in der Zukunft." % text)
    return "%04d" % j + ("-%02d" % mo if mo else "") + ("-%02d" % t if t else "")


def stand(ort):
    return hashlib.sha1(json.dumps(ort, sort_keys=True).encode()).hexdigest()


def eigener(o):
    return "wikidata" not in o and "schluessel" not in o


def hauptname(ort):
    return next((n["name"] for n in ort["namen"] if n["status"] != a.ABGELEHNT), ort["namen"][0]["name"])


def angaben(ort):
    for f in EINZELN:
        if f in ort:
            yield ort[f]
    for f in LISTEN:
        yield from ort.get(f, [])


class Bestand:
    def __init__(self, wurzel):
        self.wurzel, self.sperre, self.frueher, self._stand, self._teile = wurzel, threading.RLock(), {}, None, {}
        self._sprachstand, self.sprachen = None, {}

    def teile(self):
        index = a.uebersicht(self.wurzel)
        dateien = [self.wurzel / t["datei"] for t in index["teile"]]
        zeiten = [(d, d.stat().st_mtime_ns) for d in dateien]
        if zeiten != self._stand:
            self._teile = {t["datei"]: a.lies(self.wurzel / t["datei"])["orte"] for t in index["teile"]}
            self._stand = zeiten
        return index, self._teile

    def andere(self):
        """{Kennung: {Sprache: Name}} aus den Sprachdateien."""
        with self.sperre:
            dateien = sorted((self.wurzel / "sprachen").glob("*/*.json"))
            zeiten = [(d, d.stat().st_mtime_ns) for d in dateien]
            if zeiten != self._sprachstand:
                self.sprachen = {}
                for d in dateien:
                    for k, n in a.lies(d)["namen"].items():
                        self.sprachen.setdefault(k, {})[d.stem] = n
                self._sprachstand = zeiten
            return self.sprachen

    def name(self, o, sprache="de"):
        """Der Name in dieser Sprache; Eigenes und Geprüftes geht vor, sonst gilt der Hauptname."""
        if not sprache or sprache == "de":
            return hauptname(o)
        eigen = next((n["name"] for n in o["namen"] if n["sprache"] == sprache and a.geschuetzt(n) and n["status"] != a.ABGELEHNT and "bis" not in n), None)
        falsch = {n["name"] for n in o["namen"] if n["sprache"] == sprache and n["status"] == a.ABGELEHNT}
        anderer = self.andere().get(o["id"], {}).get(sprache)
        return eigen or (anderer if anderer not in falsch else None) or hauptname(o)

    def alle(self):
        return {o["id"]: o for orte in self.teile()[1].values() for o in orte}

    def kurz(self, o, alle, sprache="de"):
        b = o.get("besteht", {})
        return {"id": o["id"], "name": self.name(o, sprache), "art": o.get("art", {}).get("wert", ""),
                "oben": ", ".join(self.name(alle[r["id"]], sprache) for r in o.get("oberorte", []) if r["id"] in alle and r["status"] != a.ABGELEHNT),
                "offen": self.offen(o), "von": b.get("von"), "bis": b.get("bis"), "eigen": any(a.geschuetzt(x) for x in angaben(o)),
                "fertig": all(x["status"] != a.UNGEPRUEFT for x in angaben(o))}

    @staticmethod
    def offen(o):
        b = o.get("besteht", {})
        return o.get("art", {}).get("wert") not in ("Planet", "Kontinent") and "von" not in b and b.get("status") != a.GEPRUEFT

    def suche(self, text="", nur="", anzahl=300, sprache="de"):
        alle, text, andere = self.alle(), text.strip().casefold(), self.andere()
        treffer = []
        for o in alle.values():
            namen = [n["name"].casefold() for n in o["namen"]]
            guete = 0 if not text or namen[0].startswith(text) else 1 if any(n.startswith(text) for n in namen) else \
                2 if any(text in n for n in namen) or text == o["id"].casefold() else \
                3 if any((" " + n.casefold()).find(" " + text) >= 0 for n in andere.get(o["id"], {}).values()) else None
            if guete is None:
                continue
            k = self.kurz(o, alle, sprache)
            if nur == "offen" and not k["offen"] or nur == "eigen" and not k["eigen"] or nur == "ungeprueft" and k["fertig"]:
                continue
            treffer.append((guete, k["name"].translate(str.maketrans("ÄÖÜ", "AOU")), k))
        treffer.sort(key=lambda t: t[:2])
        return {"anzahl": len(treffer), "orte": [t[2] for t in treffer[:anzahl]], "gesamt": len(alle),
                "offen": sum(self.offen(o) for o in alle.values())}

    def ort(self, kennung, sprache="de"):
        alle = self.alle()
        if kennung not in alle:
            raise Meldung("Diesen Ort gibt es nicht: " + kennung)
        o = alle[kennung]
        return {"ort": o, "stand": stand(o), "name": self.name(o, sprache), "zurueck": len(self.frueher.get(kennung, [])),
                "sprachen": self.andere().get(kennung, {}), "loeschbar": eigener(o),
                "oben": {r["id"]: self.name(alle[r["id"]], sprache) for r in o.get("oberorte", []) if r["id"] in alle}}

    def kette(self, kennung, sprache="de"):
        """Der Ort und alle Oberorte darüber für das Flussdiagramm."""
        alle, r, offen = self.alle(), {}, [kennung]
        while offen:
            k = offen.pop()
            if k in r or k not in alle:
                continue
            o = alle[k]
            r[k] = {"name": self.name(o, sprache), "art": o.get("art", {}).get("wert", ""), "von": o.get("besteht", {}).get("von"),
                    "bis": o.get("besteht", {}).get("bis"),
                    "oben": [{f: x[f] for f in ("id", "von", "bis", "status") if f in x} for x in o.get("oberorte", []) if x["status"] != a.ABGELEHNT]}
            offen += [x["id"] for x in r[k]["oben"]]
        return r

    # ---- Speichern
    def _angabe(self, feld, neu, alt):
        """Eine Angabe aus der Seite, geprüft und umgewandelt. alt: die Angabe davor oder None."""
        r = dict(alt or {})
        for f in FELDER[feld]:
            w = neu.get(f)
            if f in ("von", "bis"):
                w = lies_datum(w)
            elif f in ("breite", "laenge"):
                try:
                    w = round(float(str(w).replace(",", ".")), 5)
                except ValueError:
                    raise Meldung("Lage: Bitte Breite und Länge als Zahl angeben, z. B. 48,7866.")
                if abs(w) > (90 if f == "breite" else 180):
                    raise Meldung("Lage: Die Breite geht bis 90, die Länge bis 180.")
            else:
                w = " ".join(str(w or "").split())
                if not w:
                    raise Meldung("%s: Ein Feld ist leer." % WORT[feld])
            if w is None:
                r.pop(f, None)
            else:
                r[f] = w
        quelle, status = " ".join(str(neu.get("quelle") or "").split()), neu.get("status")
        if status not in (a.GEPRUEFT, a.UNGEPRUEFT, a.ABGELEHNT):
            raise Meldung("Unbekannter Status.")
        anders = not alt or a._inhalt(r) != a._inhalt(alt)
        if not quelle:
            raise Meldung("%s: Bitte angeben, woher du das weißt." % WORT[feld])
        if anders and a.automatisch(quelle) and status != a.ABGELEHNT:
            # Ein Jahr, das im Hinweis steht, nennt Wikidata selbst
            genannt = (alt or {}).get("hinweis", "") + " " + " ".join(str(v) for v in a._inhalt(alt).values())
            if not all(str(v) in genannt for v in a._inhalt(r).values()):
                raise Meldung("%s: Du hast etwas geändert, als Quelle steht aber noch Wikidata. "
                              "Bitte angeben, woher du das weißt." % WORT[feld])
        r["quelle"], r["status"] = quelle, status
        if not alt or r != alt:
            if anders and status == a.UNGEPRUEFT and a.automatisch(quelle):
                raise Meldung("%s: Geändertes braucht „geprüft“, sonst überschreibt es der nächste Abruf." % WORT[feld])
            if status == a.UNGEPRUEFT:
                r.pop("geprueft_am", None)
            else:
                r["geprueft_am"] = datetime.date.today().isoformat()
        return r

    def speichere(self, kennung, neu, von_stand):
        with self.sperre:
            index, teile = self.teile()
            datei = next((d for d, orte in teile.items() if any(o["id"] == kennung for o in orte)), None)
            if not datei:
                raise Meldung("Diesen Ort gibt es nicht: " + kennung)
            alt = next(o for o in teile[datei] if o["id"] == kennung)
            if stand(alt) != von_stand:
                raise Meldung("Der Ort wurde inzwischen an anderer Stelle geändert. Bitte neu öffnen.")
            r = copy.deepcopy(alt)
            for f in EINZELN:
                if neu.get(f):
                    r[f] = self._angabe(f, neu[f], alt.get(f))
            for f in LISTEN:
                vorher, benutzt, liste = alt.get(f, []), set(), []
                for x in neu.get(f, []):
                    nr = x.get("nr")
                    da = vorher[nr] if isinstance(nr, int) and 0 <= nr < len(vorher) and nr not in benutzt else None
                    if da:
                        benutzt.add(nr)
                    liste.append(self._angabe(f, x, da))
                for nr, x in enumerate(vorher):
                    if nr not in benutzt and a.automatisch(x["quelle"]):
                        raise Meldung("%s: Angaben aus Wikidata bitte als „falsch“ kennzeichnen statt entfernen, sonst kommen sie wieder." % WORT[f])
                if liste:
                    r[f] = liste
                else:
                    r.pop(f, None)
            if all(n["status"] == a.ABGELEHNT for n in r.get("namen", [])):
                raise Meldung("Mindestens ein Name muss stehen bleiben.")
            if r == alt:
                return {"geaendert": False, **self.ort(kennung)}
            self._ablegen(index, teile, datei, r)
            self.frueher.setdefault(kennung, []).append(alt)
            return {"geaendert": True, **self.ort(kennung), "warnungen": self.warnungen(r)}

    def neu(self, d):
        with self.sperre:
            index, teile = self.teile()
            if d.get("teil") not in teile:
                raise Meldung("Bitte wählen, wohin der Ort gehört.")
            namen = [self._angabe("namen", {"name": d.get("name"), "sprache": d.get("sprache") or "de", "quelle": d.get("quelle"), "status": a.GEPRUEFT}, None)]
            o = {"id": "ARI%07d" % index["naechste"], "namen": namen,
                 "art": self._angabe("art", {"wert": d.get("art"), "quelle": d.get("quelle"), "status": a.GEPRUEFT}, None)}
            gleich = [x["id"] for x in self.alle().values() if not d.get("trotzdem") and any(n["name"].casefold() == namen[0]["name"].casefold() for n in x["namen"])]
            if gleich:
                raise Meldung("Den Namen gibt es schon: %s. Ist es ein anderer Ort, setz den Haken bei „Trotzdem anlegen“." % ", ".join(
                    "%s (%s)" % (hauptname(self.alle()[k]), self.alle()[k].get("art", {}).get("wert", "")) for k in gleich[:4]))
            index["naechste"] += 1
            self._ablegen(index, {**teile, d["teil"]: teile[d["teil"]] + [o]}, d["teil"], o)
            return self.ort(o["id"])

    def loesche(self, kennung):
        with self.sperre:
            index, teile = self.teile()
            o = self.alle().get(kennung)
            if not o or not eigener(o):
                raise Meldung("Nur selbst angelegte Orte kann man löschen.")
            unten = [hauptname(x) for x in self.alle().values() if any(r["id"] == kennung for r in x.get("oberorte", []))]
            if unten:
                raise Meldung("Zu diesem Ort gehören noch andere: " + ", ".join(unten[:5]))
            datei = next(d for d, orte in teile.items() if o in orte)
            self._ablegen(index, teile, datei, None, kennung)
            self.frueher.pop(kennung, None)
            return {}

    def zurueck(self, kennung):
        with self.sperre:
            if not self.frueher.get(kennung):
                raise Meldung("Hier gibt es nichts rückgängig zu machen.")
            index, teile = self.teile()
            datei = next(d for d, orte in teile.items() if any(o["id"] == kennung for o in orte))
            self._ablegen(index, teile, datei, self.frueher[kennung][-1])
            self.frueher[kennung].pop()
            return self.ort(kennung)

    def _ablegen(self, index, teile, datei, neu, weg=None):
        orte = [neu if neu and o["id"] == neu["id"] else o for o in teile[datei] if o["id"] != weg]
        fehler = a.pruefe([o for d, l in teile.items() for o in (orte if d == datei else l)])
        if fehler:
            text = fehler[0]
            if "Zeitraum falsch" in text:
                text = "Das Ende liegt vor dem Anfang. Bitte die Jahre prüfen."
            elif "Kreis" in text:
                text = "Das geht nicht: Der Ort würde über Umwege zu sich selbst gehören."
            elif "fehlt" in text and "Oberort" in text:
                text = "Den Ort bei „Gehört zu“ gibt es nicht. Bitte aus der Liste wählen."
            raise Meldung(text)
        ablage = self.wurzel / "sicherungen"
        ablage.mkdir(exist_ok=True)
        name = pathlib.Path(datei).stem
        zeit = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        (ablage / ("%s-%s.json" % (name, zeit))).write_bytes((self.wurzel / datei).read_bytes())
        for alt in sorted(ablage.glob(name + "-*.json"))[:-100]:
            alt.unlink()
        titel = next(t["titel"] for t in index["teile"] if t["datei"] == datei)
        a.speichere(name, titel, orte, index, self.wurzel)
        self._stand = None

    def warnungen(self, o):
        alle, r = self.alle(), []
        for ref in o.get("oberorte", []):
            oben = alle.get(ref["id"], {}).get("besteht", {})
            if ref["status"] == a.ABGELEHNT:
                continue
            if ref.get("von") and oben.get("von") and ref["von"] + "~" < oben["von"]:
                r.append("„%s“ gab es laut Datenbank erst später als %s." % (hauptname(alle[ref["id"]]), ref["von"][:4]))
            if ref.get("bis") and oben.get("bis") and ref["bis"] > oben["bis"] + "~":
                r.append("„%s“ gab es laut Datenbank %s nicht mehr." % (hauptname(alle[ref["id"]]), ref["bis"][:4]))
        return r


class Web(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    bestand = None

    def log_message(self, *_):
        pass

    def _sende(self, daten, typ, status=200):
        self.send_response(status)
        for k, v in (("Content-Type", typ + "; charset=utf-8"), ("Content-Length", str(len(daten))),
                     ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(daten)

    def _json(self, wert, status=200):
        self._sende(json.dumps(wert, ensure_ascii=False).encode(), "application/json", status)

    def _tu(self, arbeit):
        # nur vom eigenen Rechner und nur von der eigenen Seite
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] not in ("localhost", "127.0.0.1"):
            return self._json({"fehler": "Nicht erlaubt."}, 403)
        try:
            arbeit()
        except Meldung as e:
            self._json({"fehler": str(e)}, 400)
        except ConnectionError:
            self.close_connection = True
        except Exception as e:
            traceback.print_exc()
            self._json({"fehler": "Unerwarteter Fehler: %s: %s" % (type(e).__name__, e)}, 500)

    def do_GET(self):
        self._tu(self._get)

    def do_POST(self):
        self._tu(self._post)

    def _get(self):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            self._sende((HIER / "bearbeiten.html").read_bytes(), "text/html")
        elif u.path == "/api/suche":
            self._json({**self.bestand.suche(q.get("q", ""), q.get("nur", ""), min(int(q.get("n", 300)), 300), q.get("s", "de")),
                        "teile": {t["datei"]: t["titel"] for t in a.uebersicht(self.bestand.wurzel)["teile"]}, "sprachen": a.SPRACHEN})
        elif u.path == "/api/ort":
            self._json(self.bestand.ort(q.get("id", ""), q.get("s", "de")))
        elif u.path == "/api/kette":
            self._json(self.bestand.kette(q.get("id", ""), q.get("s", "de")))
        else:
            self._json({"fehler": "Nicht gefunden."}, 404)

    def _post(self):
        roh = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.headers.get("X-Ariadne") != "1":
            return self._json({"fehler": "Nicht erlaubt."}, 403)
        d = json.loads(roh)
        if self.path == "/api/ort":
            self._json(self.bestand.speichere(d["id"], d["ort"], d["stand"]))
        elif self.path == "/api/neu":
            self._json(self.bestand.neu(d))
        elif self.path == "/api/loeschen":
            self._json(self.bestand.loesche(d["id"]))
        elif self.path == "/api/zurueck":
            self._json(self.bestand.zurueck(d["id"]))
        else:
            self._json({"fehler": "Nicht gefunden."}, 404)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads, allow_reuse_address = True, False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ordner", type=pathlib.Path, default=a.WURZEL)
    p.add_argument("--port", type=int, default=8770)
    p.add_argument("--still", action="store_true")
    w = p.parse_args()
    adresse = "http://localhost:%d" % w.port
    try:
        server = Server(("127.0.0.1", w.port), Web)
    except OSError:
        print("Die Seite läuft vermutlich schon: " + adresse)
        return w.still or webbrowser.open(adresse)
    Web.bestand = Bestand(w.ordner)
    print("Ariadne Datenbank: %s\nDieses Fenster offen lassen. Zum Beenden schließen." % adresse, flush=True)
    if not w.still:
        webbrowser.open(adresse)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
