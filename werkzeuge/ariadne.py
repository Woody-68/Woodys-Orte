"""Gemeinsames für die Skripte der Ariadne Datenbank: Abfragen, Zusammenführen, Prüfen, Schreiben."""
import collections, datetime, hashlib, json, pathlib, re, time, urllib.error, urllib.parse, urllib.request

WURZEL = pathlib.Path(__file__).resolve().parent.parent
ZWISCHEN = WURZEL / "werkzeuge" / "_zwischen"
KENNUNG = "AriadneDatenbank/0.1 (private genealogy; python-urllib)"
PAUSE = 1.0  # Sekunden zwischen zwei Anfragen
GEPRUEFT, UNGEPRUEFT, ABGELEHNT = "geprüft", "ungeprüft", "abgelehnt"
WD = "https://www.wikidata.org/wiki/"
WP = "https://de.wikipedia.org/w/index.php"
MERKMALE = {"P31", "P17", "P30", "P131", "P361", "P571", "P576", "P625", "P1365", "P1366", "P1448", "P1705", "P2503"}
# Höchstens 50, mehr erlaubt Wikidata je Anfrage nicht. „mul“ heißt: gilt in allen Sprachen mit lateinischer Schrift
SPRACHEN = """de en fr es pt pt-br it nl ca ga da sv nb fi et lv lt is lb pl cs sk hu sl hr sr bs mk bg ro sq el tr
ru uk be ka hy he yi ar fa hi vi id ja ko zh la eo""".split()
LATEINISCH = set("de en fr es pt pt-br it nl ca ga da sv nb fi et lv lt is lb pl cs sk hu sl hr bs ro sq tr vi id la eo".split())
DATUM = re.compile(r"\d{4}(-\d\d(-\d\d)?)?$")


# ---- Abfragen
def hole(adresse, frisch=False, merken=True):
    """Antwort als JSON; liegt sie schon im Zwischenspeicher, ohne neue Anfrage."""
    datei = ZWISCHEN / (hashlib.sha1(adresse.encode()).hexdigest() + ".json")
    if datei.exists() and not frisch:
        return json.loads(datei.read_text("utf-8"))
    for versuch in range(4):
        time.sleep(PAUSE)
        warte = 5 * 2 ** versuch
        try:
            anfrage = urllib.request.Request(adresse, headers={"User-Agent": KENNUNG})
            with urllib.request.urlopen(anfrage, timeout=60) as antwort:
                daten = json.load(antwort)
            if "error" not in daten:
                if not merken:
                    return daten
                ZWISCHEN.mkdir(exist_ok=True)
                datei.write_text(json.dumps(daten, ensure_ascii=False), "utf-8")
                return daten
            if daten["error"].get("code") != "maxlag":
                raise RuntimeError(daten["error"])
        except urllib.error.HTTPError as fehler:
            if fehler.code not in (429, 500, 502, 503, 504):
                raise
            warte = max(warte, int(fehler.headers.get("Retry-After") or 0)) if \
                (fehler.headers.get("Retry-After") or "0").isdigit() else warte
        if warte > 120:
            raise RuntimeError("Wikidata bittet um eine lange Pause (%d s). Später neu starten." % warte)
        time.sleep(warte)
    raise RuntimeError("Wikidata antwortet nicht: " + adresse[:120])


def suche_klasse(klasse, frisch=False):
    """Kennungen aller Einträge einer Art; viel schneller als SPARQL."""
    liste, ab = [], 0
    while ab is not None:
        d = hole("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": "haswbstatement:P31=" + klasse, "srlimit": 500, "sroffset": ab,
            "srnamespace": 0, "format": "json", "maxlag": 5}), frisch)
        liste += [x["title"] for x in d["query"]["search"]]
        ab = d.get("continue", {}).get("sroffset")
    return liste


def kategorie(name, sprache="de", frisch=False):
    """Titel aller Artikel einer Wikipedia-Kategorie (höchstens 500)."""
    d = hole("https://%s.wikipedia.org/w/api.php?" % sprache + urllib.parse.urlencode({
        "action": "query", "list": "categorymembers", "cmtitle": "Kategorie:" + name, "cmnamespace": 0, "cmlimit": 500, "format": "json", "maxlag": 5}), frisch)
    return [x["title"] for x in d["query"]["categorymembers"]]


