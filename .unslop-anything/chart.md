# SupportTrace — unslop chart

- Platform: web app (plain HTML/CSS/JS served by FastAPI), desktop-first internal tool, responsive to phone.
- Top tasks: open a support case; run an investigation and review its diagnosis.
- Brand: AI Security Plane design system (user's own project) — paper ground, ink structure, colour is state, Schibsted Grotesk 400/500, Geist Mono for data. This is accepted brand, never flag it as a tell.
- Visits: on.

## Accepted exceptions (waived tells)

- `status-dot` / `decorative-pulse`: severity dots are dot+text (AISCP SeverityBadge pattern); the pulsing dot appears only while an investigation runs, beside its text label — AISCP's own live-status pattern.
- `em-dash`: the AISCP house voice uses em dashes in short copy; brand wins.
- `focus-removed`: every `outline:none` is paired with a palette box-shadow ring (`style.css:36`, `:107`) — the AISCP ring pattern.
- `tracked-caps-label` (landing eyebrows): AISCP section-eyebrow pattern, also used in the dashboard (`diag-eyebrow`); brand wins.
- `status-dot` (landing trace nodes): commit-graph nodes are the product signature, labelled by adjacent text — not status dots.
