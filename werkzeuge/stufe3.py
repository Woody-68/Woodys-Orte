"""Stufe 3: Länder, Regionen, Kreise und Bezirke, Land für Land. Bisher: Tschechien.

Aufruf: python werkzeuge/stufe3.py [--neu]   (erst nach stufe1.py und stufe2.py)
Wikidata (CC0) ist die Hauptquelle. Die Listen der deutschen Wikipedia (CC BY-SA 4.0) ergänzen Bezirke, die dort fehlen,
und sagen, zu welchem politischen Bezirk ein Gerichtsbezirk gehörte (Stand 1910).
"""
import re, sys
import ariadne as a
import stufe2

BOEHMEN, MAEHREN, SCHLESIEN = "Q42585", "Q2670751", "Q298874"
LAENDER = {"Q10860611": "Land", "Q10860596": "Land", "Q10860593": "Land", "Q81040715": "Land", "Q81224389": "Land",
           "Q1991965": "Gliedstaat", "Q3496079": "Gliedstaat", "Q39193": "Historisches Land", "Q43266": "Historisches Land",
           "Q315432": "Reichsgau", "Q9305739": "Regierungsbezirk", "Q15437433": "Regierungsbezirk", "Q15437426": "Regierungsbezirk",
           "Q12060243": "Kreis"}
GEBIET = {BOEHMEN, MAEHREN, SCHLESIEN, "Q10860611", "Q10860596", "Q10860593", "Q81040715", "Q81224389"}
KLASSEN = {"Q38911": "Region", "Q548611": "Bezirk", "Q20724764": "Region", "Q12769662": "Region",
           "Q95675149": "Politischer Bezirk", "Q691899": "Kreis"}
OHNE = {"Q125763535"}  # Bezirk Bielitz ist bei Wikidata doppelt, genommen wird Q18201542 (mit Artikel)
# Welches Land folgte wann? (Jahre aus Wikidata: Bestand dieser Länder)
FOLGE = {BOEHMEN: [(BOEHMEN, None, "1918"), ("Q10860611", "1918", "1948")],
         MAEHREN: [(MAEHREN, None, "1918"), ("Q10860596", "1918", "1928"), ("Q10860593", "1928", "1948")],
         SCHLESIEN: [(SCHLESIEN, None, "1918"), ("Q81040715", "1918", "1928"), ("Q10860593", "1928", "1948")]}
LISTEN = {"Liste der Gerichtsbezirke in Böhmen": BOEHMEN, "Liste der Gerichtsbezirke in Mähren": MAEHREN,
          "Liste der Gerichtsbezirke in Schlesien": SCHLESIEN}
BEZIRKSLISTEN = {"Liste der Bezirke in Böhmen": BOEHMEN, "Liste der Bezirke in Mähren": MAEHREN,
                 "Liste der Bezirke und Statutarstädte im Herzogtum Ober- und Niederschlesien": SCHLESIEN}
VERWEIS = re.compile(r"\[\[([^]|]+)(?:\|([^]]*))?\]\]")


# ---- Tabellen der Wikipedia
def sauber(zelle):
    zelle = re.sub(r"<ref.*?(</ref>|/>)|<[^>]+>|\{\{[^}]*\}\}|'''?|&shy;", "", zelle, flags=re.S)
    return " ".join(VERWEIS.sub(lambda m: m.group(2) or m.group(1), zelle).replace("&nbsp;", " ").split())


def tabelle(text):
    """Zeilen der sortierbaren Tabellen: je Zelle (Ziel des ersten Verweises, Text)."""
    zeilen = []
    for t in re.findall(r'\{\| class="wikitable.*?\n\|\}', text, re.S):
        for z in re.split(r"\n\|-[^\n]*", t[:-3]):
            zellen = []
            for c in re.split(r"\n\||\|\|", "\n" + z.strip())[1:]:
                c = re.sub(r'^\s*(?:(?:style|align|class)\s*=\s*(?:"[^"]*"|[\w:;-]+)\s*)+\|', "", c)
                ziel = VERWEIS.search(c)
                zellen.append((ziel.group(1) if ziel else None, sauber(c)))
            if len(zellen) > 3:
                zeilen.append(zellen)
    return zeilen


def vergleich(name):
    """Zum Wiederfinden trotz kleiner Unterschiede in der Schreibweise. Gespeichert wird immer das Original."""
    name = re.sub(r"\(.*?\)|\bBezirk\b|\bGerichtsbezirk\b|\b[Ss]oudní okres\b|\b[Pp]olitický okres\b", " ", name).casefold()
    return re.sub(r"[^\w]+", "", re.sub(r"\bsankt\b", "", name).replace("ß", "ss").replace("ú", "u").replace("ů", "u"))


