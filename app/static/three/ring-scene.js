// Ported from AI Security Plane (platform/frontend/src/components/site/three/ring-scene.ts).
// Close section: the merge ring the hero leaves open. Scroll draws it shut
// from the top; the head node turns green only once it closes (merged).
// Pointer tilts it in depth.
import * as THREE from "../vendor/three.module.min.js";

import { createSiteScene } from "./scene-kit.js";

const RADIUS = 1.6;
const SEGMENTS = 180;
const RADIAL = 14;

class Circle extends THREE.Curve {
  getPoint(t, target = new THREE.Vector3()) {
    const a = Math.PI / 2 - t * Math.PI * 2;
    return target.set(Math.cos(a) * RADIUS, Math.sin(a) * RADIUS, 0);
  }
}

export function createRingScene(canvas, palette) {
  return createSiteScene(canvas, { fov: 30, distance: 9, fitWidth: 4.6 }, ({ scene, track }) => {
    const root = new THREE.Group();
    scene.add(root);
    const curve = new Circle();

    const ghostGeo = track(new THREE.BufferGeometry().setFromPoints(curve.getPoints(120)));
    const ghostMat = track(new THREE.LineBasicMaterial({ color: palette.ink300 }));
    root.add(new THREE.LineLoop(ghostGeo, ghostMat));

    const tubeGeo = track(new THREE.TubeGeometry(curve, SEGMENTS, 0.06, RADIAL, false));
    const inkMat = track(new THREE.MeshStandardMaterial({ color: palette.ink, roughness: 0.55 }));
    root.add(new THREE.Mesh(tubeGeo, inkMat));

    const nodeGeo = track(new THREE.SphereGeometry(0.14, 24, 16));
    const start = new THREE.Mesh(nodeGeo, inkMat);
    start.position.copy(curve.getPoint(0));
    root.add(start);
    const headMat = track(new THREE.MeshStandardMaterial({ color: palette.ink, roughness: 0.5 }));
    const head = new THREE.Mesh(nodeGeo, headMat);
    root.add(head);

    return ({ progress, px, py }) => {
      // TubeGeometry indexes segment by segment, so a draw range draws an arc.
      tubeGeo.setDrawRange(0, Math.round(progress * SEGMENTS) * RADIAL * 6);
      curve.getPoint(Math.min(progress, 0.9999), head.position);
      const closed = progress > 0.995;
      headMat.color.setHex(closed ? palette.passed : palette.ink);
      head.scale.setScalar(closed ? 1.25 : 1);
      root.rotation.set(0.45 + py * 0.35, -0.3 + px * 0.5, 0);
    };
  }, palette);
}
