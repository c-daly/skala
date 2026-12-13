import layouts from './layouts.json' with {type: 'json'};

export const SCENARIOS = layouts;
export const savedLayouts = ['open', 'doorway', 'offset'];
export function generateLayout(seed) {
  let state = seed >>> 0;
  const random = () => ((state = (Math.imul(1664525, state) + 1013904223) >>> 0) / 4294967296);
  const cells = [];
  for (const x of [-1.65, 0, 1.65]) for (const y of [-1.65, 0, 1.65]) {
    if (x || y) cells.push({x, y});
  }
  const walls = Array.from({length:4}, () => {
    const center = cells.splice(Math.floor(random() * cells.length), 1)[0];
    const horizontal = random() < .5;
    return {x:center.x + (random()-.5)*.2, y:center.y + (random()-.5)*.2,
      w:horizontal ? 1.15 : .16, h:horizontal ? .16 : 1.15};
  });
  return {label:'Generated floor · ' + seed, seed, start:{x:0,y:0,heading:0}, walls};
}
export const BODY_RADIUS = 0.15;
export const INNER_EDGE = 2.95;
export const RAY_ANGLES = Object.freeze(Array.from({length: 36}, (_, i) => i * Math.PI / 18));
const directions = RAY_ANGLES.map(a => [Math.cos(a), Math.sin(a)]);
const centered = {x: 0, y: 0, yaw: 0};

export function targetIsFree(scenario, point) {
  const layout = SCENARIOS[scenario];
  return clearPoint(layout, point, scenario === 'open');
}
export function clearPoint(layout, point, open = false, wallClearance = BODY_RADIUS) {
  if (!layout || !point || !Number.isFinite(point.x) || !Number.isFinite(point.y)) return false;
  const limit = (open ? 3 : INNER_EDGE) - BODY_RADIUS;
  if (Math.abs(point.x) > limit || Math.abs(point.y) > limit) return false;
  return layout.walls.every(w => {
    const dx = Math.max(0, Math.abs(point.x - w.x) - w.w / 2);
    const dy = Math.max(0, Math.abs(point.y - w.y) - w.h / 2);
    return dx * dx + dy * dy > wallClearance * wallClearance;
  });
}

function distanceToSegment(x, y, p, q) {
  const dx = q.x - p.x, dy = q.y - p.y, length = dx * dx + dy * dy;
  const t = length ? Math.max(0, Math.min(1, ((x - p.x) * dx + (y - p.y) * dy) / length)) : 0;
  return Math.hypot(x - p.x - t * dx, y - p.y - t * dy);
}

export function sweptIsFree(scenario, p, q) {
  if (!targetIsFree(scenario, q)) return false;
  for (const w of SCENARIOS[scenario].walls) {
    // The shortest distance between two nonintersecting segments occurs at an endpoint.
    for (const x of [w.x - w.w / 2, w.x + w.w / 2]) {
      for (const y of [w.y - w.h / 2, w.y + w.h / 2]) {
        if (distanceToSegment(x, y, p, q) <= BODY_RADIUS) return false;
      }
    }
    let low = 0, high = 1;
    for (const [field, extent] of [['x', w.w / 2], ['y', w.h / 2]]) {
      const v = q[field] - p[field];
      if (v === 0) {
        if (Math.abs(p[field] - w[field]) > extent) high = -1;
      } else {
        const a = (w[field] - extent - p[field]) / v, b = (w[field] + extent - p[field]) / v;
        low = Math.max(low, Math.min(a, b)); high = Math.min(high, Math.max(a, b));
      }
    }
    if (low <= high) return false;
  }
  return true;
}

