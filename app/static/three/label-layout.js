// Ported from AI Security Plane (platform/frontend/src/components/site/graph/label-layout.ts).
// Placement for the hero's node labels, recomputed every frame from projected
// node positions. Pure: no DOM access.

export const CHIP_HEIGHT = 24;
const STEM_OFFSET = 24;
const STEM_GAP = 4;

function overlaps(a, b, gap) {
  return a.left < b.right + gap && a.right > b.left - gap && a.top < b.bottom + gap && a.bottom > b.top - gap;
}

export function layoutLabels(labels, stageWidth, { edge = 12, gap = 4, floor = Number.POSITIVE_INFINITY } = {}) {
  const result = new Map();
  const placed = [];
  const ordered = [...labels].sort((a, b) => b.priority - a.priority);

  for (const label of ordered) {
    const onStage = label.x >= 0 && label.x <= stageWidth;
    if (!onStage || label.width <= 0) {
      result.set(label.id, { visible: false, shift: 0 });
      continue;
    }

    const half = label.width / 2;
    let shift = 0;
    if (label.x - half < edge) shift = edge - (label.x - half);
    else if (label.x + half > stageWidth - edge) shift = stageWidth - edge - (label.x + half);

    const reach = STEM_OFFSET + label.stem + STEM_GAP;
    const top = label.below ? label.y + reach : label.y - reach - CHIP_HEIGHT;
    const rect = {
      left: label.x - half + shift,
      right: label.x + half + shift,
      top,
      bottom: top + CHIP_HEIGHT,
    };

    if (rect.bottom > floor || placed.some((other) => overlaps(rect, other, gap))) {
      result.set(label.id, { visible: false, shift: 0 });
      continue;
    }
    placed.push(rect);
    result.set(label.id, { visible: true, shift });
  }
  return result;
}
