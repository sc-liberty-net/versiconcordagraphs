"""smoke_concordagraph.py - load the built page in a real browser and print
what it actually produced.

WHY THIS EXISTS. On 25 Sept 2026 the published page rendered blank for three
pushes while every check passed. The checks read the served HTML for the right
strings - the biblehub URLs were present, all 25 book slugs resolved, META held
the right counts - and all of that was true of a file whose script never ran. A
second `const HUB` collided with the hub-cluster constant, and a duplicate
declaration is a PARSE error, so the whole script died before its first line.
Nothing that reads HTML as text can see that. Only running it can.

So this loads the page in Chromium and reports what the DOM contains afterwards.

WHAT IT PRINTS, AND WHY IT PRINTS POPULATIONS. Every line is `label: value`,
and every check prints the population it examined rather than a verdict. A
check that prints `ok` looks identical whether it read 164 nodes or none; a
check that prints `164` cannot. Pair this with smoke_diff.py from the
smoke-gate skill, which fails on any line that moves against a recorded
baseline - including lines no assertion covers.

DETERMINISM. Fixed viewport, no timings, no seeds, and the layout is seeded
from node index rather than Math.random, so the same corpus gives the same
output. Sizes are rounded to the nearest 10 px to keep sub-pixel noise out.

ISOLATION. The page is copied to a temporary directory WITHOUT verses.js, so
what runs is the published page - references and summaries only - not the local
copy that has the NRSV payload beside it. That first pass also has no
wordstudy.js, so it checks the page's fallback. A second copy, with wordstudy.js
and still without verses.js, checks the Word Study at desktop and phone width.

    python smoke_concordagraph.py                     # defaults to concordagraph.html
    python smoke_concordagraph.py --page other.html
    python smoke_concordagraph.py > smoke.out         # then gate with smoke_diff.py

Exit 0 if the page ran, 1 if it did not (console errors, or nothing drawn).
The gate, not this script, decides whether an unchanged-but-different run is
acceptable.
"""
import sys, os, io, json, shutil, tempfile, argparse

sys.stdout.reconfigure(encoding='utf-8')

ap = argparse.ArgumentParser()
ap.add_argument('--page', default='concordagraph.html')
args = ap.parse_args()

if not os.path.exists(args.page):
    sys.exit('not found: %s' % args.page)

from playwright.sync_api import sync_playwright

tmp = tempfile.mkdtemp(prefix='concordagraph-smoke-')
shutil.copy(args.page, os.path.join(tmp, 'index.html'))
url = 'file:///' + os.path.join(tmp, 'index.html').replace('\\', '/')
# a second copy, with the Word Study beside it (filled in near the end)
tmp2 = tempfile.mkdtemp(prefix='concordagraph-smoke-ws-')
shutil.copy(args.page, os.path.join(tmp2, 'index.html'))
url2 = 'file:///' + os.path.join(tmp2, 'index.html').replace('\\', '/')

errors, fatal = [], []


def P(label, value):
    print('%s: %s' % (label, value))


def ev(page, expr, default='UNAVAILABLE', arg=None):
    """Evaluate in the page, but never let a dead page crash the suite.

    When the script has not run, the elements it creates do not exist and
    probes like `#net g`.getBBox() throw. A suite that dies on a traceback
    gives the gate nothing to diff and the reader nothing to read - which is
    exactly the failure this file exists to report. So every probe degrades to
    a printed value instead.
    """
    try:
        return page.evaluate(expr) if arg is None else page.evaluate(expr, arg)
    except Exception as exc:
        return '%s (%s)' % (default, str(exc).splitlines()[0][:60])


def pick(obj, key):
    """Read a key whether the probe returned a dict or an error string.

    ev() degrades to a string when the page is dead. Indexing that string
    raised TypeError and killed the suite halfway through its own report -
    caught while proving the suite against the HUB defect it was built for.
    """
    return obj.get(key, 'MISSING') if isinstance(obj, dict) else obj


