// Run with: node software/skala_sim/tests/waypoint_recent_history.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import {ACTIONS, CONFIG, createAgent, createEpisode, observeStep, preferredWaypointAction, selectAction,
  setRouteGuidance, stepEpisode, waypointState} from '../gym/engine.mjs';
import {rayScan} from '../gym/scenarios.mjs';

const origin = {x:0, y:0, heading:0}, target = {x:1.6, y:0};
const start = (options = {}) => createEpisode({start:origin, target, startEpsilon:0, recentActions:true, ...options});
const agent = createAgent();
// Teach each track command from the same starting pose using the normal motion model.
for (let action = 0; action < ACTIONS.length; action++) {
  stepEpisode(start({recentActions:false}), agent, {action, train:true});
}
const preferred = episode => preferredWaypointAction(episode, agent);
const scan = rayScan('doorway', origin);
const doorway = options => start({scenario:'doorway', scan, ...options});

test('a stall changes the next choice; moving forward keeps a productive repeat available', () => {
  const stalled = start();
  assert.equal(preferred(stalled), 0);
  observeStep(stalled, agent, 0, origin);
  const alternative = selectAction(stalled, agent);
  assert.notEqual(alternative, 0);
  assert.equal(stalled.selectedMove.recentAvoided, 0);
  assert.equal(preferred(start()), 0, 'a new trial starts with fresh history');

  const loop = start();
  stepEpisode(loop, agent, {action:0});
  assert.ok(loop.last.progress > .09);
  assert.equal(preferred(loop), 0, 'forward is still useful from the new position');
  stepEpisode(loop, agent, {action:1});
  assert.ok(Math.hypot(loop.pose.x,loop.pose.y) < 1e-9);
  assert.notEqual(preferred(loop), 0, 'the earlier departure matters again after reversing back');
});

test('nearby poses can match across the yaw wrap; distinct positions or headings in one state bin do not', () => {
  const nearPi = {...origin, heading:Math.PI-.005};
  const wrapped = start({start:nearPi});
  const reverse = preferred(wrapped);
  observeStep(wrapped, agent, reverse, {x:.004, y:0, heading:-Math.PI+.005});
  assert.notEqual(preferred(wrapped), reverse);

  for (const pose of [{...origin, x:.09}, {...origin, heading:.07}]) {
    const episode = start();
    assert.equal(waypointState(origin,target).bin, waypointState(pose,target).bin);
    observeStep(episode, agent, 0, pose);
    assert.equal(preferred(episode), preferred(start({start:pose})));
    assert.equal(preferred(episode), 0);
  }
});

test('stationary sensor jitter at adjacent position and heading cells shares one action row', () => {
  const center = {x:.04, y:-.04, heading:Math.PI};
  const episode = start({start:center});
  for (let i = 0; i < 80; i++) {
    const sign = i % 2 ? 1 : -1;
    const pose = {x:center.x+.003*sign, y:center.y-.003*sign, heading:sign*(Math.PI-.004)};
    observeStep(episode, agent, i % 2, pose);
  }
  assert.equal(episode.actionTable.size, 1);
  assert.deepEqual(episode.actionTable.costsFor({pose:episode.pose,guide:episode.target}), [80,80,0,0,0,0,0,0]);
  const nearby = {...center, x:center.x+.03};
  observeStep(episode, agent, 0, nearby);
  observeStep(episode, agent, 0, nearby);
  assert.equal(episode.actionTable.size, 2, 'a physically distinct location gets a separate row');
});

test('clearance and the active route guide distinguish visits at the same pose', () => {
  const similar = scan.slice(), changed = scan.slice();
  similar[0] -= .005;
  changed[0] = .13;
  assert.equal(waypointState(origin,target,scan).bin, waypointState(origin,target,changed).bin);
  for (const [nextScan, shouldAvoid] of [[similar, true], [changed, false]]) {
    const episode = doorway();
    assert.equal(preferred(episode), 0);
    observeStep(episode, agent, 0, origin, {scan:nextScan});
    assert.equal(preferred(episode) !== 0, shouldAvoid);
  }

  const route = doorway();
  setRouteGuidance(route, true);
  assert.ok(Math.hypot(route.guide.x-target.x, route.guide.y-target.y) > .1);
  const guided = preferred(route);
  observeStep(route, agent, guided, origin, {scan});
  assert.notEqual(preferred(route), guided);
  // Record the command that will rank first when aiming at the final target.
  observeStep(route, agent, 0, origin, {scan});
  setRouteGuidance(route, false);
  assert.equal(preferred(route), preferred(doorway()), 'the previous guide has a different destination');
});