def wikipedia(titel, sprache="de", frisch=False):
    """{Titel: {"q": Wikidata, "quelle": Link auf genau diese Fassung, "text": Wikitext}}, Weiterleitungen aufgelöst."""
    r, titel = {}, sorted(set(titel))
    for i in range(0, len(titel), 40):
        d = hole("https://%s.wikipedia.org/w/api.php?" % sprache + urllib.parse.urlencode({
            "action": "query", "prop": "revisions|pageprops", "rvprop": "content|ids", "rvslots": "main", "ppprop": "wikibase_item",
            "redirects": 1, "titles": "|".join(titel[i:i + 40]), "format": "json", "formatversion": 2, "maxlag": 5}), frisch)["query"]
        von = {}
        for x in d.get("normalized", []) + d.get("redirects", []):
            von.setdefault(x["to"], []).append(x["from"])
        for s in d["pages"]:
            if "revisions" in s:
                x = {"q": s.get("pageprops", {}).get("wikibase_item"), "quelle": WP + "?oldid=%d" % s["revisions"][0]["revid"],
                     "text": s["revisions"][0]["slots"]["main"]["content"]}
                for name in [s["title"]] + von.get(s["title"], []):
                    r[name] = x
    return r


def frage(sparql, frisch=False):
    d = hole("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(sparql), frisch)
    return d["results"]["bindings"]


def eintraege(kennungen, frisch=False, melden=lambda text: None):
    """Einträge aus Wikidata. Gespeichert wird je Eintrag nur, was gebraucht wird.

    Wikidata kürzt zu große Antworten ohne Fehlermeldung, darum wird Fehlendes nachgeholt."""
    alle, offen = {}, []
    for q in sorted(set(kennungen), key=lambda q: int(q[1:])):
        datei = ZWISCHEN / (q + ".json")
        x = json.loads(datei.read_text("utf-8")) if datei.exists() and not frisch else {}
        if x.get("sprachen") == SPRACHEN:
            alle[q] = x
        else:
            offen.append(q)
    menge = 50
    while offen:
        melden("noch %d Einträge zu holen" % len(offen))
        teil = offen[:menge]
        d = hole("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode({
            "action": "wbgetentities", "ids": "|".join(teil), "languages": "|".join(SPRACHEN), "redirects": "no",
            "props": "labels|aliases|claims", "format": "json", "maxlag": 5}), True, False)
        da = {q: merke(q, x) for q, x in d["entities"].items() if q in teil and "claims" in x}
        if not da:
            raise RuntimeError("Wikidata liefert nichts zu " + ", ".join(teil))
        alle.update(da)
        menge = max(10, min(50, len(da) + 5))
        offen = [q for q in offen if q not in da]
    return alle


def merke(q, x):
    x = {"sprachen": SPRACHEN, "labels": {s: v for s, v in (x.get("labels") or {}).items()},
         "aliases": {s: v for s, v in (x.get("aliases") or {}).items() if s == "de"},
         "claims": {p: [{k: v for k, v in a.items() if k in ("mainsnak", "rank", "qualifiers")} for a in l]
                    for p, l in x["claims"].items() if p in MERKMALE}}
    ZWISCHEN.mkdir(exist_ok=True)
    (ZWISCHEN / (q + ".json")).write_text(json.dumps(x, ensure_ascii=False), "utf-8")
    return x


# ---- Wikidata lesen
def wert(aussage):
    return aussage["mainsnak"].get("datavalue", {}).get("value")


def aussagen(eintrag, merkmal, beste=False):
    """Alle nicht verworfenen Aussagen; mit beste nur die bevorzugten, falls es welche gibt."""
    alle = [a for a in eintrag["claims"].get(merkmal, []) if a["rank"] != "deprecated" and wert(a)]
    return beste and [a for a in alle if a["rank"] == "preferred"] or alle


def datum(w):
    """Wikidata-Zeit als 1918, 1918-10 oder 1918-10-28; Ungenaueres und v. Chr. bleibt offen."""
    if not w or w["precision"] < 9 or w["time"][0] != "+" or len(w["time"].split("-")[0]) != 5:
        return None
    return "-".join(w["time"][1:].split("T")[0].split("-")[:w["precision"] - 8])


def spanne(aussage):
    k = aussage.get("qualifiers", {})
    r = {feld: datum(k[p][0].get("datavalue", {}).get("value"))
         for feld, p in (("von", "P580"), ("bis", "P582")) if p in k}
    return {feld: t for feld, t in r.items() if t}