def landfolge(land, jahre, quelle):
    """Zu welchem Land gehörte ein Bezirk aus der Liste? Ohne Endjahr nur das Kronland, das die Liste nennt."""
    von, bis = (jahre or {}).get("von"), (jahre or {}).get("bis")
    r = []
    for q, ab, ende in FOLGE[land]:
        if (von and von > ende) or (ab and (not bis or bis <= ab)):
            continue
        spanne = {"von": max(filter(None, (ab, von)), default=None), "bis": min(filter(None, (ende, bis)))}
        r.append({"id": q, **{k: v for k, v in spanne.items() if v}, "quelle": quelle, "status": a.UNGEPRUEFT})
    return r


# ---- Orte
def zugehoerig(q, x, da):
    r = {}
    for p in ("P131", "P361", "P17"):
        for y in a.aussagen(x, p):
            ziel, spanne = a.wert(y)["id"], a.spanne(y)
            if ziel == q or ziel not in da or (p != "P131" and r):
                continue
            if stufe2.getrennt(da[q], da[ziel]) or (spanne and stufe2.getrennt(spanne, da[ziel])):
                continue
            r[(ziel, spanne.get("von"), spanne.get("bis"))] = {
                "id": ziel, **spanne, "quelle": a.WD + q + "#" + p, "status": a.UNGEPRUEFT}
    liste = list(r.values())
    return [v for v in liste if not any(stufe2.genauer(w, v) for w in liste)]


def aus_liste(schluessel, namen, art, quelle, **mehr):
    fest = {"quelle": quelle, "status": a.UNGEPRUEFT}
    o = {"schluessel": schluessel, "namen": [{"name": n, "sprache": s, **fest} for n, s in namen if n], "art": {"wert": art, **fest}, **mehr}
    return {k: v for k, v in o.items() if v}


