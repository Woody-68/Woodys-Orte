import json, pathlib, shutil, sys, tempfile, unittest
W = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W / "werkzeuge"))
import ariadne as a
import bearbeiten as b
import stufe1


class Test(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp()); (self.t / "daten").mkdir()
        stufe1.laufe(self.t, melden=lambda x: None)
        self.b = b.Bestand(self.t)
        self.id = {o["wikidata"]: o["id"] for o in self.b.alle().values()}
        self.addCleanup(shutil.rmtree, self.t)

    def form(self, q):
        d = self.b.ort(self.id[q]); o = json.loads(json.dumps(d["ort"]))
        for f in b.LISTEN:
            for nr, x in enumerate(o.get(f, [])):
                x["nr"] = nr
        return o, d["stand"]

    def test_datum(self):
        self.assertEqual([b.lies_datum(x) for x in ("28.10.1918", "10.1918", "1918", "1918-10-28", "301", "", None, "3. 9. 301")],
                         ["1918-10-28", "1918-10", "1918", "1918-10-28", "0301", None, None, "0301-09-03"])
        for x in ("31.2.1918", "13.1918", "bald", "2999", "0"):
            self.assertRaises(b.Meldung, b.lies_datum, x)

    def test_jahr_eintragen_und_neu_abrufen(self):
        o, s = self.form("Q28")
        self.assertIn(self.id["Q28"], [x["id"] for x in self.b.suche(nur="offen")["orte"]])
        o["besteht"].update(von="16.11.1918", status=a.GEPRUEFT)
        self.assertRaises(b.Meldung, self.b.speichere, self.id["Q28"], o, s)  # Quelle noch Wikidata
        o["besteht"]["quelle"] = "Ein Buch, S. 5"
        r = self.b.speichere(self.id["Q28"], o, s)
        self.assertEqual((r["geaendert"], r["ort"]["besteht"]["von"]), (True, "1918-11-16"))
        self.assertIn("geprueft_am", r["ort"]["besteht"])
        self.assertRaises(b.Meldung, self.b.speichere, self.id["Q28"], o, s)  # veralteter Stand
        stufe1.laufe(self.t, melden=lambda x: None)
        self.assertEqual(self.b.ort(self.id["Q28"])["ort"]["besteht"]["von"], "1918-11-16")
        self.assertNotIn(self.id["Q28"], [x["id"] for x in self.b.suche(nur="offen")["orte"]])
        self.assertEqual(len(list((self.t / "sicherungen").iterdir())), 1)

    def test_jahr_aus_dem_hinweis(self):
        o, s = self.form("Q45"); o["besteht"].update(von="1143-10-05", status=a.GEPRUEFT)
        self.assertEqual(self.b.speichere(self.id["Q45"], o, s)["ort"]["besteht"]["von"], "1143-10-05")

    def test_fehlender_bestand(self):
        o, s = self.form("Q35"); self.assertNotIn("besteht", o)
        o["besteht"] = {"von": "1849", "bis": "", "quelle": "Buch", "status": a.GEPRUEFT}
        self.assertEqual(self.b.speichere(self.id["Q35"], o, s)["ort"]["besteht"]["von"], "1849")

    def test_namen_und_reihenfolge(self):
        o, s = self.form("Q40"); vorher = [n["name"] for n in o["namen"]]
        o["namen"][-1]["status"] = a.GEPRUEFT; o["namen"][1]["status"] = a.ABGELEHNT
        o["namen"].append({"name": "Mein Name", "sprache": "de", "quelle": "Opa", "status": a.UNGEPRUEFT})
        self.b.speichere(self.id["Q40"], o, s)
        stufe1.laufe(self.t, melden=lambda x: None)
        d = self.b.ort(self.id["Q40"])
        self.assertEqual([n["name"] for n in d["ort"]["namen"]], vorher + ["Mein Name"])
        self.assertEqual(d["ort"]["namen"][1]["status"], a.ABGELEHNT)
        o, s = self.form("Q40"); del o["namen"][0]
        self.assertRaises(b.Meldung, self.b.speichere, self.id["Q40"], o, s)
        o, s = self.form("Q40"); del o["namen"][-1]
        self.assertEqual(len(self.b.speichere(self.id["Q40"], o, s)["ort"]["namen"]), len(vorher))

    def test_fehler_speichern_nichts(self):
        vor = (self.t / "daten/welt.json").read_bytes()
        for aendern in (lambda o: o["besteht"].update(bis="1900", quelle="x", status=a.GEPRUEFT),
                        lambda o: o["oberorte"].append({"id": o["id"], "quelle": "x", "status": a.GEPRUEFT}),
                        lambda o: o["oberorte"].append({"id": "ARI9999999", "quelle": "x", "status": a.GEPRUEFT}),
                        lambda o: o["lage"].update(breite="100", quelle="x"),
                        lambda o: [n.update(status=a.ABGELEHNT) for n in o["namen"]]):
            o, s = self.form("Q40"); aendern(o)
            self.assertRaises(b.Meldung, self.b.speichere, self.id["Q40"], o, s)
        self.assertEqual(vor, (self.t / "daten/welt.json").read_bytes())

    def test_zurueck_und_unveraendert(self):
        vor = (self.t / "daten/welt.json").read_bytes()
        o, s = self.form("Q40")
        self.assertFalse(self.b.speichere(self.id["Q40"], o, s)["geaendert"])
        o["lage"].update(breite="47,5", quelle="Karte", status=a.GEPRUEFT)
        self.b.speichere(self.id["Q40"], o, s)
        self.b.zurueck(self.id["Q40"])
        self.assertEqual(vor, (self.t / "daten/welt.json").read_bytes())
        self.assertRaises(b.Meldung, self.b.zurueck, self.id["Q40"])

    def test_sprachen(self):
        d = self.id["Q183"]
        self.assertEqual((self.b.name(self.b.alle()[d], "pt"), self.b.name(self.b.alle()[d], "de")), ("Alemanha", "Deutschland"))
        self.assertIn(d, [x["id"] for x in self.b.suche("Alemanha", sprache="pt")["orte"]])
        self.assertIn(self.id["Q145"], [x["id"] for x in self.b.suche("Unido", sprache="pt")["orte"]])
        self.assertEqual(self.b.kette(d, "pt")[self.id["Q46"]]["name"], "Europa")
        o, s = self.form("Q183"); o["namen"].append({"name": "Mein Alemanha", "sprache": "pt", "quelle": "Buch", "status": a.GEPRUEFT})
        self.b.speichere(d, o, s)
        self.assertEqual(self.b.name(self.b.alle()[d], "pt"), "Mein Alemanha")

    def test_neu_und_loeschen(self):
        vor = (self.t / "daten/welt.json").read_bytes()
        x = {"name": "Herrschaft Test", "art": "Herrschaft", "teil": "daten/welt.json", "quelle": "Buch"}
        self.assertRaises(b.Meldung, self.b.neu, {**x, "quelle": ""})
        self.assertRaises(b.Meldung, self.b.neu, {**x, "name": "Deutschland"})
        k = self.b.neu(x)["ort"]["id"]
        self.assertEqual(k, "ARI0000206")
        stufe1.laufe(self.t, melden=lambda x: None)
        self.assertIn(k, self.b.alle())
        self.assertRaises(b.Meldung, self.b.loesche, self.id["Q183"])
        self.b.loesche(k)
        self.assertEqual(vor, (self.t / "daten/welt.json").read_bytes())
        self.assertEqual(self.b.neu(x)["ort"]["id"], "ARI0000207")  # nie neu vergeben

    def test_kette(self):
        k = self.b.kette(self.id["Q159"])
        self.assertEqual({x["name"] for x in k.values()}, {"Russland", "Europa", "Asien", "Erde"})

    def test_suche(self):
        self.assertEqual(self.b.suche("Bundesrepublik Deu")["orte"][0]["name"], "Deutschland")
        self.assertEqual((self.b.suche()["gesamt"], self.b.suche(nur="offen")["anzahl"]), (205, 9))


if __name__ == "__main__":
    unittest.main()