test('an uncertain pose suspends recall, while a new map frame clears it', () => {
  const episode = doorway();
  observeStep(episode, agent, 0, origin, {scan});
  const alternative = preferred(episode);
  assert.notEqual(alternative, 0);
  observeStep(episode, agent, alternative, origin, {scan, localization:{localized:false}});
  assert.equal(preferred(episode), 0);
  observeStep(episode, agent, alternative, origin, {scan, localization:{localized:true}});
  assert.equal(preferred(episode), alternative, 'only the trusted forward stall counts after pose recovery');
  observeStep(episode, agent, alternative, origin, {scan, localization:{localized:true, method:'Map relocalization'}});
  assert.equal(preferred(episode), 0);
});

test('on returning to the doorway after 36 moves the trial remembers which command got Skala clear', () => {
  const episode = doorway();
  const reverse = 1;
  for (let action = 0; action < ACTIONS.length; action++) {
    if (action !== reverse) observeStep(episode, agent, action, origin, {scan});
  }
  function moveTo(x, action) {
    const pose = {...origin,x};
    observeStep(episode, agent, action, pose, {scan:rayScan('doorway',pose)});
  }
  // Reverse 1.8 m, then return facing the same wall, 5 mm from the original spot.
  for (let step = 1; step <= 18; step++) moveTo(-.1 * step, reverse);
  for (let step = 17; step > 0; step--) moveTo(-.1 * step, 0);
  moveTo(-.005, 0);
  assert.equal(preferred(episode), reverse, 'all other commands previously stalled at this spot');
  assert.equal(preferred(doorway()), 0, 'a fresh trial can choose forward again');
});

test('exploration records the executed track command and can still repeat an avoided one', () => {
  const episode = start({startEpsilon:1});
  const draws = [0, 1.5/ACTIONS.length];
  const sampled = selectAction(episode, agent, {draw:()=>draws.shift()});
  assert.equal(episode.selectedMove.preferred, 0);
  assert.equal(sampled, 1);
  observeStep(episode, agent, sampled, origin);
  assert.equal(episode.last.selection.source, 'random');
  assert.equal(preferred(episode), 0, 'sampling reverse must not count as trying forward');
  // A policy which knows only reverse can expose the recorded cost of the sampled command.
  const reverseOnly = createAgent();
  stepEpisode(start(), reverseOnly, {action:1, train:true});
  assert.equal(preferredWaypointAction(start(), reverseOnly), 1);
  assert.notEqual(preferredWaypointAction(episode, reverseOnly), 1);
  observeStep(episode, agent, 0, origin);
  assert.notEqual(preferred(episode), 0);
  const repeated = selectAction(episode, agent, {draw:()=>0});
  assert.equal(repeated, 0);
  assert.equal(episode.selectedMove.recentAvoided, 0);
  assert.equal(episode.selectedMove.source, 'random');
});

test('identical accepted observations yield identical rewards and persistent movement learning', () => {
  function replay(recentActions) {
    const episode = start({recentActions}), learning = createAgent();
    const away = {...origin, x:.1};
    for (const [action, pose, elapsedSeconds] of [[0,origin,1.25],[0,away,.75],[1,origin,.5],[0,origin,2]]) {
      observeStep(episode, learning, action, pose, {train:true, elapsedSeconds});
      assert.equal(episode.last.reward, episode.last.progress-CONFIG.timeCostPerSecond*elapsedSeconds);
    }
    assert.ok(Math.abs(episode.totalReward + CONFIG.timeCostPerSecond*4.5) < 1e-12);
    return {transitions:episode.transitions, learning};
  }
  assert.deepEqual(replay(true), replay(false));
});
