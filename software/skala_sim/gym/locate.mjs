import markers from './markers.json' with {type: 'json'};

// The stationary, level camera faces upright panels of known height. Image columns
// increase to the right, while the robot's lateral coordinate increases to the left.
export function locateMarker({rgb, width, height, fx, fy, cx, origin}, color) {
  const channels = markers.colors[color];
  if (!channels) return null;
  const mask = new Uint8Array(width * height);
  for (let p = 0; p < mask.length; p++) {
    let low = 255, high = 0;
    for (let c = 0; c < 3; c++) {
      const value = rgb[p * 3 + c];
      if (channels[c]) low = Math.min(low, value);
      else high = Math.max(high, value);
    }
    mask[p] = low >= 80 && low - high >= 50;
  }

  const queue = new Int32Array(mask.length);
  let candidate = null;
  for (let p = 0; p < mask.length; p++) {
    if (!mask[p]) continue;
    let count = 1, xmin = width, xmax = -1, ymin = height, ymax = -1;
    mask[p] = 0;
    queue[0] = p;
    for (let i = 0; i < count; i++) {
      const pos = queue[i], x = pos % width, y = Math.floor(pos / width);
      xmin = Math.min(xmin, x); xmax = Math.max(xmax, x);
      ymin = Math.min(ymin, y); ymax = Math.max(ymax, y);
      for (const neighbor of [x > 0 ? pos - 1 : -1, x + 1 < width ? pos + 1 : -1, pos - width, pos + width]) {
        if (mask[neighbor]) {
          mask[neighbor] = 0;
          queue[count++] = neighbor;
        }
      }
    }
    const w = xmax - xmin + 1, h = ymax - ymin + 1;
    const aspect = w / h / (fx / fy);
    if (xmin === 0 || xmax === width - 1 || ymin === 0 || ymax === height - 1 ||
        h < 8 || count < 0.8 * w * h || Math.abs(aspect - markers.width / markers.height) > 0.12) continue;
    if (candidate) return null; // Two plausible panels of the requested color.
    const depth = fy * markers.height / h;
    candidate = {forward: origin[0] + depth, left: origin[1] + (cx - (xmin + xmax) / 2) * depth / fx,
                 box: {x: xmin, y: ymin, w, h}};
  }
  return candidate;
}
