import assert from 'node:assert/strict';
import {CONFIG, crossedMarker, integrateTracks} from '../gym/engine.mjs';

const start = {x:0,y:0,heading:0}, end = {x:.1,y:0,heading:0};
const goal = {x:.05,y:.116};
const distance = (p,q) => Math.hypot(p.x-q.x,p.y-q.y);
assert.ok(distance(start,goal) > CONFIG.arrivalRadius && distance(end,goal) > CONFIG.arrivalRadius);
assert.ok(crossedMarker(start,end,goal) && crossedMarker(end,start,goal));
assert.equal(crossedMarker(start,end,{x:.05,y:.121}),false);
assert.equal(crossedMarker(start,{...start,heading:1},{x:.125,y:0}),false);
for (const sign of [-1,1]) {
  const mid = integrateTracks(start,0,sign*.2,.25);
  const finish = integrateTracks(start,0,sign*.2,.5);
  const outside = offset => ({x:mid.x+offset*Math.sin(mid.heading), y:mid.y-offset*Math.cos(mid.heading)});
  assert.ok(crossedMarker(start,finish,outside(.1199)));
  assert.ok(!crossedMarker(start,finish,outside(.1201)));
}
if (process.argv.includes('--gazebo')) {
  async function post(path,body) {
    const reply = await fetch('http://localhost:18774/api/gym/'+path,{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const result=await reply.json();
    assert.ok(reply.ok,result.error);
    return result;
  }
  const {session} = await post('start',{});
  try {
    const reset = async()=>post('configure',{session,reset:true});
    let state = await reset();
    const placement = {x:.20,y:0};
    await post('place',{session,...placement});
    const forward = async()=>post('action',{session,sequence:++state.last_sequence,left:.2,right:.2,duration:2});
    const result = await forward();
    assert.ok(distance(state.observer_pose,placement)>.12 && distance(result.observer_pose,placement)>.12);
    assert.equal(result.marker_reached,true);
    assert.equal((await post('action',{session,sequence:state.last_sequence,left:.2,right:.2,duration:2})).marker_reached,true);
    await post('place',{session,x:.20,y:.02});
    state = await reset(); // Teleport across the new marker.
    assert.equal(state.marker_reached,false);
    await post('place',{session,x:.20,y:.15});
    assert.equal((await forward()).marker_reached,false);
    console.log(JSON.stringify({startDistance:distance(start,placement),endDistance:distance(result.observer_pose,placement),
      crossing:result.marker_reached,nearMiss:false,resetCrossing:false}));
  } finally { await post('stop',{session}); }
}
