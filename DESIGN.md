# SupportTrace design system

Frontend design ported from the author's **AI Security Plane** project
(`AI-security-plane/platform/frontend`, its `DESIGN.md`): *a commit graph
on paper* — ink for structure, colour only for state. Tokens below mirror
that system (light ramp + its night ramp for dark mode).

## Tokens (see `app/static/style.css`)

- Paper `#fafaf9` ground, Sheet `#ffffff` cards, Sidebar Paper `#f4f3f1`;
  graphite ramp ink `#171716` → ink-600/500/200/150/100. Dark mode turns
  the same ramp around (`#121211` ground, `#1a1a19` card, `#ecebe8` ink)
  with lifted muted/code tokens for AA contrast.
- **Theme selection:** defaults to the OS preference via
  `@media (prefers-color-scheme: dark)` (`:root:not([data-theme="light"])`)
  when no choice is stored. The sidebar theme toggle writes `data-theme`
  (`"light"` or `"dark"`) and persists it in `localStorage` under
  `st-theme`, which always overrides the system default. Toggle label
  and `aria-pressed` stay synced on load and on system theme changes.
- State hues only: Passed Green `#1f7a4d`, Medium Amber `#9a5706`,
  Finding Red `#b42318`, High Rust `#c2410c` (lifted in dark mode).
- Type: **no external CDN webfonts.** Refined system sans stack
  (`ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI",
  Roboto, "Helvetica Neue", Arial, sans-serif`) for UI copy and headings,
  with `ui-monospace` (`SFMono-Regular, Menlo, Monaco, Consolas, ...`) and
  tabular numerals for data — evidence excerpts, counts, timings, and IDs.
- Radius 6/8/10/14px; cards 14px with 16–20px padding; flat surfaces lifted
  by tone steps and 1px hairlines, never shadows. Content column is capped
  at `1160px` for comfortable reading on wide displays.

## Components

- **Brand mark:** the fork-and-merge graph glyph (vertical main line,
  branch curving out and back, hollow nodes filled with the sidebar tone).
- **Sidebar:** active item carries a 2×18px ink rail that fades in;
  sentence case throughout, simulated-app health dot (checking / ok /
  unreachable), and accessible theme toggle. Collapses into a scrollable
  top bar below `980px`.
- **Buttons:** one ink action per view (Ink fill, Paper text, 10px radius,
  press nudges 1px); outline is Paper + hairline; destructive is a 10%
  red wash, never a solid block. Touch targets are at least `40px` tall;
  async actions show a disabled busy state with spinner and updated label.
- **Badges:** status = wash + text (tone wash); severity = dot + text
  in its state colour, no fill, never colour alone.
- **Investigation steps & diagnosis:** steps are drawn as a commit-graph
  rail with solid nodes; the diagnosis panel carries a 3px ink left rail
  as the merge point the engineer must approve, with an evidence-derived
  confidence bar (switches to Passed Green when verified).
- **Evidence excerpts:** monospace blocks wrapped on a dedicated tonal
  background (`--code-bg`) with a 1px hairline border (`--code-border`).
- **Loading skeletons:** tonal shimmer placeholders for stats, activity,
  trace, case/knowledge lists, and evaluation rows while `aria-busy="true"`
  is set on the region.
- **Empty & error states:** unified centered `.empty-state` card with an
  inline SVG glyph, heading, one-line guidance, and optional action button
  (distinguishing "no items yet" from "no search results"). Failed fetches
  render an inline `.error-state` with a Retry button.
- **Toasts:** bottom-right `aria-live` notification stack for async
  completion, warnings, and errors, with dismiss buttons and full-width
  mobile layout.

## Motion

The app barely moves, as in AISCP: colour/background transitions at
180–200ms with `cubic-bezier(0.23,1,0.32,1)`, a 180ms screen crossfade,
subtle skeleton shimmer while loading, and the live-status pulse (1.6s)
only while checking health or running an investigation.
`prefers-reduced-motion` collapses all durations and turns skeleton
shimmers and pulses into static surfaces; content is visible without
animation.