def besteht(q, eintrag):
    """Anfang und Ende nur, wenn die Quelle EINEN besten Wert nennt; alles andere steht im Hinweis."""
    r, hinweise = {}, []
    for feld, merkmal, wort in (("von", "P571", "Anfang"), ("bis", "P576", "Ende")):
        texte = lambda liste: sorted({datum(wert(a)) for a in liste} - {None})
        beste, alle = texte(aussagen(eintrag, merkmal, True)), texte(aussagen(eintrag, merkmal))
        if len(beste) == 1:
            r[feld] = beste[0]
        andere = [t for t in alle if t != r.get(feld)]
        if andere:
            hinweise.append("%s: Wikidata nennt %s%s" % (wort, "auch " if feld in r else "mehrere Jahre, keines gewählt: ",
                                                         ", ".join(andere)))
    if not r and not hinweise:
        return None
    if hinweise:
        r["hinweis"] = "; ".join(hinweise)
    return {**r, "quelle": WD + q + ("#P571" if "P571" in eintrag["claims"] else "#P576"), "status": UNGEPRUEFT}


def lage(q, eintrag):
    orte = aussagen(eintrag, "P625", True)
    if not orte:
        return None
    w = wert(orte[0])
    return {"breite": round(w["latitude"], 5), "laenge": round(w["longitude"], 5),
            "quelle": WD + q + "#P625", "status": UNGEPRUEFT}


def namen(q, eintrag, sprachen=("de", "cs", "en")):
    liste, da = [], set()

    def dazu(name, sprache, quelle, **mehr):
        name = " ".join(name.split())
        schluessel = (name, sprache, mehr.get("von"), mehr.get("bis"))
        if schluessel not in da:
            da.add(schluessel)
            liste.append({"name": name, "sprache": sprache, **mehr, "quelle": quelle, "status": UNGEPRUEFT})
    for s in sprachen:
        if bezeichnung(eintrag, s):
            dazu(bezeichnung(eintrag, s), s, WD + q)
    eigene = {wert(a)["language"] for a in aussagen(eintrag, "P1705")} | set(sprachen)
    for merkmal in ("P1448", "P1705"):
        for a in aussagen(eintrag, merkmal):
            if wert(a)["language"] in eigene:
                dazu(wert(a)["text"], wert(a)["language"], WD + q + "#" + merkmal, **spanne(a))
    # derselbe Name mit Zeitraum sagt mehr als ohne
    datiert = {(n["name"], n["sprache"]) for n in liste if "von" in n or "bis" in n}
    liste = [n for n in liste if "von" in n or "bis" in n or n["quelle"] == WD + q or (n["name"], n["sprache"]) not in datiert]
    for a in eintrag.get("aliases", {}).get("de", []):
        if len(a["value"]) > 3 and a["value"][0].isalpha() and (a["value"], "de") not in {(n["name"], n["sprache"]) for n in liste}:
            dazu(a["value"], "de", WD + q, hinweis="weiterer Name")
    return liste


# ---- Zusammenführen: Geprüftes, Abgelehntes und Eigenes bleibt
def automatisch(quelle):
    """Hat ein Skript die Angabe geholt? Skripte nennen Wikidata oder eine feste Fassung (oldid) der Wikipedia."""
    return (quelle or "").startswith((WD, WP + "?oldid="))


def geschuetzt(angabe):
    return bool(angabe) and (angabe.get("status") != UNGEPRUEFT or not automatisch(angabe.get("quelle")))


def _ueberlappt(eins, zwei):
    return (eins.get("von") or "0") <= (zwei.get("bis") or "9") + "~" and (zwei.get("von") or "0") <= (eins.get("bis") or "9") + "~"


def _inhalt(angabe):
    return {k: v for k, v in (angabe or {}).items() if k not in ("status", "quelle", "hinweis", "geprueft_am")}


