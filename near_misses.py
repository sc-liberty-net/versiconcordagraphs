"""near_misses.py - verses that use the graph's own words but are not in the graph.

The corpus has no record of what was considered and turned down, so "what
didn't make the cut" has to be asked of the text. This asks it through the
motif lemmas: every verse in the Bible that carries one of a motif's Hebrew or
Greek words, minus the verses already in corpus_nodes.csv.

    python near_misses.py                  # per motif, lists of 60 or fewer
    python near_misses.py tithe tax        # only these motifs, listed in full
    python near_misses.py --all            # every motif, listed in full
    python near_misses.py --refs           # one deduplicated list, Bible order
    python near_misses.py --refs tithe     # the same, for these motifs only

The motifs and their lemmas are read from MOTIFS in build_motifs.py, without
running it (running it rewrites corpus_motifs.csv).

A NEAR MISS IS A CANDIDATE, NOT A FINDING. A lemma is not a sense: H4522 *mas*
catches twenty-odd verses about forced labour in the tax motif, and whether
that is tribute depends on which lexicon you ask (Gesenius says yes, BDB says
no - see bible-sources/lexicons/gesenius/lookups.md). Read the verse before
proposing it as a node. The gloss column is STEPBible's English note, not a
definition.

COVERAGE. strongs_index.json covers the Hebrew OT and Greek NT only, so the
deuterocanonical books can never appear here.
"""
import ast, csv, io, json, re, sys, collections

# Protestant canonical order. A book name in the index that is not here is an
# error, not something to sort last: it would mean the index and this list
# disagree about spelling, which is how a whole book goes missing.
BOOKS = ['Genesis', 'Exodus', 'Leviticus', 'Numbers', 'Deuteronomy', 'Joshua',
         'Judges', 'Ruth', '1 Samuel', '2 Samuel', '1 Kings', '2 Kings',
         '1 Chronicles', '2 Chronicles', 'Ezra', 'Nehemiah', 'Esther', 'Job',
         'Psalm', 'Proverbs', 'Ecclesiastes', 'Song of Solomon', 'Isaiah',
         'Jeremiah', 'Lamentations', 'Ezekiel', 'Daniel', 'Hosea', 'Joel',
         'Amos', 'Obadiah', 'Jonah', 'Micah', 'Nahum', 'Habakkuk', 'Zephaniah',
         'Haggai', 'Zechariah', 'Malachi',
         'Matthew', 'Mark', 'Luke', 'John', 'Acts', 'Romans', '1 Corinthians',
         '2 Corinthians', 'Galatians', 'Ephesians', 'Philippians', 'Colossians',
         '1 Thessalonians', '2 Thessalonians', '1 Timothy', '2 Timothy', 'Titus',
         'Philemon', 'Hebrews', 'James', '1 Peter', '2 Peter', '1 John',
         '2 John', '3 John', 'Jude', 'Revelation']
ORDER = {b: i for i, b in enumerate(BOOKS)}
REF = re.compile(r'(.+) (\d+):(\d+)$')
SHORT_LIST = 60


def load_motifs():
    src = io.open('build_motifs.py', encoding='utf-8').read()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'MOTIFS':
            return ast.literal_eval(node.value)
    sys.exit('MOTIFS not found in build_motifs.py')


def bible_order(ref):
    m = REF.match(ref)
    if not m or m.group(1) not in ORDER:
        sys.exit('near_misses.py does not know the book in %r - add it to BOOKS' % ref)
    return (ORDER[m.group(1)], int(m.group(2)), int(m.group(3)))


def main(argv):
    sys.stdout.reconfigure(encoding='utf-8')
    flags = {a for a in argv if a.startswith('--')}
    wanted = [a for a in argv if not a.startswith('--')]

    motifs = load_motifs()
    known = {m[0] for m in motifs}
    unknown = [w for w in wanted if w not in known]
    if unknown:
        sys.exit('no motif called %s; motifs are: %s'
                 % (', '.join(unknown), ', '.join(sorted(known))))
    if wanted:
        motifs = [m for m in motifs if m[0] in wanted]

    idx = json.load(open('strongs_index.json', encoding='utf-8'))
    verses, gloss = idx['verses'], idx['gloss']
    in_graph = {n['ref'] for n in csv.DictReader(io.open('corpus_nodes.csv', encoding='utf-8'))}

    missed = collections.OrderedDict()
    for key, label, lemmas, _note in motifs:
        hits = [r for r, nums in verses.items()
                if r not in in_graph and set(lemmas) & set(nums)]
        missed[key] = (label, lemmas, sorted(hits, key=bible_order))

    if '--refs' in flags:
        for r in sorted({r for _, _, hits in missed.values() for r in hits}, key=bible_order):
            print(r)
        return

    full = '--all' in flags or bool(wanted)
    print('%d verses in the graph. Near misses by motif:' % len(in_graph))
    for key, (label, lemmas, hits) in missed.items():
        print('\n[%s] %s: %d not in the graph' % (key, label, len(hits)))
        if not full and len(hits) > SHORT_LIST:
            print('  (over %d - name the motif or pass --all to list them)' % SHORT_LIST)
            continue
        for r in hits:
            carried = [L for L in lemmas if L in verses[r]]
            print('  %-22s %s' % (r, ', '.join('%s %s' % (L, gloss.get(L, '')) for L in carried)))


if __name__ == '__main__':
    main(sys.argv[1:])