export function wallRay(walls, x, y, dx, dy) {
  const tx = Math.abs(dx) < 1e-10 ? Infinity : (Math.sign(dx) * INNER_EDGE - x) / dx;
  const ty = Math.abs(dy) < 1e-10 ? Infinity : (Math.sign(dy) * INNER_EDGE - y) / dy;
  let hit = Math.min(tx, ty);
  for (const w of walls) {
    // Intersection of a forward ray with the x- and y-slabs of a wall.
    if ((Math.abs(dx) < 1e-10 && Math.abs(x - w.x) > w.w / 2) ||
        (Math.abs(dy) < 1e-10 && Math.abs(y - w.y) > w.h / 2)) continue;
    const xa = dx > 0 ? -w.w / 2 : w.w / 2;
    const ya = dy > 0 ? -w.h / 2 : w.h / 2;
    const enter = Math.max(0, Math.abs(dx) < 1e-10 ? -Infinity : (w.x + xa - x) / dx,
      Math.abs(dy) < 1e-10 ? -Infinity : (w.y + ya - y) / dy);
    const leave = Math.min(Math.abs(dx) < 1e-10 ? Infinity : (w.x - xa - x) / dx,
      Math.abs(dy) < 1e-10 ? Infinity : (w.y - ya - y) / dy);
    if (enter <= leave && leave > 0) hit = Math.min(hit, enter);
  }
  return hit;
}

export function rayScan(scenario, pose, offset = centered) {
  const {walls} = SCENARIOS[scenario];
  const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
  const x = pose.x + c * offset.x - s * offset.y, y = pose.y + s * offset.x + c * offset.y;
  const yaw = pose.heading + (offset.yaw ?? 0);
  const a = Math.cos(yaw), b = Math.sin(yaw);
  return directions.map(([u, v]) => {
    const dx = a * u - b * v, dy = b * u + a * v;
    return wallRay(walls, x, y, dx, dy);
  });
}

export function applyOdometry(pose, previous, next) {
  const delta = pose.heading - previous.heading;
  const dx = next.x - previous.x, dy = next.y - previous.y;
  const h = pose.heading + next.heading - previous.heading;
  return {x: pose.x + Math.cos(delta) * dx - Math.sin(delta) * dy,
    y: pose.y + Math.sin(delta) * dx + Math.cos(delta) * dy,
    heading: Math.atan2(Math.sin(h), Math.cos(h))};
}

export function usableScan(scan) {
  return Array.isArray(scan) && scan.length === RAY_ANGLES.length &&
    scan.filter(value => Number.isFinite(value) && value > 0).length >= 6;
}

const angularDistance = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));

// The perimeter and interior walls are axis-aligned. Three consecutive returns
// on a straight face constrain heading modulo a quarter turn from their chords.
function roomHeadings(scan, offset) {
  const points = scan.map((r, i) => Number.isFinite(r) && r > 0
    ? {x:r * directions[i][0], y:r * directions[i][1]} : null);
  let x = 0, y = 0, votes = 0;
  for (let i = 0; i < points.length; i++) {
    const a = points[i], b = points[(i+1)%points.length], c = points[(i+2)%points.length];
    if (!a || !b || !c) continue;
    const first = Math.atan2(b.y-a.y, b.x-a.x), second = Math.atan2(c.y-b.y, c.x-b.x);
    if (angularDistance(first, second) > .10) continue;
    const angle = 4 * Math.atan2(c.y-a.y, c.x-a.x);
    x += Math.cos(angle); y += Math.sin(angle); votes++;
  }
  if (votes < 3 || Math.hypot(x,y) < .75*votes) return RAY_ANGLES;
  const heading = -Math.atan2(y, x)/4 - (offset.yaw ?? 0);
  return [0,1,2,3].map(i => heading + i * Math.PI/2);
}

// A return on a vertical face implies x = faceX - rayX; horizontal faces
// likewise vote for y. Repeated votes refine the grid near corners, where
// shifting even a single coarse bin can change which partition a ray hits.
function translationVotes(faces, endpoints) {
  const votes = [];
  for (const face of faces) {
    for (const point of endpoints) {
      const value = face - point;
      if (Math.abs(value) < INNER_EDGE) votes.push(value);
    }
  }
  votes.sort((a,b) => a-b);
  const clusters = [];
  let end = 0;
  for (let start = 0; start < votes.length; start++) {
    while (end < votes.length && votes[end]-votes[start] <= .04) end++;
    if (end-start >= 2) clusters.push({value:votes[Math.floor((start+end-1)/2)], count:end-start});
  }
  clusters.sort((a,b) => b.count-a.count);
  const selected = [];
  for (const cluster of clusters) {
    if (selected.every(value => Math.abs(value-cluster.value) > .06)) selected.push(cluster.value);
    if (selected.length >= 10) break;
  }
  return selected;
}

