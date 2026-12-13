import {ACTIONS, CONFIG, integrateTracks} from './engine.mjs';
import markers from './markers.json' with {type:'json'};
import {RAY_ANGLES} from './scenarios.mjs';

const CELL = .15, SURFACE_MARGIN = .03;
const TAU = 2 * Math.PI, BEAMS = RAY_ANGLES.length;
const CENTERED = {x:0, y:0, yaw:0};
const key = (ix, iy) => ix + 65536 * iy; // Trial-local cell coordinates (rooms span tens of cells).
const cell = v => Math.floor(v / CELL);
const centre = i => (i + .5) * CELL;
const advance = ACTIONS.map(({left, right}) => integrateTracks({x:0,y:0,heading:0}, left, right, CONFIG.stepSeconds));

function usableImage(frame) {
  if (!frame || !(frame.width >= 4 && frame.height >= 4 && frame.fx > 0 && frame.fy > 0) ||
      ![frame.fx,frame.fy,frame.cx,frame.origin?.[0],frame.origin?.[1]].every(Number.isFinite) ||
      frame.rgb?.length !== frame.width * frame.height * 3) return false;
  // A blank, disconnected or deliberately blinded camera supplies no negative sighting.
  const {width,height,rgb} = frame;
  for (const row of [.08,.3,.55,.8,.999]) for (const col of [.15,.5,.85]) {
    const p = 3 * (Math.floor(row*height)*width + Math.floor(col*width));
    if ([0,1,2].some(c => Math.abs(rgb[p+c] - rgb[c]) >= 5)) return true;
  }
  return false;
}

function beamAt(x, y, sensor) {
  const dx = x - sensor.x, dy = y - sensor.y;
  const radians = Math.atan2(dy,dx) - (sensor.yaw ?? 0);
  const index = (Math.floor(radians * BEAMS / TAU) % BEAMS + BEAMS) % BEAMS;
  return {index, distance:Math.hypot(dx,dy)};
}

function sectorLimits(scan) {
  // Each interval is supported by both bounding beams. Taking the shorter one
  // keeps the far return of a doorway from clearing the area behind its jamb.
  return RAY_ANGLES.map((_, i) => {
    const a = scan[i], b = scan[(i+1) % BEAMS];
    return Number.isFinite(a) && a > 0 && Number.isFinite(b) && b > 0 ?
      Math.min(a,b) * Math.cos(Math.PI / BEAMS) : -1;
  });
}

function calibration(frame) {
  return {ox:frame.origin[0], oy:frame.origin[1], minSlope:(frame.cx - (frame.width - 1)) / frame.fx,
    maxSlope:frame.cx / frame.fx,
    // The mapped detector needs a silhouette at least three pixels high.
    // Limit the local search estimate to readily resolved panels.
    depth:Math.min(2.6, frame.fy * markers.height / 3, frame.fx * markers.width / 2)};
}

// Precompute the local coordinates and supporting scan sector for every probe.
// Only the measured range, localization and trial-local searched cells vary each step.
function viewRays(lens, sensor, motion, count, spacing) {
  const c = Math.cos(motion.heading), s = Math.sin(motion.heading);
  const ox = motion.x + c*lens.ox - s*lens.oy, oy = motion.y + s*lens.ox + c*lens.oy;
  return Array.from({length:count}, (_, i) => {
    const slope = lens.minSlope + (lens.maxSlope - lens.minSlope) * (i + .5) / count;
    const dx = c - s*slope, dy = s + c*slope;
    const points = [];
    const steps = Math.ceil(lens.depth / spacing);
    for (let j = 1; j <= steps; j++) {
      const depth = lens.depth * j / steps;
      const x = ox + dx*depth, y = oy + dy*depth;
      const detectable = (slope - lens.minSlope)*depth >= markers.width/2 &&
        (lens.maxSlope - slope)*depth >= markers.width/2;
      points.push({x,y,depth,detectable, ...beamAt(x,y,sensor)});
    }
    return points;
  });
}

const templates = new Map();
function geometry(frame, sensor) {
  const id = [frame.width,frame.fx,frame.fy,frame.cx,...frame.origin,sensor.x,sensor.y,sensor.yaw ?? 0].join(',');
  let value = templates.get(id);
  if (!value) {
    const lens = calibration(frame);
    value = {lens,
      observation:viewRays(lens, sensor, CENTERED_POSE, 39, CELL * .48),
      actions:advance.map(motion => viewRays(lens, sensor, motion, 11, CELL)),
    };
    if (templates.size >= 16) templates.clear();
    templates.set(id, value);
  }
  return value;
}
const CENTERED_POSE = {x:0, y:0, heading:0};

