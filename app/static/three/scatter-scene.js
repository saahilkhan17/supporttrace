// Ported from AI Security Plane (platform/frontend/src/components/site/three/scatter-scene.ts).
// Problem section: finding cards scattered through depth that scroll files
// into a single severity-ordered queue on an ink rail. Pointer tilts the field.
import * as THREE from "../vendor/three.module.min.js";

import { clamp01, createSiteScene, smooth } from "./scene-kit.js";

// Queue order, most severe first; the scatter ignores it.
const QUEUE = [
  ...Array(2).fill("critical"),
  ...Array(4).fill("high"),
  ...Array(5).fill("medium"),
  ...Array(5).fill("low"),
];
const SPACING = 0.5;
const RAIL_Y = -0.42;

/** Deterministic, so the scatter is the same on every load */
function seeded(seed) {
  let s = seed;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function createScatterScene(canvas, palette) {
  return createSiteScene(canvas, { fov: 30, distance: 8, fitWidth: 9.6 }, ({ scene, track }) => {
    const root = new THREE.Group();
    scene.add(root);

    const cardGeo = track(new THREE.PlaneGeometry(0.9, 0.56));
    const edgeGeo = track(new THREE.EdgesGeometry(cardGeo));
    const dotGeo = track(new THREE.CircleGeometry(0.055, 20));
    const barGeos = [
      track(new THREE.PlaneGeometry(0.42, 0.045)),
      track(new THREE.PlaneGeometry(0.62, 0.04)),
      track(new THREE.PlaneGeometry(0.44, 0.04)),
    ];
    const cardMat = track(new THREE.MeshBasicMaterial({ color: palette.sheet, side: THREE.DoubleSide }));
    const edgeMat = track(new THREE.LineBasicMaterial({ color: palette.rail ?? palette.ink300 }));
    const barMats = [
      track(new THREE.MeshBasicMaterial({ color: palette.bar1 ?? palette.ink200 })),
      track(new THREE.MeshBasicMaterial({ color: palette.bar2 ?? palette.ink150 })),
    ];
    const dotMats = Object.fromEntries(
      Object.entries(palette.severity).map(([k, c]) => [k, track(new THREE.MeshBasicMaterial({ color: c }))]),
    );

    const rand = seeded(7);
    const spread = (half) => (rand() * 2 - 1) * half;
    const offset = ((QUEUE.length - 1) * SPACING) / 2;

    const cards = QUEUE.map((severity, i) => {
      const card = new THREE.Group();
      card.add(new THREE.Mesh(cardGeo, cardMat));
      card.add(new THREE.LineSegments(edgeGeo, edgeMat));
      const dot = new THREE.Mesh(dotGeo, dotMats[severity]);
      dot.position.set(-0.3, 0.12, 0.003);
      card.add(dot);
      [
        [0.04, 0.12],
        [-0.03, -0.04],
        [-0.12, -0.14],
      ].forEach(([x, y], b) => {
        const bar = new THREE.Mesh(barGeos[b], barMats[b === 0 ? 0 : 1]);
        bar.position.set(x ?? 0, y ?? 0, 0.003);
        card.add(bar);
      });
      root.add(card);
      return {
        card,
        from: {
          pos: new THREE.Vector3(spread(5.6), spread(1.5), -0.6 + spread(2)),
          rot: new THREE.Euler(spread(1), spread(1.1), spread(0.7)),
        },
        to: {
          pos: new THREE.Vector3(i * SPACING - offset, 0, 0),
          // Turned like index cards, so each card's severity dot stays in view.
          rot: new THREE.Euler(0, 0.75, 0),
        },
      };
    });

    const railMat = track(new THREE.LineBasicMaterial({ color: palette.ink, transparent: true, opacity: 0 }));
    const railGeo = track(
      new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(-offset - 0.6, RAIL_Y, 0.25),
        new THREE.Vector3(offset + 0.6, RAIL_Y, 0.25),
      ]),
    );
    root.add(new THREE.Line(railGeo, railMat));

    return ({ progress, px, py }) => {
      cards.forEach(({ card, from, to }, i) => {
        // Staggered: the most severe cards file in first.
        const t = smooth(clamp01(progress * 1.35 - (i / cards.length) * 0.35));
        card.position.lerpVectors(from.pos, to.pos, t);
        card.rotation.set(
          from.rot.x + (to.rot.x - from.rot.x) * t,
          from.rot.y + (to.rot.y - from.rot.y) * t,
          from.rot.z + (to.rot.z - from.rot.z) * t,
        );
      });
      railMat.opacity = clamp01((progress - 0.7) / 0.3);
      root.rotation.set(py * 0.16, px * 0.28, 0);
    };
  }, palette);
}
