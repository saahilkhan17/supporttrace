// SupportTrace landing 3D orchestration.
// Ports the AI Security Plane site pattern (commit-graph hero + scroll
// scenes): three.js is lazy-imported only when the environment allows WebGL
// motion; otherwise (reduced motion, no WebGL, any failure) the static
// fallback markup stays on screen and this module does nothing.
import { GRAPH_NODES, LABEL_META, branchDrawFor } from "./graph-data.js";
import { layoutLabels } from "./label-layout.js";
import { readMode } from "./webgl-mode.js";

const LABEL_PRIORITY = { finding: 10, merge: 9, proposal: 8, tests: 7, scenario: 6, case: 3, scope: 2, rescan: 1 };
const STEM_SHORT = 12;
const STEM_LONG = 40;
const BOTTOM_CLEARANCE = 12;
const LABEL_FLOOR = 76;
const FIX_NODE_IDS = GRAPH_NODES.filter((n) => n.lane === "fix").map((n) => n.id);
const clamp01 = (v) => Math.min(1, Math.max(0, v));

let cleanups = [];
let graphScene = null;
let scatterScene = null;
let ringScene = null;
let labelEls = new Map();
let builtForTheme = null;

function on(target, type, fn, opts) {
  target.addEventListener(type, fn, opts);
  cleanups.push(() => target.removeEventListener(type, fn, opts));
}

function buildLabels(container) {
  container.innerHTML = "";
  labelEls = new Map();
  for (const node of GRAPH_NODES) {
    const below = node.lane === "fix";
    const lowered = below && FIX_NODE_IDS.indexOf(node.id) % 2 === 1;
    const secondary = ["scope", "rescan", "case"].includes(node.id);
    const el = document.createElement("div");
    el.className = "graph-label" + (secondary ? " is-secondary" : "");
    el.dataset.reached = "pending";
    el.innerHTML =
      '<div class="label-col ' + (below ? "below" : "above") + '">' +
      '<span class="stem" style="height:' + (lowered ? STEM_LONG : STEM_SHORT) + 'px"></span>' +
      '<span class="chip" data-chip><span class="dot-kind kind-' + node.kind + '"></span>' +
      "<span class='chip-title'>" + node.title + "</span>" +
      (LABEL_META.has(node.id) ? "<span class='chip-meta'>" + node.meta + "</span>" : "") +
      "</span></div>";
    container.appendChild(el);
    labelEls.set(node.id, el);
  }
}

async function initGraph(palette) {
  const stage = document.getElementById("graphStage");
  const canvas = document.getElementById("graphCanvas");
  const labels = document.getElementById("graphLabels");
  const section = document.getElementById("hero3d");
  if (!stage || !canvas || !labels || !section) return;
  buildLabels(labels);

  const { createGraphScene } = await import("./graph-scene.js");
  const scene = createGraphScene(canvas, palette);
  graphScene = scene;

  const widths = new Map();
  const chips = new Map();
  const measure = () => {
    for (const [id, el] of labelEls) {
      const chip = el.querySelector("[data-chip]");
      if (chip) chips.set(id, chip);
      widths.set(id, chip ? chip.offsetWidth : 0);
    }
  };
  scene.onFrame(() => {
    const maxY = stage.clientHeight - LABEL_FLOOR;
    const projected = scene.projected().map((p) => {
      const node = GRAPH_NODES.find((n) => n.id === p.id);
      const below = node?.lane === "fix";
      return {
        ...p,
        y: Math.min(p.y, maxY),
        below,
        stem: below && FIX_NODE_IDS.indexOf(p.id) % 2 === 1 ? STEM_LONG : STEM_SHORT,
      };
    });
    const placements = layoutLabels(
      projected.map((p) => ({
        id: p.id, x: p.x, y: p.y,
        width: widths.get(p.id) ?? 0,
        below: p.below, stem: p.stem,
        priority: LABEL_PRIORITY[p.id] ?? 0,
      })),
      stage.clientWidth,
      { floor: stage.clientHeight - BOTTOM_CLEARANCE },
    );
    for (const p of projected) {
      const el = labelEls.get(p.id);
      if (!el) continue;
      el.style.transform = `translate3d(${p.x}px, ${p.y}px, 0)`;
      el.dataset.reached = String(p.reached);
      const place = placements.get(p.id);
      el.dataset.fits = String(place?.visible ?? false);
      const chip = chips.get(p.id);
      if (chip) chip.style.transform = `translateX(${place?.shift ?? 0}px)`;
    }
  });

  const resize = () => {
    scene.resize(stage.clientWidth, stage.clientHeight);
    measure();
  };
  const ro = new ResizeObserver(resize);
  ro.observe(stage);
  cleanups.push(() => ro.disconnect());
  resize();
  if (document.fonts?.ready) document.fonts.ready.then(() => measure()).catch(() => {});

  // A short lead-in on load starts the fork; scroll takes over from there.
  let scrollDraw = 0;
  let introDraw = 0;
  const apply = () => scene.setDraw(Math.max(introDraw, scrollDraw));
  let introRaf = 0;
  const t0 = performance.now() + 500;
  const tickIntro = (now) => {
    const t = clamp01((now - t0) / 1600);
    introDraw = 0.08 * (1 - Math.pow(1 - t, 3)); // power3.out
    apply();
    if (t < 1) introRaf = requestAnimationFrame(tickIntro);
  };
  introRaf = requestAnimationFrame(tickIntro);
  cleanups.push(() => cancelAnimationFrame(introRaf));

  const heroSection = section;
  const updateScroll = () => {
    const rect = heroSection.getBoundingClientRect();
    const total = rect.height - window.innerHeight;
    scrollDraw = branchDrawFor(total > 0 ? clamp01(-rect.top / total) : 0);
    apply();
  };
  on(window, "scroll", updateScroll, { passive: true });
  on(window, "resize", updateScroll);
  updateScroll();

  on(window, "pointermove", (event) => {
    if (stage.clientWidth < 768) return;
    const rect = stage.getBoundingClientRect();
    scene.setPointer(
      ((event.clientX - rect.left) / rect.width) * 2 - 1,
      ((event.clientY - rect.top) / rect.height) * 2 - 1,
    );
  }, { passive: true });
}

