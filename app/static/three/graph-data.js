// Ported from AI Security Plane's graph-data.ts, re-voiced for SupportTrace:
// one support case walks the investigation pipeline — it branches off the
// main line, gathers evidence and its verdict checks, and resolves only at a
// human click. Topology, lanes and timing are the original's; every label is
// SupportTrace's own vocabulary. Example data, labelled as such on screen.

export const FIX_LANE_Z = 2.4;
export const FORK_X = -2;
export const MERGE_X = 9.6;
export const BRANCH_NAME = "supporttrace/expired-token-a1";

export const GRAPH_NODES = [
  { id: "case", kind: "commit", lane: "main", x: -8.4, title: "Support case opened", meta: "severity High · Open" },
  { id: "scenario", kind: "commit", lane: "main", x: -5.2, title: "Scenario activated", meta: "15 reproducible failures" },
  { id: "finding", kind: "finding", lane: "main", x: FORK_X, title: "Symptom: 401 token expired", meta: "/v1/users/me · token_expired" },
  { id: "proposal", kind: "proposal", lane: "fix", x: 1, title: "Agent hypothesises", meta: "platform collects evidence" },
  { id: "scope", kind: "passed", lane: "fix", x: 3.1, title: "AI Security Plane", meta: "Passed · audited" },
  { id: "rescan", kind: "passed", lane: "fix", x: 5.2, title: "Evidence signature", meta: "token_expired" },
  { id: "tests", kind: "neutral", lane: "fix", x: 7, title: "Verification probe", meta: "Not run yet" },
  { id: "merge", kind: "merge", lane: "main", x: MERGE_X, title: "Resolved", meta: "waits for your click" },
];

export const DEPTH_LANES = [
  { z: -3.2, opacity: 0.5 },
  { z: -6.8, opacity: 0.28 },
];

export const LABEL_META = new Set(["finding", "scope", "rescan", "tests", "merge"]);

/** Maps hero scroll progress (0..1) to how much of the fix branch is drawn. */
export function branchDrawFor(progress) {
  const p = Math.min(Math.max(progress, 0), 1);
  return Math.min(Math.max((p - 0.06) / 0.8, 0), 1);
}

export function isReached(draw, at) {
  return draw >= at - 0.004;
}