export function correctPoseFromScan(scenario, predicted, scan, offset = centered, previousPose = null) {
  if (!usableScan(scan)) throw new Error('At least six valid lidar returns are required to localize.');
  const valid = scan.flatMap((value, i) => Number.isFinite(value) && value > 0 ? [i] : []);
  const loss = pose => {
    if (![pose.x, pose.y, pose.heading].every(Number.isFinite) ||
        Math.abs(pose.x) >= INNER_EDGE || Math.abs(pose.y) >= INNER_EDGE ||
        SCENARIOS[scenario].walls.some(w => Math.abs(pose.x-w.x) < w.w/2 && Math.abs(pose.y-w.y) < w.h/2))
      return Infinity;
    const expected = rayScan(scenario, pose, offset);
    let total = 0;
    for (const i of valid) total += Math.min(.35, Math.abs(scan[i] - expected[i]));
    return total / valid.length;
  };
  function refine(seed, coarse = false) {
    let pose = {x:seed.x, y:seed.y, heading:seed.heading}, residual = loss(pose);
    const steps = [[.06,.035], [.025,.015], [.01,.006], [.004,.0025]];
    if (coarse) steps.unshift([.12,.07]);
    for (const [linear, angular] of steps) {
      for (const field of ['heading', 'x', 'y']) {
        const center = pose, delta = field === 'heading' ? angular : linear;
        for (const sign of [-1, 1]) {
          const next = {...center, [field]:center[field] + sign * delta};
          const error = loss(next);
          if (error < residual) { pose = next; residual = error; }
        }
      }
    }
    pose.heading = Math.atan2(Math.sin(pose.heading), Math.cos(pose.heading));
    return {pose, residual};
  }
  const result = (fit, method) => ({method, ...fit, localized:true, ambiguous:false,
    correction:Math.hypot(fit.pose.x - predicted.x, fit.pose.y - predicted.y)});
  let best = refine(predicted);
  // A stopped body can have moving tracks. Rotation can also continue when a
  // collision blocks translation. Let the scan decide between those motions.
  const jumped = previousPose && (Math.hypot(best.pose.x-previousPose.x, best.pose.y-previousPose.y) > .5 ||
                                  angularDistance(best.pose.heading,previousPose.heading) > .75);
  if (previousPose && (best.residual > .006 || jumped)) {
    for (const candidate of [previousPose, {...previousPose, heading:predicted.heading}]) {
      if (loss(candidate) > best.residual + .01) continue;
      const stationary = refine(candidate);
      if (stationary.residual < best.residual ||
          (jumped && candidate === previousPose && stationary.residual <= best.residual + .009))
        best = stationary;
    }
  }
  if (previousPose && best.residual <= .04) return result(best, 'Lidar scan matching');

  // On a page reload the absolute encoder pose can be metres outside the room.
  // Search the known map and refine distinct hypotheses before accepting a fix.
  const seeds = [];
  const walls = SCENARIOS[scenario].walls;
  const facesX = [-INNER_EDGE, INNER_EDGE, ...walls.flatMap(w => [w.x-w.w/2,w.x+w.w/2])];
  const facesY = [-INNER_EDGE, INNER_EDGE, ...walls.flatMap(w => [w.y-w.h/2,w.y+w.h/2])];
  for (const heading of roomHeadings(scan, offset)) {
    const score = (x,y) => {
      const pose = {x,y,heading}, residual = loss(pose);
      if (residual < .18) seeds.push({pose,residual});
    };
    const dx = offset.x*Math.cos(heading) - offset.y*Math.sin(heading);
    const dy = offset.x*Math.sin(heading) + offset.y*Math.cos(heading);
    const angles = valid.map(i => heading + (offset.yaw ?? 0) + RAY_ANGLES[i]);
    const xs = translationVotes(facesX,valid.map((i,n) => dx+scan[i]*Math.cos(angles[n])));
    const ys = translationVotes(facesY,valid.map((i,n) => dy+scan[i]*Math.sin(angles[n])));
    for (const x of xs) for (const y of ys) score(x,y);
    for (let ix = -14; ix <= 14; ix++) {
      for (let iy = -14; iy <= 14; iy++) score(ix*.2, iy*.2);
    }
  }
  seeds.sort((a,b) => a.residual-b.residual);
  const selected = [];
  for (const seed of seeds) {
    if (selected.some(other => Math.hypot(other.x-seed.pose.x,other.y-seed.pose.y) < .35 &&
                                angularDistance(other.heading,seed.pose.heading) < .16)) continue;
    selected.push(seed.pose);
    if (selected.length >= 32) break;
  }
  const fits = [best,...selected.map(pose => refine(pose,true))].sort((a,b) => a.residual-b.residual);
  best = fits[0];
  const acceptable = best.residual <= .045;
  const contenders = fits.filter(fit => fit.residual <= best.residual+.009);
  const distinct = (a,b) => Math.hypot(a.x-b.x, a.y-b.y) > .27 || angularDistance(a.heading,b.heading) > .22;
  const ambiguous = acceptable && contenders.some(fit => distinct(fit.pose,best.pose));
  if (ambiguous && previousPose) {
    const near = contenders.filter(fit => !distinct(fit.pose,previousPose));
    if (near.length && near.every(fit => !distinct(fit.pose,near[0].pose))) return result(near[0], 'Lidar scan matching');
  }
  if (!acceptable || ambiguous) return {method:'Map relocalization', pose:null, localized:false, ambiguous,
    residual:Number.isFinite(best.residual) ? best.residual : null, correction:null};
  return result(best, 'Map relocalization');
}