def baue(frisch, melden, wurzel):
    vorhanden = {o["wikidata"]: o.get("besteht") for t in ("welt", "historische-staaten")
                 for o in a.lies(wurzel / "daten" / (t + ".json"))["orte"] if o.get("wikidata")}
    arten = dict(LAENDER)
    treffer = {k: a.suche_klasse(k, frisch) for k in list(KLASSEN) + ["Q15687338"]}
    e = a.eintraege({q for t in treffer.values() for q in t} | set(LAENDER), frisch, melden)
    in_ = lambda q: {a.wert(y)["id"] for p in ("P131", "P17") for y in a.aussagen(e[q], p)}
    for k, art in KLASSEN.items():
        for q in treffer[k]:
            passt = in_(q) & GEBIET if k in ("Q95675149", "Q691899") else k in ("Q38911", "Q548611") or "Q213" in in_(q) or \
                "P131" in e[q]["claims"] and not re.search("Košic|Žilin|Prešov|Bystri|Bratislav|Nitr|sloven", a.bezeichnung(e[q], "cs") or "", re.I)
            if passt and q not in OHNE and q not in vorhanden and (a.bezeichnung(e[q], "de") or a.bezeichnung(e[q], "cs")):
                arten.setdefault(q, art)
    if "Q1085" in arten:
        arten["Q1085"] = "Stadt"
    seiten = a.wikipedia(list(LISTEN) + list(BEZIRKSLISTEN), frisch=frisch)

    # Politische Bezirke: Listenzeile -> Wikidata oder eigener Schlüssel
    bezirke, listenorte, jahre, ober_land = {}, {}, {}, {}
    nach_name = {}
    for q, art in arten.items():
        if art == "Politischer Bezirk":
            for s in ("de", "cs"):
                n = a.bezeichnung(e[q], s)
                for g in in_(q) & {BOEHMEN, MAEHREN, SCHLESIEN} if n else ():
                    nach_name.setdefault((g, s, vergleich(n)), set()).add(q)
    ziele = a.wikipedia({z[0][0] for l in BEZIRKSLISTEN for z in tabelle(seiten[l]["text"]) if (z[0][0] or "").startswith("Bezirk ")}, frisch=frisch)
    for l, land in BEZIRKSLISTEN.items():
        for z in tabelle(seiten[l]["text"]):
            (ziel, de), cs = z[0], z[1][1]
            if "(Stadt)" in de or any(c[1] == "Statutarstadt" for c in z[:4]):
                continue  # Städte kommen mit Stufe 4
            ort = re.sub(r"\s*\(.*", "", de)
            q = ziele.get(ziel, {}).get("q")
            if not q or q in treffer["Q548611"]:  # manche Titel führen zum heutigen Okres
                q = next((min(m) for m in (nach_name.get((land, "de", vergleich(ort))), nach_name.get((land, "cs", vergleich(cs)))) if m and len(m) == 1), None)
            quelle = seiten[l]["quelle"]
            if q:
                if q not in e:
                    e.update(a.eintraege([q], frisch))
                arten[q] = "Politischer Bezirk"
            else:
                q = "Bezirk %s (%s)" % (ort, {BOEHMEN: "Böhmen", MAEHREN: "Mähren", SCHLESIEN: "Schlesien"}[land])
                listenorte[q] = aus_liste(q, [("Bezirk " + ort, "de"), ("Politický okres " + cs if cs else "", "cs")], "Politischer Bezirk", quelle)
            m = next((m for c in z for m in [re.fullmatch(r"\((\d{4})\s*–\s*(\d{4})\)", c[1])] if m), None)
            seit = re.search(r"\(seit (\d{4})\)", de)
            if m or seit:
                jahre[q] = ({"von": m.group(1), "bis": m.group(2)} if m else {"von": seit.group(1)}) | {"quelle": quelle, "status": a.UNGEPRUEFT}
            ober_land[q] = landfolge(land, jahre.get(q), quelle)
            for n in {vergleich(ort), vergleich(ziel or "") if (ziel or "").startswith("Bezirk ") else vergleich(ort)}:
                bezirke[(land, n)] = q

    # Gerichtsbezirke
    gerichte = {}
    for q in treffer["Q15687338"]:
        for s in ("de", "cs"):
            if a.bezeichnung(e[q], s):
                gerichte.setdefault((s, vergleich(a.bezeichnung(e[q], s))), set()).add(q)
    zeilen = [(l, z) for l in LISTEN for z in tabelle(seiten[l]["text"])]
    ziele = a.wikipedia({z[i][0] for _, z in zeilen for i in (0, 2, 3) if (z[i][0] or "").startswith(("Gerichtsbezirk ", "Bezirk "))}, frisch=frisch)
    ober_liste, offen, tschechisch = {}, [], {}
    for l, z in zeilen:
        land, quelle = LISTEN[l], seiten[l]["quelle"]
        (ziel, de), cs = z[0], z[1][1]
        polit = z[3] if land == SCHLESIEN else z[2]
        q = ziele.get(ziel, {}).get("q") if (ziel or "").startswith("Gerichtsbezirk ") else None
        if q and q not in treffer["Q15687338"]:
            q = None  # Weiterleitung auf den politischen Bezirk
        ober = [ziele[polit[0]]["q"]] if ziele.get(polit[0], {}).get("q") in arten and "," not in polit[1] else []
        for n in [] if ober else [polit[0] or ""] + polit[1].split(","):
            t = bezirke.get((land, vergleich(n)))
            if not t:
                w = nach_name.get((land, "de", vergleich(n)), set())
                t = min(w) if len(w) == 1 else None
            if t and t not in ober and "(Stadt)" not in n:
                ober.append(t)
        if not q:
            kandidaten = {k for s, n in (("de", de), ("cs", cs)) for k in gerichte.get((s, vergleich(n)), ())
                          if {a.wert(y)["id"] for y in a.aussagen(e[k], "P131")} & set(ober)}
            q = min(kandidaten) if len(kandidaten) == 1 else None
        if q:
            if q not in e:
                e.update(a.eintraege([q], frisch))
            arten[q] = "Gerichtsbezirk"
            tschechisch[q] = (cs, quelle)
        else:
            q = "Gerichtsbezirk %s (%s)" % (re.sub(r"\s*\(.*", "", de), {BOEHMEN: "Böhmen", MAEHREN: "Mähren", SCHLESIEN: "Schlesien"}[land])
            listenorte[q] = aus_liste(q, [("Gerichtsbezirk " + de, "de"), ("Soudní okres " + cs if cs else "", "cs")], "Gerichtsbezirk", quelle)
        if ober:
            ober_liste[q] = [{"id": t, "quelle": quelle, "status": a.UNGEPRUEFT, "hinweis": "Stand 1910"} for t in ober]
        else:
            offen.append("%s -> %s" % (de, polit[1]))

    # Landkreise im Sudetenland
    titel = {t for k in ("Ehemaliger Landkreis in Böhmen", "Ehemaliger Landkreis in Mähren") for t in a.kategorie(k, frisch=frisch)}
    regierung = {"Troppau": "Q9305739", "Aussig": "Q15437433", "Eger": "Q15437426"}
    for t, s in sorted(a.wikipedia(titel, frisch=frisch).items()):
        if t not in titel or not s["q"] or s["q"] in arten:
            continue
        text = sauber(s["text"][:4000])
        m = re.search(r"(?:zwischen|von|in den Jahren)(?: den Jahren)? (19[34]\d) (?:und|bis) (1945)", text)
        rb = {r for r in re.findall(r"\[\[Regierungsbezirk (\w+)", s["text"]) if r in regierung}
        if s["q"] not in e:
            e.update(a.eintraege([s["q"]], frisch))
        arten[s["q"]] = "Landkreis"
        fest = {"quelle": s["quelle"], "status": a.UNGEPRUEFT}
        if m:
            jahre[s["q"]] = {"von": m.group(1), "bis": m.group(2), **fest}
        if len(rb) == 1:
            ober_liste[s["q"]] = [{"id": regierung[rb.pop()], **fest}]
        elif not rb:
            ober_liste[s["q"]] = [{"id": "Q7318", **fest}]  # Deutsches Reich

    # Bestand: Wikidata, sonst die Liste
    da = dict(vorhanden)
    for q in list(arten) + list(listenorte):
        b = stufe2.zeitraum(q, e[q]) if q in arten else None
        j = jahre.get(q)
        if j and not (b and ("von" in b or "bis" in b)):
            b = j
        elif j and any(b.get(f, j[f])[:4] != j[f] for f in ("von", "bis") if f in j):
            b["hinweis"] = "; ".join(h for h in (b.get("hinweis"), "Wikipedia-Liste nennt %s bis %s" % (j.get("von", "?"), j.get("bis", "?"))) if h)
        da[q] = b
    neu = []
    for q in sorted(arten, key=lambda q: (list(dict.fromkeys(list(LAENDER.values()) + list(KLASSEN.values()) + ["Gerichtsbezirk", "Landkreis", "Stadt"])).index(arten[q]),
                                          a.bezeichnung(e[q], "de") or a.bezeichnung(e[q], "cs"), int(q[1:]))):
        x, ober = e[q], zugehoerig(q, e[q], da)
        ober += [r for r in ober_liste.get(q, []) if r["id"] not in {o["id"] for o in ober}]
        if arten[q] == "Gerichtsbezirk":  # undatiert ist hier nur der politische Bezirk sinnvoll, nicht der heutige Okres
            ober = [r for r in ober if arten.get(r["id"]) != "Bezirk"]
        if arten[q] == "Landkreis":  # gab es nur im Deutschen Reich
            ober = [r for r in ober if r["id"] != "Q33946"]
        ober = ober or ober_land.get(q, [])
        namen = a.namen(q, x)
        if q in tschechisch and tschechisch[q][0] and not any(n["sprache"] == "cs" for n in namen):
            namen.append({"name": "Soudní okres " + tschechisch[q][0], "sprache": "cs", "quelle": tschechisch[q][1], "status": a.UNGEPRUEFT})
        o = {"wikidata": q, "gov": sorted({a.wert(g) for g in a.aussagen(x, "P2503")}),
             "art": {"wert": arten[q], "quelle": a.WD + q + "#P31", "status": a.UNGEPRUEFT}, "namen": namen, "oberorte": ober, "besteht": da[q], "lage": a.lage(q, x)}
        neu.append({k: v for k, v in o.items() if v})
    for q, o in sorted(listenorte.items()):
        o["oberorte"] = ober_land.get(q, []) + ober_liste.get(q, [])
        neu.append({k: v for k, v in {**o, "besteht": da[q]}.items() if v})
    if offen:
        melden("Gerichtsbezirke ohne gefundenen politischen Bezirk: " + "; ".join(offen))
    return neu, {q: e[q] for q in arten}


def laufe(wurzel=a.WURZEL, frisch=False, melden=print):
    neu, e = baue(frisch, melden, wurzel)
    stufe2.ohne_kreise([{**o, "wikidata": o.get("wikidata") or o["schluessel"], "oberorte": o.get("oberorte", [])} for o in neu], melden)
    neu = [{k: v for k, v in o.items() if v} for o in neu]
    return a.uebernimm("tschechien", "Tschechien: Länder, Kreise, Bezirke", neu, e, wurzel, melden)


if __name__ == "__main__":
    laufe(frisch="--neu" in sys.argv)
