// Bus Farts: the made-up physics. Pure code, no drawing, so it can be tested on its own.
// Units are metres and seconds. The bus is drawn front at the top: y = 0 is the windscreen,
// y grows towards the back. x = 0 is the kerb side (left, doors), x = W is the driver's side.
(function (root) {
  "use strict";
  var W = 2.5, L = 12.5, AISLE = W / 2;
  var FRONT_DOOR = [0.45, 1.65], MID_DOOR = [5.85, 7.15];
  var SIZES = { squeaker: 0.45, standard: 1, pie: 1.9 };
  var KERNEL = 0.42;            // how far a nose reaches (m)
  var THRESHOLD = 10;           // how much smell it takes to notice (tuned in tests)

  function rng(seed) {          // small seeded random, so a reset gives a fresh bus
    var s = seed >>> 0 || 1;
    return function () { s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
  }

  function seats() {
    var out = [], y, i, L1 = [0.42, 0.88], R1 = [1.62, 2.08];
    [2.25, 3.05, 3.85, 4.65, 5.4].forEach(function (y) { L1.forEach(function (x) { out.push({ x: x, y: y, kind: "seat" }); }); });
    [2.25, 3.05, 3.85, 4.65].forEach(function (y) { R1.forEach(function (x) { out.push({ x: x, y: y, kind: "seat" }); }); });
    for (y = 7.75; y < 11.7; y += 0.8) { L1.concat(R1).forEach(function (x) { out.push({ x: x, y: y, kind: "seat" }); }); }
    for (i = 0; i < 5; i++) out.push({ x: 0.42 + i * 0.415, y: 12.0, kind: "seat" });
    // standing room: the wheelchair bay across from the middle door
    [[1.85, 5.75], [2.15, 6.3], [1.8, 6.85], [2.15, 7.25]].forEach(function (p) { out.push({ x: p[0], y: p[1], kind: "stand" }); });
    return out;
  }

  function Sim(opts) {
    opts = opts || {};
    this.rand = rng(opts.seed || (Date.now() & 0xffffffff));
    this.spots = seats();
    this.mode = "aircon";       // "aircon" (windows shut) or "open"
    this.stopped = false;       // at a stop with the doors open
    this.farterY = opts.farterY || 6.5;
    this.t = 0;
    this.parts = [];
    this.flow = [];
    this.pending = 0;           // particles still to come out
    this.rate = 480;            // particles let out per second
    this.noses = 0;             // everyone who has smelled it, ever, on this trip
    this.driver = { x: 2.0, y: 0.95, smelled: false, driver: true, a: 1 };
    this.people = [];
    this.fill(opts.load || 0.72);
    for (var i = 0; i < 90; i++) this.flow.push(this.tracer());
  }

  Sim.prototype.tracer = function () {
    return { x: 0.15 + this.rand() * (W - 0.3), y: 0.3 + this.rand() * (L - 0.5), age: this.rand() * 3 };
  };

  Sim.prototype.fill = function (load) {
    var r = this.rand, self = this;
    this.people = [];
    this.spots.forEach(function (s) {
      if (r() < (s.kind === "stand" ? load * 0.6 : load)) self.people.push(self.person(s, 1));
    });
  };

  Sim.prototype.person = function (s, a) {
    var r = this.rand;
    return { x: s.x, y: s.y, spot: s, smelled: false, dose: 0, a: a, going: false,
      look: Math.floor(r() * 1e6), turn: (r() - 0.5) * 0.5, pop: 0 };
  };

  Sim.prototype.onBoard = function () { return this.people.filter(function (p) { return !p.going; }).length; };

  // Air: a slow drift towards the back (return grille at the back, or open windows with
  // the bus moving forward) plus swirls that roll along the bus. Swirls come from a stream
  // function, so they never push air through the walls.
  Sim.prototype.air = function (x, y, t) {
    var open = this.mode === "open", stop = this.stopped;
    var base = stop ? 0.03 : open ? 0.42 : 0.11;
    var A = stop ? 0.05 : open ? 0.13 : 0.075;
    var k = 2 * Math.PI / (open ? 2.2 : 2.6), w = open ? 0.55 : 0.18;
    var sx = Math.sin(Math.PI * x / W), cx = Math.cos(Math.PI * x / W);
    var ph = k * y - w * t;
    var u = A * sx * k * Math.cos(ph) + 0.35 * A * Math.sin(2 * Math.PI * x / W) * k * 1.7 * Math.cos(1.7 * k * y + 0.6 * w * t + 1.3);
    var v = base * (0.55 + 0.45 * sx) - A * (Math.PI / W) * cx * Math.sin(ph)
      - 0.35 * A * (2 * Math.PI / W) * Math.cos(2 * Math.PI * x / W) * Math.sin(1.7 * k * y + 0.6 * w * t + 1.3);
    if (stop) {                 // open doors pull air out to the kerb
      [FRONT_DOOR, MID_DOOR].forEach(function (d) {
        var dy = (d[0] + d[1]) / 2 - y, dx = -0.3 - x, dd = Math.sqrt(dx * dx + dy * dy) + 0.01;
        var m = 0.5 * Math.exp(-(dd * dd) / (1.4 * 1.4));
        u += m * dx / dd; v += m * dy / dd;
      });
    }
    if (y < 0.6) v += (0.6 - y) * 0.6; // windscreen fans keep it off the glass
    return [u, v];
  };

  Sim.prototype.fart = function (size) {
    var s = SIZES[size] || 1;
    this.pending += Math.round(240 * s);
    this.rate = 480;
  };

  // Crop dusting: a slow leak while walking the aisle.
  Sim.prototype.dust = function (seconds, size) {
    this.rate = 42 * (SIZES[size] || 1);
    this.pending += Math.round(this.rate * seconds);
  };

  Sim.prototype.inDoor = function (y) {
    return (y > FRONT_DOOR[0] && y < FRONT_DOOR[1]) || (y > MID_DOOR[0] && y < MID_DOOR[1]);
  };

  Sim.prototype.step = function (dt) {
    var r = this.rand, open = this.mode === "open", self = this;
    this.t += dt;
    // let it out over about half a second
    if (this.pending > 0) {
      var n = Math.min(this.pending, Math.floor(this.rate * dt + this.rand()));
      this.pending -= n;
      for (var i = 0; i < n; i++) {
        var a = r() * Math.PI * 2, sp = 0.15 + r() * 0.45;
        this.parts.push({ x: AISLE + (r() - 0.5) * 0.12, y: this.farterY + 0.12 + (r() - 0.5) * 0.1,
          vx: Math.cos(a) * sp, vy: Math.sin(a) * sp * 0.6 + 0.2, m: 1, age: 0, seed: r() });
      }
    }
    var D = this.stopped ? 0.03 : open ? 0.06 : 0.018;
    var tau = open ? 70 : 140, decay = Math.exp(-dt / tau), sd = Math.sqrt(2 * D * dt);
    var keep = [];
    for (var j = 0; j < this.parts.length; j++) {
      var p = this.parts[j], f = this.air(p.x, p.y, this.t);
      p.vx *= Math.exp(-dt * 3); p.vy *= Math.exp(-dt * 3);
      p.x += (f[0] + p.vx) * dt + sd * gauss(r);
      p.y += (f[1] + p.vy) * dt + sd * gauss(r);
      p.age += dt; p.m *= decay;
      var gone = false;
      if (p.x < 0.1) {
        if (this.stopped && this.inDoor(p.y)) gone = true;
        else if (open && p.y > 1.9 && p.y < 11.8 && r() < 0.25) gone = true;
        else p.x = 0.2 - p.x;
      }
      if (p.x > W - 0.1) {
        if (open && p.y > 1.9 && p.y < 11.8 && r() < 0.25) gone = true;
        else p.x = 2 * (W - 0.1) - p.x;
      }
      if (p.y < 0.15) p.y = 0.3 - p.y;
      if (p.y > L - 0.12) {
        if (r() < (open ? 0.5 : 0.12)) gone = true; // back windows / return grille
        else p.y = 2 * (L - 0.12) - p.y;
      }
      if (!gone && p.m > 0.02) keep.push(p);
    }
    this.parts = keep;
    // tracers for the drawn air streaks
    this.flow.forEach(function (q, k) {
      var f = self.air(q.x, q.y, self.t);
      q.x += f[0] * dt * 1.4; q.y += f[1] * dt * 1.4; q.age += dt;
      q.u = f[0]; q.v = f[1];
      if (q.age > 4 || q.x < 0.1 || q.x > W - 0.1 || q.y < 0.2 || q.y > L - 0.15) self.flow[k] = self.tracer(), self.flow[k].age = 0;
    });
    // noses
    var fresh = 0, everyone = this.people.concat([this.driver]);
    if (this.parts.length) {
      everyone.forEach(function (q) {
        if (q.going || q.a < 0.6) return;
        var c = 0;
        for (var k = 0; k < self.parts.length; k++) {
          var pp = self.parts[k], dx = pp.x - q.x, dy = pp.y - q.y, d2 = dx * dx + dy * dy;
          if (d2 < 1.2) c += pp.m * Math.exp(-d2 / (2 * KERNEL * KERNEL));
        }
        q.dose = c;
        if (!q.smelled && c > (self.threshold || THRESHOLD)) { q.smelled = true; q.pop = 1; fresh++; if (!q.driver) self.noses++; }
      });
    } else everyone.forEach(function (q) { q.dose = 0; });
    everyone.forEach(function (q) { if (q.pop > 0) q.pop = Math.max(0, q.pop - dt * 0.25); });
    return fresh;
  };

  // A stop: a few get off, a few get on. New noses haven't smelled anything yet.
  Sim.prototype.swap = function () {
    var r = this.rand, self = this, off = 0, on = 0;
    var target = 2 + Math.floor(r() * 4);
    this.people.forEach(function (p) { if (!p.going && off < target && r() < 0.28) { p.going = true; off++; } });
    var taken = {};
    this.people.forEach(function (p) { if (!p.going) taken[p.spot.x + "," + p.spot.y] = 1; });
    var free = this.spots.filter(function (s) { return !taken[s.x + "," + s.y]; });
    var want = 2 + Math.floor(r() * 5);
    while (want-- > 0 && free.length) {
      var s = free.splice(Math.floor(r() * free.length), 1)[0];
      this.people.push(this.person(s, 0)); on++;
    }
    return { off: off, on: on };
  };

  Sim.prototype.ease = function (dt) {     // fade people in and out
    this.people.forEach(function (p) { p.a = p.going ? p.a - dt * 1.5 : Math.min(1, p.a + dt * 1.5); });
    this.people = this.people.filter(function (p) { return p.a > 0; });
  };

  Sim.prototype.cloud = function () {
    var m = 0; for (var i = 0; i < this.parts.length; i++) m += this.parts[i].m; return m;
  };

  Sim.prototype.freshAir = function () {
    this.parts = []; this.pending = 0; this.noses = 0;
    this.people.forEach(function (p) { p.smelled = false; p.pop = 0; p.dose = 0; });
    this.driver.smelled = false; this.driver.pop = 0;
  };

  function gauss(r) { var u = r() || 1e-9, v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }

  var api = { Sim: Sim, W: W, L: L, AISLE: AISLE, FRONT_DOOR: FRONT_DOOR, MID_DOOR: MID_DOOR, SIZES: SIZES };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.BusFarts = api;
})(this);