// Bit positions are stable across layouts and shared with describeBin for inspection.
export const SECTORS = ['front', 'left', 'back', 'right'];
export function clearanceMask(scan) {
  let mask = 0;
  for (let i = 0; i < scan.length; i++) {
    if (Number.isFinite(scan[i]) && scan[i] > 0 && scan[i] < .45) {
      mask |= 1 << (Math.round(i / (scan.length / 4)) % 4);
    }
  }
  return mask;
}

// A short-range route guide built from measured beam endpoints only. Cells without
// observations remain traversable; each scan can reveal a previously hidden partition.
const CELL = .15, SIDE = 41, CENTER = 20, COUNT = SIDE * SIDE;
const grid = value => Math.max(0, Math.min(SIDE - 1, Math.round(value / CELL) + CENTER));
const indexAt = (x, y) => grid(y) * SIDE + grid(x);
const fromIndex = i => ({x: ((i % SIDE) - CENTER) * CELL, y: (Math.floor(i / SIDE) - CENTER) * CELL});

// Preserve beam indices so adjacent returns stay identifiable across missing readings.
export function scanEndpoints(pose, scan, offset = centered) {
  const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
  const ox = pose.x + c * offset.x - s * offset.y, oy = pose.y + s * offset.x + c * offset.y;
  return scan.map((value, i) => {
    if (!(Number.isFinite(value) && value > 0)) return null;
    const angle = pose.heading + (offset.yaw ?? 0) + RAY_ANGLES[i];
    return {x: ox + value * Math.cos(angle), y: oy + value * Math.sin(angle)};
  });
}

