import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "werkzeuge"))
import ariadne as a
import stufe2 as s


def x(name="Grafschaft X", **claims):
    def aussage(w):
        w, von, bis = w if isinstance(w, tuple) else (w, None, None)
        wert = {"id": w} if w[0] == "Q" else {"time": w, "precision": 9}
        k = {p: [{"datavalue": {"value": {"time": "+%s-00-00T" % j, "precision": 9}}}] for p, j in (("P580", von), ("P582", bis)) if j}
        return {"rank": "normal", "mainsnak": {"datavalue": {"value": wert}}, "qualifiers": k}
    return {"labels": {"de": {"value": name}}, "claims": {p: [aussage(w) for w in l] for p, l in claims.items()}}


class Test(unittest.TestCase):
    def ober(self, e, da, heute=()):
        return [(r["id"], r.get("von"), r.get("bis")) for r in s.oberorte("Q1", e, {"Q1": da.pop("Q1", None), **da}, set(heute))]

    def test_art(self):
        self.assertEqual([s.art(x(n), ["Q3024240"]) for n in ("Fürstentum Waldeck", "Freistaat Danzig", "Samo", "Großherzogtum Baden")],
                         ["Fürstentum", "Republik", "historischer Staat", "Großherzogtum"])

    def test_nicht_gleichzeitig(self):
        self.assertEqual(self.ober(x(P17=["Q9"]), {"Q1": {"bis": "1806"}, "Q9": {"von": "1871"}}), [])
        self.assertEqual(self.ober(x(P17=["Q9"]), {"Q1": {"bis": "1806"}, "Q9": {"von": "0962"}}), [("Q9", None, None)])

    def test_heutiger_staat_nur_mit_jahren(self):
        self.assertEqual(self.ober(x(P17=["Q183"]), {"Q183": {"von": "1949"}}, ["Q183"]), [])
        self.assertEqual(self.ober(x(P17=[("Q183", "1950", "1960")]), {"Q183": {"von": "1949"}}, ["Q183"]), [("Q183", "1950", "1960")])

    def test_mitglied_und_doppeltes(self):
        e = x(P31=[("Q26830017", "1198", "1806")], P361=[("Q12548", None, "1806")], P17=["Q12548"])
        self.assertEqual(self.ober(e, {"Q12548": {"von": "0962", "bis": "1806"}}), [("Q12548", "1198", "1806")])

    def test_kreise(self):
        orte = [{"wikidata": "Q1", "oberorte": [{"id": "Q2"}, {"id": "Q3"}]}, {"wikidata": "Q2", "oberorte": [{"id": "Q1"}]}, {"wikidata": "Q3"}]
        s.ohne_kreise(orte, lambda t: None)
        self.assertEqual([[r["id"] for r in o.get("oberorte", [])] for o in orte], [["Q3"], [], []])

    def test_verdrehte_jahre(self):
        b = s.zeitraum("Q1", x(P571=["+1500-00-00T"], P576=["+1400-00-00T"]))
        self.assertFalse({"von", "bis"} & set(b)); self.assertIn("1500", b["hinweis"])

    def test_vor_christus(self):
        self.assertTrue(s.vor_christus(x(P576=["-0100-00-00T"])))
        self.assertFalse(s.vor_christus(x(P571=["-0100-00-00T"], P576=["+0300-00-00T"])))


if __name__ == "__main__":
    unittest.main()
