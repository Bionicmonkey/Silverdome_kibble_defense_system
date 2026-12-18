# Phase 3 — UI Review

**Audited:** 2026-12-18
**Baseline:** Abstract 6-pillar standards (no UI-SPEC.md exists for this phase)
**Screenshots:** not captured (no dev server on localhost:3000/5173/8080 — MonitorAppweb Flask app not running; code-only audit)
**Interaction captures:** off (workflow.ui_interaction_capture is false) — all interaction findings are code-derived and labeled as such

**Audit scope note:** The frontend under audit is the two Jinja/vanilla-JS templates in `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/` (timeline.html, 856 lines; dashboard.html, 413 lines), per the orchestrator's path note. Phase 03's own diff (commits `ddfa5eb`, `2056a22`) is the species-fed icon/highlight resolution: `iconSource` block at timeline.html:592-600, `refreshLastEvent` at dashboard.html:283-287. **Phase 03's delta was verified correct against its plan** (guard gates re-checked live: `iconSource` ×3, `entry.animal.toUpperCase()` ×1, `lastAnimal.species` ×2, working tree clean). Nearly all findings below are **pre-existing defects in the audited surface** — provenance is tagged per finding so disposition can separate phase-introduced regressions (none found) from page-level debt. Contrast ratios are computed (WCAG 2.x relative luminance), not eyeballed.

---

## Pillar Scores

| Pillar | Score | Key Finding |
|--------|-------|-------------|
| 1. Copywriting | 3/4 | Domain-specific voice with real defects: "No events found." misused as loading/error state, "1 photos" pluralization, raw `20261212` in viewer title, cross-page time-format split |
| 2. Visuals | 2/4 | Divergent `getAnimalIcon` tables (same animal, different icon per page), overlapping timeline dots (no positioned ancestor), icon-only buttons with no aria-labels, dead `.event-icon` CSS |
| 3. Color | 2/4 | Primary CTA fails AA at 2.24:1 (hover 1.67:1); 3 more contrast failures; ~27 hardcoded hex colors, zero tokens, palette drift between sibling pages |
| 4. Typography | 2/4 | 14 distinct font sizes across two pages (standard flags >4), no line-height anywhere, no scale, inconsistent weight spelling |
| 5. Spacing | 3/4 | Timeline largely holds a 0.25rem grid; dashboard mixes px/rem, 6 inline-styled elements, `&nbsp;` used as layout separators |
| 6. Experience Design | 2/4 | BLOCKER: diff-polling keyed on date-string cluster IDs means same-day new events never render; deletions never reflected; fetch errors silent behind a misleading empty state |

**Overall: 14/24**

---

## Top 3 Priority Fixes

1. **[BLOCKER] Timeline change-detection is keyed on date strings — same-day new events never appear.** `grouping.py:179` sets cluster `"id": cluster[0]["date_str"]`, so every cluster on one day shares one ID; `hasNewEvents` (timeline.html:815-818) only re-renders when an ID is *new*. After the first render of a day, new detections that day are invisible until an event from a *different* day (or an arm entry with `id: undefined`) coincidentally triggers a render. Arm entries carry no `id` at all (`app.py:138-143`), so they all hash to `undefined` in the cache set. User impact: the timeline's core job — showing recent detections — silently fails for the most common case (intraday events); a hard refresh is the only workaround. Fix: give clusters a unique identity (e.g. `f"{date_str}|{start_ts}|{end_ts}"` server-side in `api_events`, or add a real per-cluster ID in `_make_cluster`), and make the diff bidirectional — re-render when the ID *set* changes in either direction (adds **or** removals), which also fixes finding W3 (culled events lingering). Pre-existing (predates the Phase 03 diff), but it lives in the audited surface and defeats the page's purpose.

2. **[WARNING] Misleading empty/loading/error conflation on the timeline — "No events found." is the page's answer to everything.** timeline.html:851 calls `renderEvents([])` at startup, which paints "No events found." (line 538) *before the first fetch resolves* — the static "Loading events..." markup (line 440) is unreachable dead copy. If the fetch then fails, the catch (lines 843-845) only does `console.error`, so with 2,528 events on disk the user can be left staring at "No events found." indefinitely with no error indication and no retry. Dashboard has the same pattern in miniature (`refreshState`/`refreshLastEvent` catches at dashboard.html:265-267, 294-296 leave "Loading..."/"No events yet" stuck). Fix: don't call `renderEvents([])` on init (keep the loading state until first response); add a distinct user-visible error state with a retry affordance in both catch blocks; reserve "No events found." for a confirmed empty API response.

