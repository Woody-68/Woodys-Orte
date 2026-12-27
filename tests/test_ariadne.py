import copy, json, pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "werkzeuge"))
import ariadne as a
import stufe1

W = a.WD + "Q1"
U = lambda **k: {**k, "quelle": W, "status": a.UNGEPRUEFT}
G = lambda **k: {**k, "quelle": W, "status": a.GEPRUEFT}


def zeit(t, p, rang="normal"):
    return {"rank": rang, "mainsnak": {"datavalue": {"value": {"time": t, "precision": p}}}}


class Lesen(unittest.TestCase):
    def test_datum(self):
        d = lambda t, p: a.datum({"time": t, "precision": p})
        self.assertEqual([d("+1918-10-28T00:00:00Z", 11), d("+1918-10-00T00:00:00Z", 10), d("+1198-00-00T00:00:00Z", 9)],
                         ["1918-10-28", "1918-10", "1198"])
        self.assertEqual([d("+0900-00-00T00:00:00Z", 7), d("-0500-00-00T00:00:00Z", 9), d("-4540000000-00-00T00:00:00Z", 2)], [None] * 3)

    def test_nie_raten(self):
        viele = {"claims": {"P571": [zeit("+1905-06-07T", 11), zeit("+1814-05-17T", 11)]}}
        b = a.besteht("Q20", viele)
        self.assertNotIn("von", b)
        self.assertIn("1814-05-17, 1905-06-07", b["hinweis"])
        viele["claims"]["P571"][0]["rank"] = "preferred"
        self.assertEqual(a.besteht("Q20", viele)["von"], "1905-06-07")
        self.assertIsNone(a.besteht("Q20", {"claims": {}}))


class Schutz(unittest.TestCase):
    def test_geprueftes_bleibt(self):
        alt = {"id": "ARI0000001", "besteht": G(von="1920"), "art": U(wert="Staat"),
               "namen": [G(name="A", sprache="cs", von="1920", bis="1938"), U(name="Alt", sprache="de")], "oberorte": [G(id="ARI0000002", von="1920")]}
        neu = {"besteht": U(von="1918"), "art": U(wert="Reich"), "oberorte": [U(id="ARI0000002")],
               "namen": [U(name="A", sprache="cs", von="1919", bis="1938"), U(name="A", sprache="cs", von="1945", bis="1960"), U(name="Neu", sprache="de")]}
        vorher, meldungen = copy.deepcopy(alt), []
        r = a.verbinde(alt, neu, meldungen.append)
        self.assertEqual(alt, vorher)
        self.assertEqual((r["besteht"]["von"], r["art"]["wert"], r["oberorte"]), ("1920", "Reich", alt["oberorte"]))
        self.assertEqual([(n["name"], n.get("von")) for n in r["namen"]], [("A", "1920"), ("A", "1945"), ("Neu", None)])
        self.assertEqual(len(meldungen), 3)

    def test_abgelehntes_kommt_nicht_wieder(self):
        alt = {"id": "ARI0000001", "namen": [{**U(name="Falsch", sprache="de"), "status": a.ABGELEHNT}]}
        r = a.verbinde(alt, {"namen": [U(name="Falsch", sprache="de")]})
        self.assertEqual([n["status"] for n in r["namen"]], [a.ABGELEHNT])

    def test_eigene_quelle_bleibt(self):
        eigen = {"name": "Mundart", "sprache": "de", "quelle": "https://example.org", "status": a.UNGEPRUEFT}
        self.assertIn(eigen, a.verbinde({"id": "ARI0000001", "namen": [eigen]}, {"namen": [U(name="X", sprache="de")]})["namen"])

    def test_pruefe(self):
        o = lambda n, *oben, **k: {"id": "ARI000000%d" % n, "namen": [U(name="x", sprache="de")], "oberorte": [U(id="ARI000000%d" % i) for i in oben], **k}
        self.assertEqual(a.pruefe([o(1), o(2, 1)]), [])
        self.assertTrue(a.pruefe([o(1, 2), o(2, 1)]))
        self.assertTrue(a.pruefe([o(1, 9)]))
        self.assertTrue(a.pruefe([o(1), o(1)]))
        self.assertTrue(a.pruefe([o(1, besteht=U(von="1950", bis="1918"))]))
        self.assertEqual(a.pruefe([o(1, besteht=U(von="1918-05", bis="1918"))]), [])


class Echt(unittest.TestCase):
    """Mit den gespeicherten Antworten von Wikidata, in einem eigenen Ordner."""
    def test_zweimal_und_geprueft(self):
        with tempfile.TemporaryDirectory() as t:
            t, m = pathlib.Path(t), []
            stufe1.laufe(t, melden=m.append)
            eins = (t / "daten/welt.json").read_bytes(), (t / "index.json").read_bytes()
            stufe1.laufe(t, melden=m.append)
            self.assertEqual(eins, ((t / "daten/welt.json").read_bytes(), (t / "index.json").read_bytes()))
            self.assertIn("unverändert", m[-1])
            d = json.loads(eins[0]); at = next(o for o in d["orte"] if o["wikidata"] == "Q40")
            at["besteht"] = {"von": "1955-07-27", "quelle": at["besteht"]["quelle"], "status": a.GEPRUEFT}
            (t / "daten/welt.json").write_text(json.dumps(d, ensure_ascii=False), "utf-8")
            r = stufe1.laufe(t, melden=m.append)
            self.assertEqual(next(o for o in r if o["wikidata"] == "Q40")["besteht"]["von"], "1955-07-27")
            self.assertTrue(any("bleibt" in x and "1918-11-12" in x for x in m))
            self.assertEqual([o["id"] for o in r], [o["id"] for o in json.loads(eins[0])["orte"]])
            self.assertEqual(sum(o["art"]["wert"] == "Staat" for o in r), 197)
            von = {o["wikidata"]: o.get("besteht", {}).get("von") for o in r}
            self.assertEqual([von[q] for q in ("Q159", "Q1028", "Q183", "Q28", "Q20", "Q227", "Q34")],
                             ["1991-12-25", "1956-03-02", "1949-05-23", None, "1905-06-07", "1991-08-30", "1523-06-06"])
            self.assertTrue({"Q35", "Q55"} <= set(von) and "Q29999" not in von)


if __name__ == "__main__":
    unittest.main()
