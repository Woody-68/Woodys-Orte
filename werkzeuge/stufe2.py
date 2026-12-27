"""Stufe 2: historische Staaten (Reiche, Königreiche, Herzogtümer, Grafschaften …) aus Wikidata (CC0).

Aufruf: python werkzeuge/stufe2.py [--neu]   (erst nach stufe1.py)
Aufgenommen wird, was Wikidata als historischen Staat o. ä. führt und einen deutschen Namen hat.
werkzeuge/karte_kennungen.json: zusätzliche Wikidata-Kennungen aus der Geschichtskarte Cliopatria (CC BY 4.0),
daraus nur die Kennungen, keine Jahre.
"""
import json, re, sys
import ariadne as a

# Klasse in Wikidata -> Art; die erste passende gilt, wenn der Name nichts sagt
KLASSEN = {
    "Q20521456": "Kurfürstentum",
    "Q463742": "Hochstift", "Q1366274": "Erzstift", "Q27492289": "Markgrafschaft", "Q20856058": "Landgrafschaft", "Q2991489": "Pfalzgrafschaft",
    "Q708751": "Reichsabtei", "Q203688": "Reichsabtei", "Q24305436": "Fürstabtei", "Q131401": "Kalifat", "Q254978": "Freie Stadt",
    "Q13218276": "Freie Stadt", "Q1454036": "Standesherrschaft", "Q12356456": "Vizekönigreich", "Q671370": "Generalgouvernement",
    "Q20724789": "Generalgouvernement", "Q20724791": "Generalgouvernement", "Q62825": "Republik", "Q914425": "Signoria", "Q853309": "Beylik",
    "Q5402094": "Königreich", "Q174834": "Herrschaft",
    "Q57318": "Reichsstadt", "Q165116": "Großherzogtum", "Q154547": "Herzogtum", "Q691981": "Herzogtum",
    "Q417175": "Königreich", "Q48349": "Kaiserreich", "Q208500": "Fürstentum", "Q1336152": "Fürstenstaat", "Q353344": "Grafschaft",
    "Q12759805": "Sultanat", "Q331644": "Khanat", "Q189898": "Emirat", "Q133156": "Kolonie", "Q164142": "Protektorat", "Q133442": "Stadtstaat",
    "Q170156": "Staatenbund", "Q190967": "Kreuzfahrerstaat", "Q472538": "Republik", "Q1010624": "Republik", "Q217177": "Taifa-Königreich",
    "Q681026": "Kronland", "Q196068": "Herrschaft", "Q1371288": "Vasallenstaat", "Q1250464": "Reich", "Q26830017": "Territorium",
    "Q1621034": "Territorium", "Q26879769": "historischer Staat", "Q113136497": "historischer Staat", "Q50068795": "historischer Staat",
    "Q12857432": "historischer Staat", "Q99541706": "historischer Staat", "Q26879763": "historischer Staat",
    "Q107230986": "historischer Staat", "Q3024240": "historischer Staat"}
OHNE = {"Q188800"}  # Personalunion: kein Staat, sondern zwei
WORT = re.compile(r"\b(Großherzogtum|Erzherzogtum|Herzogtum|Kurfürstentum|Königreich|Kaiserreich|Kaisertum|Fürsterzbistum|Fürstbistum|Hochstift|"
                  r"Erzstift|Reichsabtei|Reichsstift|Fürststift|Fürstabtei|Fürstpropstei|Fürstentum|Markgrafschaft|Landgrafschaft|Burggrafschaft|Pfalzgrafschaft|Grafschaft|"
                  r"Reichsstadt|Herrschaft|Republik|Freistaat|Sultanat|Khanat|Emirat|Kalifat|Protektorat|Kolonie|Oberamt|Pflegamt|Vogteiamt|Amt)\b")
GEMEINT = {"Kaisertum": "Kaiserreich", "Freistaat": "Republik", "Reichsstift": "Reichsabtei", "Fürststift": "Fürstabtei"}
# Wer als Mitglied geführt wird, gehörte dazu: Klasse -> das Ganze
MITGLIED = {"Q26830017": "Q12548", "Q57318": "Q12548", "Q26879769": "Q154741", "Q113136497": "Q151624"}
KONTINENTE = {"Q15", "Q51", "Q48", "Q46", "Q49", "Q55643", "Q18"}
GLEICH = {"Q538": "Q55643", "Q3960": "Q55643"}


def vor_christus(x):
    enden = [a.wert(y)["time"] for y in a.aussagen(x, "P576", True) or a.aussagen(x, "P571", True)]
    return bool(enden) and all(t[0] == "-" for t in enden)


def art(x, klassen):
    m = WORT.search(a.bezeichnung(x, "de"))
    return GEMEINT.get(m.group(1), m.group(1)) if m else next(w for k, w in KLASSEN.items() if k in klassen)


def zeitraum(q, x):
    b = a.besteht(q, x)
    if b and b.get("von") and b.get("bis") and b["von"] > b["bis"] + "~":
        text = "Wikidata nennt Anfang %s nach Ende %s" % (b.pop("von"), b.pop("bis"))
        b["hinweis"] = "; ".join(h for h in (text, b.get("hinweis")) if h)
    return b


def getrennt(eins, zwei):
    """Gab es die beiden sicher nicht gleichzeitig?"""
    e, z = eins or {}, zwei or {}
    return bool(e.get("bis") and z.get("von") and e["bis"] + "~" < z["von"] or z.get("bis") and e.get("von") and z["bis"] + "~" < e["von"])