3. **[WARNING] Primary CTA fails contrast at 2.24:1.** dashboard.html:40-57 `.events-btn` renders white (#ffffff) text on #00c853 — computed 2.24:1, below the 4.5:1 AA floor for normal text and even the 3:1 large-text floor; the hover state (#00e676) is worse at 1.67:1. This is the dashboard's only primary action ("Open Events"). Fix (either option computes clean): darken the background to ≤ #007e33 keeping white text (5.21:1), or keep #00c853 and switch the label to dark #0a2413 (7.36:1); re-verify the hover state in both cases.

---

## Detailed Findings

### Pillar 1: Copywriting (3/4)

The voice is domain-specific and mostly good: "Recent animal detections from the feeder camera" (timeline.html:437), the two distinct image-empty variants "No images available for this date." vs "No images available for this event." (timeline.html:669, 680), and the actionable "Camera image unavailable -- check AnimalDetector connection" (dashboard.html:216). Findings against abstract standards:

- **WARNING — State copy is wrong for the state it appears in.** "No events found." doubles as the loading flash and the permanent fetch-failure face (timeline.html:538, 851; see Experience W1). "Loading..." on the dashboard arm-state panel (dashboard.html:199) persists forever on `/api/state` failure. Copy that misinforms is worse than generic copy.
- **MINOR — "N photos" never singularizes.** timeline.html:607 renders `entry.event_count + ' photos'`; `event_count=1` clusters are real (grouping.py:57 explicitly discusses "event_count=1 clusters"). Reads "1 photos".
- **MINOR — Raw machine-format date in user-facing title.** timeline.html:658: `'Event Images — ' + dateStr` yields "Event Images — 20261212" while every other date on the page is human-formatted (`formatDayGroupHeader`, `formatTime`).
- **MINOR — "Updated Xms ago" is semantically wrong.** dashboard.html:341/356 compute `Date.now() - lastImageUpdate` where `lastImageUpdate` is set at fetch *start* (line 325) — the safety-net path always prints "Updated 2000ms ago" regardless of actual freshness.
- **MINOR — Cross-page format splits.** Time renders "10:30 AM" on the timeline (timeline.html:485) but "10:30PM" on the dashboard (dashboard.html:318); labels are uppercased on the timeline ("CAT (PUMPKIN)", timeline.html:605) but raw-case on the dashboard ("cat (PUMPKIN)", dashboard.html:289). Same data, two presentations.
- **MINOR — Typographic nits.** Double-hyphen `--` stands in for an em dash (dashboard.html:194, 216); unknown arm actions fall back to a ☢ radioactive symbol (timeline.html:530) — semantically odd, and inconsistently encoded as an HTML entity while its siblings return raw emoji.

### Pillar 2: Visuals (2/4)

Hierarchy and focal structure are sound (centered h1 + subtitle, day-column grid, icon+label rows, newest day leftmost), and Phase 03's own icon-resolution change is correct — `cat (Raccoon)` now resolves species `cat` → 🐱 with no highlight, exactly per plan. But the surrounding visual system has notable gaps:

- **WARNING — The two `getAnimalIcon` tables have diverged.** timeline.html:509-522 vs dashboard.html:360-372: labels containing *otter*, *raven*, *rat*, or *insect/bee/wasp/fly* get a real icon on the timeline (🐄/🐦/🐭/🦋) but the generic fox 🦊 on the dashboard (missing branches). The dead opossum branches also differ (🐾 vs 🐀 — and dashboard.html:366's comment says "sheep", matching neither). Phase 03's D-02 explicitly scoped de-duplication out, but the user-visible consequence is real: the same event shows different icons on two pages. The server-side `species` field is now the single source of truth for *selection* — the icon *tables* should follow it into one shared asset.
- **WARNING — Timeline dots stack on top of each other.** `.event-dot` (timeline.html:208-218) is `position: absolute; left: 1px; top: 50%`, but `.event-row` has no `position: relative` — the nearest positioned ancestor is `.events-spine` (line 132-135), so every dot in a day group resolves to the same point (1px from the spine's left edge, 50% of its height). Code-derived from the CSS cascade (no screenshot available): expect one stray dot at mid-height per day column instead of per-row spine alignment. Fix: add `position: relative` to `.event-row`.
- **WARNING — Icon-only buttons lack aria-labels/tooltips.** Three ✕ buttons (timeline.html:448, 455; dashboard.html:220) carry only the `&#10005;` glyph — the abstract standard requires aria-label or tooltip pairing. Zero `aria-*` attributes exist anywhere in either template.
- **WARNING — Dead/conflicting CSS and inert icon-column styling.** `#events-area` is declared twice with conflicting `overflow` (timeline.html:22-29 `hidden` vs 66-74 `visible` — later wins; the first block is dead). `.event-icon` sets `width: 1.5rem; text-align: center; flex-shrink: 0` (timeline.html:181-186) but it's a span inside a non-flex `.event-row` — all three properties are inert, so the 24px opossum `<img>` and ~19px emoji don't align in a consistent column.
- **MINOR — Mixed icon systems.** Opossum gets a photograph (`/opossum-icon.jpg`, route verified at app.py:275-280, file present) while every other species gets a platform-dependent emoji; ferret maps to 🐄 (cow), squirrel to 🐭 (mouse) — semantically wrong fallbacks that predate the phase but render on live rows.
- **MINOR — Heading-level skip.** Timeline goes h1 → h3 (viewer-header, timeline.html:447) with no h2; dashboard is clean h1 → h2.
- **MINOR — No dashboard mobile breakpoint.** `.panels-row` stays `1fr 1fr` below 600px (dashboard.html:33-39); the only `@media` block (line 172) adjusts `#modal-close`. At a 375px viewport each panel is ~150px wide with a 2rem state display inside.
- **MINOR — `&nbsp;` used as layout spacing** between label/time/photo-count (timeline.html:606-607) instead of flex/gap — wrapping behavior on the fixed 260px day columns is at the mercy of entity spacing.

### Pillar 3: Color (2/4)

The dark navy theme is cohesive as a family, and the highlight combo passes strongly (#1a0a00 on #FFDB58 = 14.28:1). But computed contrast auditing (WCAG relative luminance) fails four pairs, and token discipline is absent:

- **WARNING — Primary CTA 2.24:1** (see Top Fix 3). dashboard.html:49-56.
- **WARNING — Muted-text cluster fails AA for small text.** Computed: #8080a0 on #1a1a2e = **4.48:1** — used for `.event-time` (0.75rem, timeline.html:161-165), `.img-count` (line 235-238), `.month-year` (0.7rem, line 108-111); on the viewer background #16213e it drops to **4.17:1** for `.image-timestamp` (0.7rem). Empty-state #606080 = **2.83:1** (timeline.html:338-343). Version footer #4a4a6e = **2.03:1** (dashboard.html:183-188). A drop-in fix for the first group: #9a9ab8 computes 6.24:1.
- **WARNING — No token layer; ~27 unique hardcoded hex colors** across the two templates (timeline: 19 unique incl. #0a0a1e, #32325e, #4a9eff, #b8860b; dashboard: 15 unique incl. #004d1a, #4d0000, #4d3800, #ffab40, #ffe0a0). Zero CSS custom properties in either file (`grep -- "--var:"` = 0/0).
- **WARNING — Palette drift between sibling pages.** Two different "muted text" grays (#8080a0 timeline vs #8888a0 dashboard — and they compute differently: 4.48 vs 4.94), `#fff` vs `#ffffff` vs `#000` spelling variants, two different greens for the same role (#00e676 vs #00c853 on the CTA hover chain).
- **WARNING — Accent spread violates 60/30/10 discipline.** Six competing accent hues on two pages: green (#00e676/#00c853), gold (#ffd700), blue (#4a9eff — used exactly once), mustard (#FFDB58), red (#ff5252), orange (#ffab40). The abstract standard flags accent overuse; nothing marks a single primary accent.
- **MINOR — Highlight is color-only encoding for raccoon/ferret rows** (timeline.html:174-178, 594-597): the yellow background is the sole non-icon signal (opossum rows at least swap to the photo icon); WCAG 1.4.1 use-of-color.
- Passing pairs worth recording: body text 12.92:1, day-num 17.06:1, arm-label 9.72:1, all three state panels 5.00-6.06:1, stale indicator 11.15:1, viewer error text 4.98:1.

### Pillar 4: Typography (2/4)

System font stack (no web fonts — fine), but the scale discipline is absent:

- **WARNING — 14 distinct font sizes across the two pages** (0.7, 0.75, 0.85, 0.9, 0.95, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2 rem). The abstract standard flags >4. Timeline alone uses 10 (five of them exactly once: 1.2/1.3/1.4/1.5/0.95); the sibling pages disagree on the h1 (1.5rem vs 1.8rem) and share only coincidental overlaps.
- **WARNING — No line-height declared anywhere** in either template (zero `line-height:` except the close-button `line-height: 1`), so every text block runs at UA default (~1.2) — tight for the 0.85rem multi-line row content and the 2rem state display.
- **MINOR — Inconsistent weight notation:** `font-weight: 600` ×4, `700` ×1 (timeline.html:92), and the keyword `bold` ×1 (dashboard.html:67) for the same 700 value. Three spellings, two effective weights — at least the weight count itself (2) is within standard.
- **MINOR — One inline `font-size:0.85rem` with no space** (dashboard.html:206 inline style) — formatting drift within the same file.

### Pillar 5: Spacing (3/4)

The timeline largely holds a 0.25rem grid (1rem ×9, 0.5rem ×6, 0.75rem ×4, 0.25rem ×4, 1.5rem ×2), so this is the strongest pillar — but not clean:

- **MINOR — rem/px mix with no stated convention.** Dashboard layout spacing uses px one-offs (gap 6px, padding 8px/12px, margin 12px, 2px icon nudge — dashboard.html:44, 100, 103, 286) alongside its rem values; the two sibling pages disagree on units for the same roles.
- **MINOR — Six inline-styled elements bypass the stylesheet** (timeline.html:669, 680, 711; dashboard.html:206, 213, 286), each carrying its own spacing/color values (e.g. `gap:0.5rem; font-size:0.85rem; color:#8888a0` inline on #last-event-text) — these are exactly the values that drift first (and #8888a0 vs #8080a0 already has).
- **MINOR — Off-grid one-offs:** `margin-bottom: 0.15rem` (timeline.html:164) and `padding: 0.4rem` (line 199) break the 0.25 rhythm; `.event-row` 0.5rem padding vs `.arm-action` 0.4rem for visually identical rows.
- **MINOR — Magic-number coupling:** `max-height: calc(100vh * 7 / 20 - 80px)` (timeline.html:311, 422) hardcodes the 13/7 flex ratio and a magic 80px/96px chrome allowance — commented and deliberate, but any flex-ratio change silently breaks thumbnail fit.
- Passing: `box-sizing: border-box` reset on both pages, consistent 2rem/1rem page gutters, documented dvh mobile fallback (timeline.html:411-431).

### Pillar 6: Experience Design (2/4)

Genuine strengths first: context-preserving polling (scroll positions + expanded-viewer state, timeline.html:789-848), the off-screen preload pattern that avoids broken-image flash (dashboard.html:333-357), the blinking stale indicator with a 10s threshold, lazy-loaded viewer images, Escape/backdrop close, zoom toggle, and distinct viewer empty/error copy. Against the pillar rubric, however, three of five checked areas have real gaps — all findings below are code-derived (interaction capture is off; no screenshots):

- **BLOCKER — Same-day updates never render (see Top Fix 1).** timeline.html:815-818 + grouping.py:179 date-string IDs + `app.py:138-143` arm entries with no ID. The diff-based render only fires on *unseen IDs*; IDs are dates; same-day events and arm actions are therefore invisible after the first render of the day.
- **WARNING — Deletions are never reflected.** `hasNewEvents` checks adds only — when the compactor culls files between runs (this project's core job), culled clusters and shrunken counts persist on screen indefinitely, and the API's newest-50 cap (app.py:321-322) never propagates. A bidirectional set-diff fixes both this and the BLOCKER.
- **WARNING — Silent fetch failures + misleading empty state (see Top Fix 2).** Both pages' catch blocks are `console.error`-only; the viewer has a proper error state (timeline.html:711) but the primary `/api/events` path does not.
- **WARNING — Viewer "restore" actually closes the viewer.** timeline.html:832-838 calls `showImageViewer(expandedEventId, expandedStartTs, expandedEndTs)` after a re-render; inside, `currentExpandedId` still holds the same composite key, so the toggle-off branch at line 650 fires and the panel hides instead of refreshing — the exact opposite of the comment's intent ("Restore viewer for expanded event"). The dead check at line 641 (`currentExpandedId === dateStr`, never true since line 656 always stores the composite key) corroborates the key confusion. Code-derived; high confidence from the control flow.
- **WARNING — Core interactions are keyboard-inaccessible.** Event rows are click-only divs (timeline.html:601-609, 621-630 — no `tabindex`, `role`, or keydown) and the dashboard camera is a click-only `<img>` (dashboard.html:213). A keyboard user cannot open the image viewer at all. Zero `:focus`/`:focus-visible`/`outline` styles exist (grep: 0 hits); the three real `<button>`s keep UA-default rings, but no focus is ever moved into or trapped within the modal on open (timeline.html:726-734, dashboard.html:378-384).
- **WARNING — Infinite blink with no `prefers-reduced-motion`** (dashboard.html:106-113, 1.2s infinite; grep: 0 hits in either file). It's a color pulse rather than a luminance flash, so not a seizure-risk per se, but motion-sensitive users get no off switch.
- **MINOR — No loading indicator while fetching event images:** the viewer clears (timeline.html:657) and stays blank until the response lands (lines 664-709) — on a LAN/Pi deployment that's a visible dead panel.
- **MINOR — Dashboard error surfacing is partial:** `/api/state` failure is at least indirectly visible via the stale indicator (refreshImage calls `showStaleIndicator` every 2s against `lastStateUpdate`), but `refreshLastEvent` failure leaves "No events yet" with no hint, and `lastImageUpdate` is stamped at fetch *start* (dashboard.html:325) so the stale timer understates image-path failures.

---

## Registry Safety

Skipped — no `components.json` in either repo (no shadcn; Flask/Jinja + vanilla JS surface, no third-party registries to audit).

---

## Recommendation Count

- Priority fixes: 3 (Top 3 above — 1 BLOCKER, 2 WARNING)
- Minor recommendations: 16 (remaining WARNING/MINOR findings in the detailed sections)
- Total findings: 19

## Phase 03 Delta Verdict

The phase's own changes are **correct and complete** per 03-01-PLAN.md: `iconSource = entry.species || entry.animal || ''` (timeline.html:592) feeds all three regexes, the highlight class, and `getAnimalIcon` (lines 593-600); the dashboard mirrors the resolution (dashboard.html:283-284); full-label render spans are byte-identical (timeline.html:605 `entry.animal.toUpperCase()` ×1; dashboard.html:289); arm entries branch before icon logic; the `/opossum-icon.jpg` and `/opossum-photo.jpg` routes resolve to files present at the repo root (app.py:271-288). No phase-introduced regressions were found. The scores above reflect the templates as shipped, with pre-existing debt tagged as such — the BLOCKER and most WARNINGs predate `ddfa5eb`/`2056a22` but sit in the surface Phase 03 owns.

---

## Files Audited

- C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/timeline.html (856 lines — full read)
- C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/dashboard.html (413 lines — full read)
- C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/app.py (334 lines — API surface, routes, entry shape)
- C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/species.py (62 lines — extract_species contract)
- C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/grouping.py (targeted — `_make_cluster` ID semantics, event_count=1 evidence)
- Phase artifacts: 03-01-SUMMARY.md, 03-02-SUMMARY.md, 03-01-PLAN.md, 03-02-PLAN.md, 03-CONTEXT.md
- Git state: commits `ddfa5eb`, `2056a22` confirmed touching both templates; working tree clean for audited paths
