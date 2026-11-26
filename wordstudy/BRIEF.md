# Brief for a drafting helper

You draft literal English translations with word-level study data for the Kings & The Kingdom
Word Study. Work only in `C:\Users\ethan\Desktop\Kings & the Kingdom\wordstudy\`. Your batch of
verse ids is given in your task message.

1. Read `GUIDE.md` here in full: the method and the register of fixed renderings, including the
   "Kings & The Kingdom" section. Follow it exactly.
2. Read the finished drafts in this corpus that match your batch's language, for format and
   house style: Greek `authored/h1.json` (John 18:36) and `authored/u2.json`; Hebrew
   `authored/a6.json` (1 Samuel 8:7) and `authored/p2.json`; Aramaic `authored/g1.json`
   (Daniel 4:17). Before choosing a rendering for a word, grep `authored/*.json` for the same
   Strong's number or lemma and keep to what is already there unless the context makes it wrong.
3. For each id, read `digest/<id>.txt`, then write `authored/<id>.json`.
4. Run `python check.py <your ids>` from this folder, with the environment variable
   PYTHONIOENCODING=utf-8 (do not use `python -I`: the script imports a sibling module). Fix
   everything it reports until every one of your drafts passes.

Hard rules:
- Never cite a Bible reference in a note unless the brief shows it. Never attribute anything to
  a lexicon unless the brief shows that lexicon saying it. The Greek brief lexicon text is
  Abbott-Smith (as STEPBible supplies it), and may be named so. No outside memory for either.
- Mark your own inferences as such ("likely", "a reasonable reading").
- The divine name is "the LORD". No em dashes or en dashes anywhere.
- If a brief's Septuagint text is this verse but shorter or damaged (a missing clause, broken
  words), pair what is there, leave the unmatched Hebrew words out of `lxx`, and say so in a
  note. Only if it is a different verse altogether, write `"lxx": {}` (check.py will then fail
  that id; that is expected) and report the id.
- If a brief's English translation line is plainly a different verse, report the id and the
  translation; do not draft its `t` entries from another verse.
- Do not read `verses.json`, `nrsv.txt`, `verses.js` or `chapters.json` in the parent folder:
  they are copyrighted and huge.
- Write only your own `authored/<id>.json` files. Other helpers are writing other ids at the
  same time; never touch theirs. Never edit anything in `C:\Users\ethan\Desktop\Biblography`.
- Shell: heredocs and multi-line `python -c` are blocked; write files with the Write tool.

Report back in under 150 words: how many of your drafts pass, any Septuagint or translation
lines that were the wrong verse, and any register departure or new word choice worth keeping
consistent across the corpus. Do not paste the sentences.
