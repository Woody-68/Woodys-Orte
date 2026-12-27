# Ariadne Datenbank: Datenformat (Fassung 1, Stand 27.12.2026)

JSON, UTF-8, ein Ort je Zeile, damit Änderungen auf GitHub lesbar bleiben.

| Feld | Bedeutung |
|---|---|
| `id` | feste Kennung `ARI` + 7 Ziffern, wird nie neu vergeben |
| `wikidata`, `gov` | fremde Kennungen, `gov` ist eine Liste |
| `schluessel` | nur wo Wikidata den Ort nicht kennt: sein Name in der Wikipedia-Liste, damit das Skript ihn wiederfindet |
| `art` | `wert`: Staat, Königreich, Gemeinde … |
| `namen` | Liste: `name`, `sprache`, `von`, `bis` |
| `oberorte` | Liste: `id`, `von`, `bis`; gelten mehrere zugleich, zählt das kleinste Gebiet (Kontinent zuletzt) |
| `besteht` | `von`, `bis`: seit wann und bis wann es das Gebiet gab |
| `lage` | `breite`, `laenge` |

Jede Angabe hat zusätzlich `quelle` (Link), `status` und bei Bedarf `hinweis`.

- Datum: `1918`, `1918-10`, `1918-10-28`. `bis` ist der letzte gültige Zeitpunkt.
- Fehlendes bleibt weg, nie raten. Widersprüche stehen in `hinweis`, Status `ungeprüft`.
- `status` ist `geprüft`, `ungeprüft` oder `abgelehnt` (falsch, kommt nie wieder) und gilt für jede Angabe einzeln.
  Skripte ändern Geprüftes, Abgelehntes und Angaben mit eigener Quelle nie, auch nicht, wenn die Quelle etwas anderes sagt.

## Dateien
Übersicht (`index.json`: Teile, Stand, Prüfsumme), `welt.json`, `historische-staaten.json`,
je Staat eine Datei für Länder, Kreise und Bezirke (bisher `tschechien.json`), je Region eine für Gemeinden und Dörfer.

`sprachen/<teil>/<sprache>.json`: `{"namen": {"ARI0000001": "Terra"}}`, je Teil und Sprache eine Datei, damit das Plugin
nur die eigene Sprache lädt (Anzahl der Namen in `index.json`). Automatisch aus Wikidata, nie von Hand ändern.
Ein geprüfter oder eigener Name beim Ort geht vor. Fehlt der Name in einer Sprache, gilt der Hauptname.

## Neu holen
`python werkzeuge/stufe1.py`, danach `stufe2.py` und `stufe3.py` (mit `--neu` frisch von Wikidata). Kennungen bleiben gleich.
Stufe 2 nimmt auf, was Wikidata als historischen Staat, Königreich, Grafschaft, Herrschaft usw. führt und deutsch benennt.
Nicht dabei: was vor Christus endete. Zugehörigkeiten, die zeitlich nicht passen, und heutige Staaten ohne Jahre fallen weg.
Stufe 3 ergänzt Wikidata um Listen der deutschen Wikipedia. Die Quelle nennt dann die genaue Fassung (`oldid`).
`Stand 1910` heißt: So nennt es die Liste für 1910, seit wann und bis wann ist offen.

## Bearbeiten
`Ariadne bearbeiten.bat` öffnet eine Seite im Browser (`werkzeuge/bearbeiten.py`), nur auf dem eigenen Rechner.
Vor jedem Speichern kommt eine Kopie nach `sicherungen/` (die letzten 100). Geändertes braucht eine eigene Quelle.
Der erste Name in der Liste ist der Hauptname. `#ARI0000001` an der Adresse öffnet diesen Ort.
Selbst angelegte Orte haben weder `wikidata` noch `schluessel`; nur sie kann man auf der Seite löschen.
