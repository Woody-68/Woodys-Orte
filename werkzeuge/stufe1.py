"""Stufe 1: Erde, Kontinente, heutige Staaten aus Wikidata (CC0).

Aufruf: python werkzeuge/stufe1.py [--neu]   (--neu fragt Wikidata neu, sonst gilt der Zwischenspeicher)
Mehrfach aufrufbar: Geprüftes, Abgelehntes und selbst Eingetragenes bleibt, gelöscht wird nie.
"""
import sys
import ariadne as a

ERDE = "Q2"
# Wikidata trennt „Ozeanien“ und „Australien und Ozeanien“; hier ist es ein Erdteil.
KONTINENTE = ["Q15", "Q51", "Q48", "Q46", "Q49", "Q55643", "Q18"]
GLEICH = {"Q538": "Q55643", "Q3960": "Q55643"}
UMSTRITTEN = {"Q865", "Q1246", "Q219060"}  # Taiwan, Kosovo, Palästina
# Den Ländercode führt Wikidata bei Niederlande und Dänemark nicht so, dass die Abfrage sie findet.
ZUSATZ = {"Q55": "NL", "Q35": "DK"}
OHNE = {"Q29999"}  # Königreich der Niederlande: umfasst auch die Karibikinseln, sonst doppelt
# Kontrolle: die 193 Mitglieder der Vereinten Nationen, dazu Vatikan, Palästina, Taiwan, Kosovo
SOLL = set("""AF AL DZ AD AO AG AR AM AU AT AZ BS BH BD BB BY BE BZ BJ BT BO BA BW BR BN BG BF BI CV KH CM CA CF TD CL CN CO
KM CG CD CR CI HR CU CY CZ DK DJ DM DO EC EG SV GQ ER EE SZ ET FJ FI FR GA GM GE DE GH GR GD GT GN GW GY HT HN HU IS IN ID IR
IQ IE IL IT JM JP JO KZ KE KI KP KR KW KG LA LV LB LS LR LY LI LT LU MG MW MY MV ML MT MH MR MU MX FM MD MC MN ME MA MZ MM NA
NR NP NL NZ NI NE NG MK NO OM PK PW PA PG PY PE PH PL PT QA RO RU RW KN LC VC WS SM ST SA SN RS SC SL SG SK SI SB SO ZA SS ES
LK SD SR SE CH SY TJ TZ TH TL TG TO TT TN TR TM TV UG UA AE GB US UY UZ VU VE VN YE ZM ZW VA PS TW XK""".split())

# Es gilt der Anfang des heutigen Staates, Vorgänger folgen in Stufe 2.
# Gewählt wird nur unter Jahren, die Wikidata nennt; sonst bleibt der Anfang offen.
WAHL = {
    "Q159": ("1991-12-25", "1263 meint das Großfürstentum Moskau"),
    "Q1028": ("1956-03-02", "789 meint das Reich der Idrisiden"),
    "Q218": ("1877-05-10", "1330 meint das Fürstentum Walachei"),
    "Q244": ("1966-11-30", "1623 liegt in der Kolonialzeit"),
    "Q916": ("1975-11-11", "1992 meint nur den neuen Staatsnamen"),
    "Q754": ("1962-08-31", "1976 meint nur die Republik"),
    "Q1044": ("1961-04-27", "1971 meint nur die Republik"),
    "Q826": ("1965-07-26", "1968 meint nur die Republik"),
    "Q760": ("1979-02-22", "1967 war das Land noch nicht unabhängig"),
    "Q817": ("1961-06-19", "1991 meint das Ende der irakischen Besetzung"),
    "Q574": ("2002-05-20", "1975 folgte die Besetzung durch Indonesien"),
    "Q858": ("1946-04-17", "1920 meint das Königreich Syrien"),
}
OFFEN = {
    "Q28": "1000 meint das Königreich Ungarn", "Q851": "1727 meint den ersten saudischen Staat",
    "Q846": "1870 meint die Zeit vor der Unabhängigkeit",
}
STAATEN = """SELECT DISTINCT ?s ?iso WHERE {
 { ?s p:P31 ?m. ?m ps:P31 wd:Q3624078. } UNION { ?s p:P463 ?m. ?m ps:P463 wd:Q1065. }
 FILTER NOT EXISTS { ?m pq:P582 ?e } FILTER NOT EXISTS { ?s wdt:P576 ?x } ?s wdt:P297 ?iso. }"""


