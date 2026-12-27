import json, pathlib, shutil, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "werkzeuge"))
import ariadne as a
import bearbeiten as b
import stufe3 as s

LISTE = a.WP + "?oldid=1"


class Test(unittest.TestCase):
    def test_tabelle(self):
        t = s.tabelle('{| class="wikitable"\n! A\n|-\n| style=text-align:left | [[Bezirk Asch|Asch]] (seit 1868)\n| Aš || x\n| 1<ref>y</ref>\n|}')
        self.assertEqual(t, [[("Bezirk Asch", "Asch (seit 1868)"), (None, "Aš"), (None, "x"), (None, "1")]])

    def test_vergleich(self):
        self.assertEqual(s.vergleich("Bezirk Außig"), s.vergleich("Aussig"))
        self.assertEqual(s.vergleich("Sankt Joachimsthal"), s.vergleich("Bezirk Joachimsthal"))
        self.assertNotEqual(s.vergleich("Neuhaus"), s.vergleich("Neudek"))

    def folge(self, land, jahre):
        return [(r["id"], r.get("von"), r.get("bis")) for r in s.landfolge(land, jahre, "x")]

    def test_landfolge(self):
        self.assertEqual(self.folge(s.MAEHREN, {"von": "1920", "bis": "1938"}), [("Q10860596", "1920", "1928"), ("Q10860593", "1928", "1938")])
        self.assertEqual(self.folge(s.MAEHREN, {"von": "1862", "bis": "1938"})[0], (s.MAEHREN, "1862", "1918"))
        self.assertEqual(self.folge(s.BOEHMEN, None), [(s.BOEHMEN, None, "1918")])

    def test_automatisch(self):
        self.assertTrue(a.automatisch(LISTE) and a.automatisch(a.WD + "Q1#P31"))
        self.assertFalse(a.automatisch("https://de.wikipedia.org/wiki/Asch") or a.automatisch("Buch S. 3") or a.automatisch(None))

    def test_ohne_wikidata(self):
        t = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, t)
        ort = lambda name, **mehr: s.aus_liste("Bezirk X (Mähren)", [(name, "de")], "Politischer Bezirk", LISTE, **mehr)
        k = a.uebernimm("p", "P", [ort("Bezirk X")], {}, t, lambda x: None)[0]["id"]
        o = a.uebernimm("p", "P", [ort("Bezirk Xneu")], {}, t, lambda x: None)
        self.assertEqual([(x["id"], x["namen"][0]["name"]) for x in o], [(k, "Bezirk Xneu")])  # ungeprüft: Liste darf ändern
        self.assertRaises(b.Meldung, b.Bestand(t).loesche, k)
        # Geprüftes bleibt, und lernt Wikidata den Ort später kennen, bleibt die Kennung
        d = json.loads((t / "daten/p.json").read_text("utf-8")); d["orte"][0]["namen"][0]["status"] = a.GEPRUEFT
        (t / "daten/p.json").write_text(json.dumps(d), "utf-8")
        o = a.uebernimm("p", "P", [{**ort("Bezirk Y"), "wikidata": "Q5"}], {}, t, lambda x: None)
        self.assertEqual((len(o), o[0]["id"], o[0]["wikidata"], o[0]["namen"][0]["name"]), (1, k, "Q5", "Bezirk Xneu"))

    def test_daten(self):
        o = {x.get("wikidata"): x for x in a.lies(a.WURZEL / "daten/tschechien.json")["orte"]}
        n = {x["id"]: x["namen"][0]["name"] for t in ("tschechien", "historische-staaten", "welt") for x in a.lies(a.WURZEL / "daten" / (t + ".json"))["orte"]}
        ober = lambda q: [n[r["id"]] for r in o[q]["oberorte"]]
        self.assertEqual(ober("Q1803062"), ["Regierungsbezirk Eger"])  # Landkreis Asch
        self.assertEqual(ober("Q853777"), ["Königreich Böhmen", "Land Böhmen"])  # Bezirk Hohenelbe
        self.assertEqual(o["Q757240"]["art"]["wert"], "Bezirk")  # heutiger Okres, nicht der alte Bezirk
        for x in o.values():
            if x["art"]["wert"] == "Gerichtsbezirk":
                self.assertTrue(x.get("oberorte"), x["namen"][0]["name"])


if __name__ == "__main__":
    unittest.main()