async function initScrollScene({ wrapId, canvasId, fallbackId, loader, progressFor }) {
  const wrap = document.getElementById(wrapId);
  const canvas = document.getElementById(canvasId);
  if (!wrap || !canvas) return null;
  const create = await loader();
  const palette = (await import("./scene-kit.js")).currentPalette();
  const scene = create(canvas, palette);
  wrap.classList.add("is-live");
  const fallback = fallbackId ? document.getElementById(fallbackId) : null;
  if (fallback) fallback.style.display = "none";
  cleanups.push(() => {
    wrap.classList.remove("is-live");
    if (fallback) fallback.style.display = "";
  });

  const ro = new ResizeObserver(() => scene.resize(wrap.clientWidth, wrap.clientHeight));
  ro.observe(wrap);
  cleanups.push(() => ro.disconnect());
  scene.resize(wrap.clientWidth, wrap.clientHeight);

  const update = () => scene.setProgress(progressFor(wrap));
  on(window, "scroll", update, { passive: true });
  on(window, "resize", update);
  update();

  on(window, "pointermove", (event) => {
    if (event.pointerType !== "mouse") return;
    scene.setPointer(
      (event.clientX / window.innerWidth) * 2 - 1,
      (event.clientY / window.innerHeight) * 2 - 1,
    );
  }, { passive: true });
  return scene;
}

const scatterProgress = (wrap) => {
  const rect = wrap.getBoundingClientRect();
  const vh = window.innerHeight;
  return clamp01((0.7 * vh - rect.top) / (0.65 * vh));
};
const ringProgress = (wrap) => {
  const rect = wrap.getBoundingClientRect();
  const vh = window.innerHeight;
  const endTop = 0.6 * vh - rect.height / 2;
  return clamp01((0.85 * vh - rect.top) / Math.max(1, 0.85 * vh - endTop));
};

async function initAll() {
  teardown();
  builtForTheme = document.documentElement.dataset.theme || "(system)";
  try {
    const palette = (await import("./scene-kit.js")).currentPalette();
    await initGraph(palette);
    scatterScene = await initScrollScene({
      wrapId: "scatterWrap", canvasId: "scatterCanvas", fallbackId: null,
      loader: () => import("./scatter-scene.js").then((m) => m.createScatterScene),
      progressFor: scatterProgress,
    });
    ringScene = await initScrollScene({
      wrapId: "ringWrap", canvasId: "ringCanvas", fallbackId: "ringFallback",
      loader: () => import("./ring-scene.js").then((m) => m.createRingScene),
      progressFor: ringProgress,
    });
  } catch {
    teardown();
    document.documentElement.classList.remove("mode-3d");
  }
}

function teardown() {
  cleanups.forEach((fn) => { try { fn(); } catch {} });
  cleanups = [];
  graphScene?.dispose(); graphScene = null;
  scatterScene?.dispose(); scatterScene = null;
  ringScene?.dispose(); ringScene = null;
}

if (readMode() === "3d") {
  initAll().catch(() => {
    teardown();
    document.documentElement.classList.remove("mode-3d");
  });
  // Scene colors come from CSS variables: rebuild on theme change.
  const observer = new MutationObserver(() => {
    const theme = document.documentElement.dataset.theme || "(system)";
    if (theme !== builtForTheme) initAll().catch(() => {});
  });
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  window.addEventListener("pagehide", () => { observer.disconnect(); teardown(); }, { once: true });
}