export class SearchCoverage {
  constructor() {
    this.searched = new Set();
    this.free = new Set();
    this.surfaces = new Set();
  }

  *cells() {
    for (const id of this.searched) {
      const iy = Math.round(id/65536);
      yield {x:centre(id - 65536*iy), y:centre(iy)};
    }
  }

  observe({frame, pose, scan, sensorOffset = CENTERED, localized, cameraAvailable = true}) {
    const result = {available:false, newCells:0, visibleCells:0, totalCells:this.searched.size, cellSize:CELL,
      actionNovelty:Array(ACTIONS.length).fill(null), views:{left:null,right:null,forward:null}, frontClearance:null};
    if (!localized || !cameraAvailable || !usableImage(frame) || scan?.length !== BEAMS ||
        ![pose?.x,pose?.y,pose?.heading,sensorOffset?.x,sensorOffset?.y,sensorOffset?.yaw ?? 0].every(Number.isFinite)) return result;

    const limits = sectorLimits(scan), sensor = sensorOffset;
    const {lens,observation,actions} = geometry(frame,sensor);
    const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
    const toCell = (x, y) => key(cell(pose.x + c*x - s*y), cell(pose.y + s*x + c*y));
    const oldSize = this.searched.size, visible = new Set();
    for (const ray of observation) {
      for (const p of ray) {
        const limit = limits[p.index];
        if (limit < 0 || p.distance > limit - SURFACE_MARGIN) break;
        const gx = cell(pose.x + c*p.x - s*p.y), gy = cell(pose.y + s*p.x + c*p.y);
        const id = key(gx,gy);
        if (visible.has(id)) continue;
        // Record the cell centre only when the full panel fits horizontally
        // and both adjacent returns support the centre itself.
        const dx = centre(gx) - pose.x, dy = centre(gy) - pose.y;
        const x = dx*c + dy*s, y = dy*c - dx*s;
        const depth = x - lens.ox, left = y - lens.oy;
        const beam = beamAt(x,y,sensor);
        if (beam.distance > limits[beam.index] - SURFACE_MARGIN) continue;
        this.free.add(id);
        if (depth <= 0 || depth > lens.depth || left - markers.width/2 < depth * lens.minSlope ||
            left + markers.width/2 > depth * lens.maxSlope) continue;
        visible.add(id);
        this.searched.add(id);
      }
    }
    // Unknown bearings from a camera-only scan can later be checked against
    // surfaces actually measured during a previous sweep from this trial.
    for (let i = 0; i < BEAMS; i++) {
      if (!(Number.isFinite(scan[i]) && scan[i] > 0 && scan[i] < lens.depth + 1)) continue;
      const angle = RAY_ANGLES[i] + (sensor.yaw ?? 0);
      this.surfaces.add(toCell(sensor.x + scan[i]*Math.cos(angle), sensor.y + scan[i]*Math.sin(angle)));
    }
    result.visibleCells = visible.size;
    result.totalCells = this.searched.size;
    result.newCells = result.totalCells - oldSize;
    const front = beamAt(1 + sensor.x,sensor.y,sensor);
    const limit = limits[front.index];
    // Treat missing evidence on either side of straight ahead conservatively.
    const previous = limits[(front.index + BEAMS - 1) % BEAMS];
    if (limit > 0 && previous > 0) result.frontClearance = Math.max(0,Math.min(limit,previous) + sensor.x);
    if (!visible.size) return result;
    result.available = true;
    result.actionNovelty = actions.map(rays => {
      let known = 0, novel = 0, unknown = 0;
      for (const ray of rays) {
        for (let j = 0; j < ray.length; j++) {
          const p = ray[j], bound = limits[p.index], id = toCell(p.x,p.y);
          if (bound >= 0 && p.distance > bound - SURFACE_MARGIN) break;
          const seen = this.searched.has(id);
          if (bound < 0 && !this.free.has(id)) {
            if (this.surfaces.has(id)) break;
            // The rest of this ray may reveal new space. Do not certify it
            // as exhausted merely because the measured portion was familiar.
            for (; j < ray.length; j++) if (ray[j].detectable) unknown += ray[j].depth;
            break;
          }
          if (!p.detectable) continue;
          known += p.depth;
          if (!seen) novel += p.depth;
        }
      }
      if (!known || unknown > .20 * (known + unknown)) return null;
      // Even a small unsupported sliver counts as potentially new.
      return (novel + unknown) / (known + unknown);
    });
    result.views = {left:result.actionNovelty[2],right:result.actionNovelty[3],forward:result.actionNovelty[0]};
    return result;
  }
}
