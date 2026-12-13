import {applyOdometry, MeasuredSurfaceMap} from './scenarios.mjs';

const start = {x:0, y:0, heading:0};

// Every trial builds a local map starting at its first encoder reading.
export class MarkerOdometry {
  constructor() {
    this.map = new MeasuredSurfaceMap({recordOccupancy:false});
    this.firstEncoder = null;
  }

  observe(encoder, scan, offset, camera = false) {
    if (![encoder?.x, encoder?.y, encoder?.heading].every(Number.isFinite)) {
      return {pose:this.map.pose ?? start, localized:false, method:'Waiting for track odometry'};
    }
    this.firstEncoder ??= {...encoder};
    const odom = applyOdometry(start, this.firstEncoder, encoder);
    return this.map.observe(scan ?? [], odom, offset, camera);
  }
}
