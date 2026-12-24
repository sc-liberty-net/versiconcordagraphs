"""List every original word rendered more than one way across the drafts, for the consistency pass.

    python audit_renderings.py            -> audit_renderings.out (every difference, articles included)
    python audit_renderings.py --content  -> audit_content.out (only differences in the content words,
                                             each with its verses; * marks a word that has a note)

For each Strong's number used in two or more verses: the English each verse gives it (the `en`
piece whose words include it as the first listed). Several renderings are not wrong in themselves
(context decides); the list is for reading, not for mechanical fixing.
"""
import collections, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set("the a an and of to in for with by from on at upon into that which who whom whose he she it they his her "
           "its their him them is are was were be been being am shall will would let do does did not no nor so then "
           "you your yours my me i we us our have has had having this these those one ones as but or when if "
           "up out o over before against".split())


def content(t):
    """The content words of an English piece, cut to stems so number and tense do not count."""
    ws = [w for w in re.findall(r"[a-z]+", t.lower().replace("’s", "").replace("'s", "")) if w not in STOP]
    return " ".join(sorted(re.sub(r"(ing|ed|es|s)$", "", w)[:5].rstrip("e") for w in ws))


uses = collections.defaultdict(list)   # strong -> [(id, ref, lemma, english, noted, pos)]
for p in sorted(glob.glob(os.path.join(HERE, "authored", "*.json"))):
    vid = os.path.basename(p)[:-5]
    a = json.load(open(p, encoding="utf-8"))
    d = json.load(open(os.path.join(HERE, "data", vid + ".json"), encoding="utf-8"))
    words = {w["n"]: w for w in d["words"]}
    for piece in a["en"]:
        if isinstance(piece, dict) and piece.get("w"):
            w = words.get(piece["w"][0])
            if w and w.get("num"):
                noted = bool(a["words"].get(piece["w"][0], {}).get("n"))
                uses[w["num"]].append((vid, d["ref"], w.get("lemma", ""), piece["t"], noted, str(w.get("gram", ""))))

out = []
if "--content" in sys.argv:
    KEEP = ("noun", "verb", "adjective", "adverb", "participle", "infinitive")
    for num, us in sorted(uses.items(), key=lambda kv: -len(kv[1])):
        groups = collections.defaultdict(list)
        for u in us:
            if any(k in u[5] for k in KEEP) and "pronoun" not in u[5]:
                groups[content(u[3])].append(u)
        groups.pop("", None)
        if len(groups) < 2 or len({u[0] for g in groups.values() for u in g}) < 2:
            continue
        out.append(f"{num} {us[0][2]}: " + " || ".join(
            f"{g[0][3]}{' (x' + str(len(g)) + ')' if len(g) > 1 else ''} [" +
            ", ".join(sorted({u[0] + ('*' if u[4] else '') for u in g})) + "]"
            for _, g in sorted(groups.items(), key=lambda kv: -len(kv[1]))))
    name = "audit_content.out"
else:
    for num, us in sorted(uses.items(), key=lambda kv: -len(kv[1])):
        eng = collections.Counter(u[3].lower() for u in us)
        if len({u[0] for u in us}) < 2 or len(eng) < 2:
            continue
        out.append(f"{num} {us[0][2]} ({len(us)} uses): " + "; ".join(
            f"{e} x{c} [{', '.join(sorted({u[0] for u in us if u[3].lower() == e}))[:60]}]" for e, c in eng.most_common()))
    name = "audit_renderings.out"
open(os.path.join(HERE, name), "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(out), "words with more than one rendering ->", name)
