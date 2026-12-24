// Ported from AI Security Plane (platform/frontend/src/components/site/three/webgl-mode.ts).
// The environment decides the mode once per page load; anything but "3d"
// renders the static fallback instead of a canvas.
function supportsWebGL() {
  try {
    const probe = document.createElement("canvas");
    return Boolean(probe.getContext("webgl2") ?? probe.getContext("webgl"));
  } catch {
    return false;
  }
}

let detectedMode = null;
export function readMode() {
  detectedMode ??=
    !window.matchMedia("(prefers-reduced-motion: reduce)").matches && supportsWebGL()
      ? "3d"
      : "static";
  return detectedMode;
}
