/* Little bus (trial, 2 Jan 2027, owner asked). Every 30 to 120 seconds a small see-through bus drives around the page
     for about 20 to 30 seconds along the edges of the tiles and cards, stops at little red flashing stops to pick people
     up, then drives off. It never takes taps (pointer-events none), stops when the tab is hidden, and never runs when the
     phone asks for reduced motion. Switching the site's tabs doesn't restart the countdown.
     ?preview=bus runs it straight away and again a few seconds after each run.
     add &bendy=1 to make every preview run a bendy bus.
     add &ev=1 to make an emergency vehicle come past early in every preview run.
     ?preview=evs shows the three emergency vehicles standing still, lights flashing.
     ?preview=bus&gallery shows the passengers and extras standing still, at phone size and three times bigger.
     add &prop=surf,turkey,school,ramp,runner,cyclist,rain (any of them) to force those extras in a preview.
     ?bus=settings opens a settings panel. Changes there are saved on that phone only; "Copy my settings" gives a line to
     paste back so the defaults below can be changed for everyone.
   Shared by every page of the site (index, route pages, how we count). */
(function () {
  if (window.__zbLoaded) return; window.__zbLoaded = true;
  var st = document.createElement("style"); st.textContent = `
.zb-layer{position:absolute;left:0;top:0;overflow:hidden;pointer-events:none;z-index:45}
.zb-bus{position:absolute;left:0;top:0;will-change:transform}
@media (hover:hover) and (pointer:fine){.zb-bus{filter:drop-shadow(0 0 1px #fff) drop-shadow(0 2px 3px rgba(15,23,42,.4))}}
.zb-bus svg{display:block;overflow:visible}.zb-art .zb-rw,.zb-art .zb-br,.zb-art .zb-ri{display:none}
.zb-puff{position:absolute;width:5px;height:5px;margin:-2.5px 0 0 -2.5px;border-radius:50%;background:#aab4c4;opacity:.5;animation:zbPuff .7s ease-out forwards}
@keyframes zbPuff{to{transform:translate(var(--dx),var(--dy)) scale(2.4);opacity:0}}
.zb-stop{position:absolute;width:0;height:0;transition:opacity .35s}
.zb-stop b{position:absolute;left:calc(-3px * var(--zs,1));top:calc(-3px * var(--zs,1));width:calc(6px * var(--zs,1));height:calc(6px * var(--zs,1));border-radius:50%;background:#dc2626;box-shadow:0 0 0 0 rgba(220,38,38,.6);animation:zbFlash .9s ease-out infinite}
@keyframes zbFlash{0%{box-shadow:0 0 0 0 rgba(220,38,38,.65);opacity:1}60%{box-shadow:0 0 0 7px rgba(220,38,38,0);opacity:.55}100%{box-shadow:0 0 0 0 rgba(220,38,38,0);opacity:1}}
.zb-man{position:absolute;width:6px;height:6px;margin:-3px 0 0 -3px;scale:var(--zs,1);transition:transform .32s ease-in,opacity .32s ease-in}
.zb-man::before{content:"";position:absolute;left:0;top:1px;width:6px;height:4px;border-radius:50%;background:var(--c);box-shadow:0 0 0 .6px #fff}
.zb-p::before,.zb-p::after{display:none}
.zb-man::after{content:"";position:absolute;left:1.5px;top:1.5px;width:3px;height:3px;border-radius:50%;background:#5b3a29;box-shadow:0 0 0 .4px #fff}
@media (prefers-color-scheme:dark){.zb-puff{background:#64748b}}
@media (prefers-reduced-motion:reduce){.zb-layer:not(.zb-rmok){display:none}}
.zb-board{position:absolute;left:6px;top:-9px;width:6px;height:21px;border-radius:50% 50% 45% 45%;background:linear-gradient(90deg,#fde047 0 40%,#ef4444 40% 60%,#fde047 60%);box-shadow:0 0 0 .8px #fff,0 0 0 1.4px #92400e;transform:rotate(28deg)}
.zb-chair::before,.zb-chair::after{display:none}.zb-chair svg{position:absolute;left:-3px;top:-3px;overflow:visible}
.zb-kneel svg{transform:scale(.97);transition:transform .4s}.zb-bus svg{transition:transform .4s}
.zb-ramp{position:absolute;height:calc(12px * var(--zs,1));margin-top:calc(-6px * var(--zs,1));background:repeating-linear-gradient(90deg,#64748b 0 3px,#94a3b8 3px 6px);border-top:2px solid #facc15;border-bottom:2px solid #facc15;box-shadow:0 0 0 1px #fff;transform-origin:0 50%;transition:width .45s ease-out;width:0}
.zb-walk{position:absolute;width:6px;height:6px;margin:-3px 0 0 -3px;scale:var(--zs,1)}
.zb-walk i{position:absolute;inset:0;border-radius:50%;background:var(--c);box-shadow:0 0 0 .6px #fff}
.zb-kid i{display:none}.zb-kid svg,.zb-lady svg{position:absolute;overflow:visible}
.zb-lady i{display:none}
.zb-turkey{position:absolute;width:0;height:0;animation:zbBob .35s ease-in-out infinite alternate}.zb-turkey svg{position:absolute;overflow:visible}
@keyframes zbBob{from{translate:0 -.6px}to{translate:0 .6px}}
.zb-zebra{position:absolute;width:0;height:0}
.zb-zebra i{position:absolute;background:rgba(255,255,255,.95);box-shadow:0 0 0 .5px #cbd5e1}
.zb-cyc{position:absolute;width:0;height:0}
.zb-rain{position:fixed;left:0;top:0;right:0;bottom:0;pointer-events:none;overflow:hidden;z-index:44;background:rgba(71,85,105,.08)}
.zb-rain i{position:absolute;top:-16px;width:2px;height:15px;border-radius:1px;background:linear-gradient(rgba(59,110,190,0),rgba(59,110,190,.75));transform:rotate(12deg);animation:zbRain linear infinite}
@keyframes zbRain{from{translate:0 -20px}to{translate:-24px 105vh}}
.zb-note{position:fixed;left:8px;right:8px;top:8px;z-index:61;max-width:460px;margin:0 auto;background:#fff7ed;color:#7c2d12;border:1px solid #fdba74;border-radius:12px;padding:9px 12px;font-size:13px}
.zb-set{position:fixed;left:8px;right:8px;bottom:8px;z-index:60;max-width:460px;margin:0 auto;background:var(--surface-1,#fff);color:var(--text-primary,#191919);border:1px solid var(--border,#e2e2e2);border-radius:14px;box-shadow:0 8px 30px rgba(0,0,0,.22);padding:10px 12px;font-size:13.5px;max-height:48vh;overflow:auto}
.zb-set h3{margin:0 0 6px;font-size:16px}.zb-set p{margin:0 0 8px;color:var(--text-secondary,#666);font-size:12.5px}
.zb-set label{display:block;margin:5px 0 0}.zb-set label span{float:right;font-weight:650}
.zb-set input[type=range]{width:100%;margin:2px 0 0}
.zb-set .zb-row{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.zb-set button{flex:1 1 auto;padding:9px 10px;border-radius:10px;border:1px solid var(--border,#ccc);background:transparent;color:inherit;font:inherit;font-weight:600}
.zb-set button.zb-go{background:#2f63e0;border-color:#2f63e0;color:#fff}
`;
  document.head.appendChild(st);
})();

