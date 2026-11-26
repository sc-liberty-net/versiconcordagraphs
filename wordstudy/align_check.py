"""Find corpus verses where a translation's text, under the English reference, is a different verse.

    python extract.py; python align_check.py     -> align_check.out: one line per suspect, with the best-matching nearby verse

Several of the seven translations number some chapters as the Hebrew or the Vulgate does (Daniel 4,
psalm headings). Each translation's text is compared with the KJV's by shared words; a low score is
checked against nearby verses. A suggestion is only a suggestion: read both texts before using it.
"""
import csv, json, os, re
from sources import ROOT, TRANSLATIONS, TRANS_ORDER, BOOKS

NT_BOOKS = {b for b, (code, f, lb) in BOOKS.items() if f.startswith("TAGNT")}

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set("the and of to a in that is for he his him they them their it be shall unto with not i you my me thou thee thy your".split())


def words(t):
    return {w for w in re.findall(r"[a-z]+", (t or "").lower().replace("v", "u").replace("j", "i")) if w not in STOP}


def score(a, b):
    a, b = words(a), words(b)
    return len(a & b) / max(1, min(len(a), len(b)))


nodes = list(csv.DictReader(open(os.path.join(ROOT, "corpus_nodes.csv"), encoding="utf-8")))
out = []
for nd in nodes:
    book, cv = nd["ref"].rsplit(" ", 1)
    ch, vs = (int(x) for x in cv.split(":"))
    # Judge what the brief actually carries (data/<id>.json, after extract.py's numbering fixes).
    built = {t["key"]: t["text"] for t in json.load(open(os.path.join(HERE, "data", nd["id"] + ".json"),
                                                         encoding="utf-8"))["translations"]}
    kjv = built.get("KJV")
    for v in TRANS_ORDER[1:]:
        if book in NT_BOOKS and v == "JPS":
            continue  # the JPS has no New Testament
        t = built.get(v)
        s = score(kjv, t)
        if s >= 0.34:
            continue
        best = (s, nd["ref"])
        for c in range(ch - 1, ch + 2):
            for x in range(max(1, vs - 4), vs + 5):
                r = f"{book} {c}:{x}"
                s2 = score(kjv, TRANSLATIONS.get(r, {}).get(v))
                if s2 > best[0]:
                    best = (s2, r)
        out.append(f"{nd['id']}\t{nd['ref']}\t{v}\tscore {s:.2f}\tbest {best[1]} ({best[0]:.2f})")
open(os.path.join(HERE, "align_check.out"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(out), "suspect lines")
