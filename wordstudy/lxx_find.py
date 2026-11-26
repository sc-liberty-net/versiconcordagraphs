"""Find Swete verses in one book that contain all the given Greek words (by dictionary form or spelling).

    python lxx_find.py Prov βουλή καρδία ἀνήρ      -> every Prov.c.v whose words include all three

Used to fix a Septuagint numbering the brief got wrong. Read the verse before adding it to
LXX_VERSE in sources.py.
"""
import sys, unicodedata
from sources import LXX


def plain(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower().strip(".,;·:")


book, want = sys.argv[1], [plain(w) for w in sys.argv[2:]]
out = []
for ref, words in LXX.items():
    if not ref.startswith(book + "."):
        continue
    have = {plain(w.get("lemma")) for w in words} | {plain(w.get("w")) for w in words}
    if all(w in have for w in want):
        out.append(ref + ": " + " ".join(w["w"] for w in words))
open("lxx_find.out", "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(out), "verses")
