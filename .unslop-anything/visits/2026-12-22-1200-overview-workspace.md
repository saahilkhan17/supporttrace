Dr. Unslopovich's diagnosis
Verdict: The AISCP paper design survived the port; the web plumbing around it (URLs, alerts, 15px inputs) had not.
Stack: plain HTML/CSS/JS on FastAPI, web app.
Reviewed: Overview + workspace screens from the running app at 1440 and 390; top tasks: open a case, run and review an investigation.
Score: 18/24 Outpatient -> 20/24 Outpatient. Task path 3 · Truth 3->4 · Native fit 2->3 · States 3 · Access 3 · Specificity 4
Performance: Not profiled.

Noticeable
- app/static/app.js show() — screens and the open case were not in the URL; the back button and deep links did nothing -> screen and case now sync to ?screen=/?case= with popstate handling.
- app/static/app.js review()/runEvaluation() — errors used alert() -> inline status pills with a recovery sentence.
- app/static/style.css inputs — 15px text triggers iOS focus zoom on a web app -> 16px.

Minor
- app/static/app.js activity list — a "verified" investigation rendered with a neutral badge while green means passed everywhere else -> statusClass() maps states to the AISCP washes.
- app/main.py dashboard + app.js trace — "Latest trace" duplicated the newest activity row -> it now lists the latest investigation's real steps.
- app/static/style.css .trace/.flow — marker indent read loose -> 38px to 26px.

Waived
- status-dot / decorative-pulse — kept: severity is dot+text (AISCP SeverityBadge), sim-dot and the 1.8s pulse carry real status beside text. Recorded in chart.md.
- em-dash ×5 — kept: AISCP house voice. Recorded in chart.md.
- focus-removed — false positive: both outline:none sites pair with a palette box-shadow ring (style.css:36, :107).

Worth keeping
- The AISCP paper system itself, the commit-graph step rail, teaching empty states, the evidence ledger.

Not checked
- Performance (not profiled); screen-reader pass and 200% zoom (reasoned from CSS, not run); night theme rendered via tokens only.

Rewritten
- app/static/app.js "Run an investigation first." (alert) -> inline "no investigation — Run the investigation first, then review it here."
- app/static/app.js alert(e.message) -> "<status> not done / run failed — {message}" beside the control it belongs to.

Task path 3 -> 3
Truth 3 -> 4
Native fit 2 -> 3
States 3 -> 3
Access 3 -> 3
Specificity 4 -> 4