def verbinde(alt, neu, melden=lambda text: None):
    """Neuer Stand eines Ortes. alt wird nicht verändert."""
    r = {**alt, "gov": sorted(set(alt.get("gov", [])) | set(neu.get("gov", [])))}
    if not r["gov"]:
        del r["gov"]
    for feld in ("art", "besteht", "lage"):
        if geschuetzt(alt.get(feld)):
            if neu.get(feld) and _inhalt(neu[feld]) != _inhalt(alt[feld]):
                melden("%s, %s: bleibt %s, Wikidata nennt %s" % (alt["id"], feld, _inhalt(alt[feld]), _inhalt(neu[feld])))
        elif neu.get(feld):
            r[feld] = neu[feld]
        else:
            r.pop(feld, None)  # die Quelle nennt es nicht mehr
    for feld, schluessel in (("namen", ("name", "sprache")), ("oberorte", ("id",))):
        fest = [a for a in alt.get(feld, []) if geschuetzt(a)]
        gleich = lambda a, b: all(a[s] == b[s] for s in schluessel) and _ueberlappt(a, b)
        dazu = []
        for a in neu.get(feld, []):
            treffer = [f for f in fest if gleich(a, f)]
            if not treffer:
                dazu.append(a)
            elif all(_inhalt(f) != _inhalt(a) and f["status"] == GEPRUEFT for f in treffer):
                melden("%s, %s: bleibt %s, Wikidata nennt %s" % (alt["id"], feld, _inhalt(treffer[0]), _inhalt(a)))
        # Die Reihenfolge bleibt: Der erste Name ist der Hauptname
        stelle = lambda x: tuple(x[s] for s in schluessel) + (x.get("von"),)
        folge = []
        for a in alt.get(feld, []):
            if a in fest:
                folge.append(a)
            else:
                ersatz = next((d for d in dazu if stelle(d) == stelle(a)), None)
                if ersatz:
                    dazu.remove(ersatz)
                    folge.append(ersatz)
        if folge or dazu:
            r[feld] = folge + dazu
        else:
            r.pop(feld, None)
    return {k: r[k] for k in ("id", "wikidata", "schluessel", "gov", "art", "namen", "oberorte", "besteht", "lage") if k in r} | \
        {k: v for k, v in r.items() if k not in ("id", "wikidata", "schluessel", "gov", "art", "namen", "oberorte", "besteht", "lage")}


# ---- Dateien
def lies(datei):
    return json.loads(datei.read_text("utf-8")) if datei.exists() else None


def uebersicht(wurzel=WURZEL):
    return lies(wurzel / "index.json") or {"name": "Ariadne Datenbank", "format": 1, "lizenz": "CC BY-SA 4.0",
                                           "naechste": 1, "teile": []}


def _schreibe(datei, text):
    neben = datei.with_suffix(".teil")
    neben.write_text(text, "utf-8", newline="\n")
    neben.replace(datei)


def speichere(teil, titel, orte, index, wurzel=WURZEL, heute=None):
    """Schreibt daten/<teil>.json (ein Ort je Zeile) und die Übersicht. Sagt, ob sich etwas geändert hat."""
    text = '{"format":1,"orte":[\n' + ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in orte) + "\n]}\n"
    summe = hashlib.sha256(text.encode()).hexdigest()
    alt = next((t for t in index["teile"] if t["datei"] == "daten/%s.json" % teil), None)
    neu = {"datei": "daten/%s.json" % teil, "titel": titel, "orte": len(orte), "sha256": summe,
           "stand": alt["stand"] if alt and alt["sha256"] == summe else (heute or datetime.date.today().isoformat())}
    index["teile"] = sorted([t for t in index["teile"] if t is not alt] + [neu], key=lambda t: t["datei"])
    (wurzel / "daten").mkdir(exist_ok=True)
    _schreibe(wurzel / "daten" / (teil + ".json"), text)
    _schreibe(wurzel / "index.json", json.dumps(index, ensure_ascii=False, indent=1) + "\n")
    return not alt or alt["sha256"] != summe


def bezeichnung(eintrag, sprache):
    x = eintrag["labels"].get(sprache) or (eintrag["labels"].get("mul") if sprache in LATEINISCH else None)
    return x and " ".join(x["value"].split())


def speichere_sprachen(teil, eintraege_nach_id, index, wurzel=WURZEL):
    """Je Sprache eine Datei: Kennung -> Name. Nur aus Wikidata, Eigenes steht beim Ort und geht vor."""
    ordner = wurzel / "sprachen" / teil
    ordner.mkdir(parents=True, exist_ok=True)
    zahl = {}
    for s in SPRACHEN:
        namen = {k: bezeichnung(e, s) for k, e in sorted(eintraege_nach_id.items())}
        namen = {k: n for k, n in namen.items() if n}
        if namen:
            zahl[s] = len(namen)
            text = '{"format":1,"sprache":"%s","quelle":"Wikidata (CC0)","namen":{\n' % s + ",\n".join(
                json.dumps(k) + ":" + json.dumps(n, ensure_ascii=False) for k, n in namen.items()) + "\n}}\n"
            _schreibe(ordner / (s + ".json"), text)
    index.setdefault("sprachen", {})[teil] = zahl


