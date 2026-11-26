"""List every original word rendered more than one way across the drafts, for the consistency pass.

    python audit_renderings.py     -> audit_renderings.out

For each Strong's number used in two or more verses: the English each verse gives it (the `en`
piece whose first listed word is that word). Several renderings are not wrong in themselves
(context decides); the list is for reading, not for mechanical fixing.
"""
import collections, glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
uses = collections.defaultdict(list)   # strong -> [(id, lemma, english)]
for p in sorted(glob.glob(os.path.join(HERE, "authored", "*.json"))):
    vid = os.path.basename(p)[:-5]
    a = json.load(open(p, encoding="utf-8"))
    d = json.load(open(os.path.join(HERE, "data", vid + ".json"), encoding="utf-8"))
    words = {w["n"]: w for w in d["words"]}
    for piece in a["en"]:
        if isinstance(piece, dict) and piece.get("w"):
            w = words.get(piece["w"][0])
            if w and w.get("num"):
                uses[w["num"]].append((vid, w.get("lemma", ""), piece["t"]))
out = []
for num, us in sorted(uses.items(), key=lambda kv: -len(kv[1])):
    eng = collections.Counter(u[2].lower() for u in us)
    if len({u[0] for u in us}) < 2 or len(eng) < 2:
        continue
    lemma = us[0][1]
    out.append(f"{num} {lemma} ({len(us)} uses): " + "; ".join(
        f"{e} x{c} [{', '.join(sorted({u[0] for u in us if u[2].lower() == e}))[:60]}]" for e, c in eng.most_common()))
open(os.path.join(HERE, "audit_renderings.out"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(out), "words with more than one rendering")
