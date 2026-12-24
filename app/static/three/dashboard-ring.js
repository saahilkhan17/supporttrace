// Dashboard resolution ring: the AI Security Plane merge-ring scene, driven
// by live data. Progress = resolved / total cases from /api/dashboard
// (published by app.js into #dashRingWrap's data-progress). The ring draws
// shut as cases verify resolved and its head turns green only at 100%.
// Falls back to the static ring in the markup under reduced motion/no WebGL.
import { readMode } from "./webgl-mode.js";

let scene = null;
let cleanups = [];
let cancelled = false;

async function init() {
  const wrap = document.getElementById("dashRingWrap");
  const canvas = document.getElementById("dashRingCanvas");
  const fallback = document.getElementById("dashRingFallback");
  if (!wrap || !canvas) return;

  const { currentPalette } = await import("./scene-kit.js");
  const { createRingScene } = await import("./ring-scene.js");
  if (cancelled) return;
  try {
    scene = createRingScene(canvas, currentPalette());
  } catch {
    return;
  }
  wrap.classList.add("is-live");
  if (fallback) fallback.style.display = "none";
  cleanups.push(() => {
    wrap.classList.remove("is-live");
    if (fallback) fallback.style.display = "";
  });

  const applyProgress = () => scene.setProgress(parseFloat(wrap.dataset.progress || "0") || 0);
  const ro = new ResizeObserver(() => scene.resize(wrap.clientWidth, wrap.clientHeight));
  ro.observe(wrap);
  cleanups.push(() => ro.disconnect());
  scene.resize(wrap.clientWidth, wrap.clientHeight);
  applyProgress();

  const mo = new MutationObserver(applyProgress);
  mo.observe(wrap, { attributes: true, attributeFilter: ["data-progress"] });
  cleanups.push(() => mo.disconnect());

  const onPointer = (event) => {
    if (event.pointerType !== "mouse") return;
    scene.setPointer(
      (event.clientX / window.innerWidth) * 2 - 1,
      (event.clientY / window.innerHeight) * 2 - 1,
    );
  };
  window.addEventListener("pointermove", onPointer, { passive: true });
  cleanups.push(() => window.removeEventListener("pointermove", onPointer));
}

function teardown() {
  cleanups.forEach((fn) => { try { fn(); } catch {} });
  cleanups = [];
  scene?.dispose();
  scene = null;
}

if (readMode() === "3d") {
  init().catch(() => teardown());
  // Scene colors come from CSS variables: rebuild on theme change.
  let theme = document.documentElement.dataset.theme || "(system)";
  const observer = new MutationObserver(() => {
    const next = document.documentElement.dataset.theme || "(system)";
    if (next !== theme) {
      theme = next;
      teardown();
      init().catch(() => teardown());
    }
  });
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  window.addEventListener("pagehide", () => {
    cancelled = true;
    observer.disconnect();
    teardown();
  }, { once: true });
}
