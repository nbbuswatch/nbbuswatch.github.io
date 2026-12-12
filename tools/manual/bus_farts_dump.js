// Bus Farts video: runs the made-up scenes from bus-farts/sim.js and writes one JSON line per frame.
// node tools/manual/bus_farts_dump.js bus-farts/sim.js out.jsonl [seed]
// Runs the video's scenes and writes one JSON line per frame.
const B = require(process.argv[2]); const out = require('fs').createWriteStream(process.argv[3]);
const SEED = +process.argv[4] || 4242, FPS = 30;
const r2 = v => Math.round(v * 100) / 100;
function snap(s, extra) {
  return Object.assign({
    fy: r2(s.farterY), noses: s.noses, onboard: s.onBoard(),
    parts: s.parts.map(p => [r2(p.x), r2(p.y), r2(p.m)]),
    flow: s.flow.map(q => [r2(q.x), r2(q.y), r2(q.u || 0), r2(q.v || 0), r2(q.age)]),
    people: s.people.map(p => [r2(p.x), r2(p.y), p.smelled ? 1 : 0, r2(p.pop), p.look]),
    driver: [s.driver.smelled ? 1 : 0, r2(s.driver.pop || 0)],
  }, extra);
}
// Scene 1: front vs back, same bus, same people
const A = new B.Sim({ seed: SEED, farterY: 2.6 }), Z = new B.Sim({ seed: SEED, farterY: 11.2 });
const S1 = +process.argv[5] || 11, SP1 = 7;
for (let f = 0; f < S1 * FPS; f++) {
  const t = f / FPS;
  if (f === Math.round(1.2 * FPS)) { A.fart('standard'); Z.fart('standard'); }
  for (let k = 0; k < 4; k++) { A.step(SP1 / FPS / 4); Z.step(SP1 / FPS / 4); }
  out.write(JSON.stringify({ scene: 1, t: r2(t), a: snap(A), b: snap(Z) }) + "\n");
}
// Scene 2: crop dusting up and down the aisle
const C = new B.Sim({ seed: SEED, farterY: 11.2 });
const S2 = +process.argv[6] || 9, SP2 = 3.2; let dir = -1, walking = false;
for (let f = 0; f < S2 * FPS; f++) {
  const t = f / FPS, dt = SP2 / FPS;
  if (f === Math.round(0.8 * FPS)) { C.dust(15, 'standard'); walking = true; }
  for (let k = 0; k < 4; k++) {
    if (walking && C.pending > 0) { C.farterY += dir * 1.25 * dt / 4; if (C.farterY < 2.3) dir = 1; if (C.farterY > 11.3) dir = -1; }
    C.step(dt / 4);
  }
  out.write(JSON.stringify({ scene: 2, t: r2(t), a: snap(C, { walking: walking && C.pending > 0, dir }) }) + "\n");
}
out.end();
