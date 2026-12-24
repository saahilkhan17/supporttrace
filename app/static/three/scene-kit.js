// Ported from AI Security Plane (platform/frontend/src/components/site/three/scene-kit.ts).
// Shared plumbing for the small scroll-driven three.js scenes. Renders on
// demand: eases toward the scroll and pointer targets and stops once they
// settle, so an idle page costs nothing. Colors come from the page's CSS
// variables (via palette) so the scenes follow light/dark themes.
import * as THREE from "../vendor/three.module.min.js";

export function cssHex(varName, fallback) {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
  const m = raw.match(/^#([0-9a-f]{6})$/i);
  return m ? parseInt(m[1], 16) : fallback;
}

export function currentPalette() {
  const explicit = document.documentElement.dataset.theme;
  const dark =
    explicit === "dark" ||
    (explicit !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  const ink = cssHex("--ink", 0x171716);
  const ink800 = cssHex("--ink-800", 0x2e2e2c);
  return {
    dark,
    ink,
    ink800,
    // Foreground tones for geometry: in dark themes --ink-800 is a dark
    // surface tone, so solid commits take --ink; depth lanes take --ink-500.
    commit: dark ? ink : ink800,
    rail: dark ? cssHex("--ink-500", 0x686762) : cssHex("--ink-300", 0xb5b4af),
    ink300: cssHex("--ink-300", 0xb5b4af),
    ink200: cssHex("--ink-200", 0xdcdbd7),
    ink150: cssHex("--ink-150", 0xe7e6e3),
    bar1: dark ? cssHex("--ink-500", 0x686762) : cssHex("--ink-200", 0xdcdbd7),
    bar2: dark ? cssHex("--ink-300", 0xb5b4af) : cssHex("--ink-150", 0xe7e6e3),
    ink500: cssHex("--ink-500", 0x686762),
    paper: cssHex("--paper", 0xfafaf9),
    sheet: cssHex("--sheet", 0xffffff),
    passed: cssHex("--ok", 0x1f7a4d),
    severity: {
      critical: cssHex("--error", 0xb42318),
      high: cssHex("--high", 0xc2410c),
      medium: cssHex("--warn", 0xa15c07),
      low: cssHex("--low", 0x52514d),
    },
  };
}

export function createSiteScene(canvas, view, build, palette) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(view.fov, 1, 0.1, 100);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xd9d7d1, 1.9));
  const sun = new THREE.DirectionalLight(0xffffff, 1.5);
  sun.position.set(3, 5, 6);
  scene.add(sun);

  const disposables = [];
  const track = (item) => {
    disposables.push(item);
    return item;
  };
  const draw = build({ scene, track, palette });

  const target = { progress: 0, px: 0, py: 0 };
  const current = { progress: 0, px: 0, py: 0 };
  let frame = 0;
  let disposed = false;

  const render = () => {
    frame = 0;
    let moving = false;
    for (const key of ["progress", "px", "py"]) {
      const delta = target[key] - current[key];
      if (Math.abs(delta) > 1e-4) {
        current[key] += delta * 0.12;
        moving = true;
      } else {
        current[key] = target[key];
      }
    }
    draw(current);
    renderer.render(scene, camera);
    if (moving && !disposed) frame = requestAnimationFrame(render);
  };
  const kick = () => {
    if (!frame && !disposed) frame = requestAnimationFrame(render);
  };

  return {
    setProgress(progress) {
      target.progress = Math.min(1, Math.max(0, progress));
      kick();
    },
    setPointer(x, y) {
      target.px = x;
      target.py = y;
      kick();
    },
    resize(width, height) {
      if (!width || !height) return;
      const aspect = width / height;
      camera.aspect = aspect;
      // Pull back on narrow canvases so the full layout width stays in view.
      const halfTan = Math.tan(THREE.MathUtils.degToRad(view.fov / 2));
      camera.position.set(0, 0, Math.max(view.distance, view.fitWidth / (2 * halfTan * aspect)));
      camera.lookAt(0, 0, 0);
      camera.updateProjectionMatrix();
      renderer.setSize(width, height, false);
      kick();
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(frame);
      disposables.forEach((d) => d.dispose());
      renderer.dispose();
    },
  };
}

export const clamp01 = (v) => Math.min(1, Math.max(0, v));
export const smooth = (v) => v * v * (3 - 2 * v);