def beginn(q, x):
    """Anfang des heutigen Staates. Hilfsangabe ist „souveräner Staat seit“ (P31)."""
    alt = a.besteht(q, x) or {"quelle": a.WD + q + "#P31", "status": a.UNGEPRUEFT}
    gegruendet = {a.datum(a.wert(y)) for y in a.aussagen(x, "P571")} - {None}
    souveraen = {a.spanne(y).get("von") for y in a.aussagen(x, "P31") if a.wert(y)["id"] == "Q3624078"} - {None}
    von, grund = alt.get("von"), None
    if q in WAHL:
        von, grund = WAHL[q]
        if von not in gegruendet | souveraen:
            raise SystemExit("Nichts gespeichert. %s: Wikidata nennt %s nicht mehr." % (q, von))
    elif q in OFFEN:
        von, grund = None, OFFEN[q]
    elif len(souveraen) == 1:
        s = next(iter(souveraen))
        if not von or s.startswith(von):  # nichts Eindeutiges, oder dasselbe Jahr genauer
            von = s
    andere = sorted((gegruendet | souveraen) - {von} - ({von[:4], von[:7]} if von else set()))
    hinweis = "; ".join(h for h in (grund, andere and "Wikidata nennt %s%s" % ("auch " if von else "", ", ".join(andere))) if h)
    if not von and not hinweis:
        return None
    r = {"von": von, "hinweis": hinweis, "quelle": a.WD + q + ("#P571" if von in gegruendet or not von else "#P31"), "status": a.UNGEPRUEFT}
    return {k: v for k, v in r.items() if v}


def baue(frisch, melden=print):
    codes = {z["s"]["value"].rsplit("/", 1)[1]: z["iso"]["value"] for z in a.frage(STAATEN, frisch)}
    codes = {q: c for q, c in {**codes, **ZUSATZ}.items() if q not in OHNE}
    if sorted(codes.values()) != sorted(SOLL):
        raise SystemExit("Nichts gespeichert. Staatenliste weicht ab: fehlt %s, zu viel %s" % (
            sorted(SOLL - set(codes.values())), sorted(q for q, c in codes.items() if c not in SOLL or list(codes.values()).count(c) > 1)))
    staaten = list(codes)
    e = a.eintraege([ERDE] + KONTINENTE + staaten, frisch, melden)
    folge = [ERDE] + KONTINENTE + sorted(staaten, key=lambda q: e[q]["labels"].get("de", {"value": q})["value"])
    for q in folge:
        x = e[q]
        art = "Planet" if q == ERDE else "Kontinent" if q in KONTINENTE else "Staat"
        o = {"wikidata": q, "gov": sorted({a.wert(g) for g in a.aussagen(x, "P2503")}),
             "art": {"wert": art, "quelle": a.WD + q + "#P31", "status": a.UNGEPRUEFT}, "namen": a.namen(q, x)}
        if q in UMSTRITTEN:
            o["art"]["hinweis"] = "Wird nicht von allen Staaten anerkannt"
        if art == "Kontinent":
            o["oberorte"] = [{"id": ERDE, "quelle": a.WD + q, "status": a.UNGEPRUEFT}]
        if art == "Staat":
            teile = list(dict.fromkeys(GLEICH.get(k, k) for k in (a.wert(c)["id"] for c in a.aussagen(x, "P30", True))))
            o["oberorte"] = [{"id": k, "quelle": a.WD + q + "#P30", "status": a.UNGEPRUEFT} for k in teile if k in KONTINENTE]
            if len(o["oberorte"]) > 1:
                for ref in o["oberorte"]:
                    ref["hinweis"] = "Liegt auf mehreren Kontinenten"
            o["besteht"], o["lage"] = beginn(q, x), a.lage(q, x)
        yield q, x, {k: v for k, v in o.items() if v}


def laufe(wurzel=a.WURZEL, frisch=False, melden=print):
    e, neu = {}, []
    for q, x, o in baue(frisch, melden):
        e[q] = x
        neu.append(o)
    return a.uebernimm("welt", "Erde, Kontinente, heutige Staaten", neu, e, wurzel, melden)


if __name__ == "__main__":
    laufe(frisch="--neu" in sys.argv)
