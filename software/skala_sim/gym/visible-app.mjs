import {INNER_EDGE, rayScan, SCENARIOS, targetIsFree, wallRay} from './scenarios.mjs';
import {locateMarker} from './locate.mjs';
import {renderScene} from './visible-scene.mjs';

function clearSight(layout, pose, marker) {
  const dx = marker.x - pose.x, dy = marker.y - pose.y;
  const ray = {...pose, heading: Math.atan2(dy, dx)};
  return rayScan(layout, ray)[0] > Math.hypot(dx, dy);
}

// Only the simulated environment receives the placed coordinates.
export const cameraOffset = {x:.116,y:0,yaw:0};
const cameraHeight = .096;

// The simulated sensor renders visible geometry. Only RGB leaves the renderer.
function roomBackground(layout, pose, width, height) {
  const pixels = new Uint8Array(width * height * 3);
  const fx = width / (2 * Math.tan(33 * Math.PI / 180)), cy = (height - 1) / 2;
  const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
  const x = pose.x + cameraOffset.x*c, y = pose.y + cameraOffset.x*s;
  for (let col = 0; col < width; col++) {
    const left = ((width - 1) / 2 - col) / fx;
    const depth = Math.max(.01, wallRay(SCENARIOS[layout].walls, x,y,c-left*s,s+left*c));
    const bottom = cy + fx * cameraHeight / depth, top = cy - fx * (.9-cameraHeight) / depth;
    const shade = Math.round(155 + 34 / (1+depth));
    for (let row = 0; row < height; row++) {
      const i = (row * width + col) * 3, color = row > bottom ? 87 : row < top ? 207 : shade;
      pixels[i] = pixels[i+1] = pixels[i+2] = color;
    }
  }
  return pixels;
}
export function markerFrame(layout, pose, marker, width = 640, height = 368, background, renderWalls = false) {
  const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
  const dx = marker ? marker.x - pose.x : 0, dy = marker ? marker.y - pose.y : 0;
  return renderScene(marker && clearSight(layout, pose, marker)
    ? [{color:'magenta', forward:c * dx + s * dy, left:c * dy - s * dx}] : [], width, height,
    renderWalls ? roomBackground(layout, pose, width, height) : background);
}

// Estimate ground-contact ranges from a level monocular camera. Reject columns
// without a floor edge and leave bearings outside the camera's field of view empty.
export function cameraRanges({rgb, width, height, fx, fy, cx, cy = (height-1)/2}, input = 'rgb') {
  const ranges = Array(36).fill(null);
  if (!rgb || height < 4 || !(fx > 0 && fy > 0)) return ranges;
  for (let beam = -8; beam <= 8; beam++) {
    const angle = beam * Math.PI / 18, col = Math.round(cx - fx * Math.tan(angle));
    if (col < 0 || col >= width) continue;
    const bottom = 3 * ((height - 1) * width + col);
    for (let row = height - 3; row > cy + 1; row--) {
      const i = 3 * (row * width + col), j = i - 3*width;
      const contrast = k => {
        const r = rgb[k]-rgb[bottom], g = rgb[k+1]-rgb[bottom+1], b = rgb[k+2]-rgb[bottom+2];
        return input === 'gray' ? Math.abs(.2126*r+.7152*g+.0722*b) : Math.max(Math.abs(r), Math.abs(g), Math.abs(b));
      };
      if (contrast(i) < 24 || contrast(j) < 24) continue;
      const range = cameraHeight * fy / ((row + .5 - cy) * Math.cos(angle));
      if (range > .08 && range < 9) ranges[(beam + 36) % 36] = range;
      break;
    }
  }
  return ranges;
}

export function detectGoal(frame, pose) {
  const detection = locateMarker(frame, 'magenta');
  if (!detection) return null;
  const {forward, left, box} = detection;
  const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
  return {target:{x:pose.x + c * forward - s * left, y:pose.y + s * forward + c * left}, box};
}

export function nextPlacement(layout, pose, random = Math.random) {
  // Sample the whole floor. A partition can hide a reachable marker until Skala moves.
  const coordinate = () => Number(((random() * 2 - 1) * INNER_EDGE).toFixed(3));
  const available = point => targetIsFree(layout, point) && Math.hypot(point.x - pose.x, point.y - pose.y) >= .8;
  for (let tryNumber = 0; tryNumber < 256; tryNumber++) {
    const point = {x:coordinate(), y:coordinate()};
    if (available(point)) return point;
  }
  // A replay can supply a fixed random draw. Search clear floor if every draw was rejected.
  for (let x = -2.5; x <= 2.5; x += .5) {
    for (let y = -2.5; y <= 2.5; y += .5) {
      if (available({x, y})) return {x, y};
    }
  }
  throw new Error('Could not find a clear placement. Choose one on the floor.');
}

export function drawObservation(canvas, frame, box, grayscale = false) {
  const ctx = canvas.getContext('2d');
  canvas.width = frame.width; canvas.height = frame.height;
  const pixels = ctx.createImageData(frame.width, frame.height);
  for (let i = 0, j = 0; i < frame.rgb.length; i += 3, j += 4) {
    const gray = grayscale ? .2126 * frame.rgb[i] + .7152 * frame.rgb[i+1] + .0722 * frame.rgb[i+2] : 0;
    pixels.data[j] = grayscale ? gray : frame.rgb[i]; pixels.data[j + 1] = grayscale ? gray : frame.rgb[i + 1];
    pixels.data[j + 2] = grayscale ? gray : frame.rgb[i + 2]; pixels.data[j + 3] = 255;
  }
  ctx.putImageData(pixels, 0, 0);
  if (box) {
    ctx.strokeStyle = 'white'; ctx.lineWidth = 3;
    ctx.strokeRect(box.x - 3, box.y - 3, box.w + 6, box.h + 6);
  }
}
