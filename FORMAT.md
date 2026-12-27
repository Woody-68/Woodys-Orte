# Ariadne Datenbank: Datenformat (Fassung 1, Stand 27.12.2026)

JSON, UTF-8, ein Ort je Zeile, damit Änderungen auf GitHub lesbar bleiben.

| Feld | Bedeutung |
|---|---|
| `id` | feste Kennung `ARI` + 7 Ziffern, wird nie neu vergeben |
| `wikidata`, `gov` | fremde Kennungen, `gov` ist eine Liste |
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
je Staat eine Datei für Provinzen/Bezirke/Kreise, je Region eine für Gemeinden und Dörfer.

`sprachen/<teil>/<sprache>.json`: `{"namen": {"ARI0000001": "Terra"}}`, je Teil und Sprache eine Datei, damit das Plugin
nur die eigene Sprache lädt (Anzahl der Namen in `index.json`). Automatisch aus Wikidata, nie von Hand ändern.
Ein geprüfter oder eigener Name beim Ort geht vor. Fehlt der Name in einer Sprache, gilt der Hauptname.

## Neu holen
`python werkzeuge/stufe1.py`, danach `python werkzeuge/stufe2.py` (mit `--neu` frisch von Wikidata). Kennungen bleiben gleich.
Stufe 2 nimmt auf, was Wikidata als historischen Staat, Königreich, Grafschaft, Herrschaft usw. führt und deutsch benennt.
Nicht dabei: was vor Christus endete. Zugehörigkeiten, die zeitlich nicht passen, und heutige Staaten ohne Jahre fallen weg.

## Bearbeiten
`Ariadne bearbeiten.bat` öffnet eine Seite im Browser (`werkzeuge/bearbeiten.py`), nur auf dem eigenen Rechner.
Vor jedem Speichern kommt eine Kopie nach `sicherungen/` (die letzten 100). Geändertes braucht eine eigene Quelle.
Der erste Name in der Liste ist der Hauptname. `#ARI0000001` an der Adresse öffnet diesen Ort.
Selbst angelegte Orte haben kein `wikidata`; nur sie kann man auf der Seite löschen.
