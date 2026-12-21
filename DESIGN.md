# SupportTrace design system

Frontend design ported from the author's **AI Security Plane** project
(`AI-security-plane/platform/frontend`, its `DESIGN.md`): *a commit graph
on paper* — ink for structure, colour only for state. Tokens below mirror
that system exactly (light ramp + its night ramp for dark mode, selected
by `prefers-color-scheme`).

## Tokens (see `app/static/style.css`)

- Paper `#fafaf9` ground, Sheet `#ffffff` cards, Sidebar Paper `#f4f3f1`;
  graphite ramp ink `#171716` → ink-600/500/200/150/100. Dark mode turns
  the same ramp around (`#121211` ground, `#1a1a19` card, `#ecebe8` ink).
- State hues only: Passed Green `#1f7a4d`, Medium Amber `#a15c07`,
  Finding Red `#b42318`, High Rust `#c2410c` (lifted in dark mode).
- Type: Schibsted Grotesk at weights **400/500 only**; Geist Mono (tabular)
  exclusively for data — evidence excerpts, counts, identifiers.
- Radius 6/8/10/14px; cards 14px with 16px padding; flat surfaces lifted
  by tone steps and 1px hairlines, never shadows.

## Components

- **Brand mark:** the fork-and-merge graph glyph (vertical main line,
  branch curving out and back, hollow nodes filled with the sidebar tone).
- **Sidebar:** active item carries a 2×16px ink rail that fades in;
  sentence case throughout, no tracked labels.
- **Buttons:** one ink action per view (Ink fill, Paper text, 10px radius,
  hover to 80% ink, press nudges 1px); outline is Paper + hairline;
  destructive is a 10% red wash, never a solid block.
- **Badges:** status = wash + text (9% tone wash); severity = dot + text
  in its state colour, no fill, never colour alone.
- **Investigation steps** are drawn in the graph vocabulary: a rail with
  solid nodes for steps that ran, the diagnosis as the merge point the
  engineer must approve.

## Motion

The app barely moves, as in AISCP: colour/background transitions at
200ms with `cubic-bezier(0.23,1,0.32,1)`, a 180ms screen crossfade, and
the single live-status pulse (1.8s) only while an investigation runs.
`prefers-reduced-motion` collapses all durations; content is visible
without animation.