def oberorte(q, x, da, heute):
    """da: {Kennung: Bestand} aller Orte. heute: die Staaten aus Stufe 1."""
    r = {}

    def dazu(ziel, quelle, spanne):
        if ziel == q or ziel not in da:
            return
        if ziel not in KONTINENTE:
            if getrennt(da[q], da[ziel]) or (spanne and getrennt(spanne, da[ziel])):
                return
            # heutige Staaten nur, wenn die Zeit wirklich passt; Wikidata meint sonst die heutige Lage
            if ziel in heute and not spanne:
                return
        schluessel = (ziel, spanne.get("von"), spanne.get("bis"))
        if schluessel not in r:
            r[schluessel] = {"id": ziel, **spanne, "quelle": a.WD + q + "#" + quelle, "status": a.UNGEPRUEFT}
    for y in a.aussagen(x, "P31"):
        if a.wert(y)["id"] in MITGLIED:
            dazu(MITGLIED[a.wert(y)["id"]], "P31", a.spanne(y))
    for p in ("P131", "P361", "P17", "P30"):
        for y in a.aussagen(x, p, p == "P30"):
            dazu(GLEICH.get(a.wert(y)["id"], a.wert(y)["id"]), p, a.spanne(y) if p != "P30" else {})
    # steht dasselbe auch mit Jahren da, zählt nur das
    datiert = {k[0] for k in r if k[1] or k[2]}
    liste = [v for k, v in r.items() if k[1] or k[2] or k[0] not in datiert]
    return [v for v in liste if not any(genauer(w, v) for w in liste)]


def genauer(eins, zwei):
    """Sagt eins dasselbe wie zwei, nur genauer (1804-08-11 statt 1804, oder mit Anfang)?"""
    laenge = lambda r: len(r.get("von", "")) + len(r.get("bis", ""))
    return eins["id"] == zwei["id"] and laenge(eins) > laenge(zwei) and all(
        f not in zwei or eins.get(f, "")[:4] == zwei[f][:4] for f in ("von", "bis"))


def ohne_kreise(orte, melden):
    """Wikidata lässt manchmal zwei Gebiete gegenseitig zueinander gehören: Solche Angaben fallen weg."""
    nach = {o["wikidata"]: o for o in orte}

    def erreicht(start, ziel):
        weg, offen = set(), [start]
        while offen:
            k = offen.pop()
            if k == ziel:
                return True
            if k not in weg:
                weg.add(k)
                offen += [r["id"] for r in nach.get(k, {}).get("oberorte", [])]
        return False
    zahl = 0
    weg = [(o, r) for o in orte for r in o.get("oberorte", []) if r["id"] in nach and erreicht(r["id"], o["wikidata"])]
    for o, r in weg:
        o["oberorte"].remove(r)
        zahl += 1
    if zahl:
        melden("%d Angaben im Kreis weggelassen" % zahl)


def laufe(wurzel=a.WURZEL, frisch=False, melden=print):
    welt = a.lies(wurzel / "daten" / "welt.json")["orte"]
    heute = {o["wikidata"]: o.get("besteht", {}) for o in welt}
    kandidaten = {z["s"]["value"].rsplit("/", 1)[1] for z in a.frage(
        'SELECT DISTINCT ?s WHERE{VALUES ?k{%s} ?s wdt:P31 ?k. ?s rdfs:label ?l FILTER(lang(?l)="de")}' % " ".join("wd:" + k for k in sorted(KLASSEN)), frisch)}
    kandidaten |= set(json.loads((a.WURZEL / "werkzeuge" / "karte_kennungen.json").read_text("utf-8")))
    e = a.eintraege(kandidaten - set(heute), frisch, melden)
    genommen, weg = {}, {}
    for q, x in e.items():
        klassen = [a.wert(y)["id"] for y in a.aussagen(x, "P31")]
        b = zeitraum(q, x)
        grund = "kein deutscher Name" if not a.bezeichnung(x, "de") else "kein Staat" if not set(klassen) & set(KLASSEN) else \
            "vor Christus" if vor_christus(x) else \
            "Personalunion" if set(klassen) & OHNE and "Q3024240" not in klassen or a.bezeichnung(x, "de").startswith("Personalunion") else \
            "Titel" if a.bezeichnung(x, "de").startswith(("Herzogin", "Herzog ", "Prinz", "Fürst ", "Graf ")) else None
        if grund:
            weg[grund] = weg.get(grund, 0) + 1
        else:
            genommen[q] = (x, klassen, b)
    melden("nicht aufgenommen: " + ", ".join("%s %d" % z for z in sorted(weg.items())))
    da = {**heute, **{q: b for q, (_, _, b) in genommen.items()}}
    neu = []
    for q in sorted(genommen, key=lambda q: (a.bezeichnung(genommen[q][0], "de"), int(q[1:]))):
        x, klassen, b = genommen[q]
        o = {"wikidata": q, "gov": sorted({a.wert(g) for g in a.aussagen(x, "P2503")}),
             "art": {"wert": art(x, klassen), "quelle": a.WD + q + "#P31", "status": a.UNGEPRUEFT}, "namen": a.namen(q, x),
             "oberorte": oberorte(q, x, da, set(heute) - KONTINENTE), "besteht": b, "lage": a.lage(q, x)}
        neu.append({k: v for k, v in o.items() if v})
    ohne_kreise(neu, melden)
    for o in neu:
        if not o.get("oberorte"):
            o.pop("oberorte", None)
    return a.uebernimm("historische-staaten", "Historische Staaten", neu, {q: g[0] for q, g in genommen.items()}, wurzel, melden)


if __name__ == "__main__":
    laufe(frisch="--neu" in sys.argv)