// Align a scan to straight surfaces learned from earlier scans. No scenario,
// layout geometry or simulator pose is available to this mapper.
function lineSegment(a, b) {
  const length = Math.hypot(b.x-a.x,b.y-a.y);
  return {a,b,length,ux:(b.x-a.x)/length,uy:(b.y-a.y)/length};
}
function lineCoordinates(line, point) {
  const x = point.x-line.a.x, y = point.y-line.a.y;
  return [x*line.ux+y*line.uy, y*line.ux-x*line.uy];
}
function fitSurfaces(points) {
  const lines = [];
  // Allow triples on either side of the forward bearing to wrap around index 0.
  for (let i=0; i<points.length; i++) {
    const a=points[i], b=points[(i+1)%points.length], c=points[(i+2)%points.length];
    if (!a || !b || !c) continue;
    const line=lineSegment(a,c);
    if (!(line.length > .06 && line.length < 3.2)) continue;
    const [along,across]=lineCoordinates(line,b);
    if (Math.abs(across) <= .025 && along > .10*line.length && along < .90*line.length) lines.push(line);
  }
  return lines;
}
function mergeSurface(lines, observed) {
  for (const line of lines) {
    if (Math.abs(line.ux*observed.uy-line.uy*observed.ux) > .09) continue;
    const [a,da]=lineCoordinates(line,observed.a), [b,db]=lineCoordinates(line,observed.b);
    if (Math.max(Math.abs(da),Math.abs(db)) > .045 ||
        Math.min(a,b) > line.length+.06 || Math.max(a,b) < -.06) continue;
    const lo=Math.min(0,a,b), hi=Math.max(line.length,a,b);
    line.b={x:line.a.x+hi*line.ux,y:line.a.y+hi*line.uy};
    line.a={x:line.a.x+lo*line.ux,y:line.a.y+lo*line.uy};
    line.length=hi-lo;
    return;
  }
  lines.push(observed);
}
export class MeasuredSurfaceMap {
  constructor({recordOccupancy = true} = {}) {
    this.lines=[]; this.pose=null; this.odom=null; this.occupied=new Map();
    this.recordOccupancy=recordOccupancy;
  }
  // Endpoint evidence is distinct from line features used for pose estimation.
  // A beam only marks its terminal cell. Traversal of a cell removes stale hits.
  markReturns(pose, scan, offset) {
    const size = .06, endpoints = scanEndpoints(pose, scan, offset);
    const origin = scanEndpoints(pose, [Number.EPSILON], offset)[0];
    const key = (x,y) => Math.floor(x/size) + ',' + Math.floor(y/size);
    const free = new Set();
    for (const hit of endpoints) {
      if (!hit) continue;
      const dx = hit.x-origin.x, dy = hit.y-origin.y, range = Math.hypot(dx,dy);
      for (let d = 0; d < range-size; d += size/2) free.add(key(origin.x+dx*d/range,origin.y+dy*d/range));
    }
    for (const cell of free) this.occupied.delete(cell);
    for (const hit of endpoints) if (hit) this.occupied.set(key(hit.x,hit.y),hit);
  }
  observe(scan, odom, offset, camera = false) {
    const predicted = this.odom ? applyOdometry(this.pose,this.odom,odom) : {...odom};
    const local = scanEndpoints({x:0,y:0,heading:0},scan,offset);
    const usable = local.filter(Boolean);
    const project = (p,c,s,pose) => ({x:pose.x+c*p.x-s*p.y, y:pose.y+s*p.x+c*p.y});
    const evaluate = pose => {
      const c=Math.cos(pose.heading), s=Math.sin(pose.heading);
      let error=0, matches=0;
      for (const p of usable) {
        const x=pose.x+c*p.x-s*p.y, y=pose.y+s*p.x+c*p.y;
        let nearest=.18*.18;
        for (const line of this.lines) {
          const dx=x-line.a.x, dy=y-line.a.y;
          const along=dx*line.ux+dy*line.uy;
          const gap=Math.max(0,-along,along-line.length);
          const across=dy*line.ux-dx*line.uy;
          nearest=Math.min(nearest,gap*gap+across*across);
        }
        error+=nearest;
        if (nearest < .065*.065) matches++;
      }
      return {pose,error,matches};
    };
    let pose=predicted, accepted=false;
    const minMatches=camera ? 3 : 8;
    if (usable.length >= minMatches) {
      if (this.lines.length) {
        let best=evaluate(predicted);
        // Odometry may advance while the chassis stays against a wall.
        const stationary=evaluate(this.pose);
        if (stationary.error < best.error) best=stationary;
        for (const [distance,angle] of [[.10,.075],[.04,.035],[.016,.012],[.006,.004]]) {
          for (let iter=0; iter<4; iter++) {
            const base=best;
            for (const [field,delta] of [['heading',angle],['x',distance],['y',distance]]) {
              for (const sign of [-1,1]) {
                const test=evaluate({...base.pose,[field]:base.pose[field]+sign*delta});
                if (test.error < best.error-1e-9) best=test;
              }
            }
            if (best === base) break;
          }
        }
        accepted=best.matches >= Math.max(minMatches,Math.ceil(usable.length*(camera ? .55 : .40)));
        if (accepted) pose=best.pose;
      }
      const c=Math.cos(pose.heading), s=Math.sin(pose.heading);
      const lines=fitSurfaces(local.map(p=>p && project(p,c,s,pose)));
      if (!this.lines.length) accepted=lines.length>0;
      if (accepted) {
        for (const line of lines) mergeSurface(this.lines,line);
        if (this.recordOccupancy) this.markReturns(pose, scan, offset);
      }
    }
    if (accepted || !this.odom) {
      this.pose={...pose}; this.odom={...odom};
    }
    return {pose,localized:accepted,returns:usable.length,method:camera?'Camera surface matching':'Lidar surface matching'};
  }
}