(function () {
  // ===== Little bus settings (the defaults for everyone) =====
  var DEFAULTS = {
    on: 1,          // 1 = on, 0 = off
    speed: 100,     // % of normal speed
    size: 75,       // bus length in px on a phone, 75 is about 2 cm (a bit bigger on a computer)
    opacity: 90,    // % solid; lower lets more text show through
    run: 25,        // about how many seconds each drive lasts
    first: 30,      // first drive starts within this many seconds of opening the page
    gapMin: 20,     // shortest wait between drives, seconds
    gapMax: 40,     // longest wait between drives, seconds
    dayShare: 25,   // owner asked (3 Jan): only on for about this % of each day, in random blocks
    blockMin: 15, blockMax: 60,   // each on-block lasts this many minutes
    dayFrom: 6, dayTo: 22,        // owner asked (3 Jan): waking hours only, 6am to 10pm Sydney time
    stops: 4,       // bus stops per drive (give or take one)
    people: 3,      // most people waiting at a stop
    zip: 75,        // how zippy: 0 = smooth and steady, 100 = lots of speed changes
    bendy: 50,      // % of drives that are a bendy (articulated) bus
    bendyRunMin: 30, bendyRunMax: 45,   // a bendy drive lasts this many seconds
    bendyPeople: 6, // most people waiting at a stop on a bendy drive
    propChance: 100, propMin: 1, propMax: 4,   // % of drives with extras, and the fewest and most on one drive (picked at random in between)
    prSurf: 1, prTurkey: 1, prSchool: 1, prRamp: 1, prRunner: 1, prCyclist: 1, prRain: 1,   // the extras: 1 = on, 0 = off
    evMin: 1, evMax: 2,   // a police car, ambulance or fire truck turns up on one drive in every evMin to evMax (evMax 0 = never)
    rmOk: 0         // 1 = still show on a phone set to reduce motion (only ever set from the settings panel, on that phone)
  };
  // ===========================================================
  var KEY = "bwBusCfg2", CFG = {}, saved = {};   // new key from v1.79 so sliders saved on older versions (tiny bus) no longer apply
  try { saved = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) {}
  if (!saved.xv) { ["propChance", "propMin", "propMax", "prSurf", "prTurkey", "prSchool", "prRamp", "prRunner", "prCyclist", "prRain"].forEach(function (n) { delete saved[n]; }); }   // extras sliders saved before v1.101 no longer apply
  for (var k0 in DEFAULTS) CFG[k0] = typeof saved[k0] === "number" ? saved[k0] : DEFAULTS[k0];

  var Q = /[?&]preview=bus\b/.test(location.search), SET = /[?&]bus=settings\b/.test(location.search);
  var RM = window.matchMedia ? matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };
  var NS = "http://www.w3.org/2000/svg", run = null, timer = 0, due = false, force = false, evLeft = null, soonNext = false, nextAt = 0;

  // 18 seats in two rows, seen through the roof; a seat shows a passenger's head once filled
  // Seen from above. People show as heads in the window band along each side.
  var SEATS = "";
  for (var sc = 0; sc < 9; sc++) SEATS += '<circle class="zb-seat" cx="' + (13 + sc * 7) + '" cy="6.7" r="1.3" fill="#3a4d75"/><circle class="zb-seat" cx="' + (13 + sc * 7) + '" cy="27.3" r="1.3" fill="#3a4d75"/>';
  function PILLARS(x0, x1) { var d = ""; for (var px = x0; px <= x1; px += 7) d += "M" + px + " 4.4V9M" + px + " 25V29.6"; return '<path d="' + d + '" stroke="#4a6aa3" stroke-width=".7"/>'; }
  function ROOFGRAD(id) { return '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#bcc6d4"/><stop offset=".3" stop-color="#eef1f6"/><stop offset=".5" stop-color="#fff"/><stop offset=".7" stop-color="#eef1f6"/><stop offset="1" stop-color="#bcc6d4"/></linearGradient></defs>'; }
  // soft glows for the lights (defined once in the front half's svg, used by both halves)
  var GLOWS = '<defs>' +
    '<radialGradient id="zbGY"><stop offset="0" stop-color="#fff6c2"/><stop offset=".3" stop-color="#ffbf00" stop-opacity=".95"/><stop offset="1" stop-color="#ff9d00" stop-opacity="0"/></radialGradient>' +
    '<radialGradient id="zbGR"><stop offset="0" stop-color="#ffd0d0"/><stop offset=".3" stop-color="#ff1f1f" stop-opacity=".95"/><stop offset="1" stop-color="#ff0000" stop-opacity="0"/></radialGradient>' +
    '<radialGradient id="zbGB"><stop offset="0" stop-color="#dbe8ff"/><stop offset=".3" stop-color="#2f6bff" stop-opacity=".95"/><stop offset="1" stop-color="#1e4fd6" stop-opacity="0"/></radialGradient>' +
    '<radialGradient id="zbGW"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#fffbe0" stop-opacity=".95"/><stop offset="1" stop-color="#fff6c8" stop-opacity="0"/></radialGradient>' +
    '<linearGradient id="zbBeam" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fffbe0" stop-opacity=".75"/><stop offset="1" stop-color="#fffbe0" stop-opacity="0"/></linearGradient></defs>';
  var LAMP = function (cls, cx, cy, big) { var c = cls ? ' class="' + cls + '"' : ''; return '<circle' + c + ' cx="' + cx + '" cy="' + cy + '" r="' + (big ? 9 : 6) + '" fill="url(#zbGY)"/><circle' + c + ' cx="' + cx + '" cy="' + cy + '" r="' + (big ? 2.6 : 1.8) + '" fill="#ffd54d"/><circle' + c + ' cx="' + cx + '" cy="' + cy + '" r="' + (big ? 1.2 : .8) + '" fill="#fffbe6"/>'; };
  var BRAKE = function (x) { return '<g class="zb-br" opacity=".35"><circle cx="' + (x + 1.3) + '" cy="6" r="8.5" fill="url(#zbGR)"/><circle cx="' + (x + 1.3) + '" cy="28" r="8.5" fill="url(#zbGR)"/><rect x="' + x + '" y="3.4" width="2.8" height="5.2" rx="1" fill="#ff3030"/><rect x="' + x + '" y="25.4" width="2.8" height="5.2" rx="1" fill="#ff3030"/></g>'; };
  var HEAD = '<g class="zb-hl"><path d="M86 3L114 -7L114 15L86 8.2Z" fill="url(#zbBeam)"/><path d="M86 25.8L114 19L114 41L86 31Z" fill="url(#zbBeam)"/>' +
    '<circle cx="85.4" cy="5.4" r="7" fill="url(#zbGW)"/><circle cx="85.4" cy="28.6" r="7" fill="url(#zbGW)"/><circle cx="85.4" cy="5.4" r="1.9" fill="#fff"/><circle cx="85.4" cy="28.6" r="1.9" fill="#fff"/></g>';
  var BUS = '<svg viewBox="-34 -2 124 40" xmlns="' + NS + '" aria-hidden="true" focusable="false">' + ROOFGRAD("zbRfF") + GLOWS +
    '<g class="zb-lines" stroke="#9aa6b8" stroke-width="1.6" stroke-linecap="round" opacity="0">' +
      '<line x1="-4" y1="8" x2="-22" y2="8"/><line x1="-2" y1="17" x2="-30" y2="17"/><line x1="-4" y1="26" x2="-20" y2="26"/></g>' +
    '<g class="zb-body">' +
      '<path d="M5.5 4.5H81.5Q89 4.5 89.4 11.5V27Q89 34.5 81.5 34.5H5.5Q3.5 34.5 3.5 32.5V6.5Q3.5 4.5 5.5 4.5Z" fill="#0f172a" opacity=".18"/>' +
      '<rect x="14" y="1" width="8" height="2.6" rx="1" fill="#111827"/><rect x="68" y="1" width="8" height="2.6" rx="1" fill="#111827"/>' +
      '<rect x="14" y="30.4" width="8" height="2.6" rx="1" fill="#111827"/><rect x="68" y="30.4" width="8" height="2.6" rx="1" fill="#111827"/>' +
      '<path d="M81 2.6L83.5 -1.2H85.5V.4Z M81 31.4L83.5 35.2H85.5V33.6Z" fill="#1f2937"/>' +
      '<path d="M4 2H80Q87 2 87.4 9V25Q87 32 80 32H4Q2 32 2 30V4Q2 2 4 2Z" fill="#2457c5" stroke="#173a86" stroke-width=".8"/>' +
      '<rect x="58.5" y="2.1" width="9.5" height="2.2" fill="#7f9ad6"/><path d="M63.2 2.1V4.3" stroke="#2457c5" stroke-width=".5"/>' +
      '<rect x="24.5" y="2.1" width="8.5" height="2.2" fill="#7f9ad6"/><path d="M28.7 2.1V4.3" stroke="#2457c5" stroke-width=".5"/>' +
      '<rect x="5.5" y="4.4" width="70" height="4.6" rx="1.4" fill="#1b2a4a"/><rect x="5.5" y="25" width="70" height="4.6" rx="1.4" fill="#1b2a4a"/>' +
      PILLARS(9.5, 72.5) + SEATS +
      '<rect x="4.5" y="9" width="72.5" height="16" rx="2" fill="url(#zbRfF)"/>' +
      '<path d="M20 9.4V24.6M36 9.4V24.6M68 9.4V24.6" stroke="#d3d9e3" stroke-width=".6"/>' +
      '<rect x="42" y="11" width="22" height="12" rx="3" fill="#dde2ea" stroke="#a9b3c2" stroke-width=".6"/>' +
      '<circle cx="48" cy="17" r="3.4" fill="#c2cad6" stroke="#95a1b3" stroke-width=".5"/><circle cx="58" cy="17" r="3.4" fill="#c2cad6" stroke="#95a1b3" stroke-width=".5"/>' +
      '<path d="M45.4 17H50.6M48 14.4V19.6M55.4 17H60.6M58 14.4V19.6" stroke="#95a1b3" stroke-width=".5"/>' +
      '<rect x="24" y="13.5" width="7" height="7" rx="1" fill="#e7ebf1" stroke="#b1bbc9" stroke-width=".5"/><rect x="69.5" y="13.8" width="5" height="6.4" rx="1" fill="#e7ebf1" stroke="#b1bbc9" stroke-width=".5"/>' +
      '<g class="zb-rw"><path d="M6.5 11.8H13M6.5 13.8H13M6.5 15.8H13M6.5 17.8H13M6.5 19.8H13M6.5 21.8H13" stroke="#a3adbd" stroke-width=".7"/><path d="M2.5 9.5Q3.3 17 2.5 24.5L4.3 24.5Q5 17 4.3 9.5Z" fill="#15244d"/></g>' +
      '<path d="M77 5H80.5Q86 5.5 86.3 11V23Q86 28.5 80.5 29H77Q79 17 77 5Z" fill="#15244d"/>' +
      '<path d="M79.5 7.5L82.5 8.2L81.6 14L79 14Z" fill="#fff" opacity=".28"/><path d="M78.5 17H85.5" stroke="#0b1430" stroke-width=".5"/>' +
      '<g class="zb-surf" style="display:none" transform="rotate(-7 40 -1)"><rect x="24" y="-6" width="32" height="8" rx="4" fill="#fde047" stroke="#92400e" stroke-width=".8"/><rect x="24" y="-3" width="32" height="2" fill="#ef4444"/><rect x="24" y="-6" width="32" height="8" rx="4" fill="none" stroke="#fff" stroke-width=".5"/></g>' +
      '<g class="zb-wipers" style="display:none" stroke="#f1f5f9" stroke-width="1.6" stroke-linecap="round"><line x1="78.6" y1="10" x2="85" y2="10"><animateTransform attributeName="transform" type="rotate" values="-35 78.6 10;35 78.6 10;-35 78.6 10" dur="1.3s" repeatCount="indefinite"/></line><line x1="78.6" y1="22" x2="85" y2="22"><animateTransform attributeName="transform" type="rotate" values="-35 78.6 22;35 78.6 22;-35 78.6 22" dur="1.3s" repeatCount="indefinite"/></line></g>' +
      HEAD + BRAKE(1.2) +
      '<g class="zb-il" opacity="0">' + LAMP("", 86.2, 3.6, 1) + LAMP("", 44, 1.4, 0) + LAMP("zb-ri", 2.8, 3.2, 1) + '</g>' +
      '<g class="zb-ir" opacity="0">' + LAMP("", 86.2, 30.4, 1) + LAMP("", 44, 32.6, 0) + LAMP("zb-ri", 2.8, 30.8, 1) + '</g>' +
    '</g>' +
    '</svg>';

  // Back half of a bendy bus, seen from above, facing right: body x 0 to 44, then the bellows to the joint at x 47.
  // The bellows (zb-bel) and its folds are redrawn every frame so they stretch on the outside of a bend and squash on the inside.
  var TSEATS = "";
  for (var tc = 0; tc < 5; tc++) TSEATS += '<circle class="zb-seat" cx="' + (8 + tc * 7) + '" cy="6.7" r="1.3" fill="#3a4d75"/><circle class="zb-seat" cx="' + (8 + tc * 7) + '" cy="27.3" r="1.3" fill="#3a4d75"/>';
  var TRAILER = '<svg viewBox="-2 -2 58 40" xmlns="' + NS + '" aria-hidden="true" focusable="false" style="overflow:visible">' + ROOFGRAD("zbRfT") +
    '<path class="zb-bsh" d="" fill="#0f172a" opacity=".18"/>' +
    '<path class="zb-bel" d="" fill="#3b4555" stroke="#1f2937" stroke-width=".6"/><path class="zb-fold" d="" stroke="#8592a6" stroke-width=".7" fill="none"/>' +
    '<circle class="zb-tt" cx="47" cy="17" r="4.2" fill="none" stroke="#c9d1dc" stroke-width=".8" opacity=".8"/>' +
    '<path d="M3.5 4.5H45.5V34.5H3.5Q1.5 34.5 1.5 32.5V6.5Q1.5 4.5 3.5 4.5Z" fill="#0f172a" opacity=".18"/>' +
    '<rect x="11" y="1" width="8" height="2.6" rx="1" fill="#111827"/><rect x="11" y="30.4" width="8" height="2.6" rx="1" fill="#111827"/>' +
    '<path d="M3 2H44V32H3Q1 32 1 30V4Q1 2 3 2Z" fill="#2457c5" stroke="#173a86" stroke-width=".8"/>' +
    '<rect x="20.5" y="2.1" width="8.5" height="2.2" fill="#7f9ad6"/><path d="M24.7 2.1V4.3" stroke="#2457c5" stroke-width=".5"/>' +
    '<rect x="3.5" y="4.4" width="39" height="4.6" rx="1.4" fill="#1b2a4a"/><rect x="3.5" y="25" width="39" height="4.6" rx="1.4" fill="#1b2a4a"/>' +
    PILLARS(4.5, 39.5) + TSEATS +
    '<rect x="3" y="9" width="40" height="16" rx="2" fill="url(#zbRfT)"/>' +
    '<rect x="18" y="11.5" width="15" height="11" rx="2.6" fill="#dde2ea" stroke="#a9b3c2" stroke-width=".6"/><circle cx="25.5" cy="17" r="3.2" fill="#c2cad6" stroke="#95a1b3" stroke-width=".5"/><path d="M23 17H28M25.5 14.5V19.5" stroke="#95a1b3" stroke-width=".5"/>' +
    '<rect x="36" y="13.8" width="5" height="6.4" rx="1" fill="#e7ebf1" stroke="#b1bbc9" stroke-width=".5"/>' +
    '<path d="M5.5 11.8H12M5.5 13.8H12M5.5 15.8H12M5.5 17.8H12M5.5 19.8H12M5.5 21.8H12" stroke="#a3adbd" stroke-width=".7"/>' +
    '<path d="M1.5 9.5Q2.3 17 1.5 24.5L3.3 24.5Q4 17 3.3 9.5Z" fill="#15244d"/>' +
    BRAKE(.2) +
    '<g class="zb-il" opacity="0">' + LAMP("", 1.8, 3.2, 1) + LAMP("", 22, 1.4, 0) + '</g>' +
    '<g class="zb-ir" opacity="0">' + LAMP("", 1.8, 30.8, 1) + LAMP("", 22, 32.6, 0) + '</g>' +
    '</svg>';

  // the screen size, read once per resize rather than every frame (reading it every frame makes phones redo the page layout)
  var VW = document.documentElement.clientWidth, VH = innerHeight;
  addEventListener("resize", function () { VW = document.documentElement.clientWidth; VH = innerHeight; }, { passive: true });
  function setA(e, n, val) { var key = "_a_" + n; if (e[key] !== val) { e[key] = val; e.setAttribute(n, val); } }   // only touch the drawing when something actually changes
  function rnd(a, b) { return a + Math.random() * (b - a); }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
  function rm() { return RM.matches && !CFG.rmOk; }
  function offPage() { return document.body && document.body.dataset.tab === "report"; }   // owner asked: every page except the Report tab
  function ok() { return !rm() && !document.hidden && !offPage() && (CFG.on || force); }
  // ---- On-times: the bus only runs in random blocks through the day (Sydney time), the same blocks for everyone that day ----
  function sydNow() {   // [date string, minutes since Sydney midnight]
    try {
      var f = new Intl.DateTimeFormat("en-AU", { timeZone: "Australia/Sydney", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date(Date.now())), o = {};
      f.forEach(function (x) { o[x.type] = x.value; });
      return [o.year + "-" + o.month + "-" + o.day, (+o.hour % 24) * 60 + +o.minute];
    } catch (e) { var d = new Date(Date.now()); return [d.toDateString(), d.getHours() * 60 + d.getMinutes()]; }
  }
  function dayBlocks(ds) {   // random blocks for that date: each blockMin to blockMax minutes, adding up to dayShare% of the day
    var key = ds + CFG.dayShare + "/" + CFG.blockMin + "/" + CFG.blockMax + "/" + CFG.dayFrom + "/" + CFG.dayTo;
    if (dayBlocks.c && dayBlocks.c[0] === key) return dayBlocks.c[1];
    var d0 = Math.max(0, Math.min(23, CFG.dayFrom)) * 60, d1 = Math.max(d0 + 60, Math.min(24, CFG.dayTo) * 60), span = d1 - d0;   // the part of the day it can run in
    var h = 2166136261; for (var i = 0; i < ds.length; i++) { h ^= ds.charCodeAt(i); h = Math.imul(h, 16777619); }
    var sr = function () { h += 0x6D2B79F5; var x = h; x = Math.imul(x ^ x >>> 15, x | 1); x ^= x + Math.imul(x ^ x >>> 7, x | 61); return ((x ^ x >>> 14) >>> 0) / 4294967296; };
    var lo = Math.max(5, Math.min(CFG.blockMin, CFG.blockMax)), hi = Math.max(lo, CFG.blockMin, CFG.blockMax), want = span * Math.max(0, Math.min(100, CFG.dayShare)) / 100, lens = [], sum = 0;
    while (sum < want - 0.5) { var l = Math.round(lo + sr() * (hi - lo)), rest = want - sum; if (l > rest || rest - l < lo) l = Math.max(lo, Math.round(rest - (rest - l < lo && rest > hi ? lo : 0))); if (l > hi) { lens.push(hi); sum += hi; continue; } lens.push(l); sum += l; }
    var free = Math.max(0, span - sum), wts = [], wsum = 0; for (var j = 0; j <= lens.length; j++) { var w = sr() + 0.15; wts.push(w); wsum += w; }
    var out = [], at0 = d0; for (var k2 = 0; k2 < lens.length; k2++) { at0 += free * wts[k2] / wsum; out.push([Math.round(at0), Math.round(at0 + lens[k2])]); at0 += lens[k2]; }
    dayBlocks.c = [key, out]; return out;
  }
  function onTime() {   // is now inside one of today's on-blocks? (previews, the settings Play button and 100% skip this)
    if (Q || force || (CFG.dayShare >= 100 && CFG.dayFrom <= 0 && CFG.dayTo >= 24)) return true;
    var n = sydNow(); return dayBlocks(n[0]).some(function (b) { return n[1] >= b[0] && n[1] < b[1]; });
  }
  window.__busBlocks = function () { var n = sydNow(); return dayBlocks(n[0]).map(function (b) { return ("0" + Math.floor(b[0] / 60)).slice(-2) + ":" + ("0" + b[0] % 60).slice(-2) + "-" + ("0" + Math.floor(b[1] / 60) % 24).slice(-2) + ":" + ("0" + b[1] % 60).slice(-2); }).join(", "); };

  function schedule(first) {
    clearTimeout(timer);
    var lo = Math.min(CFG.gapMin, CFG.gapMax), hi = Math.max(CFG.gapMin, CFG.gapMax);
    var ms = Q ? (first ? 800 : rnd(2500, 4000)) : first ? rnd(2, Math.max(3, CFG.first)) * 1000 : rnd(lo, hi) * 1000;
    if (soonNext && !first) { ms = Q ? 2000 : rnd(4, 7) * 1000; soonNext = false; }   // the last drive got stuck and was cut short: the next one comes soon
    if (!Q) {   // the countdown carries on across the site's pages: pick up where the last page left off
      var nx = 0; try { nx = +localStorage.getItem("bwBusNext") || 0; } catch (e) {}
      var now = Date.now();
      if (first && nx > now && nx - now < (hi + 60) * 1000) ms = nx - now;
      else if (first && nx && nx <= now && now - nx < 10 * 60 * 1000) ms = rnd(1.5, 4) * 1000;   // it was due while changing pages: soon
      try { localStorage.setItem("bwBusNext", String(now + ms)); } catch (e) {}
    }
    nextAt = Date.now() + ms;
    timer = setTimeout(function () { if (rm() || run || !CFG.on || offPage() || !onTime()) schedule(); else if (document.hidden) due = true; else start(); }, ms);
  }

  // ---- The route: around the edges of tiles and cards on screen, in page coordinates so it scrolls with the page ----
  // Any page: if the page hasn't enough boxes on screen to make roads from, it drives a made-up grid of streets over the screen instead
  function route(G, target, from, hd) { return routeOn(G, target, from, hd, false) || routeOn(G, target, from, hd, true); }
  function routeOn(G, target, from, hd, virt) {
    var sx = scrollX, sy = scrollY, W = document.documentElement.clientWidth, H = innerHeight, m = 10, M = 60;
    var V = { l: sx + m, t: sy + m, r: sx + W - m, b: sy + H - m };
    var rects = [], ckey = [sx, sy, W, H, G].join(","), nowC = performance.now();
    if (virt) {   // 2 or 3 blocks across and 3 or 4 down, with streets between them
      var nc = W > 700 ? 3 : 2, nr = H > 700 ? 4 : 3, gx = 34, bw = (W - gx * (nc + 1)) / nc, bh = (H - gx * (nr + 1)) / nr;
      for (var ci = 0; ci < nc; ci++) for (var ri = 0; ri < nr; ri++) { var l0 = sx + gx + ci * (bw + gx), t0 = sy + gx + ri * (bh + gx); rects.push({ l: l0 - G, t: t0 - G, r: l0 + bw + G, b: t0 + bh + G }); }
    }
    else if (route.c && route.c.key === ckey && nowC - route.c.at < 3000) rects = route.c.rects.slice();   // the same screen a moment ago: don't measure the page again (it's slow on phones)
    else {
    var els = document.querySelectorAll(".tile, .card"), vis = 0;
    for (var j0 = 0; j0 < els.length; j0++) { var b0 = els[j0].getBoundingClientRect(); if (b0.width >= 60 && b0.height >= 24 && b0.bottom > 0 && b0.top < H) vis++; }
    if (vis < 3) els = document.querySelectorAll("main > *, .tab-panel > *, [role=tabpanel] > *, .box, table, details, section, article, form, header, nav, .card, .tile");   // other tabs and pages: drive round whatever blocks are on screen
    for (var i = 0; i < els.length; i++) {
      if (els[i].closest && els[i].closest(".zb-layer, .zb-note, .zb-gal, .zb-set")) continue;
      var b = els[i].getBoundingClientRect();
      if (b.width < 60 || b.height < 24 || b.bottom < 0 || b.top > H) continue;
      rects.push({ l: b.left + sx - G, t: b.top + sy - G, r: b.right + sx + G, b: b.bottom + sy + G });
    }
    route.c = { key: ckey, at: nowC, rects: rects.slice() };
    }
    if (!rects.length) return null;
    // Edges that nearly line up become one street, so the gaps between tiles join up into a road map
    function lines(v) {
      v.sort(function (a, b) { return a - b; });
      var out = [], g = [];
      v.forEach(function (x) { if (g.length && x - g[g.length - 1] > 14) { out.push(g); g = []; } g.push(x); });
      out.push(g);
      return out.map(function (g) { return g.reduce(function (s, x) { return s + x; }, 0) / g.length; });
    }
    var xs = lines([].concat.apply([], rects.map(function (R) { return [R.l, R.r]; })));
    var ys = lines([].concat.apply([], rects.map(function (R) { return [R.t, R.b]; })));
    function near(v, L) { var best = L[0]; L.forEach(function (x) { if (Math.abs(x - v) < Math.abs(best - v)) best = x; }); return best; }
    rects = rects.map(function (R) { return { l: near(R.l, xs), r: near(R.r, xs), t: near(R.t, ys), b: near(R.b, ys) }; });
    function K(p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }
    function inV(p) { return p[0] >= V.l && p[0] <= V.r && p[1] >= V.t && p[1] <= V.b; }
    var nodes = {};
    rects.forEach(function (R) { [[R.l, R.t], [R.r, R.t], [R.r, R.b], [R.l, R.b]].forEach(function (p) { if (inV(p)) nodes[K(p)] = p; }); });
    var list = Object.keys(nodes).map(function (k) { return nodes[k]; }), adj = {};
    function link(a, b) { var ka = K(a), kb = K(b); (adj[ka] = adj[ka] || []).indexOf(kb) < 0 && adj[ka].push(kb); (adj[kb] = adj[kb] || []).indexOf(ka) < 0 && adj[kb].push(ka); }
    rects.forEach(function (R) {   // each side of each tile is a street, split wherever another corner sits on it
      [[R.t, R.l, R.r, 0], [R.b, R.l, R.r, 0], [R.l, R.t, R.b, 1], [R.r, R.t, R.b, 1]].forEach(function (s) {
        var on = list.filter(function (p) { return Math.abs(p[1 - s[3]] - s[0]) < 0.5 && p[s[3]] >= s[1] - 0.5 && p[s[3]] <= s[2] + 0.5; });
        on.sort(function (a, b) { return a[s[3]] - b[s[3]]; });
        for (var j = 1; j < on.length; j++) link(on[j - 1], on[j]);
      });
    });
    // join corners that face each other across open space (e.g. a card above a row of tiles)
    function blocked(a, b) {
      var x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
      return rects.some(function (R) { return x1 > R.l + G + 2 && x0 < R.r - G - 2 && y1 > R.t + G + 2 && y0 < R.b - G - 2; });
    }
    list.forEach(function (p) {
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) {
        var best = null, bd = 1e9;
        list.forEach(function (q) {
          if (q === p) return;
          var along = d[0] ? (q[0] - p[0]) * d[0] : (q[1] - p[1]) * d[1], off = d[0] ? Math.abs(q[1] - p[1]) : Math.abs(q[0] - p[0]);
          if (off < 0.5 && along > 0 && along < bd) { bd = along; best = q; }
        });
        if (best && bd < 160 && !blocked(p, best)) link(p, best);
      });
    });
    // drop dead ends so the bus never has to turn back
    var changed = true;
    while (changed) {
      changed = false;
      Object.keys(adj).forEach(function (k) {
        if (adj[k].length < 2) { adj[k].forEach(function (n) { adj[n] = adj[n].filter(function (x) { return x !== k; }); }); delete adj[k]; changed = true; }
      });
    }
    var keys = Object.keys(adj);
    if (keys.length < 4) return null;
    // a corner that is the last one on its line can come in from, or leave to, that side of the screen
    function exits(k) {
      var p = nodes[k], out = [];
      var row = keys.filter(function (q) { return Math.abs(nodes[q][1] - p[1]) < 0.5; }).map(function (q) { return nodes[q][0]; });
      var col = keys.filter(function (q) { return Math.abs(nodes[q][0] - p[0]) < 0.5; }).map(function (q) { return nodes[q][1]; });
      if (p[0] <= Math.min.apply(null, row)) out.push([sx - M, p[1]]);
      if (p[0] >= Math.max.apply(null, row)) out.push([sx + W + M, p[1]]);
      if (p[1] <= Math.min.apply(null, col)) out.push([p[0], sy - M]);
      if (p[1] >= Math.max.apply(null, col)) out.push([p[0], sy + H + M]);
      return out.filter(function (e) { return !blocked(p, e); });
    }
    function md(a, b) { return Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]); }
    var starts = keys.filter(function (k) { return exits(k).length; });
    if (!starts.length && !from) return null;
    // Each drive crosses the screen one way (usually top to bottom or the reverse on a phone), weaving side to side.
    // It never goes back against that direction and never uses a corner twice, so it can't drive in circles.
    var ax = H > W * 1.2 ? 1 : W > H * 1.2 ? 0 : pick([0, 1]), dir = pick([1, -1]);
    if (from) { if (from[1] < V.t + 40) { ax = 1; dir = 1; } else if (from[1] > V.b - 40) { ax = 1; dir = -1; } else if (hd[ax]) dir = hd[ax]; }
    function prog(a, b) { return (b[ax] - a[ax]) * dir; }
    var mid = (ax ? (V.l + V.r) : (V.t + V.b)) / 2;
    function walk(cur0, pts0, len0) {
      var cur = cur0, pts = pts0.slice(), len = len0, seen = {}, latRun = 0, ldir = nodes[cur0][1 - ax] < mid ? 1 : -1, afterProg = true, g = 0;
      seen[cur] = 1;
      while (g++ < 200) {
        var p = nodes[cur], opts = adj[cur].filter(function (n) { return !seen[n] && prog(p, nodes[n]) > -0.5; });
        if (!opts.length) break;
        var w = opts.map(function (n) {
          var q = nodes[n];
          if (prog(p, q) > 0.5) return (0.5 + latRun / 160) * (len > target * 0.8 ? 4 : 1);   // move on: likelier once it has crossed
          var l = Math.sign(q[1 - ax] - p[1 - ax]);
          return l === ldir ? 2.4 : afterProg ? 0.5 : 0.04;                                     // keep crossing the same way
        });
        var sum = w.reduce(function (s, x) { return s + x; }, 0), r = Math.random() * sum, c = 0;
        for (var j = 0; j < opts.length; j++) { r -= w[j]; if (r <= 0) { c = j; break; } }
        var nx = opts[c], q = nodes[nx];
        if (prog(p, q) > 0.5) { afterProg = true; latRun = 0; ldir = q[1 - ax] < mid ? 1 : -1; }
        else { afterProg = false; latRun += Math.abs(q[1 - ax] - p[1 - ax]); ldir = Math.sign(q[1 - ax] - p[1 - ax]); }
        len += md(p, q); pts.push(q); seen[nx] = 1; cur = nx;
      }
      var pc = nodes[cur], ex = exits(cur), fwd = ex.filter(function (e) { return prog(pc, e) > 0; });
      var side = ex.filter(function (e) { return Math.abs(prog(pc, e)) < 0.5; });
      var out = fwd.length ? pick(fwd) : side.length ? pick(side) : null;
      if (!out) return null;
      pts.push(out); len += md(pc, out);
      return { pts: pts, len: len, fwd: fwd.length > 0 };
    }
    var tries = [], s0, pre, len0;
    if (from) {   // carry on from where the bus is now (after a scroll): head for the nearest corner on screen
      var bk = null, bd = 1e9;
      keys.forEach(function (k) { var q = nodes[k], d = md(from, q) + (Math.abs(q[0] - from[0]) < 1 || Math.abs(q[1] - from[1]) < 1 ? 0 : 40) + (prog(from, q) < -1 ? 200 : 0); if (d < bd) { bd = d; bk = k; } });
      var q0 = nodes[bk]; pre = [[from[0] - hd[0] * 20, from[1] - hd[1] * 20], from];
      if (Math.abs(q0[0] - from[0]) > 0.5 && Math.abs(q0[1] - from[1]) > 0.5) pre.push(hd[1] ? [from[0], q0[1]] : [q0[0], from[1]]);
      pre.push(q0);
      for (var t1 = 0; t1 < 25; t1++) { var r1 = walk(bk, pre, md(from, q0)); if (r1) tries.push(r1); }
    } else {      // come in from the starting side
      var entries = [];
      starts.forEach(function (k) { exits(k).forEach(function (e) { if (prog(e, nodes[k]) > 0) entries.push([k, e]); }); });
      if (!entries.length) starts.forEach(function (k) { exits(k).forEach(function (e) { entries.push([k, e]); }); });
      if (!entries.length) return null;
      for (var t2 = 0; t2 < 40; t2++) { var en = pick(entries), r2 = walk(en[0], [en[1], nodes[en[0]]], md(en[1], nodes[en[0]])); if (r2) tries.push(r2); }
    }
    if (!tries.length) return null;
    var fw = tries.filter(function (x) { return x.fwd; }); if (fw.length) tries = fw;
    var goal = Math.min(target, Math.max.apply(null, tries.map(function (x) { return x.len; })));
    var ok = tries.filter(function (x) { return x.len >= goal * 0.7 && x.len <= target * 1.3; });   // any good-length route, picked at random so each drive differs
    var best = pick(ok.length ? ok : tries).pts; best.rects = rects; return best;
  }

  // Turn corner points into straight bits, rounded corners and on-the-spot turns (for a U-turn)
  function build(pts, R) {
    var P = [pts[0]];
    for (var i = 1; i < pts.length; i++) {   // drop repeats and points in the middle of a straight line
      var a = P[P.length - 1], b = pts[i];
      if (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) < 1) continue;
      if (P.length > 1) {
        var z = P[P.length - 2], d1 = [Math.sign(a[0] - z[0]), Math.sign(a[1] - z[1])], d2 = [Math.sign(b[0] - a[0]), Math.sign(b[1] - a[1])];
        if (d1[0] === d2[0] && d1[1] === d2[1]) { P[P.length - 1] = b; continue; }
      }
      P.push(b);
    }
    var segs = [], s = 0, th = 0, flip = 1;
    function dirOf(a, b) { return [Math.sign(b[0] - a[0]), Math.sign(b[1] - a[1])]; }
    function near(t0, t) { while (t - t0 > Math.PI) t -= 2 * Math.PI; while (t - t0 < -Math.PI) t += 2 * Math.PI; return t; }
    var cut = [];   // how much each corner rounds off
    for (i = 1; i < P.length - 1; i++) {
      var u = dirOf(P[i - 1], P[i]), w = dirOf(P[i], P[i + 1]);
      var rev = u[0] === -w[0] && u[1] === -w[1];
      var l1 = Math.abs(P[i][0] - P[i - 1][0]) + Math.abs(P[i][1] - P[i - 1][1]), l2 = Math.abs(P[i + 1][0] - P[i][0]) + Math.abs(P[i + 1][1] - P[i][1]);
      cut[i] = rev ? 0 : Math.min(R, l1 / 2, l2 / 2);
    }
    cut[0] = 0; cut[P.length - 1] = 0;
    th = Math.atan2(P[1][1] - P[0][1], P[1][0] - P[0][0]);
    flip = Math.cos(th) < -0.5 ? -1 : 1;
    for (i = 0; i < P.length - 1; i++) {
      var d = dirOf(P[i], P[i + 1]), L = Math.abs(P[i + 1][0] - P[i][0]) + Math.abs(P[i + 1][1] - P[i][1]);
      th = near(th, Math.atan2(d[1], d[0]));
      if (d[1] === 0) flip = d[0];   // roof stays up on level stretches
      var ll = L - cut[i] - cut[i + 1];
      segs.push({ k: "L", x: P[i][0] + d[0] * cut[i], y: P[i][1] + d[1] * cut[i], d: d, len: Math.max(0, ll), s0: s, th: th, f: flip });
      s += Math.max(0, ll);
      if (i + 1 < P.length - 1) {
        var d2 = dirOf(P[i + 1], P[i + 2]);
        if (d2[0] === -d[0] && d2[1] === -d[1]) {   // U-turn: spin on the spot
          var t2 = th + Math.PI * pick([1, -1]);
          segs.push({ k: "S", x: P[i + 1][0], y: P[i + 1][1], len: 0, s0: s, th: th, th2: t2, f: d2[1] === 0 ? d2[0] : flip, f0: flip });
          th = t2;
        } else {
          var r = cut[i + 1], cw = d[0] * d2[1] - d[1] * d2[0], K = P[i + 1];
          var nf = d2[1] === 0 ? d2[0] : flip;
          segs.push({ k: "A", cx: K[0] - d[0] * r + d2[0] * r, cy: K[1] - d[1] * r + d2[1] * r, r: r, d1: d, d2: d2, len: Math.PI * r / 2, s0: s, th: th, cw: cw, f: nf, f0: flip });
          s += Math.PI * r / 2; th += cw * Math.PI / 2;
        }
      }
    }
    return { segs: segs, total: s };
  }

  function at(path, t) {
    var S = path.segs, g = S[0];
    for (var i = 0; i < S.length; i++) { if (S[i].s0 <= t) g = S[i]; else break; }
    if (g.k === "S") return [g.x, g.y, g.th2, g.f, g];
    var u = t - g.s0;
    if (g.k === "L") return [g.x + g.d[0] * u, g.y + g.d[1] * u, g.th, g.f, g];
    var f = u / g.r;
    return [g.cx - g.d2[0] * g.r * Math.cos(f) + g.d1[0] * g.r * Math.sin(f), g.cy - g.d2[1] * g.r * Math.cos(f) + g.d1[1] * g.r * Math.sin(f), g.th + g.cw * f, g.f, g];   // any mirror flip happens as the turn starts, while the bus still points up or down
  }

  // Police car, ambulance and fire truck, seen from above, facing right, centred on 0,0, in the general look of Sydney's
  // (colours and check patterns only, no badges or words). Lightbars and corner lights flash about twice a second.
  function evSVG(type) {
    var fire = type === "fire", amb = type === "amb", pol = type === "police";
    var L = fire ? 68 : amb ? 54 : 46, W = fire ? 24 : amb ? 22 : 19, x0 = -L / 2, y0 = -W / 2, xf = L / 2;
    var body = fire ? "#d2191f" : amb ? "#fbfbf2" : "#ffffff", edge = fire ? "#8c0f12" : "#9aa5b5";
    var ca = pol ? "#1f3f9e" : amb ? "#d81e1e" : "#ffffff", cb = pol ? "#ffffff" : amb ? "#ffd21f" : "#d2191f";
    function checks(y, x1, x2) {   // two rows of squares along a side, like the check bands on the real thing
      var o = "", sq = 2.6, i = 0;
      for (var x = x1; x < x2 - 0.1; x += sq, i++) o += '<rect x="' + x.toFixed(1) + '" y="' + y + '" width="' + sq + '" height="' + sq + '" fill="' + (i % 2 ? cb : ca) + '"/><rect x="' + x.toFixed(1) + '" y="' + (y + sq) + '" width="' + sq + '" height="' + sq + '" fill="' + (i % 2 ? ca : cb) + '"/>';
      return o;
    }
    var g = '<svg viewBox="-50 -20 100 40" xmlns="' + NS + '" aria-hidden="true" focusable="false" style="overflow:visible">' +
      '<rect x="' + (x0 + 1.5) + '" y="' + (y0 + 2.5) + '" width="' + L + '" height="' + W + '" rx="4" fill="#0f172a" opacity=".2"/>' +
      '<path d="M' + (xf - 1) + ' ' + (y0 + 2) + 'L' + (xf + 24) + ' ' + (y0 - 6) + 'V' + (y0 + 10) + 'Z M' + (xf - 1) + ' ' + (-y0 - 2) + 'L' + (xf + 24) + ' ' + (-y0 + 6) + 'V' + (-y0 - 10) + 'Z" fill="url(#zbBeam)"/>' +
      '<rect x="' + x0 + '" y="' + y0 + '" width="' + L + '" height="' + W + '" rx="' + (fire ? 3 : 5) + '" fill="' + body + '" stroke="' + edge + '" stroke-width=".8"/>';
    if (!fire) g += checks(y0 + .5, x0 + 3, xf - 7) + checks(-y0 - 5.7, x0 + 3, xf - 7);
    if (pol) g += '<rect x="' + (x0 + 11) + '" y="' + (y0 + 6) + '" width="22" height="' + (W - 12) + '" rx="2.5" fill="#f1f4f8" stroke="#cfd6e0" stroke-width=".5"/>' +   // white roof
      '<rect x="' + (x0 + 31) + '" y="' + (y0 + 5.6) + '" width="6" height="' + (W - 11.2) + '" rx="2" fill="#15244d"/><rect x="' + (x0 + 6) + '" y="' + (y0 + 5.6) + '" width="5" height="' + (W - 11.2) + '" rx="1.5" fill="#15244d"/>';
    if (amb) g += '<rect x="' + (x0 + 2) + '" y="' + (y0 + 6.2) + '" width="' + (L - 15) + '" height="' + (W - 12.4) + '" rx="2" fill="#ffe14d" stroke="#e5c22a" stroke-width=".5"/>' +   // yellow roof panel
      '<rect x="' + (xf - 13) + '" y="' + (y0 + 5.6) + '" width="6" height="' + (W - 11.2) + '" rx="2" fill="#15244d"/>';
    if (fire) g += '<path d="M' + (x0 + 1) + ' ' + (y0 + 1.4) + 'H' + (xf - 2) + 'M' + (x0 + 1) + ' ' + (-y0 - 1.4) + 'H' + (xf - 2) + '" stroke="#ffffff" stroke-width="1.5"/>' +
      '<path d="M' + (x0 + 1) + ' ' + (y0 + 3.2) + 'H' + (xf - 2) + 'M' + (x0 + 1) + ' ' + (-y0 - 3.2) + 'H' + (xf - 2) + '" stroke="#ffd21f" stroke-width="1"/>' +
      '<rect x="' + (x0 + 4) + '" y="-4.2" width="' + (L - 22) + '" height="8.4" rx="1" fill="#d7dde5" stroke="#9aa5b5" stroke-width=".5"/>' +
      (function () { var d = ""; for (var lx = x0 + 7; lx < xf - 19; lx += 5) d += "M" + lx + " -4.2V4.2"; return '<path d="' + d + '" stroke="#9aa5b5" stroke-width=".7"/>'; })() +
      '<rect x="' + (xf - 14) + '" y="' + (y0 + 2.5) + '" width="12" height="' + (W - 5) + '" rx="2" fill="#b3141a"/><rect x="' + (xf - 5.5) + '" y="' + (y0 + 3.5) + '" width="4" height="' + (W - 7) + '" rx="1.5" fill="#15244d"/>';
    var bx = pol ? x0 + 22 : amb ? xf - 17 : xf - 10;          // where the lightbar sits
    var c1 = "url(#zbGR)", c2 = fire ? "url(#zbGW)" : "url(#zbGB)", k1 = "#ff5a5a", k2 = fire ? "#ffffff" : "#6aa6ff";
    g += '<rect x="' + (bx - 2.2) + '" y="' + (y0 + 2) + '" width="4.4" height="' + (W - 4) + '" rx="1.6" fill="#1f2937"/>' +
      '<g class="zb-fa">' +
        '<circle cx="' + bx + '" cy="' + (y0 + 4.5) + '" r="9" fill="' + c1 + '"/><rect x="' + (bx - 1.8) + '" y="' + (y0 + 2.6) + '" width="3.6" height="' + (W / 2 - 3) + '" rx="1" fill="' + k1 + '"/>' +
        '<circle cx="' + (xf - 1) + '" cy="' + (-y0 - 4) + '" r="4.5" fill="' + c1 + '"/><circle cx="' + (x0 + 1) + '" cy="' + (y0 + 4) + '" r="4.5" fill="' + c1 + '"/>' +
      '</g>' +
      '<g class="zb-fb">' +
        '<circle cx="' + bx + '" cy="' + (-y0 - 4.5) + '" r="9" fill="' + c2 + '"/><rect x="' + (bx - 1.8) + '" y="' + 0.4 + '" width="3.6" height="' + (W / 2 - 3) + '" rx="1" fill="' + k2 + '"/>' +
        '<circle cx="' + (xf - 1) + '" cy="' + (y0 + 4) + '" r="4.5" fill="' + c2 + '"/><circle cx="' + (x0 + 1) + '" cy="' + (-y0 - 4) + '" r="4.5" fill="' + c2 + '"/>' +
      '</g>' +
      '<circle cx="' + (xf - 1.5) + '" cy="' + (y0 + 3) + '" r="1.4" fill="#fff"/><circle cx="' + (xf - 1.5) + '" cy="' + (-y0 - 3) + '" r="1.4" fill="#fff"/>' +
      '<rect x="' + (x0 - .4) + '" y="' + (y0 + 2) + '" width="2" height="3.5" rx=".8" fill="#ff3030"/><rect x="' + (x0 - .4) + '" y="' + (-y0 - 5.5) + '" width="2" height="3.5" rx=".8" fill="#ff3030"/>';
    return g + '</svg>';
  }

  function puff(layer, x, y, th) {
    var p = document.createElement("i"); p.className = "zb-puff";
    p.style.left = x + "px"; p.style.top = y + "px";
    p.style.setProperty("--dx", (-Math.cos(th) * rnd(6, 14) + rnd(-4, 4)) + "px");
    p.style.setProperty("--dy", (-Math.sin(th) * rnd(6, 14) + rnd(-4, 4)) + "px");
    p.addEventListener("animationend", function () { this.remove(); });
    layer.appendChild(p);
  }

  function start() {
    try { if (!Q) localStorage.setItem("bwBusNext", String(Date.now() + (CFG.run + rnd(Math.min(CFG.gapMin, CFG.gapMax), Math.max(CFG.gapMin, CFG.gapMax))) * 1000)); } catch (e) {}   // if the page changes mid-drive, the next one comes on schedule
    if (run) run.stop();
    var W = document.documentElement.clientWidth, phone = W < 520;
    var body = Math.max(20, CFG.size) * (phone ? 1 : 1.15), k = body / 85, L = 124 * k, BH = 40 * k, zs = Math.max(1, body / 40);
    var G = 5;                                               // drives down the middle of the gap between tiles
    var spd = Math.max(0.2, CFG.speed / 100), vMax = (phone ? 460 : 560) * spd, zip = CFG.zip / 100, vc = 90 * Math.sqrt(spd);
    var bendy = /[?&]bendy=1\b/.test(location.search) ? true : Math.random() * 100 < CFG.bendy;            // some drives are a bendy bus: longer drive, more stops, bigger groups
    // extras for this drive: a random 1 to 4 little scenes (settings can change the range)
    var PN = ["surf", "turkey", "school", "ramp", "runner", "cyclist", "rain"], PK = { surf: "prSurf", turkey: "prTurkey", school: "prSchool", ramp: "prRamp", runner: "prRunner", cyclist: "prCyclist", rain: "prRain" };
    var props = {}, fp = /[?&]prop=([a-z,]+)/.exec(location.search);
    if (fp) fp[1].split(",").forEach(function (n) { if (PK[n]) props[n] = 1; });
    else if (Math.random() * 100 < CFG.propChance) {
      var on = PN.filter(function (n) { return CFG[PK[n]]; }).sort(function () { return Math.random() - 0.5; });
      var pLo = Math.min(CFG.propMin, CFG.propMax), pHi = Math.max(CFG.propMin, CFG.propMax);
      on.slice(0, pLo + Math.floor(Math.random() * (pHi - pLo + 1))).forEach(function (n) { props[n] = 1; });
    }
    var roadX = (props.turkey ? 1 : 0) + (props.school ? 1 : 0) + (props.cyclist ? 1 : 0);
    var T = (bendy ? rnd(CFG.bendyRunMin, Math.max(CFG.bendyRunMin, CFG.bendyRunMax)) : CFG.run * rnd(0.8, 1.2)) + roadX * 3;   // a little longer drive when there are road scenes to fit in
    var pts = route(G, T * vMax * 0.45);
    if (!pts) { schedule(); return; }
    var path = build(pts, Math.max(9, body * 0.22));
    var doc = document.documentElement;
    var layer = document.createElement("div"); layer.className = "zb-layer" + (CFG.rmOk ? " zb-rmok" : ""); layer.setAttribute("aria-hidden", "true");
    layer.style.setProperty("--zs", zs.toFixed(2));
    layer.style.width = doc.scrollWidth + "px"; layer.style.height = doc.scrollHeight + "px";
    var el = document.createElement("div"); el.className = "zb-bus";
    el.style.width = L + "px"; el.style.height = BH + "px"; el.style.opacity = Math.max(0.15, Math.min(1, CFG.opacity / 100));
    el.innerHTML = BUS; el.firstChild.setAttribute("width", L); el.firstChild.setAttribute("height", BH);
    el.style.transformOrigin = (78.5 * k) + "px " + (17 * k) + "px";
    var tr = null, tOff = 70.5 * k;   // distance along the road from the front half's middle to the back half's
    if (bendy) {
      el.classList.add("zb-art");
      tr = document.createElement("div"); tr.className = "zb-bus"; tr.style.width = 58 * k + "px"; tr.style.height = BH + "px"; tr.style.opacity = el.style.opacity;
      tr.innerHTML = TRAILER; tr.firstChild.setAttribute("width", 58 * k); tr.firstChild.setAttribute("height", BH);
      tr.style.transformOrigin = (49 * k) + "px " + (17 * k) + "px";   // turns about the joint (svg x 47)
      var bel = tr.querySelector(".zb-bel"), fold = tr.querySelector(".zb-fold"), bsh = tr.querySelector(".zb-bsh"), axle = null;
      layer.appendChild(tr);
    }
    layer.appendChild(el); document.body.appendChild(layer);
    var seats = Array.prototype.slice.call(el.querySelectorAll(".zb-seat")).concat(tr ? Array.prototype.slice.call(tr.querySelectorAll(".zb-seat")) : []), full = [];
    // people waiting and getting off: a random mix of commuters, seen from above, big enough to tell apart (about 15 px on a phone)
    var SKIN = ["#ffdbac", "#f1c27d", "#e0ac69", "#c68642", "#a0662f", "#8d5524", "#5c3a1e"], HAIR = ["#1c1917", "#1c1917", "#3b2314", "#6b4423", "#d6b370", "#a0522d"];
    var SHIRT = ["#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c", "#0891b2", "#db2777", "#475569", "#ca8a04", "#f8fafc"];
    function personHTML(type) {
      var sk = pick(SKIN), hr = pick(HAIR), sh = pick(SHIRT), o = "", wd = 16.5;
      var head = '<circle cx="0" cy="-.4" r="2.3" fill="' + sk + '" stroke="#fff" stroke-width=".5"/>', body = '<ellipse cx="0" cy=".7" rx="4.3" ry="2.6" fill="' + sh + '" stroke="#fff" stroke-width=".6"/>';
      var shortHair = '<path d="M-2.3 -.6A2.3 2.3 0 0 1 2.3 -.6Q0 -1.3 -2.3 -.6Z" fill="' + hr + '"/>';
      if (type === "woman") o = '<ellipse cx="0" cy="-2" rx="2.7" ry="2.9" fill="' + hr + '"/>' + body + head + '<path d="M-2.3 -.5A2.3 2.3 0 0 1 2.3 -.5Q0 -1.6 -2.3 -.5Z" fill="' + hr + '"/>';
      else if (type === "man") o = body + head + shortHair;
      else if (type === "young") o = body + head + shortHair + '<path d="M-2.6 -.2A2.6 2.6 0 0 1 2.6 -.2" stroke="#111827" stroke-width=".7" fill="none"/><circle cx="-2.5" cy="-.1" r=".75" fill="#111827"/><circle cx="2.5" cy="-.1" r=".75" fill="#111827"/>';   // headphones
      else if (type === "older") { var g = pick(["#e5e7eb", "#d1d5db", "#f8fafc"]);
        o = '<ellipse cx="0" cy=".7" rx="4.3" ry="2.6" fill="' + pick(["#78716c", "#57534e", "#7c2d12", "#365314", "#1e3a8a"]) + '" stroke="#fff" stroke-width=".6"/>' + head + '<path d="M-2.3 -.5A2.3 2.3 0 0 1 2.3 -.5Q0 -1.2 -2.3 -.5Z" fill="' + g + '" stroke="#9ca3af" stroke-width=".25"/>' +
          '<path d="M4.6 -1.6L5.4 4.6" stroke="#7c4a1e" stroke-width=".9" stroke-linecap="round"/><path d="M4.6 -1.6Q3.8 -2.4 3.4 -1.4" stroke="#7c4a1e" stroke-width=".9" fill="none" stroke-linecap="round"/>'; }   // grey hair and a walking stick
      else if (type === "kid") { var ht = pick(["#1e3a8a", "#7f1d1d", "#166534", "#0c4a6e"]); wd = 13.5;
        o = '<rect x="-2.6" y="-4.6" width="5.2" height="3.8" rx="1" fill="' + pick(["#f97316", "#ec4899", "#22c55e", "#eab308", "#a855f7"]) + '" stroke="#fff" stroke-width=".5"/>' + body + head + '<circle cx="0" cy="-.4" r="3.1" fill="' + ht + '" stroke="#fff" stroke-width=".55"/><circle cx="0" cy="-.4" r="1.8" fill="' + ht + '" stroke="rgba(255,255,255,.6)" stroke-width=".4"/>'; }   // school hat and backpack
      else if (type === "dog") { wd = 22.5;
        o = '<g transform="translate(-2 0)">' + body + head + (Math.random() < 0.5 ? shortHair : '<path d="M-2.3 -.5A2.3 2.3 0 0 1 2.3 -.5Q0 -1.6 -2.3 -.5Z" fill="' + hr + '"/>') + '</g>' +
          '<g transform="translate(4.6 1.6)"><ellipse cx="0" cy="-.6" rx="1.7" ry="3.2" fill="' + pick(["#e0b062", "#111827", "#d6a35c"]) + '" stroke="#fff" stroke-width=".5"/><circle cx="0" cy="3" r="1.45" fill="' + pick(["#e0b062", "#d6a35c"]) + '" stroke="#fff" stroke-width=".4"/><path d="M-1.7 .2H1.7" stroke="#facc15" stroke-width=".9"/></g>' +
          '<path d="M1.9 .8L4.6 1.8" stroke="#facc15" stroke-width=".7"/>'; }   // a guide dog in its yellow harness
      return '<svg width="' + wd + '" height="' + wd + '" viewBox="' + (type === "dog" ? "-7.5 -7.5 15 15" : "-6 -6 12 12") + '" style="position:absolute;left:' + (3 - wd / 2) + 'px;top:' + (3 - wd / 2) + 'px;overflow:visible">' + o + '</svg>';
    }
    function chairHTML() { return '<svg width="18" height="18" viewBox="-6 -6 12 12" style="left:-6px;top:-6px"><rect x="-5.6" y="-5.2" width="2.4" height="10.4" rx="1.1" fill="#111827" stroke="#fff" stroke-width=".6"/><rect x="3.2" y="-5.2" width="2.4" height="10.4" rx="1.1" fill="#111827" stroke="#fff" stroke-width=".6"/><rect x="-3.4" y="-3.6" width="6.8" height="7.6" rx="1.2" fill="#2563eb" stroke="#fff" stroke-width=".6"/><circle cx="0" cy="-.6" r="2.3" fill="' + pick(SKIN) + '" stroke="#fff" stroke-width=".6"/></svg>'; }
    var PRAM = '<svg width="18" height="18" viewBox="-6 -6 12 12" style="left:-6px;top:-6px"><rect x="-4" y="-4.8" width="8" height="9.6" rx="3.4" fill="#db2777" stroke="#fff" stroke-width=".7"/><path d="M-4 -1.4A4 4 0 0 1 4 -1.4" fill="#9d174d"/><circle cx="-4.2" cy="4.4" r="1.3" fill="#111827"/><circle cx="4.2" cy="4.4" r="1.3" fill="#111827"/><circle cx="-4.2" cy="-4.2" r="1.1" fill="#111827"/><circle cx="4.2" cy="-4.2" r="1.1" fill="#111827"/></svg>';
    function cycHTML() {
      var ck = k * 2.85, jer = pick(["#16a34a", "#e11d48", "#f59e0b", "#0ea5e9"]);   // a bike from above: wheels, frame, rider in a bright jersey and helmet
      return '<svg width="' + 24 * ck + '" height="' + 12 * ck + '" viewBox="-12 -6 24 12" style="position:absolute;left:' + (-12 * ck) + 'px;top:' + (-6 * ck) + 'px;overflow:visible">' +
        '<rect x="-11" y="-1" width="7" height="2" rx="1" fill="#111827" stroke="#fff" stroke-width=".5"/><rect x="4" y="-1" width="7" height="2" rx="1" fill="#111827" stroke="#fff" stroke-width=".5"/>' +
        '<path d="M-6 0H6" stroke="#475569" stroke-width="1.1"/><path d="M5 -3.6V3.6" stroke="#334155" stroke-width="1.1" stroke-linecap="round"/>' +
        '<path d="M-1 -2.6L4.6 -3.2M-1 2.6L4.6 3.2" stroke="#f1c27d" stroke-width="1" stroke-linecap="round"/>' +
        '<ellipse cx="-2" cy="0" rx="3.4" ry="3.6" fill="' + jer + '" stroke="#fff" stroke-width=".7"/>' +
        '<ellipse cx=".6" cy="0" rx="2.4" ry="2.1" fill="#facc15" stroke="#111827" stroke-width=".6"/><path d="M-.9 -.9H2M-.9 .9H2" stroke="#111827" stroke-width=".45"/></svg>';
    }
    function randPerson() { var r = Math.random() * 100; return r < 25 ? "man" : r < 50 ? "woman" : r < 64 ? "older" : r < 78 ? "young" : r < 94 ? "kid" : "dog"; }
    function personEl(type) { var m = document.createElement("i"); m.className = "zb-man zb-p"; m.innerHTML = personHTML(type || randPerson()); return m; }
    var SCOLS = ["#ffd166", "#ff8fa3", "#7cc4ff", "#7ee2a8", "#ffb26b", "#d6b4ff", "#ffe8c2", "#ff6b6b"];   // bright heads so passengers stand out on the dark glass
    var COLS = ["#334155", "#7c3aed", "#0f766e", "#b45309", "#be185d", "#1d4ed8", "#15803d", "#a16207"];
    function seatOn() {   // a passenger sits in a random empty seat
      var empty = []; for (var q = 0; q < seats.length; q++) if (full.indexOf(q) < 0) empty.push(q);
      if (!empty.length) return; var e = pick(empty); full.push(e);
      seats[e].setAttribute("r", "2.9"); seats[e].setAttribute("fill", pick(SCOLS)); seats[e].setAttribute("stroke", "#fff"); seats[e].setAttribute("stroke-width", ".9");
    }
    function seatOff() { if (!full.length) return; var e = full.splice(Math.floor(Math.random() * full.length), 1)[0]; seats[e].setAttribute("r", "1.3"); seats[e].setAttribute("fill", "#3a4d75"); seats[e].removeAttribute("stroke"); }
    for (var f0 = Math.floor(rnd(3, 7)); f0 > 0; f0--) seatOn();   // a few already on board
    var lines = el.querySelector(".zb-lines"), brakes = tr ? tr.querySelectorAll(".zb-br") : el.querySelectorAll(".zb-br"), indL = layerQ(".zb-il"), indR = layerQ(".zb-ir"), leaveT = 0;
    function layerQ(q) { return Array.prototype.slice.call(el.querySelectorAll(q)).concat(tr ? Array.prototype.slice.call(tr.querySelectorAll(q)) : []); }

    // bus stops on straight stretches, spread out along the route and across the screen (made again after a scroll)
    var propUsed = {}, stops = [], wantAll = Math.max(0, Math.round(CFG.stops + (bendy ? rnd(1, 2.4) : 0) + rnd(-1, 1))), finalDone = false;
    function addStops(want) {
    var cand = [], W = document.documentElement.clientWidth;
    var vx0 = scrollX + body, vx1 = scrollX + W - body, vy0 = scrollY + body, vy1 = scrollY + innerHeight - body, scx = scrollX + W / 2, scy = scrollY + innerHeight / 2;
    path.segs.forEach(function (g, i) {
      if (g.k !== "L" || g.len < 100 || i === 0 || i === path.segs.length - 1) return;
      for (var u = 70; u < g.len - 25; u += 40) {   // well clear of the corner behind, where the queue stands
        var su = g.s0 + u + rnd(-8, 8), px = g.x + g.d[0] * (su - g.s0), py = g.y + g.d[1] * (su - g.s0);
        var kx = px + g.d[1] * (BH * 0.5 + 22), ky = py - g.d[0] * (BH * 0.5 + 22);   // where people wait, on the bus's left (kerb) side
        if (px > vx0 && px < vx1 && py > vy0 && py < vy1 && kx > scrollX + 12 && kx < scrollX + W - 12 && ky > scrollY + 12 && ky < scrollY + innerHeight - 12) cand.push({ g: g, s: su });
      }
    });
    cand.sort(function () { return Math.random() - 0.5; });
    var gapS = path.total / (want + 2), picked = [];
    cand.forEach(function (c) {
      if (picked.length >= want) return;
      var x = c.g.x + c.g.d[0] * (c.s - c.g.s0), y = c.g.y + c.g.d[1] * (c.s - c.g.s0);
      if (picked.every(function (q) { return Math.abs(q.s - c.s) > gapS && Math.hypot(q.x - x, q.y - y) > 110; })) picked.push({ g: c.g, s: c.s, x: x, y: y });
    });
    // the last stop of the drive: everyone gets off, then the empty bus drives away
    if (!finalDone) {
      var fc = cand.filter(function (c) { return c.s > path.total * 0.55 && c.s < path.total * 0.88 && picked.every(function (q) { return Math.abs(q.s - c.s) > 120; }); }).sort(function (a, b) { return b.s - a.s; })[0];
      if (fc) { var fxx = fc.g.x + fc.g.d[0] * (fc.s - fc.g.s0), fyy = fc.g.y + fc.g.d[1] * (fc.s - fc.g.s0); picked.push({ g: fc.g, s: fc.s, x: fxx, y: fyy, final: true }); }
      else if (picked.length) { picked.sort(function (a, b) { return a.s - b.s; }); picked[picked.length - 1].final = true; }
    }
    picked.sort(function (a, b) { return a.s - b.s; }).forEach(function (c) {
      var g = c.g, s = c.s;
      var x = g.x + g.d[0] * (s - g.s0), y = g.y + g.d[1] * (s - g.s0);
      // Australia drives on the left, so people always wait and get on on the bus's left side (stops are only placed where that side is on screen)
      var nx = g.d[1], ny = -g.d[0];
      var stop = document.createElement("div"); stop.className = "zb-stop"; stop.style.opacity = "0";
      var sx0 = x + nx * (BH * 0.42 + 4 + 8 * zs) + g.d[0] * body * 0.3, sy0 = y + ny * (BH * 0.42 + 4 + 8 * zs) + g.d[1] * body * 0.3;   // a little further back on the footpath now the people are bigger
      stop.style.left = sx0 + "px"; stop.style.top = sy0 + "px"; stop.innerHTML = "<b></b>";
      var men = [], n = c.final ? 0 : 1 + Math.floor(Math.random() * Math.max(1, bendy ? CFG.bendyPeople : CFG.people)) + (Math.random() < 0.5 ? 1 : 0);
      for (var j = 0; j < n; j++) {
        var m = personEl();
        var off = (9 + Math.floor(j / 2) * 15) * zs, lat2 = (2 + (j % 2) * 13) * zs;   // a short queue two abreast, so it never reaches back to a corner
        m.style.left = (sx0 - g.d[0] * off + nx * lat2) + "px"; m.style.top = (sy0 - g.d[1] * off + ny * lat2) + "px";
        // start scattered around the stop (kerb side); they shuffle into the queue when the bus comes
        var sc = rnd(-10, 10) * zs, so = rnd(2, 12) * zs;
        m.style.transform = "translate(" + (g.d[0] * sc + nx * so).toFixed(1) + "px," + (g.d[1] * sc + ny * so).toFixed(1) + "px)";
        men.push(m); layer.appendChild(m); m.style.opacity = "0";
      }
      layer.appendChild(stop);
      stops.push({ s: s, el: stop, men: men, x: x, y: y, nx: nx, ny: ny, d: g.d, lead: rnd(1, 3), final: !!c.final, shown: false, done: false });
    });
    ["surf", "ramp", "runner"].forEach(function (n) {   // give each stop extra to one stop that still has people waiting
      if (!props[n] || propUsed[n]) return;
      var cands = stops.filter(function (st) { return !st.done && !st.final && st.men.length && !st.surf && !st.ramp && !st.runner; });
      if (!cands.length) return;
      var st = cands[Math.floor(Math.random() * cands.length)]; st[n] = 1; propUsed[n] = 1;
      if (n === "surf") { var bd = document.createElement("b"); bd.className = "zb-board"; st.men[0].appendChild(bd); }
      if (n === "ramp") { var cm = st.men[st.men.length - 1]; cm.classList.add("zb-chair");   // a wheelchair from above: two big wheels, blue seat, the person's head
        cm.innerHTML = Math.random() < 0.6 ? chairHTML() : PRAM; }
    });
    }
    if (props.rain) {   // a light shower, with the wipers going
      var rain = document.createElement("div"); rain.className = "zb-rain";
      for (var rd = 0; rd < 70; rd++) { var dr = document.createElement("i"); dr.style.left = rnd(0, 106) + "%"; dr.style.animationDuration = rnd(0.55, 0.9).toFixed(2) + "s"; dr.style.animationDelay = (-rnd(0, 0.9)).toFixed(2) + "s"; rain.appendChild(dr); }
      layer.appendChild(rain); el.querySelector(".zb-wipers").style.display = "";
    }
    addStops(wantAll);

    var t = 0, v = vMax * 0.6, vt = vMax * 0.8, nextPick = 0.5, aS = 0, time = 0, last = 0, spin = 0, fv = path.segs[0].f;
    var dwell = 0, stopAt = null, spinAt = null, spinT = 0;
    var raf;
    // now and then an emergency vehicle comes up behind: the bus pulls over to the left and stops, it zooms past, then the bus pulls out again
    var evThis = false;
    if (CFG.evMax > 0) { if (evLeft == null || evLeft > CFG.evMax) evLeft = Math.floor(rnd(Math.min(CFG.evMin, CFG.evMax), CFG.evMax + 0.999)); evLeft--; if (evLeft <= 0) { evThis = true; evLeft = null; } }
    var cross = null, cyc = null, ovl = 0, xingAt = (props.turkey || props.school) ? rnd(2.5, 6) : -1, cycAt = props.cyclist ? rnd(2, 6) : -1, quietT = 0;
    if (xingAt > 0 && cycAt > 0) { if (Math.random() < 0.5) cycAt = xingAt + rnd(7, 10); else xingAt = cycAt + rnd(8, 11); }   // one after the other, not bunched
    var evAt = /[?&]ev=1\b/.test(location.search) ? rnd(0.5, 1.5) : evThis ? rnd(0.5, 3) : -1, EV = null, po = 0;
    function evPos(d) {   // a point on the road, carried on straight past either end
      if (d >= 0 && d <= path.total) return at(path, d);
      var e = d < 0 ? 0 : path.total, q = at(path, e), x = d - e; return [q[0] + Math.cos(q[2]) * x, q[1] + Math.sin(q[2]) * x, q[2]];
    }
    function startEV() {
      var type = pick(["police", "amb", "fire"]), e = document.createElement("div");
      e.className = "zb-bus zb-ev"; e.style.width = 100 * k + "px"; e.style.height = 40 * k + "px"; e.style.transformOrigin = 50 * k + "px " + 20 * k + "px";
      e.innerHTML = evSVG(type); e.firstChild.setAttribute("width", 100 * k); e.firstChild.setAttribute("height", 40 * k);
      layer.appendChild(e);
      // first it drives around the screen on its own for about 10 seconds, lights going, so you can watch it
      var dims = { fire: [34, 12], amb: [27, 11], police: [23, 9.5] }[type];
      EV = { el: e, phase: "roam", rp: null, rt: 0, rv: vMax * 0.8, roamEnd: time + rnd(8, 11), born: time, hl: dims[0] * k, hw: dims[1] * k, side: 0, hold: false, fa: e.querySelector(".zb-fa"), fb: e.querySelector(".zb-fb") };
      busPark = parkSpot();
      if (!evLap()) { EV.phase = "wait"; EV.el.style.visibility = "hidden"; }   // no clear way round: it comes straight along the bus's road instead
    }
    function evLap() { busPark = v < 30 && busBody ? busBody.slice() : parkSpot(); for (var tr2 = 0; tr2 < 14; tr2++) { var np = route(G, 2600); if (!np) return false; var pp = build(np, Math.max(Rr * 1.8, 26)); if (lapClear(pp)) { EV.rp = pp; EV.rt = 0; EV.rtMin = 0; EV.rhS = null; return true; } } return false; }   // a road round the screen that stays clear of the bus
    function evTurnAway(fwdOnly) {   // boxed in by the bus: take another street, turning round on the spot if it has to
      var r = at(EV.rp, EV.rt); if (r[4].k !== "L") { EV.turned = time - 2.6; return false; }   // only from a straight bit of road
      var h0 = Math.abs(Math.cos(r[2])) > Math.abs(Math.sin(r[2])) ? [Math.sign(Math.cos(r[2])), 0] : [0, Math.sign(Math.sin(r[2]))], ox = r[0] - Math.sin(r[2]) * (5 * k + EV.side), oy = r[1] + Math.cos(r[2]) * (5 * k + EV.side);
      for (var tt = 0; tt < 16; tt++) { var back = tt >= 6; if (back && fwdOnly) break; back = tt >= 6; var hd = back ? [-h0[0], -h0[1]] : h0, np = route(G, 2000, [r[0], r[1]], hd); if (!np || np.length < 3) continue;
        if (back) np[0] = [r[0] - h0[0] * 20, r[1] - h0[1] * 20];
        var pp = build(np, Math.max(Rr * 1.8, 26)); var sdG = (function () { var q1 = at(pp, 20); return (ox - q1[0]) * -Math.sin(q1[2]) + (oy - q1[1]) * Math.cos(q1[2]) - 5 * k; })(); if (!lapClear(pp, 20 + EV.hl * 0.6, 10, sdG)) continue;   // from just ahead of where it stands
        var q = at(pp, 20), sd0 = (ox - q[0]) * -Math.sin(q[2]) + (oy - q[1]) * Math.cos(q[2]) - 5 * k, al0 = (ox - q[0]) * Math.cos(q[2]) + (oy - q[1]) * Math.sin(q[2]); if (Math.abs(sd0) > 60 * k || Math.abs(al0) > 6) continue;   // only a road it can join from right where it is
        EV.rp = pp; EV.rt = 20; EV.rtMin = 20; EV.side = sd0; EV.holdT = 0; EV.holdMin = 0; EV.turned = time; return true; }
      EV.turned = time - 2.4; return false;   // nothing yet: try again in a moment, not every frame
    }
    function evMeet() {
      // then it comes along the road the bus is on: towards it from ahead, or up from behind, starting off the screen
      var e = EV.el, sg = at(path, t)[4], o = [sg.x, sg.y], dv = sg.d, head = Math.random() < 0.5;
      var edge = function (sign) {   // how far along the line (from the bus) until it is well off the screen that way
        var bx = o[0] + dv[0] * (t - sg.s0), by = o[1] + dv[1] * (t - sg.s0), W = VW, H = VH, far = 0;
        if (dv[0] * sign > 0) far = scrollX + W - bx; else if (dv[0] * sign < 0) far = bx - scrollX;
        if (dv[1] * sign > 0) far = scrollY + H - by; else if (dv[1] * sign < 0) far = by - scrollY;
        return Math.max(far + 80 * k + 60, 450);
      };
      EV = { el: e, phase: "meet", hl: EV.hl, hw: EV.hw, side: 0, hold: false, head: head, full: true, o: o, s0: sg.s0, d: dv, te: head ? t + edge(1) : t - edge(-1), v: vMax * 1.2, yield: true, wait: 0, free: false, fa: EV.fa, fb: EV.fb };
    }
    function dropEV() { if (EV) { EV.el.remove(); EV = null; } }
    function roomAhead(need, stopGap) {   // on a straight with this much road ahead, and no stop coming up
      var sg = at(path, t)[4]; if (sg.k !== "L" || sg.s0 + sg.len - t < need) return false;
      return stops.every(function (st) { return st.done || st.s < t || st.s - t > stopGap; });
    }
    // the extras' little drawings, seen from above, sized so you can tell what they are on a phone (1 unit = zs px)
    function svgAt(w, h, vb, inner) { var W2 = w * zs, H2 = h * zs; return '<svg width="' + W2 + '" height="' + H2 + '" viewBox="' + vb + '" style="left:' + (-W2 / 2) + 'px;top:' + (-H2 / 2) + 'px">' + inner + '</svg>'; }
    var TURKEY = svgAt(28.5, 19.8, "-14 -9 26 18",   // facing right: fanned tail, black body, red head, yellow wattle
      '<path d="M-3 0L-12.5 -7.5A10 10 0 0 0 -12.5 7.5Z" fill="#292524" stroke="#fff" stroke-width=".9"/>' +
      '<path d="M-4 0L-12 -5M-4 0L-12.8 -1.6M-4 0L-12.8 1.6M-4 0L-12 5" stroke="#78716c" stroke-width=".6"/>' +
      '<ellipse cx="0" cy="0" rx="5.6" ry="4.2" fill="#111" stroke="#fff" stroke-width=".9"/><path d="M-3 -2.5Q0 -3.6 3 -2.5" stroke="#44403c" stroke-width=".6" fill="none"/>' +
      '<ellipse cx="5.2" cy="0" rx="1.5" ry="2.6" fill="#facc15" stroke="#fff" stroke-width=".5"/>' +
      '<circle cx="7.6" cy="0" r="2.5" fill="#dc2626" stroke="#fff" stroke-width=".7"/><circle cx="8.3" cy="-1" r=".45" fill="#111"/><circle cx="8.3" cy="1" r=".45" fill="#111"/>' +
      '<path d="M9.8 -.8L11.6 0L9.8 .8Z" fill="#a8a29e"/>');
    var LADY = svgAt(22.5, 29.25, "-8 -17 20 26",   // hi-vis vest, white hat, round stop sign up on a pole
      '<ellipse cx="0" cy="1.5" rx="4.6" ry="3.6" fill="#d9f84a" stroke="#fff" stroke-width=".8"/><path d="M-4.4 .4H4.4M-4.4 2.8H4.4" stroke="#f97316" stroke-width="1"/>' +
      '<circle cx="0" cy="-.6" r="2.3" fill="#fff" stroke="#334155" stroke-width=".7"/>' +
      '<path d="M3.4 0L6 -9" stroke="#475569" stroke-width="1.1" stroke-linecap="round"/>' +
      '<circle cx="6.2" cy="-11.6" r="5" fill="#fff" stroke="#dc2626" stroke-width="1.7"/><text x="6.2" y="-10.5" text-anchor="middle" font-size="3.1" font-weight="800" fill="#dc2626" font-family="Arial,sans-serif">STOP</text>');
    function kidSvg(hat, bag) { return svgAt(13.5, 13.5, "-4.5 -4.5 9 9",   // school bag under a wide-brimmed school hat
      '<rect x="-3.4" y="-2" width="2.6" height="4" rx=".8" fill="' + bag + '" stroke="#fff" stroke-width=".5"/>' +
      '<circle cx=".6" cy="0" r="3.3" fill="' + hat + '" stroke="#fff" stroke-width=".7"/><circle cx=".6" cy="0" r="1.9" fill="' + hat + '" stroke="rgba(255,255,255,.55)" stroke-width=".5"/>'); }
    if (/[?&]gallery\b/.test(location.search) && !document.querySelector(".zb-gal")) {   // ?preview=bus&gallery: everyone standing still, at phone size and three times bigger
      var gl = document.createElement("div"); gl.className = "zb-note zb-gal"; gl.style.cssText = "position:fixed;left:8px;right:8px;top:100px;z-index:60;background:#f3f4f6;border-radius:12px;padding:10px 6px;pointer-events:none;font:12px/1.3 system-ui;color:#334155";
      var cast = [["man", "Commuter"], ["woman", "Commuter"], ["older", "Walking stick"], ["young", "Headphones"], ["kid", "School kid"], ["dog", "Guide dog"]];
      var cell = function (html, lab, big) { return '<div style="display:inline-block;width:' + (big ? 31 : 15) + '%;text-align:center;vertical-align:top;margin:4px 0"><div style="position:relative;height:' + (big ? 100 : 56) + 'px"><div style="position:absolute;left:50%;top:50%;' + (big ? "transform:scale(3);" : "") + '">' + html + '</div></div>' + (lab ? '<div>' + lab + '</div>' : '') + '</div>'; };
      var man = function (t) { return '<i class="zb-man zb-p" style="position:absolute;--zs:' + zs + '">' + personHTML(t) + '</i>'; };
      var chairM = '<i class="zb-man zb-p zb-chair" style="position:absolute;--zs:' + zs + '">' + chairHTML() + '</i>', pramM = '<i class="zb-man zb-p zb-chair" style="position:absolute;--zs:' + zs + '">' + PRAM + '</i>';
      var surfM = '<i class="zb-man zb-p" style="position:absolute;--zs:' + zs + '">' + personHTML("young") + '<b class="zb-board"></b></i>';
      var tk = '<div class="zb-turkey" style="position:absolute;animation:none">' + TURKEY + '</div>', ly = '<div class="zb-lady" style="position:absolute">' + LADY + '</div>', kd = '<div class="zb-kid" style="position:absolute">' + kidSvg("#1e3a8a", "#f97316") + '</div>', cy = '<div style="position:absolute">' + cycHTML() + '</div>';
      gl.innerHTML = '<b>Phone size</b><br>' + cast.map(function (c2) { return cell(man(c2[0]), ""); }).join("") + cell(chairM, "") + cell(pramM, "") + cell(surfM, "") + cell(tk, "") + cell(ly, "") + cell(kd, "") + cell(cy, "") +
        '<br><b>Three times bigger</b><br>' + cast.map(function (c2) { return cell(man(c2[0]), c2[1], 1); }).join("") + cell(chairM, "Wheelchair", 1) + cell(pramM, "Pram", 1) + cell(surfM, "Surfer", 1) + cell(tk, "Brush turkey", 1) + cell(ly, "Lollipop lady", 1) + cell(kd, "Crossing kid", 1) + cell(cy, "Cyclist", 1);
      document.body.appendChild(gl);
    }
    function startCross(kind) {   // a brush turkey, or a school crossing with a lollipop lady and a line of kids, across the road ahead
      var cs = t + 42.5 * k + 95, q = at(path, cs), d = [Math.cos(q[2]), Math.sin(q[2])], n = [d[1], -d[0]], W = BH * 0.95;
      var c = { kind: kind, cs: cs, q: q, d: d, n: n, W: W, walkers: [], els: [], clearT: 0 };
      var dir = Math.random() < 0.5 ? 1 : -1;   // which kerb they start from
      if (kind === "school") {
        var z = document.createElement("div"); z.className = "zb-zebra"; z.style.left = q[0] + "px"; z.style.top = q[1] + "px";
        for (var zi = -3; zi <= 3; zi++) { var bar = document.createElement("i"); var off = zi * 6 * zs; bar.style.cssText = "left:" + (n[0] * off - d[0] * 7 * zs - 2) + "px;top:" + (n[1] * off - d[1] * 7 * zs - 2) + "px;width:" + (Math.abs(d[0]) > 0.5 ? 14 * zs : 3.5 * zs) + "px;height:" + (Math.abs(d[0]) > 0.5 ? 3.5 * zs : 14 * zs) + "px"; z.appendChild(bar); }
        layer.appendChild(z); c.els.push(z);
        var lady = document.createElement("div"); lady.className = "zb-walk zb-lady"; lady.innerHTML = LADY; lady.style.scale = "1"; lady.style.setProperty("--c", "#f97316"); layer.appendChild(lady); c.els.push(lady);
        c.lady = { el: lady, u: -dir * 1.05, goal: -dir * 0.25 };   // steps out to the middle-ish and holds up the sign
        var nk = 4 + Math.floor(Math.random() * 3), hat = pick(["#1e3a8a", "#7f1d1d", "#166534", "#0c4a6e"]);
        for (var ki = 0; ki < nk; ki++) { var kd = document.createElement("div"); kd.className = "zb-walk zb-kid"; kd.innerHTML = kidSvg(hat, pick(["#f97316", "#ec4899", "#22c55e", "#eab308", "#a855f7", "#0ea5e9"])); kd.style.scale = "1"; kd.style.setProperty("--c", pick(SCOLS)); layer.appendChild(kd); c.els.push(kd); c.walkers.push({ el: kd, u: dir * (1.1 + ki * 0.26), v: 0.8, lat: rnd(-4, 4) * zs, kid: 1 }); }
        c.wait = 1.0;   // the lady is out first, then the kids go
      } else {
        var tk = document.createElement("div"); tk.className = "zb-turkey"; tk.innerHTML = TURKEY; layer.appendChild(tk); c.els.push(tk);
        c.walkers.push({ el: tk, u: dir * 1.15, v: 0.45, lat: 0, turkey: 1, pause: rnd(0.3, 0.9) });
        c.wait = 0;
      }
      c.dir = dir; cross = c;
    }
    function placeAcross(e, u, lat, face) {   // u = -1..1 across the road (left kerb to right kerb), lat = along the road
      var x = cross.q[0] + cross.n[0] * u * cross.W + cross.d[0] * lat, y = cross.q[1] + cross.n[1] * u * cross.W + cross.d[1] * lat;
      e._x = x; e._y = y;
      e.style.transform = "translate3d(" + x.toFixed(1) + "px," + y.toFixed(1) + "px,0)" + (face != null ? " rotate(" + face.toFixed(3) + "rad)" : "");   // moved with transform only, so phones don't re-lay the page each frame
    }
    function holdNear() { return cross && !cross.detached && cross.cs - 42.5 * k - 45 - t < 60; }
    function startCyc() {   // a cyclist on the kerb side, a little way ahead
      var e = document.createElement("div"); e.className = "zb-cyc";
      e.innerHTML = cycHTML();
      layer.appendChild(e);
      cyc = { el: e, cs: t + 42.5 * k + 60, v: vMax * 0.2, follow: 0, phase: "ahead", fade: 1 };
    }
    // ---- keeping the emergency vehicle and the bus apart: each is a line down its middle plus half its width ----
    var busBody = null, busFwd = null, busHW = 15 * k;   // the bus's middle line(s) this frame: front half, and the back half on a bendy
    function pd(px, py, x1, y1, x2, y2) { var dx = x2 - x1, dy = y2 - y1, l = dx * dx + dy * dy, u = l ? Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / l)) : 0; return Math.hypot(px - x1 - u * dx, py - y1 - u * dy); }
    function segD(a, b) {   // shortest gap between two line segments [x1, y1, x2, y2]
      var d1 = [a[2] - a[0], a[3] - a[1]], d2 = [b[2] - b[0], b[3] - b[1]], cr = function (o, p, q) { return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0]); };
      var A = [a[0], a[1]], B = [a[2], a[3]], C = [b[0], b[1]], D = [b[2], b[3]];
      if (cr(A, B, C) * cr(A, B, D) < 0 && cr(C, D, A) * cr(C, D, B) < 0) return 0;
      void d1; void d2;
      return Math.min(pd(a[0], a[1], b[0], b[1], b[2], b[3]), pd(a[2], a[3], b[0], b[1], b[2], b[3]), pd(b[0], b[1], a[0], a[1], a[2], a[3]), pd(b[2], b[3], a[0], a[1], a[2], a[3]));
    }
    function evOnScreen() { if (!EV || !EV.seg) return false; var sx0 = scrollX - 30, sy0 = scrollY - 30, sx1 = scrollX + VW + 30, sy1 = scrollY + VH + 30, g = EV.seg;   // any part of it in view
      return Math.max(g[0], g[2]) > sx0 && Math.min(g[0], g[2]) < sx1 && Math.max(g[1], g[3]) > sy0 && Math.min(g[1], g[3]) < sy1; }
    function evMostlyOut() { if (!EV || !EV.seg) return true; var cx = (EV.seg[0] + EV.seg[2]) / 2, cy = (EV.seg[1] + EV.seg[3]) / 2; return cx < scrollX || cx > scrollX + VW || cy < scrollY || cy > scrollY + VH; }   // more than half of it past the edge of the screen
    var busPark = null;   // where the bus will be once it has pulled over for the siren: pieces down its middle
    function parkSpot() {
      var tS = Math.min(path.total, t + v * v / 3600 + 4), tail = tr ? 96 * k : 42.5 * k, out = [], cg0 = at(path, t)[4];
      if (cg0.k === "A") tS = Math.min(path.total, cg0.s0 + cg0.len + 30);   // it finishes the corner first
      var kb = function (a) { var lt = BH * 0.5; return [a[0] + Math.sin(a[2]) * lt, a[1] - Math.cos(a[2]) * lt]; };   // pulled in to the kerb
      for (var u = -tail; u < 42.5 * k; u += 20 * k) { var a1 = at(path, Math.max(0, tS + u)), a2 = at(path, Math.max(0, Math.min(path.total, tS + Math.min(42.5 * k, u + 20 * k)))); var b1 = kb(a1), b2 = kb(a2); out.push([b1[0], b1[1], b2[0], b2[1]]); }
      return out;
    }
    function lapClear(pp, from, mg, sideNow, to) {   // a lap for the roaming vehicle that keeps well clear of the parked bus
      if (!busPark) return true; var lim = busHW + EV.hw + (mg == null ? 22 : mg) * k;
      var offs = [5 * k, 5 * k + (sideNow || 0)];   // in its lane, and where it is now if it's pulled out wide
      for (var u = from || 0; u <= Math.min(pp.total, to || 1e9); u += 14) { var q = at(pp, u);
        for (var oi = 0; oi < offs.length; oi++) { var qx = q[0] - Math.sin(q[2]) * offs[oi], qy = q[1] + Math.cos(q[2]) * offs[oi], sg0 = [qx - Math.cos(q[2]) * EV.hl, qy - Math.sin(q[2]) * EV.hl, qx + Math.cos(q[2]) * (EV.hl + 10), qy + Math.sin(q[2]) * (EV.hl + 10)];
          for (var i = 0; i < busPark.length; i++) if (segD(sg0, busPark[i]) < lim) return false; } }
      return true;
    }
    function evSeg(x, y, h, ahead) { var c = Math.cos(h), s2 = Math.sin(h); return [x - c * EV.hl, y - s2 * EV.hl, x + c * (EV.hl + (ahead || 0)), y + s2 * (EV.hl + (ahead || 0))]; }
    // people, the turkey and the cyclist, as things every vehicle must stop for: a crossing in use blocks its whole strip until it's clear
    var ppl = [];
    function manXY(m) { var tm = /translate\(([-\d.]+)px,\s*([-\d.]+)px/.exec(m.style.transform || ""); return [parseFloat(m.style.left) + (tm ? +tm[1] : 0), parseFloat(m.style.top) + (tm ? +tm[2] : 0)]; }
    function gatherPpl() {
      ppl.length = 0;
      if (cross) { var c3 = cross, m3 = 16 * zs, strip = [c3.q[0] + c3.n[0] * 1.45 * c3.W, c3.q[1] + c3.n[1] * 1.45 * c3.W, c3.q[0] - c3.n[0] * 1.45 * c3.W, c3.q[1] - c3.n[1] * 1.45 * c3.W];
        if (c3.evOn == null) c3.evOn = !!(EV.seg && segD(EV.seg, strip) < EV.hw + m3);   // decided once, when the crossing starts
        if (c3.evOn && EV.seg && segD(EV.seg, strip) > EV.hw + m3 + 20 * k) c3.evOn = false;   // once it has driven off, the crossing counts again
        if (!c3.evOn) ppl.push(strip.concat([m3]));
        c3.walkers.concat(c3.lady ? [c3.lady] : []).forEach(function (w) { if (!w.done && w.el._x != null) ppl.push([w.el._x, w.el._y, w.el._x, w.el._y, (w.turkey ? 12 : 8) * zs]); }); }   // and each of them, wherever they are   // already on it when the crossing starts: it drives off and the people wait for it
      if (cyc && cyc.el._x != null) ppl.push([cyc.el._x, cyc.el._y, cyc.el._x, cyc.el._y, 33 * k]);
      stops.forEach(function (st) { if (!st.shown || st.done) return; st.men.forEach(function (m) { if (m.style.opacity === "0") return; var mp = manXY(m); ppl.push([mp[0], mp[1], mp[0], mp[1], 9 * zs, 1, m]); }); });
    }
    function evSpd() { return !EV ? 0 : EV.phase === "roam" ? EV.rv || 0 : EV.v || 0; }
    function evNear(x, y, r) { return !!(EV && EV.seg && EV.el.style.visibility !== "hidden" && (EV.phase === "roam" || EV.phase === "meet") && segD(EV.seg, [x, y, x, y]) < EV.hw + r); }   // people wait for a vehicle too
    var pplHit = null;
    function hitsPpl(sg, extra) { for (var i = 0; i < ppl.length; i++) { var o = ppl[i], lim = EV.hw + o[4] + (extra || 8 * k); if (segD(sg, [o[0], o[1], o[2], o[3]]) < lim) { pplHit = o; return true; } } return false; }
    function hits(sg, extra) { if (!busBody) return false; var lim = busHW + EV.hw + (extra || 3 * k); for (var i = 0; i < busBody.length; i++) if (segD(sg, busBody[i]) < lim) return true; return false; }
    // follow the page when it's scrolled: re-plan from where the bus is, and hurry to catch up
    var lastScroll = 0, needRe = false, syRun = scrollY, Rr = Math.max(9, body * 0.22);
    function onScroll() { lastScroll = performance.now(); if (Math.abs(scrollY - syRun) > 40) needRe = true; }
    addEventListener("scroll", onScroll, { passive: true });
    function reroute(keepEV) {
      needRe = false; syRun = scrollY;
      if (finalDone) return;   // everyone's off: the empty bus just drives away
      var p = at(path, t), hd = [Math.round(Math.cos(p[2])), Math.round(Math.sin(p[2]))];
      var np = route(G, Math.max(900, (T - time) * vMax * 0.45), [p[0], p[1]], hd);
      if (!np) return;
      void keepEV;   // an emergency vehicle carries on as it was (it never vanishes in view)
      if (cross) cross.detached = true;   // a crossing already under way finishes where it is; the bus's new road doesn't wait at it
      if (cyc) { var ce0 = cyc.el; ce0.style.transition = "opacity .4s"; ce0.style.opacity = "0"; setTimeout(function () { ce0.remove(); }, 450); cyc = null; }
      var left = stops.filter(function (st) { return !st.done; }).length;
      stops.forEach(function (st) { if (!st.done) { st.el.remove(); st.men.forEach(function (m) { m.remove(); }); st.done = true; } });
      path = build(np, Rr); t = 20; stops = []; addStops(Math.max(1, left)); T = Math.max(T, time + 10);
    }
    var evBlk = 0, lastPark = false, lastEvStop = false, parkUsed = 0;   // how long the bus has been held up by the siren vehicle
    run = { w: W, lf: performance.now(), reflow: function () { needRe = true; lastScroll = 0; }, stop: function () { cancelAnimationFrame(raf); layer.remove(); removeEventListener("scroll", onScroll); run = null; force = false; } };
    var wdT = -1, wdTime = 0;   // watchdog: notices if the bus hasn't moved for a long time
    var me = run;
    raf = requestAnimationFrame(function step(now) {
      if (run !== me) return;   // a frame left over from a drive that has already ended
      try {
      if (!ok()) { run.stop(); schedule(); return; }
      run.lf = now;
      var dt = last ? Math.min(0.05, (now - last) / 1000) : 0.016; last = now; time += dt;
      if (time > T + 3) {   // keep each drive to about the set length: fade away if it runs over
        var fo = Math.max(0, 1 - (time - T - 3) / 0.8); el.style.opacity = (fo * Math.max(0.15, Math.min(1, CFG.opacity / 100))).toFixed(2); if (tr) tr.style.opacity = el.style.opacity; if (EV) EV.el.style.opacity = fo.toFixed(2);
        if (fo <= 0) { run.stop(); schedule(); return; }
      }
      // show stops a little before the bus gets there
      stops.forEach(function (st) {
        // people turn up 1 to 3 seconds before the bus gets there, standing about, then line up at the kerb as it comes in
        if (!st.shown && st.s - t < Math.max(v, vMax * 0.45) * st.lead && !evNear(st.x, st.y, 60 * zs) && !st.men.some(function (m) { var mp = manXY(m); return evNear(mp[0], mp[1], 30 * zs); })) { st.shown = true; st.el.style.opacity = "1"; st.men.forEach(function (m) { m.style.opacity = "1"; }); }
        if (st.shown && !st.lined && st.s - t < Math.max(v, vMax * 0.45) * 0.9 && !evNear(st.x, st.y, 50 * zs) && !st.men.some(function (m) { return evNear(parseFloat(m.style.left), parseFloat(m.style.top), 16 * zs); })) { st.lined = true; st.men.forEach(function (m, j) { setTimeout(function () { m.style.transition = "transform .5s ease-out, opacity .3s"; m.style.transform = "translate(0px,0px)"; }, j * 90); }); }
      });
      if (needRe && dwell <= 0 && performance.now() - lastScroll > 150 && at(path, t)[4].k === "L") reroute();
      // an emergency vehicle is on its way: keep the bus on screen a bit longer so they meet
      else if (EV && EV.phase !== "meet" && dwell <= 0 && !cross && !cyc && path.total - t < 420 && at(path, t)[4].k === "L") reroute(true);   // never while kids, the turkey or a cyclist are out
      var bpos = at(path, t), away = bpos[1] < scrollY - 10 || bpos[1] > scrollY + VH + 10 || bpos[0] < scrollX - 10 || bpos[0] > scrollX + W + 10;
      var a = 0, parkEV = !!(EV && EV.phase === "roam" && dwell > 0 && !EV.fading);
      if (evAt > 0 && time > evAt && !EV && !finalDone) { startEV(); evAt = -1; }
      var efl = Math.floor(time * 4) % 2;   // lights: 2 flashes a second each side
      if (EV) gatherPpl();
      if (EV && EV.phase === "roam") {   // driving about on its own, a bit quicker than the bus, easing off for corners
        var rg = at(EV.rp, EV.rt)[4], r0 = at(EV.rp, EV.rt), rcx = r0[0] - Math.sin(r0[2]) * (5 * k + EV.side), rcy = r0[1] + Math.cos(r0[2]) * (5 * k + EV.side);
        // the bus has right of way: the emergency vehicle waits if the bus is just ahead, and moves aside if the bus is coming its way
        var inPath = busFwd && segD(busFwd, evSeg(rcx, rcy, r0[2], 0)) < busHW + EV.hw + 16 * k;
        var ahead = false;   // look along its own road (round the corner too), not just straight ahead
        var lpf = function (u) { var q = at(EV.rp, u); return [q[0] - Math.sin(q[2]) * (5 * k + EV.side), q[1] + Math.cos(q[2]) * (5 * k + EV.side)]; }, pf0 = lpf(EV.rt + EV.hl * 0.6);
        for (var la = 15; la <= 100 && !ahead; la += 15) { var pf1 = lpf(EV.rt + EV.hl + la); ahead = hits([pf0[0], pf0[1], pf1[0], pf1[1]], 10 * k); pf0 = pf1; }   // only what is in front of its nose, not something alongside
        var pplAhead = false;   // kids on a crossing, the turkey, a cyclist or people at a stop: it stops and waits till they're clear
        var lpMax = 60 + EV.rv * EV.rv / 5000 + (EV.pplHold > 0 || EV.rv < 80 ? 45 : 0);   // from a stop it looks further ahead before going, so it doesn't stop-start
        for (var lp = 0; lp <= lpMax && !pplAhead; lp += 15) { var rp4 = at(EV.rp, Math.min(EV.rp.total, EV.rt + lp)); pplAhead = hitsPpl(evSeg(rp4[0] - Math.sin(rp4[2]) * (5 * k + EV.side), rp4[1] + Math.cos(rp4[2]) * (5 * k + EV.side), rp4[2], 4)); }
        if (pplAhead && pplHit && pplHit[5] && lp - 15 >= 30 && Math.abs(EV.side) < 58 * k) {   // people waiting at a stop, on the footpath: ease out wider and go past them, don't wait for them
          var awayP = ((-Math.sin(r0[2])) * (pplHit[0] - rcx) + Math.cos(r0[2]) * (pplHit[1] - rcy)) > 0 ? -1 : 1, nsP = Math.max(-60 * k, Math.min(60 * k, EV.side + awayP * 90 * k * dt));
          if (!hits(evSeg(r0[0] - Math.sin(r0[2]) * (5 * k + nsP), r0[1] + Math.cos(r0[2]) * (5 * k + nsP), r0[2], 10), 8 * k)) EV.side = nsP;
          EV.rv = Math.min(EV.rv, vMax * 0.3); pplAhead = false;
        }
        if (pplAhead && pplHit && pplHit[6]) {   // someone at a stop too close to its way: they step back out of it
          var sm = pplHit[6], smp = manXY(sm), cxE = (EV.seg[0] + EV.seg[2]) / 2, cyE = (EV.seg[1] + EV.seg[3]) / 2, nrx = -Math.sin(r0[2]), nry = Math.cos(r0[2]), sdn = ((smp[0] - cxE) * nrx + (smp[1] - cyE) * nry) >= 0 ? 1 : -1, ddx = nrx * sdn, ddy = nry * sdn, dl = 1;   // sideways, off its line
          var tm0 = /translate\(([-\d.]+)px,\s*([-\d.]+)px/.exec(sm.style.transform || ""), tx0 = tm0 ? +tm0[1] : 0, ty0 = tm0 ? +tm0[2] : 0;
          sm.style.transition = "opacity .3s"; sm.style.transform = "translate(" + (tx0 + ddx / dl * 45 * zs * dt).toFixed(1) + "px," + (ty0 + ddy / dl * 45 * zs * dt).toFixed(1) + "px)";
        }
        if (pplAhead) { EV.pplHold = 0.8; } else EV.pplHold = Math.max(0, (EV.pplHold || 0) - dt);
        if (inPath || ahead) EV.holdMin = 0.35; else EV.holdMin = Math.max(0, (EV.holdMin || 0) - dt);
        if (EV.holdMin > 0 && EV.holdT > 1.5 && busBody) busPark = busBody.slice();   // go by where the bus really is
        EV.look = (EV.look || 0) - dt;
        if (EV.look <= 0 && !EV.hold && busBody && v < 30) { EV.look = 0.4; busPark = busBody.slice();   // the bus has stopped somewhere its road goes by: change course early, well before it gets there
          if (!lapClear(EV.rp, EV.rt + EV.hl + 60, 10, EV.side, EV.rt + EV.hl + 320) && time - (EV.turned || -9) > 2) { var keep = EV.rt; if (evTurnAway(true)) EV.early = (EV.early || 0) + 1; else EV.rt = keep; } }
        if (EV.holdMin > 0 && EV.holdT > 1.5 && time - (EV.turned || -9) > 3 && !hits([rcx, rcy, rcx, rcy], EV.hl - EV.hw + 4 * k) && !hitsPpl([rcx, rcy, rcx, rcy], EV.hl - EV.hw + 6 * k) && evTurnAway()) { inPath = ahead = false; }
        EV.hold = EV.holdMin > 0 || EV.pplHold > 0;
        EV.holdT = EV.holdMin > 0 ? (EV.holdT || 0) + dt : 0;   // waiting for people doesn't count towards giving up
        if (EV.hold) {
          EV.rv = Math.max(0, EV.rv - 2600 * dt);
          if (!inPath && EV.holdT > 1.2) { var bc0 = busBody[0], bmx = (bc0[0] + bc0[2]) / 2 - r0[0], bmy = (bc0[1] + bc0[3]) / 2 - r0[1], awayS = (-Math.sin(r0[2]) * bmx + Math.cos(r0[2]) * bmy) > 0 ? -1 : 1;   // round the bus on the side away from it
            var nsd2 = Math.max(-60 * k, Math.min(60 * k, EV.side + awayS * 60 * k * dt)); var sgN = evSeg(r0[0] - Math.sin(r0[2]) * (5 * k + nsd2), r0[1] + Math.cos(r0[2]) * (5 * k + nsd2), r0[2], 0); if (!hitsPpl(sgN) && !hits(sgN, 4 * k)) EV.side = nsd2; }   // stuck behind a stopped bus: pull out to go around it
          if (inPath) {   // step sideways, away from the bus's line
            var bl = busBody[0], mx = (bl[0] + bl[2]) / 2, my = (bl[1] + bl[3]) / 2, bdx = bl[2] - bl[0], bdy = bl[3] - bl[1], bn = Math.hypot(bdx, bdy) || 1;
            var sideOfLine = ((rcx - mx) * -bdy + (rcy - my) * bdx) / bn, nxr = -Math.sin(r0[2]), nyr = Math.cos(r0[2]);
            var sg2 = Math.sign((nxr * -bdy + nyr * bdx) * (sideOfLine || 1)) || 1;
            var nsd = Math.max(-60 * k, Math.min(60 * k, EV.side + sg2 * 260 * k * dt));
            var sgM = evSeg(r0[0] - Math.sin(r0[2]) * (5 * k + nsd), r0[1] + Math.cos(r0[2]) * (5 * k + nsd), r0[2], 0); if (!hitsPpl(sgM) && !hits(sgM, 2 * k)) EV.side = nsd;
          }
        } else {
          var cornerNear = EV.rp.segs.some(function (g3) { return g3.k === "A" && g3.s0 + g3.len > EV.rt && g3.s0 - EV.rt < 60; });
          EV.rv += ((rg.k === "L" && !cornerNear ? vMax * 0.95 : vMax * 0.38) - EV.rv) * Math.min(1, dt * 2.5);   // brakes ahead of corners and takes them steadily
          var back = EV.side - Math.sign(EV.side) * Math.min(Math.abs(EV.side), 30 * k * dt);   // drift back into its lane when clear
          var bsg = evSeg(r0[0] - Math.sin(r0[2]) * (5 * k + back), r0[1] + Math.cos(r0[2]) * (5 * k + back), r0[2], 40);
          if (!hits(bsg, 8 * k) && !hitsPpl(bsg)) EV.side = back;
        }
        EV.rt += EV.rv * dt;
        if (EV.hold && EV.holdMin > 0 && EV.holdT > 6 && EV.rt > (EV.rtMin || 2) + 2) { var rb = at(EV.rp, EV.rt - 12), sgB = evSeg(rb[0] - Math.sin(rb[2]) * (5 * k + EV.side), rb[1] + Math.cos(rb[2]) * (5 * k + EV.side), rb[2], 0); if (!hits(sgB, 2 * k) && !hitsPpl(sgB, 2 * k)) EV.rt -= 45 * dt; }   // still nose to nose with the bus: back up a little to let it by
        if ((EV.holdT > 4 || hits(evSeg(rcx, rcy, r0[2], 6), 6 * k + v * 0.04)) && (!evOnScreen() || (EV.holdT > 4 && evMostlyOut()))) { EV.phase = "wait"; EV.el.style.visibility = "hidden"; }   // boxed in out of sight: it comes back along the bus's road later (in view it just waits)
        if (EV.rt >= EV.rp.total && !evOnScreen()) { if (time >= EV.roamEnd || !evLap()) { EV.phase = "wait"; EV.el.style.visibility = "hidden"; } }   // carries on straight until it is out of view
        if (EV && EV.phase === "roam") {
          var rq = at(EV.rp, EV.rt), rh = rq[2];
          if (EV.rhS == null) EV.rhS = rh; var dH = rh - EV.rhS; while (dH > Math.PI) dH -= 2 * Math.PI; while (dH < -Math.PI) dH += 2 * Math.PI;
          if (Math.abs(dH) > 1.2) { EV.rt = Math.max(EV.rtMin || 0, EV.rt - EV.rv * dt); EV.rv = 0; rq = at(EV.rp, EV.rt); rh = rq[2]; }   // turning round on the spot first
          EV.rhS += Math.max(-9 * dt, Math.min(9 * dt, dH)); var rhD = EV.rhS;   // the drawn heading eases round; its place on the road doesn't jump
          EV.seg = evSeg(rq[0] - Math.sin(rh) * (5 * k + EV.side), rq[1] + Math.cos(rh) * (5 * k + EV.side), rhD, 0);
          EV.el.style.transform = "translate3d(" + (rq[0] - Math.sin(rh) * (5 * k + EV.side) - 50 * k) + "px," + (rq[1] + Math.cos(rh) * (5 * k + EV.side) - 20 * k) + "px,0) rotate(" + rhD + "rad)";
          setA(EV.fa, "opacity", efl ? "1" : ".15"); setA(EV.fb, "opacity", efl ? ".15" : "1");
        }
      }
      if (EV && EV.phase === "wait") {   // off the screen: comes back along the bus's road once there's room to pull over
        if (finalDone) dropEV();
        else if (!away && dwell <= 0) {
          var sgc = bpos[4], clear = stops.every(function (st) { return st.done || st.s < t || st.s - t > 70; });
          if (sgc.k === "L" && sgc.s0 + sgc.len - t > 200 && t - sgc.s0 > (tr ? 96 * k : 46 * k) && clear) { evMeet(); EV.el.style.visibility = ""; }   // whole bus (bendy too) straight on the road first
        }
      }
      if (EV && EV.phase === "meet") {   // up to about twice the bus's top speed as it goes past
        var rth = Math.atan2(EV.d[1], EV.d[0]), eth = rth + (EV.head ? Math.PI : 0);
        // a passing lane to the bus's right: clear of its whole length (bendy too) and the vehicle's own width, eased in and out
        var laneAt = function (te) {
          var bF = t + 42.5 * k, bR = t - (tr ? 92 * k : 42.5 * k), eF = te + EV.hl, eR = te - EV.hl, gI = Math.max(eR - bF, bR - eF, 0);
          var need = (17 - 20 * po) * k + EV.hw + 6 * k, f = gI < 40 ? 1 : gI < 230 ? 1 - (gI - 40) / 190 : 0;
          f = f * f * (3 - 2 * f);
          return 5 * k + (need - 5 * k) * f + EV.side;
        };
        var stp = (EV.head ? -1 : 1) * Math.min(vMax * 1.9, EV.v + 1200 * dt) * dt, nte = EV.te + stp, nsw0 = laneAt(nte), nsw = EV.latS == null ? nsw0 : EV.latS + (nsw0 - EV.latS) * Math.min(1, dt * 7);
        var nq = [EV.o[0] + EV.d[0] * (nte - EV.s0) - Math.sin(rth) * nsw, EV.o[1] + EV.d[1] * (nte - EV.s0) + Math.cos(rth) * nsw];
        var look = 12 + EV.v * EV.v / 6000, blocked = hits(evSeg(nq[0], nq[1], eth, 8));
        for (var lk = 20; lk <= look && !blocked; lk += 20) {   // check the road ahead along the line it will actually take, swing-out included
          var fte = nte + (EV.head ? -lk : lk), fl2 = laneAt(fte);
          blocked = hits(evSeg(EV.o[0] + EV.d[0] * (fte - EV.s0) - Math.sin(rth) * fl2, EV.o[1] + EV.d[1] * (fte - EV.s0) + Math.cos(rth) * fl2, eth, 8));
        }
        var pplB = hitsPpl(evSeg(nq[0], nq[1], eth, 4));
        for (var lk2 = 15; lk2 <= 20 + look && !pplB; lk2 += 15) { var fte2 = nte + (EV.head ? -lk2 : lk2), fl3 = laneAt(fte2); pplB = hitsPpl(evSeg(EV.o[0] + EV.d[0] * (fte2 - EV.s0) - Math.sin(rth) * fl3, EV.o[1] + EV.d[1] * (fte2 - EV.s0) + Math.cos(rth) * fl3, eth, 4)); }
        if (pplB && pplHit && pplHit[6]) { var sm2 = pplHit[6], smp2 = manXY(sm2), cxE2 = (EV.seg[0] + EV.seg[2]) / 2, cyE2 = (EV.seg[1] + EV.seg[3]) / 2, nr2x = -EV.d[1], nr2y = EV.d[0], sd2 = ((smp2[0] - cxE2) * nr2x + (smp2[1] - cyE2) * nr2y) >= 0 ? 1 : -1, dx2 = nr2x * sd2, dy2 = nr2y * sd2, dl2 = 1, tm2 = /translate\(([-\d.]+)px,\s*([-\d.]+)px/.exec(sm2.style.transform || "");
          sm2.style.transition = "opacity .3s"; sm2.style.transform = "translate(" + ((tm2 ? +tm2[1] : 0) + dx2 / dl2 * 45 * zs * dt).toFixed(1) + "px," + ((tm2 ? +tm2[2] : 0) + dy2 / dl2 * 45 * zs * dt).toFixed(1) + "px)"; }   // someone at the stop steps back out of its way
        if (pplB) EV.blockT = Math.max(EV.blockT || 0, 0.5);   // people on the road: stop and wait, don't try to go round them
        if (blocked) EV.blockT = 0.35;   // no room on that line yet
        EV.stuck = blocked && !pplB && EV.v < 20 ? (EV.stuck || 0) + dt : 0;
        if (EV.stuck > 2.5 && (!evOnScreen() || evMostlyOut())) { EV.phase = "wait"; EV.el.style.visibility = "hidden"; EV.stuck = 0; }   // still boxed in: it takes another street and tries again later   // no room yet: hold back a moment and pull out wider
        if ((EV.blockT || 0) > 0) { EV.blockT -= dt; EV.v = Math.max(0, EV.v - 3000 * dt); if (!pplB) EV.side = Math.min(40 * k, EV.side + 40 * k * dt); }
        else EV.v = Math.min(vMax * 1.9, EV.v + 1200 * dt);
        EV.te += (EV.head ? -1 : 1) * EV.v * dt;
        var swT = laneAt(EV.te); if (EV.latS == null) EV.latS = swT;
        var dLat = (swT - EV.latS) * Math.min(1, dt * 7); EV.latS += dLat;   // glides into the passing lane and back out on a smooth curve
        var sw = EV.latS, eq = [EV.o[0] + EV.d[0] * (EV.te - EV.s0), EV.o[1] + EV.d[1] * (EV.te - EV.s0)];
        var steer = Math.atan2(dLat, Math.max(1, EV.v * dt)) * (EV.head ? -1 : 1); EV.hS = (EV.hS || 0) + (Math.max(-0.5, Math.min(0.5, steer)) - (EV.hS || 0)) * Math.min(1, dt * 8);
        var ehd = eth + EV.hS;   // noses into the lane change
        EV.seg = evSeg(eq[0] - Math.sin(rth) * sw, eq[1] + Math.cos(rth) * sw, ehd, 0);
        EV.el.style.transform = "translate3d(" + (eq[0] - Math.sin(rth) * sw - 50 * k) + "px," + (eq[1] + Math.cos(rth) * sw - 20 * k) + "px,0) rotate(" + ehd + "rad)";
        setA(EV.fa, "opacity", efl ? "1" : ".15"); setA(EV.fb, "opacity", efl ? ".15" : "1");
        if (EV.yield && (EV.head ? EV.te < t - body * (tr ? 1.7 : 1) : EV.te > t + body * (tr ? 1.6 : 0.9))) { EV.yield = false; EV.wait = EV.full ? 0.7 : 0.01; }
        if (!EV.yield && (EV.head ? t - EV.te : EV.te - t) > 1600) dropEV();   // long gone off the screen
      }
      // ---- extras on the road: a crossing (turkey or school kids) and a cyclist, one at a time and never with an emergency vehicle about ----
      if (EV) {   // never a stand-off: if the siren vehicle holds the bus up for more than a few seconds, or hangs about too long, it turns off down a side street (fades away) and the bus carries on
        var held = v < 8 && dwell <= 0 && (lastPark || lastEvStop || (EV.phase === "meet" && !EV.free));
        evBlk = held ? evBlk + dt : Math.max(0, evBlk - dt * 0.5);
        if (!EV.fading && (evBlk > 4 || time - EV.born > 24 || (EV.holdT || 0) > 7)) EV.fading = time;
        if (EV.fading) { var efo = 1 - (time - EV.fading) / 0.8; EV.el.style.opacity = Math.max(0, efo).toFixed(2); if (efo <= 0) { dropEV(); evBlk = 0; } }
      }
      var busy = (EV && (EV.phase === "meet" || EV.phase === "roam")) || cross || cyc || finalDone || away || time < quietT;
      if (!busy && xingAt > 0 && time > xingAt && dwell <= 0 && roomAhead(260, 280)) { startCross(props.school && (!props.turkey || Math.random() < 0.5) ? "school" : "turkey"); if (!(props.turkey && props.school)) xingAt = -1; else { props[cross.kind] = 0; xingAt = time + rnd(5, 8); } }
      else if (!busy && cycAt > 0 && time > cycAt && dwell <= 0 && roomAhead(260, 220)) { startCyc(); cycAt = -1; }
      if (cross) {
        var c = cross, allOver = true;
        if (c.lady) {   // the lollipop lady walks out, stands with the sign up, and walks back once the kids are over
          var lg = c.walkers.every(function (w) { return w.done; }) ? -c.dir * 1.15 : c.lady.goal;
          if (!(c.lady.el._x != null && evNear(c.lady.el._x, c.lady.el._y, 13 * zs + (evSpd() < 15 ? 0 : 8 * zs + evSpd() * 0.1)))) c.lady.u += Math.sign(lg - c.lady.u) * Math.min(Math.abs(lg - c.lady.u), 0.7 * dt);
          placeAcross(c.lady.el, c.lady.u, 5 * zs);
          if (Math.abs(c.lady.u) < 1.12) allOver = false;
        }
        c.wait -= dt;
        c.walkers.forEach(function (w) {
          if (!w.done && c.wait <= 0 && !(w.el._x != null && (evNear(w.el._x - c.n[0] * c.dir * 8 * zs, w.el._y - c.n[1] * c.dir * 8 * zs, evSpd() < 15 ? (w.turkey ? 14 : 9) * zs : (w.turkey ? 21 : 15) * zs + evSpd() * 0.1) || evNear(w.el._x, w.el._y, (w.turkey ? 16 : 10) * zs)))) {
            if (w.turkey && w.pause > 0 && Math.abs(w.u) < 0.5) { w.pause -= dt; }   // stops in the middle of the road, as they do
            else w.u -= c.dir * w.v * dt;
            if ((c.dir > 0 && w.u < -1.2) || (c.dir < 0 && w.u > 1.2)) w.done = true;
          }
          if (!w.done) allOver = false;
          placeAcross(w.el, w.u, w.lat, (w.turkey || w.kid) ? Math.atan2(-c.n[1] * c.dir, -c.n[0] * c.dir) : null);
          if (w.done) w.el.style.opacity = "0";
        });
        if (allOver) { c.clearT += dt; if (c.clearT > 0.4) { c.els.forEach(function (e2) { e2.style.transition = "opacity .4s"; e2.style.opacity = "0"; setTimeout(function () { e2.remove(); }, 450); }); cross = null; quietT = time + rnd(2, 3.5); } }
      }
      if (cyc) {
        var cyQ = at(path, Math.min(cyc.cs, path.total)), cySg = cyQ[4];
        cyc.cs += cyc.v * dt;
        var busFront = t + 42.5 * k, busRear = t - (tr ? 92 * k : 42.5 * k);
        if (cyc.phase === "ahead") {
          if (cyc.cs - busFront < 70) cyc.follow += dt;
          var sgB = at(path, t)[4];
          if (cyc.follow > 0.5 && sgB === cySg && sgB.k === "L" && sgB.s0 + sgB.len - cyc.cs > 80) cyc.phase = "pass";   // room to go round it
        }
        if (cyc.phase === "pass" && busRear > cyc.cs + 25) cyc.phase = "gone";
        if (cyc.cs >= path.total - 5 || cyc.phase === "gone" || cySg.k !== "L" || cyc.cs > cySg.s0 + cySg.len - 14) cyc.fade -= dt * 2.5;   // turns off at the next corner, or once the bus is past
        var cpx = cyQ[0] + Math.sin(cyQ[2]) * BH * 0.85, cpy = cyQ[1] - Math.cos(cyQ[2]) * BH * 0.85;
        if (busBody && busBody.some(function (b) { return pd(cpx, cpy, b[0], b[1], b[2], b[3]) < busHW + 16 * k; })) cyc.fade = Math.min(cyc.fade, 0);   // never let them touch
        if (evNear(cpx, cpy, 45 * k)) cyc.fade = Math.min(cyc.fade, 0); else if (evNear(cpx, cpy, 120 * k)) cyc.fade -= dt * 4;   // pulls in and gets off the road for the emergency vehicle
        var clat = BH * 0.85;   // well over on the kerb side
        cyc.el._x = cyQ[0] + Math.sin(cyQ[2]) * clat; cyc.el._y = cyQ[1] - Math.cos(cyQ[2]) * clat;
        cyc.el.style.transform = "translate3d(" + (cyQ[0] + Math.sin(cyQ[2]) * clat).toFixed(1) + "px," + (cyQ[1] - Math.cos(cyQ[2]) * clat).toFixed(1) + "px,0) rotate(" + cyQ[2].toFixed(3) + "rad)"; cyc.el.style.opacity = Math.max(0, cyc.fade).toFixed(2);
        if (cyc.fade <= 0) { cyc.el.remove(); cyc = null; quietT = time + rnd(2, 3.5); }
      }
      if (EV && EV.phase === "meet" && !EV.free && !EV.fading && dwell <= 0) {   // pulled over for it
        if (EV.yield) { var vf = EV.full ? 0 : vMax * 0.18; a = v > vf + 1 ? -1100 : 0; v = Math.max(vf, v - 1100 * dt); t += v * dt; }   // stops, or just slows right down
        else { v = 0; EV.wait -= dt; if (EV.wait <= 0) { EV.free = true; leaveT = 1.6; v = vMax * 0.1; } }
      } else if (dwell > 0) {          // stopped: people hop on, or the bus spins round
        dwell -= dt; v = 0;
        if (spinAt) { spinT = Math.min(1, spinT + dt / 0.45); }
        if (dwell <= 0) {
          if (stopAt && stopAt.runner && !stopAt.ran) {   // just as it's about to go, someone comes running: the bus waits for them
            stopAt.ran = true; dwell = 1.7;
            var rq0 = at(path, t), rx = rq0[0] + stopAt.nx * BH * 0.3 + stopAt.d[0] * body * 0.2, ry = rq0[1] + stopAt.ny * BH * 0.3 + stopAt.d[1] * body * 0.2;
            var rn = personEl(pick(["man", "woman", "young"]));
            rn.style.left = rx + "px"; rn.style.top = ry + "px"; rn.style.transition = "none";
            rn.style.transform = "translate(" + (-stopAt.d[0] * 80 * zs + stopAt.nx * 14 * zs) + "px," + (-stopAt.d[1] * 80 * zs + stopAt.ny * 14 * zs) + "px)";
            layer.appendChild(rn);
            requestAnimationFrame(function () { requestAnimationFrame(function () { rn.style.transition = "transform 1.15s linear, opacity .25s"; rn.style.transform = "translate(0px,0px)"; }); });
            setTimeout(function () { rn.style.opacity = "0"; rn.style.transform = "translate(0px,0px) scale(.5)"; }, 1200);
            setTimeout(function () { rn.remove(); seatOn(); }, 1400);
          } else {
          if (stopAt) { stopAt.el.style.opacity = "0"; stopAt.done = true; }
          if (stopAt && stopAt.rampEl) { var re = stopAt.rampEl; re.style.width = "0"; setTimeout(function () { re.remove(); }, 500); el.classList.remove("zb-kneel"); }
          if (spinAt) spinAt.passed = true;
          if (stopAt) leaveT = 1.6;   // pulling out from the kerb: right indicator for a moment
          stopAt = null; spinAt = null; t += 0.01; v = vMax * 0.15;
          }
        }
      } else {
        nextPick -= dt;
        if (nextPick <= 0) { vt = (Math.random() < 0.25 * zip + 0.05 ? 1 : rnd(0.35 + 0.4 * (1 - zip), 1)) * vMax; nextPick = rnd(0.35, 0.9) * (1.6 - zip); }
        var goal = away ? vMax * 2.6 : vt, cap = Infinity;   // off screen after a scroll: put the foot down to catch up
        path.segs.forEach(function (g) {   // slow for corners, stop for U-turns
          if (g.s0 < t - 0.001 || g.s0 - t > 400) return;
          if (g.k === "A") cap = Math.min(cap, Math.sqrt(vc * vc + 2 * 1400 * (g.s0 - t)));
          if (g.k === "S" && !g.passed) cap = Math.min(cap, Math.sqrt(2 * 1400 * Math.max(0, g.s0 - t)));
        });
        stops.forEach(function (st) { if (!st.done && st.s >= t - 0.5) cap = Math.min(cap, Math.sqrt(2 * 1400 * Math.max(0, st.s - t))); });
        var holdS = cross && !cross.detached ? cross.cs - 42.5 * k - 45 : null;   // stop short of the crossing until everyone is over
        if (holdS != null) cap = Math.min(cap, Math.sqrt(2 * 1400 * Math.max(0, holdS - t)));
        var crossStop = false;
        if (cross && cross.detached) {   // a crossing left over from before a scroll or tab change: the bus still stops short of it if its new road goes through
          var c4 = cross, strip4 = [c4.q[0] + c4.n[0] * 1.45 * c4.W, c4.q[1] + c4.n[1] * 1.45 * c4.W, c4.q[0] - c4.n[0] * 1.45 * c4.W, c4.q[1] - c4.n[1] * 1.45 * c4.W];
          for (var xl = 0; xl <= 60 + v * v / 2800; xl += 10) { var xq = at(path, Math.min(path.total, t + 42.5 * k + xl)); if (segD([xq[0], xq[1], xq[0], xq[1]], strip4) < busHW + 18 * zs) { cap = Math.min(cap, Math.sqrt(2 * 1400 * Math.max(0, xl - 4))); if (xl < 6) crossStop = true; break; } }
        }
        if (cyc && (cyc.phase === "ahead" || (cyc.phase === "pass" && ovl < 0.7))) cap = Math.min(cap, Math.max(0, cyc.v + (cyc.cs - t - 42.5 * k - 45) * 3));   // sit behind the bike until swung out wide
        if (cyc && cyc.phase === "pass") goal = Math.max(goal, vMax * 0.85);
        var evD = EV && EV.seg && busBody ? Math.hypot((EV.seg[0] + EV.seg[2]) / 2 - (busBody[0][0] + busBody[0][2]) / 2, (EV.seg[1] + EV.seg[3]) / 2 - (busBody[0][1] + busBody[0][3]) / 2) : 1e9;
        var parkEV = !!(EV && EV.phase === "roam" && !EV.fading && EV.el.style.visibility !== "hidden" && evD < 190 && parkUsed < 3.5);   // siren close by: pull over for a few seconds while it goes by, then carry on
        if (parkEV) parkUsed += dt;   // siren about: pull over and wait till it has gone by and is well away   // siren about: pull over to the kerb and wait till it has gone by (unless it's waiting on the bus to move)
        var evStop = false;
        if (EV && EV.phase === "roam" && EV.seg && EV.el.style.visibility !== "hidden") {   // and never drive into it (even while it turns off)
          for (var hl = 6; hl <= 36 + v * v / 2800; hl += 6) { var hq = at(path, Math.min(path.total, t + hl)), hb = [hq[0] - Math.cos(hq[2]) * 42.5 * k, hq[1] - Math.sin(hq[2]) * 42.5 * k, hq[0] + Math.cos(hq[2]) * 42.5 * k, hq[1] + Math.sin(hq[2]) * 42.5 * k];
            if (segD(hb, EV.seg) < busHW + EV.hw + 12 * k) { cap = Math.min(cap, Math.sqrt(2 * 1400 * Math.max(0, hl - 8))); if (hl <= 12) evStop = true; break; } }
        }
        var cg = at(path, t)[4];
        if (cg.k === "A") goal = Math.min(goal, vc);
        if (parkEV) { if (cg.k === "A") goal = Math.min(goal, vc * 0.6); else { goal = 0; cap = Math.min(cap, Math.max(0, v - 1800 * dt)); } }
        var acc = (goal - v) * (3 + 5 * zip);
        a = Math.max(-2600, Math.min(away ? 3000 : 600 + 900 * zip, acc));
        lastPark = parkEV; lastEvStop = evStop;
        var vFl = crossStop || parkEV || evStop ? 0 : 10;   // can come right to a stop when something is in the way
        v = Math.min(Math.max(v + a * dt, vFl), Math.max(cap, vFl));
        t += v * dt;
        if (holdS != null && t > holdS) { t = Math.max(holdS, t - v * dt); v = 0; a = -2600; }
        if (cyc && (cyc.phase === "ahead" || (cyc.phase === "pass" && ovl < 0.7)) && t > cyc.cs - 42.5 * k - 40) { t = Math.max(t - v * dt, cyc.cs - 42.5 * k - 40); v = Math.min(v, cyc.v); }
        // arrived at a stop or a U-turn?
        for (var i = 0; i < stops.length; i++) {
          var st = stops[i];
          if (!st.done && t >= st.s - 0.8 && t < st.s + 2) {
            t = st.s; stopAt = st; dwell = 0.65 + 0.22 * st.men.length;
            var bp = at(path, t), dx = bp[0] + st.nx * BH * 0.3 + st.d[0] * body * 0.2, dy = bp[1] + st.ny * BH * 0.3 + st.d[1] * body * 0.2;   // the door side of the bus
            var fin = st.final && !(EV && EV.phase !== "meet"), gapMs = fin ? 90 : 200;   // an emergency vehicle still to come: not the last stop yet
            if (fin) { finalDone = true; T = 1e9; }   // no fade now: let the empty bus drive off the screen
            var offN = fin ? full.length : full.length > 4 ? Math.floor(rnd(0, 2.6)) : 0, lag = fin ? 0 : offN * gapMs;
            var doors = [0, body * 0.45]; if (tr) doors.push(tOff + body * 0.2 - 2 * k);   // front, middle and (bendy) back doors, all on the left
            for (var oi = 0; oi < offN; oi++) (function (oi) {   // someone gets off and walks away
              setTimeout(function () {
                seatOff();
                var back = fin ? doors[oi % doors.length] : pick(doors);
                var w = personEl(pick(["man", "woman", "older", "young", "kid", "man", "woman"]));
                w.style.left = (dx - st.d[0] * back) + "px"; w.style.top = (dy - st.d[1] * back) + "px"; w.style.transform = "scale(.3)"; w.style.transition = "none"; layer.appendChild(w);
                requestAnimationFrame(function () { requestAnimationFrame(function () { w.style.transition = "transform 1.1s ease-out, opacity .45s ease-in .75s"; w.style.transform = "translate(" + (st.nx * 24 * zs + st.d[0] * rnd(-14, 14)) + "px," + (st.ny * 24 * zs + st.d[1] * rnd(-14, 14)) + "px) scale(1)"; w.style.opacity = "0"; }); });
                setTimeout(function () { w.remove(); }, 1300);
              }, 80 + oi * gapMs);
            })(oi);
            dwell += offN * (gapMs / 1000);
            if (st.ramp) {   // the bus kneels and the ramp slides out for the wheelchair or pram, which takes a bit longer
              el.classList.add("zb-kneel"); dwell += 2.2;
              var rp3 = document.createElement("div"); rp3.className = "zb-ramp"; rp3.style.left = dx + "px"; rp3.style.top = dy + "px";
              rp3.style.transform = "rotate(" + Math.atan2(st.ny, st.nx) + "rad)"; layer.appendChild(rp3); st.rampEl = rp3;
              requestAnimationFrame(function () { requestAnimationFrame(function () { rp3.style.width = 22.5 * zs + "px"; }); });
            }
            st.men.forEach(function (m, j) {
              var chair = m.classList.contains("zb-chair"), d0 = 120 + lag + j * 170 + (chair ? 900 : 0), sp = chair ? 0.9 : 0.32;
              setTimeout(function () { m.style.transition = "transform " + sp + "s ease-in, opacity " + sp + "s ease-in"; m.style.transform = "translate(" + (dx - parseFloat(m.style.left)) + "px," + (dy - parseFloat(m.style.top)) + "px) scale(.3)"; m.style.opacity = "0"; }, d0);
              setTimeout(function () { m.remove(); seatOn(); if (st.surf && j === 0) el.querySelector(".zb-surf").style.display = ""; }, d0 + sp * 1000 + 30);
            });
            break;
          }
        }
        if (!stopAt) path.segs.forEach(function (g) {
          if (g.k === "S" && !g.passed && t >= g.s0 - 0.8) { t = g.s0; spinAt = g; spinT = 0; dwell = 0.5; }
        });
      }
      aS += (a - aS) * Math.min(1, dt * 10);
      if (t >= path.total) { if (EV && EV.el.style.visibility !== "hidden" && evOnScreen() && time < T + 3.7) { t = path.total - 0.01; el.style.visibility = "hidden"; if (tr) tr.style.visibility = "hidden"; } else { run.stop(); schedule(); return; } }   // the bus has gone: let the vehicle finish driving off
      var p = at(path, t), th = p[2], ft = p[3];
      if (spinAt) { var e = spinT * spinT * (3 - 2 * spinT); th = spinAt.th + (spinAt.th2 - spinAt.th) * e; ft = e < 0.5 ? spinAt.f0 : spinAt.f; }
      var poT = EV && !EV.fading && ((EV.phase === "meet" && !EV.free) || (EV.phase === "roam" && parkEV)) ? 1 : 0;
      if (poT > po && EV && EV.phase === "roam" && EV.seg && busBody && busBody.some(function (b) { return segD(b, EV.seg) < busHW + EV.hw + BH * 0.6; })) poT = po;   // it's right by the bus: stay put rather than slide over into it
      po += (poT - po) * Math.min(1, dt * 3.5);   // ease over to the kerb and back out
      ovl += ((cyc && cyc.phase === "pass" ? 1 : 0) - ovl) * Math.min(1, dt * 2.5);   // swing wide round the cyclist and back
      var lat = po * BH * 0.5 - ovl * BH * 0.45;
      if (Math.abs(lat) > 0.05) p = [p[0] + Math.sin(th) * lat, p[1] - Math.cos(th) * lat, p[2], p[3], p[4]];
      // seen from above, so no mirroring: just turn the bus to face where it's going
      el.style.transform = "translate3d(" + (p[0] - 78.5 * k) + "px," + (p[1] - 17 * k) + "px,0) rotate(" + th + "rad)";
      var bcx = p[0] - Math.sin(th) * 2 * k, bcy = p[1] + Math.cos(th) * 2 * k;   // the body sits a touch right of the road line
      busBody = [[bcx - Math.cos(th) * 42.5 * k, bcy - Math.sin(th) * 42.5 * k, bcx + Math.cos(th) * 42.5 * k, bcy + Math.sin(th) * 42.5 * k]];
      busFwd = [bcx - Math.cos(th) * 42.5 * k, bcy - Math.sin(th) * 42.5 * k, bcx + Math.cos(th) * (42.5 * k + 40 + v * 0.3), bcy + Math.sin(th) * (42.5 * k + 40 + v * 0.3)];   // where the bus will be in the next moment
      if (tr) {   // bendy bus: the back half is towed like a trailer. Its front turns on the joint and its axle follows, so it cuts the corner and swings in
        var c0 = Math.cos(th), s0 = Math.sin(th), jx = p[0] - c0 * 45.5 * k, jy = p[1] - s0 * 45.5 * k, Lt = 33 * k;
        if (!axle) axle = [jx - c0 * Lt, jy - s0 * Lt];
        var ax = jx - axle[0], ay = jy - axle[1], al = Math.hypot(ax, ay) || 1;
        axle = [jx - ax / al * Lt, jy - ay / al * Lt];
        var tth = Math.atan2(jy - axle[1], jx - axle[0]);
        tr.style.transform = "translate3d(" + (jx - 49 * k) + "px," + (jy - 17 * k) + "px,0) rotate(" + tth + "rad)";
        var tcx = jx - Math.sin(tth) * 2 * k, tcy = jy + Math.cos(tth) * 2 * k;
        busBody.push([tcx - Math.cos(tth) * 3 * k, tcy - Math.sin(tth) * 3 * k, tcx - Math.cos(tth) * 46 * k, tcy - Math.sin(tth) * 46 * k]);
        // bellows: from the back half's front edge to the front half's back edge, worked out in the back half's own units
        var ct = Math.cos(-tth), st2 = Math.sin(-tth);
        var toT = function (u, w) {   // a point on the front half (its own svg units) -> the back half's svg units
          var lx = (u - 44.5) * k, ly = (w - 15) * k, wx = p[0] + c0 * lx - s0 * ly - jx, wy = p[1] + s0 * lx + c0 * ly - jy;
          return [47 + (ct * wx - st2 * wy) / k, 15 + (st2 * wx + ct * wy) / k];
        };
        var F1 = toT(2.2, 4), F2 = toT(2.2, 30), T1 = [43.6, 4], T2 = [43.6, 30], f = function (q) { return q[0].toFixed(1) + " " + q[1].toFixed(1); };
        setA(bel, "d", "M" + f(T1) + "L" + f(F1) + "L" + f(F2) + "L" + f(T2) + "Z");
        setA(bsh, "d", "M" + f([T1[0] + 1.5, T1[1] + 2.5]) + "L" + f([F1[0] + 1.5, F1[1] + 2.5]) + "L" + f([F2[0] + 1.5, F2[1] + 2.5]) + "L" + f([T2[0] + 1.5, T2[1] + 2.5]) + "Z");
        var fd = "";
        for (var fi = 1; fi < 6; fi++) { var fr = fi / 6; fd += "M" + f([T1[0] + (F1[0] - T1[0]) * fr, T1[1] + (F1[1] - T1[1]) * fr]) + "L" + f([T2[0] + (F2[0] - T2[0]) * fr, T2[1] + (F2[1] - T2[1]) * fr]); }
        setA(fold, "d", fd);
      }
      // brake lights when slowing or stopped, indicators flashing for the next corner
      var brk = dwell > 0 || a < -150 || v < 15 || (cross && holdNear()) || (EV && EV.phase === "meet" && !EV.free) ? "1" : ".3";
      for (var bi = 0; bi < brakes.length; bi++) setA(brakes[bi], "opacity", brk);
      // indicators: about 2 seconds before each corner, left when pulling in to a stop, right when pulling out
      var turn = 0, ahead = Math.max(v, vMax * 0.3) * 2;
      for (var si = 0; si < path.segs.length; si++) { var sg = path.segs[si]; if (sg.k === "A" && sg.s0 + sg.len > t && sg.s0 - t < ahead) { turn = sg.cw; break; } }
      if (EV && EV.phase === "meet" && !EV.free) turn = EV.yield ? -1 : 1; else if (EV && EV.phase === "roam" && parkEV && v < vMax * 0.5) turn = -1;
      else if (leaveT > 0) { leaveT -= dt; turn = 1; }
      else if (stopAt && dwell > 0) { if ((dwell < 0.5 || stopAt.ran) && !stopAt.final) turn = 1; else if (dwell >= 0.5) turn = -1; }
      else if (cyc && cyc.phase === "pass" && ovl < 0.9) turn = 1;
      else { for (var sj = 0; sj < stops.length; sj++) { var sp = stops[sj]; if (!sp.done && sp.s > t && sp.s - t < ahead) { turn = -1; break; } } }
      var on = (time * 1.5) % 1 < 0.55;
      for (var ii = 0; ii < indL.length; ii++) setA(indL[ii], "opacity", turn < 0 && on ? "1" : "0");
      for (var ij = 0; ij < indR.length; ij++) setA(indR[ij], "opacity", turn > 0 && on ? "1" : "0");
      setA(lines, "opacity", (Math.round(Math.max(0, Math.min(1, (v - vMax * 0.6) / (vMax * 0.4))) * 4) * 0.2).toFixed(1));
      if (Math.abs(t - wdT) > 1 || dwell > 0) { wdT = t; wdTime = time; }
      else if (time - wdTime > 8 && time < T) { T = time - 3; soonNext = true; }   // stuck for 14 seconds (something waiting on something): fade this drive out and start fresh next time
      raf = requestAnimationFrame(step);
      } catch (err) {   // something went wrong: never leave a frozen bus on the page, clear it and try again next time
        try { if (window.console) console.warn("little bus:", err); if (run) run.stop(); } catch (e2) {}
        schedule();
      }
    });
  }

  // ---- Settings panel (?bus=settings), saved on this phone only ----
  function panel() {
    var F = [
      ["on", "Bus on or off", 0, 1, 1, ""],
      ["speed", "Speed", 20, 300, 5, "%"],
      ["size", "Size (length on a phone, 75 = about 2 cm)", 30, 150, 5, " px"],
      ["opacity", "How solid (lower = see-through)", 15, 100, 5, "%"],
      ["run", "How long each drive lasts", 5, 90, 1, " s"],
      ["first", "First drive starts within", 5, 120, 5, " s"],
      ["gapMin", "Shortest wait between drives", 5, 600, 5, " s"],
      ["gapMax", "Longest wait between drives", 5, 600, 5, " s"],
      ["dayShare", "On for this much of the day (100 = always)", 5, 100, 5, "%"],
      ["blockMin", "Shortest on-block", 5, 120, 5, " min"],
      ["blockMax", "Longest on-block", 5, 240, 5, " min"],
      ["dayFrom", "Runs from (hour, Sydney time)", 0, 23, 1, ":00"],
      ["dayTo", "Runs until (hour, Sydney time)", 1, 24, 1, ":00"],
      ["stops", "Bus stops per drive", 0, 10, 1, ""],
      ["people", "Most people at a stop", 1, 6, 1, ""],
      ["zip", "How zippy", 0, 100, 5, ""],
      ["bendy", "Bendy buses (% of drives)", 0, 100, 5, "%"],
      ["bendyRunMin", "Bendy drive, shortest", 10, 90, 5, " s"],
      ["bendyRunMax", "Bendy drive, longest", 10, 90, 5, " s"],
      ["bendyPeople", "Bendy: most people at a stop", 1, 12, 1, ""],
      ["propChance", "Extras (% of drives)", 0, 100, 5, "%"],
      ["propMin", "Fewest extras on one drive", 0, 4, 1, ""],
      ["propMax", "Most extras on one drive", 1, 4, 1, ""],
      ["prSurf", "Extra: surfer with a board", 0, 1, 1, ""],
      ["prTurkey", "Extra: brush turkey crossing", 0, 1, 1, ""],
      ["prSchool", "Extra: school crossing", 0, 1, 1, ""],
      ["prRamp", "Extra: wheelchair or pram ramp", 0, 1, 1, ""],
      ["prRunner", "Extra: someone running for the bus", 0, 1, 1, ""],
      ["prCyclist", "Extra: cyclist", 0, 1, 1, ""],
      ["prRain", "Extra: rain shower", 0, 1, 1, ""],
      ["evMin", "Emergency vehicle: at least every", 1, 10, 1, " drives"],
      ["evMax", "Emergency vehicle: at most every (0 = off)", 0, 10, 1, " drives"],
      ["rmOk", "Show even if this phone is set to reduce motion", 0, 1, 1, ""]
    ];
    var box = document.createElement("div"); box.className = "zb-set"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Little bus settings");
    var h = "<h3>Little bus settings</h3><p>Changes save on this phone only. Tap Copy my settings and paste it to Claude to make them the default for everyone.</p>";
    F.forEach(function (f) { h += '<label>' + f[1] + '<span id="zbv-' + f[0] + '"></span><input type="range" data-k="' + f[0] + '" min="' + f[2] + '" max="' + f[3] + '" step="' + f[4] + '"></label>'; });
    h += '<div class="zb-row"><button class="zb-go" data-a="play">Play now</button><button data-a="copy">Copy my settings</button></div>' +
         '<div class="zb-row"><button data-a="reset">Back to defaults</button><button data-a="close">Close</button></div>';
    box.innerHTML = h;
    function show() { F.forEach(function (f) { var i = box.querySelector('[data-k="' + f[0] + '"]'); i.value = CFG[f[0]]; box.querySelector("#zbv-" + f[0]).textContent = (f[0] === "on" || f[0] === "rmOk" ? (CFG[f[0]] ? (f[0] === "on" ? "On" : "Yes") : (f[0] === "on" ? "Off" : "No")) : CFG[f[0]] + f[5]); }); }
    function save() { var o = { xv: 1 }; for (var k in DEFAULTS) if (CFG[k] !== DEFAULTS[k]) o[k] = CFG[k]; try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) {} }
    box.addEventListener("input", function (e) { var k = e.target.getAttribute("data-k"); if (!k) return; CFG[k] = +e.target.value; save(); show(); });
    box.addEventListener("click", function (e) {
      var a = e.target.getAttribute("data-a");
      if (a === "play") { if (rm()) { e.target.textContent = "Phone is set to reduce motion (see last slider)"; return; } clearTimeout(timer); start(); force = true; }
      if (a === "reset") { for (var k in DEFAULTS) CFG[k] = DEFAULTS[k]; try { localStorage.removeItem(KEY); } catch (x) {} show(); }
      if (a === "close") box.remove();
      if (a === "copy") {
        var txt = "Little bus settings: " + F.map(function (f) { return f[0] + "=" + CFG[f[0]]; }).join(", ");
        var done = function () { e.target.textContent = "Copied"; setTimeout(function () { e.target.textContent = "Copy my settings"; }, 1800); };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done, function () { prompt("Copy this:", txt); });
        else prompt("Copy this:", txt);
      }
    });
    show(); document.body.appendChild(box);
  }

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) { if (run) { run.stop(); due = true; } }   // the phone switched apps mid-drive: a new drive comes when you're back
    else if (due) { due = false; timer = setTimeout(function () { if (ok() && onTime() && !run) start(); else schedule(); }, rnd(1200, 2500)); }
  });
  if (RM.addEventListener) RM.addEventListener("change", function () { if (rm() && run) run.stop(); schedule(); });
  // safety net: if a drive ever stops drawing, or the next one never turns up, sort it out
  setInterval(function () {
    if (document.hidden) return;
    if (run && performance.now() - (run.lf || 0) > 4000) { try { run.stop(); } catch (e) {} run = null; soonNext = true; schedule(); return; }
    if (!run && ok() && onTime() && nextAt && Date.now() > nextAt + 8000) start();
  }, 4000);
  // the tiles move when the site's tab changes or the window is resized, so that drive ends (the countdown carries on)
  // switching the site's tabs: the bus stays and finds its way round the new tab's tiles (like after a scroll)
  function reflowSoon() { setTimeout(function () { if (run) run.reflow(); }, 150); }
  document.addEventListener("click", function (e) { if (run && e.target.closest && e.target.closest('[role="tab"]')) reflowSoon(); }, true);
  addEventListener("hashchange", reflowSoon);
  addEventListener("resize", function () { if (run && document.documentElement.clientWidth !== run.w) { run.stop(); schedule(); } });
  if (SET) panel();
  if (/[?&]preview=evs\b/.test(location.search)) {   // a still look at the three emergency vehicles, lights on
    var gal = document.createElement("div"); gal.className = "zb-note"; gal.style.cssText = "position:fixed;left:8px;right:8px;top:120px;z-index:60;background:#f3f4f6;border-radius:12px;padding:10px;pointer-events:none";
    gal.innerHTML = '<svg width="0" height="0" style="position:absolute">' + GLOWS + '</svg>' + ["police", "amb", "fire"].map(function (t) { return '<div style="width:100%;max-width:420px;margin:4px auto">' + evSVG(t).replace('style="overflow:visible"', 'style="overflow:visible;width:100%;height:auto"') + '</div>'; }).join("");
    document.body.appendChild(gal);
    var gf = 0; setInterval(function () { gf ^= 1; gal.querySelectorAll(".zb-fa").forEach(function (x) { x.setAttribute("opacity", gf ? "1" : ".15"); }); gal.querySelectorAll(".zb-fb").forEach(function (x) { x.setAttribute("opacity", gf ? ".15" : "1"); }); }, 250);
  }
  if ((SET || Q) && RM.matches && !CFG.rmOk) {   // tell the owner why nothing shows
    var nt = document.createElement("div"); nt.className = "zb-note"; nt.setAttribute("role", "status");
    nt.textContent = "The little bus is hidden because this phone is set to reduce motion (Android: Remove animations). Open ?bus=settings and turn on the last slider to see it on this phone.";
    document.body.appendChild(nt); setTimeout(function () { nt.remove(); }, 12000);
  }
  schedule(true);
})();
