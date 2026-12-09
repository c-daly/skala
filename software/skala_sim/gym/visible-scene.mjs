import markers from './markers.json' with {type: 'json'};

// Lightweight camera fixture, with the field of view and neutral mount of the S1 camera.
// Placements stay on this side of the renderer/scorer boundary.
export function makeScene(random = Math.random) {
  const slots = [-0.36, 0, 0.36];
  return Object.keys(markers.colors).map(color => {
    const forward = 1 + 1.25 * random();
    const slope = slots.splice(Math.floor(random() * slots.length), 1)[0] + (random() - .5) * .06;
    return {color, forward, left: (forward - .116) * slope};
  });
}

export function renderScene(scene, width = 640, height = 368, background) {
  const cx = (width - 1) / 2, cy = (height - 1) / 2;
  const fx = width / (2 * Math.tan(33 * Math.PI / 180));
  const origin = [.116, 0], cameraHeight = .096;
  const rgb = background?.slice() ?? new Uint8Array(width * height * 3);
  if (!background) {
    rgb.fill(170, 0, width * height * 3 / 2);
    rgb.fill(106, width * height * 3 / 2);
  }
  for (const panel of [...scene].sort((a, b) => b.forward - a.forward)) {
    const depth = panel.forward - origin[0];
    if (depth <= 0) continue;
    const center = cx - fx * (panel.left - origin[1]) / depth;
    const halfWidth = fx * markers.width / (2 * depth);
    const top = Math.max(0, Math.ceil(cy - fx * (markers.height - cameraHeight) / depth));
    const bottom = Math.min(height - 1, Math.floor(cy + fx * cameraHeight / depth));
    const start = Math.max(0, Math.ceil(center - halfWidth));
    const end = Math.min(width - 1, Math.floor(center + halfWidth));
    const color = markers.colors[panel.color].map(v => v ? 224 : 24);
    for (let y = top; y <= bottom; y++) {
      for (let x = start; x <= end; x++) rgb.set(color, 3 * (y * width + x));
    }
  }
  return {width, height, fx, fy: fx, cx, origin, rgb};
}

export function scoreLocation(scene, color, estimate) {
  const panel = scene.find(item => item.color === color);
  const error = Math.hypot(panel.forward - estimate.forward, panel.left - estimate.left);
  return {error, located: error <= markers.tolerance};
}