export function addScanToMap(cells, pose, scan, offset = centered) {
  const points = scanEndpoints(pose, scan, offset);
  const mark = (x, y) => {
    for (let gy = grid(y - .23); gy <= grid(y + .23); gy++) {
      for (let gx = grid(x - .23); gx <= grid(x + .23); gx++) {
        if (((gx - CENTER) * CELL - x)**2 + ((gy - CENTER) * CELL - y)**2 <= .23**2)
          cells[gy * SIDE + gx] = 1;
      }
    }
  };
  for (let i = 0; i < points.length; i++) {
    const p = points[i], q = points[(i + 1) % points.length];
    if (!p) continue;
    mark(p.x, p.y);
    // Fill short adjacent returns along a surface without jumping across wide doorways.
    if (q && Math.hypot(p.x - q.x, p.y - q.y) < .65) {
      for (const t of [.25, .5, .75]) mark(p.x + t*(q.x - p.x), p.y + t*(q.y - p.y));
    }
  }
}

function clearLine(cells, p, q) {
  const count = Math.max(1, Math.ceil(Math.hypot(p.x - q.x, p.y - q.y) / (CELL / 2)));
  const origin = indexAt(p.x, p.y);
  for (let i = 1; i <= count; i++) {
    const k = indexAt(p.x + (q.x - p.x)*i/count, p.y + (q.y - p.y)*i/count);
    if (k !== origin && cells[k]) return false;
  }
  return true;
}

export function makeObstacleMap() { return new Uint8Array(COUNT); }

export function detourFromScanMap(cells, pose, target) {
  if (clearLine(cells, pose, target)) return target;
  const source = indexAt(pose.x, pose.y), destination = indexAt(target.x, target.y);
  const queue = new Int16Array(COUNT), parent = new Int16Array(COUNT).fill(-1);
  queue[0] = parent[source] = source;
  // Unreachable goal cells can occur at the inflated edge of a perfectly valid target.
  // Approach the nearest reachable cell so that the next scan can resolve the last segment.
  let best = source, distance = Infinity, write = 1;
  for (let read = 0; read < write; read++) {
    const cell = queue[read], x = cell % SIDE, y = Math.floor(cell / SIDE);
    const d = (x - destination % SIDE)**2 + (y - Math.floor(destination / SIDE))**2;
    if (d < distance) { distance = d; best = cell; }
    if (cell === destination) break;
    for (const [dx, dy] of [[1,0], [0,1], [-1,0], [0,-1], [1,1], [-1,1], [-1,-1], [1,-1]]) {
      const nx = x + dx, ny = y + dy;
      if (nx < 1 || nx >= SIDE-1 || ny < 1 || ny >= SIDE-1) continue;
      const n = ny * SIDE + nx;
      if (parent[n] !== -1 || cells[n]) continue;
      if (dx && dy && (cells[cell + dx] || cells[cell + dy * SIDE])) continue;
      parent[n] = cell;
      queue[write++] = n;
    }
  }
  let subgoal = null;
  while (best !== source) {
    const candidate = fromIndex(best);
    if (clearLine(cells, pose, candidate)) { subgoal = candidate; break; }
    best = parent[best];
  }
  return subgoal ?? target;
}
