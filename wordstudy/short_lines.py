"""List briefs whose translation line is much shorter than the KJV's: a sign the source text is cut off.

    python extract.py; python short_lines.py     -> short_lines.out
"""
import glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
out = []
for p in sorted(glob.glob(os.path.join(HERE, "data", "*.json"))):
    d = json.load(open(p, encoding="utf-8"))
    tr = {t["key"]: t["text"] for t in d["translations"]}
    k = len(tr.get("KJV", "").split())
    for key, text in tr.items():
        n = len(text.split())
        if key != "KJV" and k and n < 0.6 * k:
            out.append(f"{d['id']}\t{d['ref']}\t{key}\t{n} words vs KJV {k}\t{text[:90]}")
open(os.path.join(HERE, "short_lines.out"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(out), "short lines")
