"""List drafted words whose English shares nothing with a rendering most of the translations agree on.

    python majority_check.py     -> majority_check.out

GUIDE.md's majority rule: at a real fork in meaning, the majority reading goes in the text. This
finds candidates only. Most lines are synonyms or fixed register renderings, not forks: read the
note and the original before calling one a fork, and show Ethan the list before changing a draft.
"""
import collections, glob, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set("the a an and of to in for with by from on at upon unto vnto into that which who he she it they his her "
           "its their him them is are was were be been shall will let do did not no as so then thy thee thou ye you "
           "your my me i we us our haue have has had hath hast hauing having doth dost doest did didst art wast this these those up out".split())


def stems(t):
    t = (t or "").lower().replace("’", "'")
    # Geneva 1599 spells u/v and i/j the old way: fold both, and drop doubled letters and final e
    out = set()
    for w in re.findall(r"[a-z]+", t):
        if w in STOP:
            continue
        w = re.sub(r"(.)\1", r"\1", w.replace("v", "u").replace("j", "i").replace("y", "i"))
        out.add(re.sub(r"(ing|eth|est|ed|es|s|e|d)$", "", w)[:5])
    return out


out = []
for p in sorted(glob.glob(os.path.join(HERE, "authored", "*.json"))):
    a = json.load(open(p, encoding="utf-8"))
    d = json.load(open(os.path.join(HERE, "data", a["id"] + ".json"), encoding="utf-8"))
    lemma = {w["n"]: w.get("lemma", "") for w in d["words"]}
    for piece in a["en"]:
        if not (isinstance(piece, dict) and piece.get("w")):
            continue
        ours = stems(piece["t"])
        for n in piece["w"]:
            w = a["words"].get(n, {})
            given = [t for t in w.get("t", []) if t and stems(t)]
            if not ours or len(given) < 3:
                continue
            c = collections.Counter(s for t in given for s in stems(t))
            top, k = c.most_common(1)[0]
            if k * 2 > len(given) and not any(ours & stems(t) for t in given if top in stems(t)):
                out.append(f"{a['id']}\t{d['ref']}\t{lemma.get(n, '')}\tOURS: {piece['t']}\t{k}/{len(given)}: "
                           f"{' | '.join(given)}\tNOTE: {w.get('n', '')}")
open(os.path.join(HERE, "majority_check.out"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(out), "candidates")
