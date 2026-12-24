# Requirements: decisions the page must keep

One accepted decision per line, newest last. A `check:` marker must survive in the
built file; `/publish` checks them. Never delete a line to make the check pass.

- 2026-10-13: titles and labels in Title Case, with & for "and". check: function titleCase  in: concordagraph.html
- 2026-10-13: on phones the graph is turned, Genesis at the top. check: const VERT_MQ = matchMedia('(max-width: 767px)')  in: concordagraph.html
- 2026-10-13: on phones the details panel is a bottom sheet. check: class="sheetx"  in: concordagraph.html
- 2026-10-14: the groups fold away, closed by default on phones. check: id="grpGroups"  in: concordagraph.html
- 2026-10-21: link strength, link kind and motifs fold like the groups. check: 'grpWarrants','grpTypes','grpMotifs'  in: concordagraph.html
- 2026-10-21: brackets name the two testaments. check: function placeTestaments  in: concordagraph.html
- 2026-10-21: the "by group" network view stays removed.
- 2026-10-22: the emblem is nested arcs over ten passages; the preview card is dark. check: icons/og-card.png  in: concordagraph.html
- 2026-11-28: a Back button steps between picks. check: function goBack  in: concordagraph.html
- 2026-11-28: the side columns resize by their edges, kept per reader. check: cg-panel-widths  in: concordagraph.html
- 2026-11-28: pinch zoom, with a one-time gesture hint. check: cg-gesture-hint  in: concordagraph.html
- 2026-12-23: the Word Study file loads on the first pick, not at load. check: function loadStudy  in: concordagraph.html
- 2026-12-23: a pick the filters hide is let go, and the panel lists only what is showing. check: function filtersChanged  in: concordagraph.html
- 2026-12-23: zoom has a ceiling, and a width change keeps the zoom. check: const MAX_SCALE  in: concordagraph.html