def uebernimm(teil, titel, neu, eintraege_q, wurzel=WURZEL, melden=print):
    """Führt neue Orte (mit Wikidata-Kennungen als Oberorte) mit dem Bestand zusammen und speichert."""
    index = uebersicht(wurzel)
    andere = [o for t in index["teile"] if t["datei"] != "daten/%s.json" % teil for o in lies(wurzel / t["datei"])["orte"]]
    alt = (lies(wurzel / "daten" / (teil + ".json")) or {"orte": []})["orte"]
    kennung = {o[f]: o["id"] for f in ("wikidata", "schluessel") for o in andere + alt if o.get(f)}
    ergebnis = {o["id"]: o for o in alt}
    fremd = {o["id"] for o in andere}
    for o in neu:  # schluessel: Name in einer Wikipedia-Liste, falls Wikidata den Ort (noch) nicht kennt
        k = next((kennung[o[f]] for f in ("wikidata", "schluessel") if o.get(f) in kennung), None)
        if k in fremd:
            raise SystemExit("%s steht schon in einer anderen Datei: %s" % (o["namen"][0]["name"], k))
        if not k:
            k = "ARI%07d" % index["naechste"]
            index["naechste"] += 1
        kennung.update({o[f]: k for f in ("wikidata", "schluessel") if o.get(f)})
    for o in neu:
        for ref in o.get("oberorte", []):
            ref["id"] = kennung[ref["id"]]
        fest = {f: o[f] for f in ("wikidata", "schluessel") if o.get(f)}
        k = kennung[next(iter(fest.values()))]
        ergebnis[k] = verbinde({**ergebnis.get(k, {"id": k}), **fest}, o, melden)
    da = {kennung[o.get("wikidata") or o["schluessel"]] for o in neu}
    for o in alt:
        if o["id"] not in da and (o.get("wikidata") or o.get("schluessel")):
            melden("%s (%s): nicht mehr in der Abfrage, bleibt erhalten" % (o["id"], o.get("wikidata") or o["schluessel"]))
    orte = sorted(ergebnis.values(), key=lambda o: o["id"])
    fehler = pruefe(andere + orte)
    if fehler:
        raise SystemExit("Nichts gespeichert, %d Fehler:\n" % len(fehler) + "\n".join(fehler[:20]))
    speichere_sprachen(teil, {o["id"]: eintraege_q[o["wikidata"]] for o in orte if o.get("wikidata") in eintraege_q}, index, wurzel)
    geaendert = speichere(teil, titel, orte, index, wurzel)
    melden("%s: %d Orte, %s, %d Sprachen" % (titel, len(orte), "geändert" if geaendert else "unverändert", len(index["sprachen"][teil])))
    return orte


def pruefe(orte):
    """Liste der Fehler in den Daten, leer wenn alles stimmt."""
    fehler, nach = [], {}
    for o in orte:
        if not re.fullmatch(r"ARI\d{7}", o["id"]) or o["id"] in nach:
            fehler.append("Kennung falsch oder doppelt: " + o["id"])
        nach[o["id"]] = o
        if not o.get("namen"):
            fehler.append(o["id"] + ": kein Name")
    for f in ("wikidata", "schluessel"):
        q = collections.Counter(o[f] for o in orte if o.get(f))
        fehler += ["%s doppelt: %s" % (f, x) for x in q if q[x] > 1]
    for o in orte:
        for a in o.get("namen", []) + o.get("oberorte", []) + [o[f] for f in ("art", "besteht", "lage") if f in o]:
            if a.get("status") not in (GEPRUEFT, UNGEPRUEFT, ABGELEHNT) or not a.get("quelle"):
                fehler.append("%s: Status oder Quelle fehlt: %s" % (o["id"], a))
            zeiten = [a[f] for f in ("von", "bis") if f in a]
            if not all(DATUM.match(t) for t in zeiten) or (len(zeiten) == 2 and zeiten[0] > zeiten[1] + "~"):
                fehler.append("%s: Zeitraum falsch: %s" % (o["id"], a))
        weg, offen = set(), [o["id"]]
        while offen:
            for a in nach.get(offen.pop(), {}).get("oberorte", []):
                if a["id"] not in nach:
                    fehler.append("%s: Oberort %s fehlt" % (o["id"], a["id"]))
                elif a["id"] == o["id"]:
                    fehler.append(o["id"] + ": gehört im Kreis zu sich selbst")
                elif a["id"] not in weg:
                    weg.add(a["id"]); offen.append(a["id"])
    return fehler
