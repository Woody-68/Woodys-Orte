"""Lesbare Übersicht zum Nachsehen: entwurf/<teil>.html (wird nicht veröffentlicht)."""
import html, sys
import ariadne as a

teil = sys.argv[1] if len(sys.argv) > 1 else "welt"
orte = a.lies(a.WURZEL / "daten" / (teil + ".json"))["orte"]
index = a.uebersicht()
TITEL = next(t["titel"] for t in index["teile"] if t["datei"] == "daten/%s.json" % teil)
name = {o["id"]: o["namen"][0]["name"] for t in index["teile"] for o in a.lies(a.WURZEL / t["datei"])["orte"]}
E = html.escape


def tag(t):
    return ".".join(str(int(x)) for x in reversed(t.split("-"))) if t else ""


def zeile(o):
    b = o.get("besteht", {})
    hinweis = "; ".join(x for x in (b.get("hinweis"), o["art"].get("hinweis")) if x)
    art = "offen" if o["art"]["wert"] not in ("Planet", "Kontinent") and "von" not in b else "hinweis" if hinweis else ""
    weitere = ", ".join(dict.fromkeys(n["name"] for n in o["namen"][1:] if n["name"] != o["namen"][0]["name"]))
    seit = tag(b.get("von")) or ("offen" if art == "offen" else "")
    return ('<tr class="%s"><td><b>%s</b><small>%s</small></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
            '<td><a href="%s" target="_blank" rel="noopener">%s</a></td></tr>') % (
        art, E(name[o["id"]]), E(weitere), E(o["art"]["wert"]), E(", ".join(dict.fromkeys(name[r["id"]] + (" (%s–%s)" % (r.get("von", "")[:4], r.get("bis", "")[:4]) if "von" in r or "bis" in r else "") for r in o.get("oberorte", [])))),
        seit + (" bis " + tag(b["bis"]) if b.get("bis") else ""), E(hinweis), a.WD + o["wikidata"] if "wikidata" in o else E(o["namen"][0]["quelle"]), "Wikidata" if "wikidata" in o else "Quelle")


def rang(o):
    return ({"Planet": 0, "Kontinent": 1}.get(o["art"]["wert"], 2), name[o["id"]].replace("Ä", "A").replace("Ö", "O").replace("Ü", "U"))


zeilen = [zeile(o) for o in sorted(orte, key=rang)]
offen, mit = sum('class="offen"' in z for z in zeilen), sum('class="hinweis"' in z for z in zeilen)
seite = """<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ariadne Datenbank</title><style>:root{color-scheme:light}body{font:16px/1.45 "Segoe UI",sans-serif;margin:0;background:#f5f6f4;color:#1d2522}
main{max-width:1150px;margin:auto;padding:20px}h1{font-size:23px;margin:0 0 4px}p{margin:4px 0 14px}.kopf{display:flex;gap:8px;flex-wrap:wrap;position:sticky;top:0;background:#f5f6f4;padding:10px 0;z-index:1}
input,button{font:inherit;padding:8px 12px;border:1px solid #b9c4bf;border-radius:6px;background:#fff;color:inherit}input{flex:1 1 200px}button{cursor:pointer}button[aria-pressed=true]{background:#24594c;color:#fff}
.t{overflow-x:auto}table{border-collapse:collapse;width:100%%;background:#fff}td,th{padding:8px 10px;border-bottom:1px solid #dde3e0;text-align:left;vertical-align:top}td:nth-child(4){white-space:nowrap}small{display:block;color:#5c6964;font-size:14px;max-width:420px}
.offen td:nth-child(4){background:#fbe1cf}.hinweis td:nth-child(4){background:#fbf2cf}a{color:#24594c}</style></head><body><main>
<h1>Ariadne Datenbank: %s</h1><p>%d Orte. Orange: Anfang offen (%d). Gelb: Hinweis vorhanden (%d).</p>
<div class="kopf"><input id="s" placeholder="Name suchen" aria-label="Name suchen"><button data-w="">Alle</button><button data-w="offen">Anfang offen</button><button data-w="hinweis">Mit Hinweis</button></div>
<div class="t"><table><thead><tr><th>Name und weitere Namen</th><th>Art</th><th>Gehört zu</th><th>Besteht seit</th><th>Hinweis</th><th>Quelle</th></tr></thead><tbody>%s</tbody></table></div></main>
<script>let w="";const s=document.getElementById("s"),k=[...document.querySelectorAll("button")],z=[...document.querySelectorAll("tbody tr")];
function f(){const t=s.value.toLowerCase();z.forEach(r=>r.hidden=!(r.textContent.toLowerCase().includes(t)&&(!w||r.className==w)));k.forEach(b=>b.setAttribute("aria-pressed",b.dataset.w==w))}
s.oninput=f;k.forEach(b=>b.onclick=()=>{w=b.dataset.w;f()});f()</script></body></html>""" % (E(TITEL), len(orte), offen, mit, "\n".join(zeilen))
ziel = a.WURZEL / "entwurf" / (teil + ".html")
ziel.parent.mkdir(exist_ok=True)
ziel.write_text(seite, "utf-8")
print(ziel, len(orte), "Orte, offen", offen, "Hinweise", mit)