try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1400, 'height': 900})
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('pageerror: %s' % e))
        page.goto(url, wait_until='load')
        page.wait_for_timeout(1200)

        # --- did the script run at all --------------------------------------
        # verses.js is deliberately absent, so its 404 is expected and is not
        # a script failure. Anything else is.
        real = [e for e in errors if 'verses.js' not in e
                and 'Failed to load resource' not in e]
        P('console errors', len(real))
        for e in real:
            P('console error', e[:150])
            fatal.append(e)

        # --- the corpus, as the page holds it --------------------------------
        meta = ev(page, '() => (typeof META !== "undefined") ? META : null', None)
        P('META', json.dumps(meta, sort_keys=True) if meta else 'UNDEFINED - script did not run')
        if not meta:
            fatal.append('META undefined')
        P('corpus N length', ev(page, '() => (typeof N !== "undefined") ? N.length : -1'))
        P('corpus E length', ev(page, '() => (typeof E !== "undefined") ? E.length : -1'))

        # --- what was actually drawn -----------------------------------------
        drawn = ev(page, '''() => ({
            nodes: document.querySelectorAll('.node').length,
            arcs: document.querySelectorAll('path.edge').length,
            hits: document.querySelectorAll('path.hit').length,
            labels: document.querySelectorAll('.booklab').length,
            ticks: document.querySelectorAll('.tick').length
        })''')
        for k in ('nodes', 'arcs', 'hits', 'labels', 'ticks'):
            P('drawn %s' % k, pick(drawn, k))
        if pick(drawn, 'nodes') in (0, 'MISSING') or pick(drawn, 'arcs') in (0, 'MISSING'):
            fatal.append('graph drew nothing')

        # --- the rail --------------------------------------------------------
        rail = ev(page, '''() => ({
            clusters: document.querySelectorAll('#clusters .row').length,
            warrants: document.querySelectorAll('#warrants .row').length,
            kinds: document.querySelectorAll('#types .row').length,
            // the network arrangement and its control were removed on 21 Oct
            groupLensGone: typeof relax === 'undefined' && typeof setMode === 'undefined'
        })''')
        for k in ('clusters', 'warrants', 'kinds'):
            P('rail %s' % k, pick(rail, k))
        P('rail group lens gone', pick(rail, 'groupLensGone'))

        # --- the header writes itself from the generated counts ---------------
        P('header', ev(page, '() => document.getElementById("hSub").textContent.slice(0,64)'))
        P('title', page.title())

        # --- the graph occupies space ----------------------------------------
        box = ev(page, '''() => {
            const b = document.querySelector('#net g').getBBox();
            return {w: Math.round(b.width/10)*10, h: Math.round(b.height/10)*10};
        }''')
        P('graph bbox w', pick(box, 'w'))
        P('graph bbox h', pick(box, 'h'))
        if pick(box, 'w') in (0, 'MISSING') or pick(box, 'h') in (0, 'MISSING'):
            fatal.append('graph bbox is empty')

        # --- book labels are readable at the fitted zoom (Ethan's G4, 13 Oct) --
        # They were drawn in graph units and opened at about 3 px. Counter-scaled
        # now, and thinned where they would overlap.
        bl = ev(page, '''() => {
            const shown = [...document.querySelectorAll('.booklab')]
                .filter(l => getComputedStyle(l).display !== 'none');
            return {shown: shown.length,
                    px: shown.length ? Math.round(shown[0].getBoundingClientRect().height) : 0};
        }''')
        P('book labels shown at fit', pick(bl, 'shown'))
        P('book label height on screen px', pick(bl, 'px'))

        # --- the published copy must not show verse text ----------------------
        P('NRSV payload present', ev(page, '() => typeof window.NRSV !== "undefined"'))
        P('empty panel note', ev(page,
            '() => (document.querySelector(".panel .note")||{}).textContent?.slice(0,46) || "NONE"'))

        # --- clicking a passage ----------------------------------------------
        panel = ev(page, '''() => {
            const n = [...document.querySelectorAll('.node')]
                .find(g => g.getAttribute('aria-label') === 'Matthew 23:23');
            if (!n) return {found: false};
            n.dispatchEvent(new MouseEvent('click', {bubbles: true}));
            const a = document.querySelector('.ref a');
            const c = document.querySelector('.ref .chap');
            return {
                found: true,
                ref: a && a.textContent,
                verseHref: a && a.getAttribute('href'),
                chapterHref: c && c.getAttribute('href'),
                connections: document.querySelectorAll('.panel .link').length,
                heading: (document.querySelector('.panel h3')||{}).textContent
            };
        }''')
        for key, label in (('found', 'found node'), ('ref', 'ref'),
                           ('verseHref', 'verse href'), ('chapterHref', 'chapter href'),
                           ('connections', 'connections'), ('heading', 'heading')):
            P('panel %s' % label, pick(panel, key))
        if not pick(panel, 'found') or pick(panel, 'verseHref') in (None, 'MISSING'):
            fatal.append('clicking a passage produced no panel')

        # --- one pair, two arcs: the Q5 change --------------------------------
        P('edges on Matthew 9:9 to Mark 2:14', ev(page,
            '() => E.filter(e => (e[0]==="tithe:c1"&&e[1]==="tithe:c8")'
            '||(e[0]==="tithe:c8"&&e[1]==="tithe:c1")).length'))
        P('kinds on that pair', ev(page,
            '() => E.filter(e => (e[0]==="tithe:c1"&&e[1]==="tithe:c8")'
            '||(e[0]==="tithe:c8"&&e[1]==="tithe:c1")).map(e=>e[2]).sort().join(",")'))
        P('distinct arc lanes on that pair', ev(page,
            '() => new Set(edges.filter(e => (e.s.id==="tithe:c1"&&e.t.id==="tithe:c8")'
            '||(e.s.id==="tithe:c8"&&e.t.id==="tithe:c1")).map(e=>e.lane)).size'))

        # --- filtering still filters ------------------------------------------
        filt = ev(page, '''() => {
            const cb = document.querySelector('#clusters .row input');
            cb.checked = false; cb.dispatchEvent(new Event('change'));
            const hidden = document.querySelectorAll('.node.hide').length;
            cb.checked = true; cb.dispatchEvent(new Event('change'));
            return {hiddenWhenUnticked: hidden,
                    shownAgain: document.querySelectorAll('.node.hide').length};
        }''')
        P('filter hid', pick(filt, 'hiddenWhenUnticked'))
        P('filter restored', pick(filt, 'shownAgain'))
        if pick(filt, 'hiddenWhenUnticked') in (0, 'MISSING'):
            fatal.append('unticking a cluster hid nothing')

        # --- the zoom floor ---------------------------------------------------
        # There is nothing to see past the fitted view: further out is empty
        # canvas around a shrinking blob. Both the buttons and the wheel must
        # stop there, and zooming IN must still work.
        z = ev(page, '''() => {
            document.getElementById('zfit').click();
            const fitted = vs;
            // Read the floor HERE. The probe used to read minScale after a
            // final zfit, and fit() recomputes it from the live canvas size -
            // so the comparison was against a floor from a different moment
            // and reported a 0.0002 breach that had not happened.
            const floorThen = minScale;
            for (let i = 0; i < 8; i++) document.getElementById('zout').click();
            const afterButtons = vs;
            for (let i = 0; i < 3; i++) svg.dispatchEvent(new WheelEvent('wheel',
                {deltaY: 200, clientX: 300, clientY: 300, bubbles: true, cancelable: true}));
            const afterWheel = vs;
            document.getElementById('zin').click();
            const zoomedIn = vs;
            document.getElementById('zfit').click();
            // keyboard zoom (28 Nov): + zooms in, 0 fits again
            document.body.dispatchEvent(new KeyboardEvent('keydown', {key: '+', bubbles: true}));
            const keyIn = vs > fitted;
            document.body.dispatchEvent(new KeyboardEvent('keydown', {key: '0', bubbles: true}));
            const keyFit = Math.abs(vs - fitted) < 1e-6;
            const r4 = x => Math.round(x * 10000) / 10000;
            return {
                floor: r4(floorThen),
                fitted: r4(fitted),
                afterButtons: r4(afterButtons),
                afterWheel: r4(afterWheel),
                zoomedIn: r4(zoomedIn),
                keyIn, keyFit
            };
        }''', {})
        for key in ('floor', 'fitted', 'afterButtons', 'afterWheel', 'zoomedIn', 'keyIn', 'keyFit'):
            P('zoom %s' % key, pick(z, key))
        if pick(z, 'keyIn') is not True or pick(z, 'keyFit') is not True:
            fatal.append('keyboard zoom did not work')
        floor, ab, aw = pick(z, 'floor'), pick(z, 'afterButtons'), pick(z, 'afterWheel')
        if not isinstance(floor, (int, float)) or ab < floor - 1e-6 or aw < floor - 1e-6:
            fatal.append('zoom-out went below the fitted floor: floor %s, buttons %s, wheel %s'
                         % (floor, ab, aw))

        # --- the chrome -------------------------------------------------------
        P('page heading', ev(page, '() => document.getElementById("hTitle").textContent'))
        # --- icons and the link preview card (22 Oct): every file the head links to
        # exists beside the page, and the card is the 1200 x 630 the tags promise
        heads = ev(page, '''() => [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"], link[rel="manifest"]')]
            .map(l => l.getAttribute('href'))''')
        base = os.path.dirname(os.path.abspath(args.page))
        missing = [h for h in (heads if isinstance(heads, list) else []) if not os.path.isfile(os.path.join(base, h))]
        P('head icon links', '%d linked, %s' % (len(heads) if isinstance(heads, list) else 0,
                                               'all present' if not missing else 'missing ' + ', '.join(missing)))
        card = os.path.join(base, 'icons', 'og-card.png')
        if os.path.isfile(card):
            with open(card, 'rb') as f:
                hdr = f.read(24)
            P('preview card size', '%dx%d' % (int.from_bytes(hdr[16:20], 'big'), int.from_bytes(hdr[20:24], 'big')))
        else:
            P('preview card size', 'MISSING')
        P('preview card tag', ev(page, '''() => (document.querySelector('meta[property="og:image"]')||{}).content || "NONE"'''))
        P('first rail section', ev(page,
            '() => (document.querySelector(".rail .grp h2")||{}).textContent || "NONE"'))
        P('reset sits over the canvas', ev(page,
            '() => !!document.querySelector(".canvas > .reset.floating")'))
        # the testament brackets replaced the "New Testament begins" label (21 Oct):
        # two of them, named, and both below the book names rather than over the arcs
        P('testament brackets', ev(page, '''() => {
            const t = [...document.querySelectorAll('.testament .tlab')];
            const books = [...document.querySelectorAll('.booklab:not(.thin)')]
                .map(l => l.getBoundingClientRect().bottom);
            const below = t.every(x => x.getBoundingClientRect().top > Math.max(...books));
            return t.map(x => x.textContent).join(' / ') + (t.length ? ' below book names: ' + below : 'NONE'); }'''))
        P('arc stroke-width states', ev(page,
            '() => { const e = edges.find(x => x.wa === "states");'
            ' return e && e.el.getAttribute("stroke-width"); }'))
        P('groups carrying a note', ev(page,
            '() => Object.values(CL).filter(c => c.note && c.note.length).length'))
        P('group row tooltips', ev(page,
            '() => [...document.querySelectorAll("#clusters .row")]'
            '.filter(r => r.title && r.title.length > 20).length'))

        # --- the header, now that the paragraph moved into About ---------------
        P('header height px', ev(page,
            '() => Math.round(document.querySelector("header").getBoundingClientRect().height)'))
        ab = ev(page, '''() => {
            const dlg = document.getElementById('about');
            document.getElementById('aboutBtn').click();
            const opened = !dlg.hidden;
            const sub = document.getElementById('hSub').textContent.slice(0, 40);
            const headings = document.querySelectorAll('#about h3').length;
            document.getElementById('scrim').click();
            const closedByScrim = dlg.hidden;
            document.getElementById('aboutBtn').click();
            document.getElementById('aboutX').click();
            const closedByX = dlg.hidden;
            return {opened, sub, headings, closedByScrim, closedByX};
        }''', {})
        for key, label in (('opened', 'opens'), ('closedByScrim', 'closes on click-off'),
                           ('closedByX', 'closes on X'), ('headings', 'sections'),
                           ('sub', 'size sentence')):
            P('about %s' % label, pick(ab, key))
        if pick(ab, 'opened') is not True or pick(ab, 'closedByScrim') is not True \
           or pick(ab, 'closedByX') is not True:
            fatal.append('the About panel does not open and close')

        # --- select all / clear, and selecting a group by its name -------------
        gr = ev(page, '''() => {
            document.getElementById('clNone').click();
            const hiddenAfterClear = document.querySelectorAll('.node.hide').length;
            document.getElementById('clAll').click();
            const hiddenAfterAll = document.querySelectorAll('.node.hide').length;
            const gn = [...document.querySelectorAll('#clusters .gname')]
                .find(g => g.textContent === 'Tithe Statutes');   // shown in Title Case since 13 Oct
            const tickBefore = gn.parentElement.querySelector('input').checked;
            gn.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
            const out = {
                hiddenAfterClear, hiddenAfterAll,
                tickUnchanged: gn.parentElement.querySelector('input').checked === tickBefore,
                ref: (document.querySelector('.panel .ref') || {}).textContent,
                tag: (document.querySelector('.panel .tag') || {}).textContent,
                rows: document.querySelectorAll('.panel .link').length,
                lit: document.querySelectorAll('.node.lit').length
            };
            gn.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
            out.deselects = !document.querySelector('.panel .link');
            return out;
        }''', {})
        for key, label in (('hiddenAfterClear', 'clear hides'), ('hiddenAfterAll', 'select all hides'),
                           ('tickUnchanged', 'name click leaves tick alone'),
                           ('ref', 'group panel ref'), ('tag', 'group panel tag'),
                           ('rows', 'group panel rows'), ('lit', 'group lights'),
                           ('deselects', 'second click deselects')):
            P('group %s' % label, pick(gr, key))
        if pick(gr, 'rows') in (0, 'MISSING') or pick(gr, 'tickUnchanged') is not True:
            fatal.append('clicking a group name did not show its passages cleanly')

        # --- the selected group's row is marked; groups start open on desktop -
        P('groups fold open on desktop', ev(page,
            '() => { const d = document.getElementById("grpGroups"); return d ? d.open : "NONE"; }'))
        P('link and motif folds open on desktop', ev(page,
            '() => ["grpWarrants","grpTypes","grpMotifs"].map(i => { const d = document.getElementById(i); return d ? d.open : "NONE"; }).join(" ")'))
        P('fold counts', ev(page,
            '() => ["gcount","wcount","tcount","mcount"].map(i => (document.getElementById(i)||{}).textContent || "NONE").join(" ")'))
        P('selected group row marked', ev(page, '''() => {
            select(clusterFocus.anchor);
            const n = document.querySelectorAll('#clusters .row.picked').length;
            select(clusterFocus.anchor);
            return n; }'''))

        # --- hovering an arc keeps a selection lit (Ethan, 13 Oct) -------------
        # With a group selected, reaching for its arcs crossed others, and each
        # one swapped the group's highlight for its own two ends. A real pointer,
        # because the arcs listen for pointer events, not for synthetic ones.
        lit_js = ('() => [document.querySelectorAll(".node:not(.dim):not(.hide)").length,'
                  ' document.querySelectorAll("path.edge:not(.dim):not(.hide)").length].join("/")')
        ev(page, '''() => { picked = {kind: 'cluster', cl: 'anchor'}; hovered = null; studyWord = null;
            render(); draw(); }''')
        P('arc hover: group lit before', ev(page, lit_js))
        pt = ev(page, '''() => { const e = edges.find(e => e.el.classList.contains('dim')
                && !e.el.classList.contains('hide'));
            if (!e) return 'NONE';
            const L = e.hit.getTotalLength(), q = e.hit.getPointAtLength(L / 2), m = e.hit.getScreenCTM();
            return {x: q.x * m.a + q.y * m.c + m.e, y: q.x * m.b + q.y * m.d + m.f}; }''')
        if isinstance(pt, dict):
            page.mouse.move(pt['x'], pt['y'])
            page.wait_for_timeout(100)
        P('arc hover: hovering an arc', ev(page, '() => !!(hovered && hovered.s)'))
        P('arc hover: group lit during', ev(page, lit_js))
        P('arc hover: hovered arc drawn full', ev(page, '() => document.querySelectorAll("path.ehov").length'))
        page.mouse.move(5, 5)
        ev(page, '() => { picked = null; hovered = null; render(); draw(); }')

        # --- the motif explanation is a real tooltip (Ethan, 13 Oct) ----------
        try:
            page.locator('#mlabel').hover(timeout=5000)
            page.wait_for_timeout(100)
        except Exception as exc:
            P('motif tip hover failed', str(exc).splitlines()[0][:60])
        P('motif tip on hover', ev(page,
            '() => { const t = document.getElementById("mtip"); return t && !t.hidden ? t.textContent.slice(0, 40) : "hidden"; }'))
        page.mouse.move(5, 5)
        page.wait_for_timeout(100)
        P('motif tip after leaving', ev(page,
            '() => { const t = document.getElementById("mtip"); return t ? (t.hidden ? "hidden" : "shown") : "NONE"; }'))

        # --- the motif axis ---------------------------------------------------
        P('motif rows', ev(page, '() => document.querySelectorAll("#motifs .row").length'))
        P('motif keys', ev(page,
            '() => (typeof MO !== "undefined" ? Object.keys(MO).join(",") : "NONE")'))
        P('motif nodes covered', ev(page,
            '() => (typeof MO === "undefined") ? -1 : new Set('
            'Object.values(MO).flatMap(o => o.nodes.split(" "))).size'))
        mo = ev(page, '''() => {
            // Clear any selection left by an earlier probe. Without this the
            // node picked further up keeps its own neighbours lit, and the
            // counts below measure selection dimming and motif dimming
            // together - which is stable, but is not what the label says.
            picked = null; hovered = null; draw();
            const row = [...document.querySelectorAll('#motifs .row')]
                .find(r => r.textContent.startsWith('Treasure'));
            if (!row) return {found: false};
            const cb = row.querySelector('input');
            cb.checked = true; cb.dispatchEvent(new Event('change'));
            const dimmed = document.querySelectorAll('.node.dim').length;
            const lit = document.querySelectorAll('.node:not(.dim):not(.hide)').length;
            const edgesDimmed = document.querySelectorAll('path.edge.dim').length;
            cb.checked = false; cb.dispatchEvent(new Event('change'));
            return {found: true, dimmed: dimmed, lit: lit,
                    edgesDimmed: edgesDimmed,
                    restored: document.querySelectorAll('.node.dim').length};
        }''', {})
        P('motif treasure dims', pick(mo, 'dimmed'))
        P('motif treasure lights', pick(mo, 'lit'))
        P('motif treasure dims edges', pick(mo, 'edgesDimmed'))
        P('motif unticked restores to', pick(mo, 'restored'))
        if pick(mo, 'found') is not True or pick(mo, 'lit') in (0, 'MISSING'):
            fatal.append('the motif filter lit nothing')

        # --- search -----------------------------------------------------------
        P('search "tithe" hides', ev(page, '''() => {
            const q = document.getElementById('q');
            q.value = 'tithe'; q.dispatchEvent(new Event('input'));
            const n = document.querySelectorAll('.node.hide').length;
            q.value = ''; q.dispatchEvent(new Event('input'));
            return n;
        }'''))

        # --- Back in the panel (Kings port, 28 Nov) ---------------------------
        bk = ev(page, '''() => {
            const btn = () => document.querySelector('.panel .backbtn');
            const shown = () => !!btn() && !btn().hidden && btn().offsetParent !== null;
            picked = null; backStack.length = 0; render(); draw();
            const before = shown();
            const n = [...document.querySelectorAll('.node')]
                .find(g => g.getAttribute('aria-label') === 'Matthew 23:23');
            n.dispatchEvent(new MouseEvent('click', {bubbles: true}));
            const afterOne = shown();
            document.querySelector('.panel .link').click();
            const second = (picked && picked.s ? 'the arc ' : '') + nameOf(picked);
            const label = btn().getAttribute('aria-label');
            const pr = panel.getBoundingClientRect(), br = btn().getBoundingClientRect();
            const corner = pr.right - br.right < 40 && br.top - pr.top < 30;
            btn().click();
            const back = (document.querySelector('.panel .ref a') || {}).textContent;
            const afterBack = shown();
            picked = null; backStack.length = 0; render(); draw();
            return {before, afterOne, second, label, corner, back, afterBack};
        }''', {})
        for key, label in (('before', 'shown before anything'), ('afterOne', 'shown after one pick'),
                           ('second', 'second panel'), ('label', 'label'),
                           ('corner', 'in the top right corner'), ('back', 'returns to'),
                           ('afterBack', 'shown after going back to the first')):
            P('back %s' % label, pick(bk, key))
        if pick(bk, 'back') != 'Matthew 23:23' or pick(bk, 'corner') is not True or pick(bk, 'before') is not False:
            fatal.append('the Back button did not return to the last panel')

        # --- readability of the panel (Kings port, 28 Nov) ---------------------
        rd = ev(page, '''() => {
            const n = [...document.querySelectorAll('.node')]
                .find(g => g.getAttribute('aria-label') === 'Matthew 23:23');
            n.dispatchEvent(new MouseEvent('click', {bubbles: true}));
            const note = document.querySelector('.panel .lnote'), gist = document.querySelector('.panel .gist');
            const out = {
                chips: document.querySelectorAll('.panel .link .chip').length,
                noteInBodyInk: !!note && !!gist && getComputedStyle(note).color === getComputedStyle(gist).color,
                compareSize: getComputedStyle(document.querySelector('.ref .ext')).fontSize,
                readSize: getComputedStyle(document.querySelector('.ref .chap')).fontSize
            };
            picked = null; backStack.length = 0; render(); draw();
            return out;
        }''', {})
        for key, label in (('chips', 'connection chips'), ('noteInBodyInk', 'connection note in body ink'),
                           ('compareSize', 'compare link size'), ('readSize', 'read in full link size')):
            P('panel %s' % label, pick(rd, key))
        if pick(rd, 'chips') in (0, 'MISSING') or pick(rd, 'noteInBodyInk') is not True:
            fatal.append('connection rows lost their chips or their body-ink note')
        P('gesture hint on desktop', ev(page,
            '() => { const h = document.getElementById("gestureHint"); return h ? (h.hidden ? "hidden" : "shown") : "NONE"; }'))

        # --- filters and the panel agree (audit F7, 23 Dec) --------------------
        # Hiding the picked passage's group used to leave it picked and dim all
        # that was still showing; the panel kept its old connections.
        fp = ev(page, '''() => {
            const at = r => [...document.querySelectorAll('.node')].find(g => g.getAttribute('aria-label') === r);
            const box = k => document.querySelectorAll('#clusters input')[Object.keys(CL).indexOf(k)];
            const back = () => !!document.querySelector('.panel .backbtn') && !document.querySelector('.panel .backbtn').hidden;
            document.getElementById('reset').click(); picked = null; backStack.length = 0; render(); draw();
            at('Matthew 23:23').dispatchEvent(new MouseEvent('click', {bubbles: true}));
            const n = picked, links = () => document.querySelectorAll('.panel .link').length, all = links();
            const other = edges.filter(e => e.s === n || e.t === n).map(e => e.s === n ? e.t : e.s).find(m => m.cl !== n.cl);
            box(other.cl).click();
            const fewer = links() < all && picked === n;
            const note = (document.querySelector('.panel .hid') || {}).textContent || 'NONE';
            box(other.cl).click();
            const restored = links() === all;
            box(n.cl).click();
            const letGo = picked === null, dimmed = document.querySelectorAll('.node.dim:not(.hide)').length, hiddenBack = back();
            box(n.cl).click();
            const backAgain = back();
            if (backAgain) document.querySelector('.panel .backbtn').click();
            const returned = picked === n;
            picked = null; backStack.length = 0; render(); draw();
            return {fewer, note, restored, letGo, dimmed, hiddenBack, backAgain, returned};
        }''', {})
        for key, label in (('fewer', 'panel drops the hidden connections'), ('note', 'panel says'),
                           ('restored', 'connections return'), ('letGo', 'hidden pick is let go'),
                           ('dimmed', 'passages dimmed by it'), ('hiddenBack', 'Back offers it while hidden'),
                           ('backAgain', 'Back offers it once showing'), ('returned', 'Back returns to it')):
            P('filters: ' + label, pick(fp, key))
        if (pick(fp, 'fewer') is not True or pick(fp, 'letGo') is not True
                or pick(fp, 'dimmed') != 0 or pick(fp, 'returned') is not True):
            fatal.append('the panel and the filters disagree')

        # --- zoom: a ceiling, and a width change keeps it (audit F8, 23 Dec) ---
        top = ev(page, '''() => { fit(); for (let i = 0; i < 60; i++) document.getElementById('zin').click();
            const t = vs; fit(); return Math.round(t); }''')
        P('zoom ceiling', top)
        MID = '''() => { const r = svg.getBoundingClientRect(); return [vs, (r.width/2 - vx)/vs, (r.height/2 - vy)/vs]; }'''
        ev(page, "() => { for (let i = 0; i < 5; i++) document.getElementById('zin').click(); vx -= 120; apply(); }")
        m0 = ev(page, MID)
        page.set_viewport_size({'width': 1250, 'height': 900}); page.wait_for_timeout(250)
        m1 = ev(page, MID)
        kept = (isinstance(m0, list) and isinstance(m1, list) and abs(m0[0] - m1[0]) < 1e-6
                and abs(m0[1] - m1[1]) < 1 and abs(m0[2] - m1[2]) < 1)
        P('width resize keeps the zoom and the middle', kept)
        ev(page, '() => fit()')
        page.set_viewport_size({'width': 1400, 'height': 900}); page.wait_for_timeout(250)
        refit = ev(page, '() => Math.abs(vs - fitScale()) < 1e-6')
        P('width resize refits an untouched view', refit)
        if not isinstance(top, int) or top > 10 or not kept or refit is not True:
            fatal.append('zoom has no ceiling, or a width change loses it')

        # --- the side columns resize by their edges (Kings port, 28 Nov) -------
        # Last of the desktop probes: it reloads the page.
        try:
            W = lambda sel: ev(page, '(s) => Math.round(document.querySelector(s).getBoundingClientRect().width)', arg=sel)
            GUT = '''() => [...document.querySelectorAll('.gutter')].map(g => {
                const r = g.getBoundingClientRect(); return [r.left, r.top + r.height / 2]; })'''
            gut = ev(page, GUT)
            P('resize edges', len(gut) if isinstance(gut, list) else gut)
            r0, p0 = W('.rail'), W('.panel')

            def drag(x, y, dx):
                page.mouse.move(x, y); page.mouse.down()
                page.mouse.move(x + dx, y, steps=6); page.mouse.up()
                page.wait_for_timeout(150)
            drag(gut[0][0], gut[0][1], 100)
            drag(gut[1][0], gut[1][1], -100)
            r1, p1 = W('.rail'), W('.panel')
            P('resize filters column grew by', r1 - r0)
            P('resize details panel grew by', p1 - p0)
            P('resize graph still fills the middle', ev(page,
                '() => Math.round(document.querySelector(".stage").getBoundingClientRect().width) > 300'))
            page.reload(wait_until='load'); page.wait_for_timeout(1000)
            P('resize kept after reload', W('.rail') == r1 and W('.panel') == p1)
            gut = ev(page, GUT)
            drag(gut[0][0], gut[0][1], 2000)
            P('resize filters column stops at', W('.rail'))
            for i in (0, 1):
                gut = ev(page, GUT)
                page.mouse.dblclick(gut[i][0], gut[i][1]); page.wait_for_timeout(150)
            P('resize double-click restores', W('.rail') == r0 and W('.panel') == p0)
            if r1 - r0 != 100 or p1 - p0 != 100:
                fatal.append('dragging a column edge did not resize it')
        except Exception as exc:
            P('resize probe failed', str(exc).splitlines()[0][:80])
            fatal.append('column resize probe failed')

        # --- errors raised by anything above, not just by loading -------------
        # The load-time count ran before any probe touched the page, so a
        # handler that threw on every wheel turn or filter click went unseen
        # and the run passed (audit, 22 Oct). Count everything since load.
        after = [e for e in errors if 'verses.js' not in e
                 and 'Failed to load resource' not in e][len(real):]
        P('console errors during the probes', len(after))
        for e in after:
            P('console error', e[:150])
            fatal.append('desktop probes: %s' % e)

        # --- the Word Study, with wordstudy.js beside the page ----------------
        # Everything above ran without it, which is the page's fallback. Here
        # a second copy carries it, at desktop width and at phone width.
        ws_src = os.path.join(os.path.dirname(os.path.abspath(args.page)), 'wordstudy.js')
        P('wordstudy.js present', os.path.exists(ws_src))
        if not os.path.exists(ws_src):
            fatal.append('wordstudy.js missing: run wordstudy/build.py')
        else:
            shutil.copy(ws_src, os.path.join(tmp2, 'wordstudy.js'))
            for vlabel, vargs in (('desktop', dict(viewport={'width': 1400, 'height': 900})),
                                  ('phone', dict(viewport={'width': 390, 'height': 844},
                                                 is_mobile=True, has_touch=True))):
                ctx = browser.new_context(**vargs)
                wp = ctx.new_page()
                werr = []
                wp.on('console', lambda m: werr.append(m.text) if m.type == 'error' else None)
                wp.on('pageerror', lambda e: werr.append('pageerror: %s' % e))
                wp.goto(url2, wait_until='load')
                # fetched on the first pick now; asked for here so the probes below can read
                # it at once (the pick itself is covered by the web-copy probe further down)
                ev(wp, '() => { if (typeof loadStudy === "function") loadStudy(); }')
                wp.wait_for_timeout(1500)
                pre = 'study %s ' % vlabel
                if vargs.get('has_touch'):
                    # the graph runs down the screen on a phone (Ethan, 13 Oct)
                    tg = ev(wp, '''() => {
                        const shown = [...document.querySelectorAll('.booklab')]
                            .filter(l => getComputedStyle(l).display !== 'none');
                        const b = document.querySelector('#net g').getBBox();
                        return {turned: typeof VERT !== 'undefined' ? VERT : 'NONE',
                                taller: b.height > b.width,
                                zoom: Math.round(vs * 100) / 100,
                                labels: shown.length};
                    }''')
                    for k in ('turned', 'taller', 'zoom', 'labels'):
                        P('phone graph %s' % k, pick(tg, k))
                    P('phone groups folded', ev(wp,
                        '() => { const d = document.getElementById("grpGroups"); return d ? !d.open : "NONE"; }'))
                    P('phone testament brackets inside the screen width', ev(wp, '''() => {
                        const t = [...document.querySelectorAll('.testament')];
                        return t.length ? t.every(g => { const r = g.getBoundingClientRect();
                            return r.left >= 0 && r.right <= innerWidth; }) : 'NONE'; }'''))
                    P('phone link and motif folds folded', ev(wp,
                        '() => ["grpWarrants","grpTypes","grpMotifs"].map(i => { const d = document.getElementById(i); return d ? !d.open : "NONE"; }).join(" ")'))
                    P(pre + 'gesture hint on first visit', ev(wp,
                        '() => { const h = document.getElementById("gestureHint"); return h ? (h.hidden ? "hidden" : h.textContent) : "NONE"; }'))
                    P(pre + 'zoom button size px', ev(wp,
                        '() => [...document.querySelectorAll(".zoom button")].map(b => Math.round(b.getBoundingClientRect().width) + "x" + Math.round(b.getBoundingClientRect().height)).join(" ")'))
                    ph = ev(wp, '''() => ({
                        names: [...document.querySelectorAll('.node text')].filter(t => getComputedStyle(t).display !== 'none').length,
                        summary: Math.round(document.querySelector('.grpfold > summary').getBoundingClientRect().height),
                        search: getComputedStyle(document.getElementById('q')).fontSize })''')
                    P(pre + 'passage names shown at the fitted view', pick(ph, 'names'))
                    P(pre + 'filter header height px', pick(ph, 'summary'))
                    P(pre + 'search font size', pick(ph, 'search'))
                    if pick(ph, 'names') != 0 or not isinstance(pick(ph, 'summary'), int) or pick(ph, 'summary') < 44:
                        fatal.append('phone: unreadable passage names shown, or filter headers under 44px')
                    # real touch (CDP): a finger drag on the graph, then two taps
                    # on a dot (the first after a drag may produce no click in
                    # emulation), then a near miss 12px off a dot. A drag once left
                    # the click-swallow flag set, eating the next tap (14 Oct).
                    try:
                        cdp = wp.context.new_cdp_session(wp)
                        T = lambda kind, pts: cdp.send('Input.dispatchTouchEvent', {'type': kind,
                            'touchPoints': [{'x': x, 'y': y, 'id': i} for i, (x, y) in enumerate(pts)]})
                        ev(wp, "() => document.querySelector('.stage').scrollIntoView()")
                        wp.wait_for_timeout(300)
                        sx, sy = ev(wp, "() => { const r = document.querySelector('svg#net').getBoundingClientRect(); return [r.left + r.width * 0.8, r.top + r.height * 0.5]; }")
                        T('touchStart', [(sx, sy)])
                        for k in range(1, 10):
                            T('touchMove', [(sx - 3 * k, sy - 8 * k)])
                        T('touchEnd', [])
                        wp.wait_for_timeout(300)
                        d = ev(wp, '''() => { const st = document.querySelector('svg#net').getBoundingClientRect();
                            const c = nodes.map(n => ({n, r: n.circle.getBoundingClientRect()}))
                                .filter(o => o.r.top > st.top + 80 && o.r.bottom < st.top + 300);
                            const o = c[Math.floor(c.length / 2)];
                            return {x: o.r.left + o.r.width / 2, y: o.r.top + o.r.height / 2}; }''')
                        for _ in range(2):
                            T('touchStart', [(d['x'], d['y'])]); T('touchEnd', [])
                            wp.wait_for_timeout(400)
                            if ev(wp, '() => !!picked'):
                                break
                        P(pre + 'tap after a drag selects', ev(wp, '() => !!picked'))
                        ev(wp, '() => { picked = null; render(); draw(); }')
                        wp.wait_for_timeout(400)
                        T('touchStart', [(d['x'] + 12, d['y'])]); T('touchEnd', [])
                        wp.wait_for_timeout(400)
                        P(pre + 'near-miss tap selects', ev(wp,
                            "() => !picked ? 'nothing' : picked.ref ? 'a passage' : picked.s ? 'an arc' : 'other'"))
                        P(pre + 'readout lit after a tap', ev(wp, "() => document.getElementById('readout').classList.contains('on')"))
                        ev(wp, '() => { picked = null; render(); draw(); }')
                        wp.wait_for_timeout(400)
                        P(pre + 'gesture hint after first touch', ev(wp,
                            '() => { const h = document.getElementById("gestureHint"); return h ? (h.hidden ? "hidden" : "shown") : "NONE"; }'))
                        # two fingers spread apart: the scale grows, about the midpoint
                        ev(wp, "() => document.getElementById('zfit').click()")
                        wp.wait_for_timeout(200)
                        cx, cy = ev(wp, "() => { const r = document.querySelector('svg#net').getBoundingClientRect(); return [r.left + r.width * 0.5, Math.max(r.top, 0) + 200]; }")
                        s0 = ev(wp, '() => vs')
                        GP = '''([x, y]) => { const r = svg.getBoundingClientRect();
                            return [(x - r.left - vx) / vs, (y - r.top - vy) / vs]; }'''
                        gpt = ev(wp, GP, arg=[cx, cy])
                        T('touchStart', [(cx, cy - 30), (cx, cy + 30)])
                        for k in range(1, 11):
                            T('touchMove', [(cx, cy - 30 - 9 * k), (cx, cy + 30 + 9 * k)])
                        wp.wait_for_timeout(100)
                        s1 = ev(wp, '() => vs')
                        gpt1 = ev(wp, GP, arg=[cx, cy])
                        T('touchEnd', [])
                        wp.wait_for_timeout(500)
                        ratio = round(s1 / s0, 1) if isinstance(s1, (int, float)) and isinstance(s0, (int, float)) and s0 else 'NONE'
                        P(pre + 'pinch out zoom ratio', ratio)
                        held = (isinstance(gpt, list) and isinstance(gpt1, list)
                                and abs(gpt[0] - gpt1[0]) < 2 and abs(gpt[1] - gpt1[1]) < 2)
                        P(pre + 'pinch keeps the point under the fingers', held)
                        P(pre + 'pinch selects nothing', ev(wp, '() => !picked'))
                        if not isinstance(ratio, float) or ratio < 2.5 or not held:
                            fatal.append('pinch did not zoom in on a phone')
                        for _ in range(2):
                            T('touchStart', [(cx, cy - 120), (cx, cy + 120)])
                            for k in range(1, 11):
                                T('touchMove', [(cx, cy - 120 + 11 * k), (cx, cy + 120 - 11 * k)])
                            T('touchEnd', [])
                            wp.wait_for_timeout(500)
                        P(pre + 'pinch in stops at the floor', ev(wp, '() => vs < %r && vs >= minScale - 1e-9' % s1))
                        # the address bar sliding away changes only the height: the view must stay
                        ev(wp, "() => document.getElementById('zin').click()")
                        hb = ev(wp, '() => [vx, vy, vs].map(x => Math.round(x))')
                        wp.set_viewport_size({'width': 390, 'height': 760})
                        wp.wait_for_timeout(300)
                        P(pre + 'height-only resize keeps the zoom', ev(wp, '() => [vx, vy, vs].map(x => Math.round(x))') == hb)
                        wp.set_viewport_size({'width': 390, 'height': 844})
                        wp.wait_for_timeout(300)
                        ev(wp, "() => document.getElementById('zfit').click()")
                        wp.wait_for_timeout(300)
                    except Exception as exc:
                        P(pre + 'touch probe failed', str(exc).splitlines()[0][:60])
                    # the motif explanation, by tap: a title attribute never showed on a phone
                    # the motifs start folded on a phone (21 Oct): open them as a reader would
                    try:
                        wp.locator('#grpMotifs > summary').tap(timeout=5000)
                        wp.wait_for_timeout(100)
                        wp.locator('#mlabel').tap(timeout=5000)
                        wp.wait_for_timeout(100)
                    except Exception as exc:
                        P(pre + 'motif tip tap failed', str(exc).splitlines()[0][:60])
                    P(pre + 'motif tip on tap', ev(wp,
                        '() => { const t = document.getElementById("mtip"); return t ? (t.hidden ? "hidden" : "shown") : "NONE"; }'))
                    try:
                        wp.locator('#mlabel').tap(timeout=5000)   # and close it again
                    except Exception:
                        pass
                P(pre + 'passages', ev(wp, '() => window.WS ? WS.count : "NONE"'))
                P(pre + 'empty note', ev(wp,
                    '() => (document.querySelector(".panel .note")||{}).textContent?.slice(0,46) || "NONE"'))
                st = ev(wp, '''() => {
                    const n = [...document.querySelectorAll('.node')]
                        .find(g => g.getAttribute('aria-label') === 'Matthew 23:23');
                    if (!n) return {found: false};
                    n.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
                    return {
                        found: true,
                        reading: (document.querySelector('.ws-reading')||{}).textContent?.slice(58, 98) || 'NONE',
                        kjv: (document.querySelector('.ws-kjv')||{}).textContent?.slice(0, 40) || 'NONE',
                        words: document.querySelectorAll('.ws-e').length,
                        summary: !!document.querySelector('.panel .gist-sm'),
                        connections: document.querySelectorAll('.panel .link').length
                    };
                }''')
                for k in ('reading', 'kjv', 'words', 'summary', 'connections'):
                    P(pre + k, pick(st, k))
                # the panel: grows with the window on desktop; a bottom sheet on a
                # phone that is on screen once something is selected (C2, 13 Oct)
                wp.wait_for_timeout(400)
                P(pre + 'panel', ev(wp, '''() => {
                    const p = document.getElementById('panel'), r = p.getBoundingClientRect();
                    return getComputedStyle(p).position === 'fixed'
                        ? 'sheet ' + (r.top < innerHeight - 40 ? 'on screen' : 'off screen')
                        : 'column ' + Math.round(r.width) + 'px';
                }'''))
                if vargs.get('has_touch'):
                    low = ev(wp, '''() => {
                        picked = null; backStack.length = 0; render(); draw();
                        document.querySelector('.stage').scrollIntoView();   // the graph, not the folded filters
                        fit(true);   // the opening view: fully fitted, nothing sits low enough to test
                        const c = nodes.filter(n => { const r = n.circle.getBoundingClientRect();
                            return r.top > innerHeight * 0.7 && r.bottom < innerHeight - 20; });
                        if (!c.length) return 'no passage low on screen';
                        c[0].el.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                        const r = picked.circle.getBoundingClientRect(), y = r.top + r.height / 2;
                        return y > 0 && y < innerHeight * 0.45;
                    }''')
                    P(pre + 'low passage brought above the sheet', low)
                    if low is not True:
                        fatal.append('phone: a picked passage stayed under the sheet')
                    pb = ev(wp, '''() => {
                        const n = [...document.querySelectorAll('.node')]
                            .find(g => g.getAttribute('aria-label') === 'Matthew 23:23');
                        n.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                        const first = picked;
                        document.querySelector('.panel .link').click();
                        const b = document.querySelector('.sheetbar .backbtn');
                        const r = b && b.getBoundingClientRect();
                        const ok = !!b && !b.hidden && r.width >= 40;
                        if (ok) b.click();
                        return ok && picked === first;
                    }''')
                    P(pre + 'back in the sheet bar', pb)
                    if pb is not True:
                        fatal.append('the Back button is missing from the phone sheet')
                    wp.wait_for_timeout(400)
                    # tapping the sheet handle twice (full, then half) must not
                    # open a word: the tap's click once leaked through to the word
                    # that moved under the finger (13 Oct)
                    try:
                        for _ in range(2):
                            wp.locator('.sheetbar .grab').tap(timeout=5000)
                            wp.wait_for_timeout(350)
                    except Exception as exc:
                        P(pre + 'sheet handle tap failed', str(exc).splitlines()[0][:60])
                    P(pre + 'sheet handle taps open a word', ev(wp, '() => !!document.querySelector(".ws-pos")'))
                    ev(wp, '() => { const b = document.querySelector("[data-ws-back]"); if (b) b.click(); }')
                w = wp.locator('.ws-e').nth(3)
                if not vargs.get('has_touch'):
                    # hover synonyms: a real pointer, since the tooltip listens for mouseover
                    try:
                        w.hover(timeout=5000); wp.wait_for_timeout(150)
                    except Exception as exc:
                        P(pre + 'hover failed', str(exc).splitlines()[0][:60])
                    P(pre + 'hover tip', ev(wp, '''() => { const t = document.querySelector('.ws-tip');
                        return t && !t.hidden ? t.textContent.replace(/\\s+/g, ' ').trim() : 'hidden'; }'''))
                try:
                    (w.tap if vargs.get('has_touch') else w.click)(timeout=5000)
                    wp.wait_for_timeout(150)
                except Exception as exc:
                    P(pre + 'select failed', str(exc).splitlines()[0][:60])
                sd = ev(wp, '''() => ({
                    pos: (document.querySelector('.ws-pos')||{}).textContent || 'NONE',
                    orig: (document.querySelector('.ws-orig')||{}).textContent || 'NONE',
                    lexicons: document.querySelectorAll('.ws-lex details').length,
                    credit: !!document.querySelector('.ws-credit'),
                    overflowX: document.documentElement.scrollWidth - innerWidth
                })''')
                for k in ('pos', 'orig', 'lexicons', 'credit', 'overflowX'):
                    P(pre + 'word ' + k, pick(sd, k))
                back = ev(wp, '''() => {
                    const b = document.querySelector('[data-ws-back]');
                    if (!b) return 'NONE';
                    b.click();
                    return !!document.querySelector('.ws-reading');
                }''')
                P(pre + 'back to passage', back)
                real2 = [e for e in werr if 'verses.js' not in e and 'Failed to load resource' not in e]
                P(pre + 'console errors', len(real2))
                for e in real2:
                    fatal.append('%s: %s' % (vlabel, e))
                if pick(st, 'words') in (0, 'MISSING') or pick(sd, 'orig') in ('NONE', 'MISSING'):
                    fatal.append('the Word Study did not open at %s width' % vlabel)
                ctx.close()

        # --- as the web serves it: what is asked for, and when (audit F5, F12) -
        # A made-up https host answered from tmp2, since a file:// or localhost
        # copy is allowed to ask for verses.js and the live page is not.
        ctx = browser.new_context(viewport={'width': 1400, 'height': 900})
        wp = ctx.new_page()
        asked, werr = [], []

        def serve(route):
            name = route.request.url.split('/')[-1] or 'index.html'
            asked.append(name)
            f = os.path.join(tmp2, name)
            if os.path.exists(f):
                route.fulfill(path=f)
            else:
                route.fulfill(status=404, body='')
        wp.route('https://smoke.test/**', serve)
        wp.on('pageerror', lambda e: werr.append(str(e)))
        wp.goto('https://smoke.test/', wait_until='load'); wp.wait_for_timeout(500)
        P('web copy asks for verses.js', 'verses.js' in asked)
        early = 'wordstudy.js' in asked
        P('web copy asks for the Word Study before a pick', early)
        CLICK = '''(r) => { [...document.querySelectorAll('.node')].find(g => g.getAttribute('aria-label') === r)
            .dispatchEvent(new MouseEvent('click', {bubbles: true})); }'''
        ev(wp, CLICK, arg='Matthew 23:23')
        P('web copy while it loads', ev(wp, '() => (document.querySelector(".panel [role=status]") || {}).textContent || "NONE"'))
        try:
            wp.wait_for_selector('.ws-reading', timeout=8000); came = True
        except Exception:
            came = False
        P('web copy reading arrives after a pick', came)
        ev(wp, CLICK, arg='Luke 11:42')
        P('web copy Word Study requests', asked.count('wordstudy.js'))
        if 'verses.js' in asked or early or not came or asked.count('wordstudy.js') != 1:
            fatal.append('the web copy loads the wrong files, or at the wrong time')

        # --- phone to desktop and back with a passage open (audit F8) ----------
        BACK = '''() => { const b = [...document.querySelectorAll('.backbtn')][0];
            return !!b && b.offsetParent !== null ? (b.closest('.sheetbar') ? 'in the sheet bar' : 'in the panel corner') : 'not on screen'; }'''
        where = [ev(wp, BACK)]
        for w, h in ((390, 844), (1400, 900)):
            wp.set_viewport_size({'width': w, 'height': h}); wp.wait_for_timeout(400)
            where.append(ev(wp, BACK))
        P('Back, desktop to phone to desktop', ', '.join(map(str, where)))
        left = ev(wp, '() => document.body.classList.contains("sheet-open")')
        P('phone sheet space left on desktop', left)
        if where != ['in the panel corner', 'in the sheet bar', 'in the panel corner'] or left is not False:
            fatal.append('changing layout with a passage open misplaces Back')
        P('web copy errors', len(werr))
        for e in werr:
            fatal.append('web copy: %s' % e)
        ctx.close()

        browser.close()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(tmp2, ignore_errors=True)

P('fatal', len(fatal))
for f in fatal:
    P('fatal reason', f[:150])
sys.exit(1 if fatal else 0)
