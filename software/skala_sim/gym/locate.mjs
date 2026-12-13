import markers from './markers.json' with {type: 'json'};

// The stationary, level camera faces upright panels of known height. Image columns
// increase to the right, while the robot's lateral coordinate increases to the left.
export function locateMarker({rgb, width, height, fx, fy, cx, origin, cy = (height - 1) / 2}, color, {input = 'rgb', mapped = false} = {}) {
  const channels = markers.colors[color];
  if (!channels) return null;
  const mask = new Uint8Array(width * height);
  if (input === 'gray') {
    // A level scene has broad horizontal bands. Extract panels by their brightness
    // contrast to the typical background on the same row, irrespective of hue.
    const luminance = p => Math.round(.2126 * rgb[p] + .7152 * rgb[p+1] + .0722 * rgb[p+2]);
    const samples = new Uint8Array(Math.min(17, width));
    for (let y = 0; y < height; y++) {
      const row = y * width;
      for (let i = 0; i < samples.length; i++) {
        samples[i] = luminance(3 * (row + Math.floor((i + .5) * width / samples.length)));
      }
      const background = samples.sort()[samples.length >> 1];
      const spread = samples[Math.floor(samples.length * .75)] - samples[Math.floor(samples.length * .25)];
      const threshold = Math.max(4, Math.min(24, 2 * spread));
      for (let x = 0; x < width; x++) mask[row + x] = Math.abs(luminance(3 * (row + x)) - background) >= threshold;
    }
  } else {
    for (let p = 0; p < mask.length; p++) {
      let low = 255, high = 0;
      for (let c = 0; c < 3; c++) {
        const value = rgb[p * 3 + c];
        if (channels[c]) low = Math.min(low, value);
        else high = Math.max(high, value);
      }
      mask[p] = low >= 80 && low - high >= 50;
    }
  }

  const queue = new Int32Array(mask.length);
  let candidate = null, partial = null;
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
    if (h < (mapped ? 3 : 8) || count < 0.8 * w * h) continue;
    const box = {x:xmin, y:ymin, w, h};
    const clipped = xmin === 0 || xmax === width - 1 || ymin === 0 || ymax === height - 1;
    if (clipped) {
      if (!mapped || ymin > cy || ymax < cy || (xmin === 0 && xmax === width - 1)) continue;
      if (xmin === 0 || xmax === width - 1) {
        const fullWidth = h * markers.width / markers.height * fx / fy;
        if (input === 'rgb' && (ymin === 0 || ymax === height - 1 || w <= fullWidth * 1.2 + 1)) partial = {box};
        continue;
      }
      // If both sides are present, test the projected panel silhouette against
      // the portion visible above/below the horizon. Brightness alone is ambiguous.
      const fullHeight = w * markers.height / markers.width * fy / fx;
      const fractionBelow = .096 / markers.height;
      const top = Math.max(0, cy - fullHeight * (1 - fractionBelow));
      const bottom = Math.min(height - 1, cy + fullHeight * fractionBelow);
      if (Math.abs(ymin-top) > 1 + .1*h || Math.abs(ymax-bottom) > 1 + .1*h) continue;
      const partialDepth = ymax < height-1 ? fy * .096 / (ymax - cy) :
        ymin > 0 ? fy * (markers.height - .096) / (cy - ymin) : null;
      partial = {box};
      if (partialDepth > 0 && Number.isFinite(partialDepth)) {
        partial.forward = origin[0] + partialDepth;
        partial.left = origin[1] + (cx - (xmin + xmax) / 2) * partialDepth / fx;
      }
      continue;
    }
    const tolerance = mapped ? .12 + 1 / h : .12;
    if (Math.abs(aspect - markers.width / markers.height) > tolerance) continue;
    // Reject floating/background shapes. The optical centre is ~9.6 cm above
    // the floor and both the real and simulated target panels are 22 cm tall.
    if (mapped && Math.abs((ymax - cy) - h * .096 / markers.height) > 1 + h * .18) continue;
    if (candidate) return null; // Two plausible panels of the requested color.
    const depth = fy * markers.height / h;
    candidate = {forward: origin[0] + depth, left: origin[1] + (cx - (xmin + xmax) / 2) * depth / fx,
                 box};
  }
  return candidate ?? partial;
}
