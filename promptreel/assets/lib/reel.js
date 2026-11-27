// promptreel runtime: turns a scene plan (window.REEL) into an animated blocky 3D set.
// Every frame is a pure function of t, so HyperFrames can seek to any frame.
import { THREE, makeCharacter, hash, smooth, makeEmu, makeRabbit, makeHorse } from "./blocky.js";
import { makeWorld, std, B, put, speckle, clouds, birds } from "./kit.js";

const REEL = window.REEL;
const cl = (x) => Math.min(1, Math.max(0, x));

// ---------- settings ----------
const SETTINGS = {
  field: { top: "#4a86c8", bottom: "#dfe9ec", fog: "#d9e4e8", ground: ["#6f9a43", "40,80,25", "160,200,90"], tuft: "#5f8a36", dress: ["trees", "fences", "hay", "flowers"] },
  camp: { top: "#4a86c8", bottom: "#e2e8e6", fog: "#d9e2e0", ground: ["#7a9a4a", "50,80,30", "170,190,110"], tuft: "#6a8a3e", dress: ["tents", "flags", "barrels", "hay", "trees"] },
  town: { top: "#5f95d6", bottom: "#e4ddcc", fog: "#e0d8c8", ground: ["#a8957a", "90,70,50", "200,180,150"], dress: ["houses", "lamps", "barrels", "carts", "trees"] },
  desert: { top: "#3f8fd8", bottom: "#f1e3c4", fog: "#ead9b8", ground: ["#d9b77a", "150,110,60", "240,220,170"], dress: ["cactus", "rocks"] },
  beach: { top: "#3a8ad8", bottom: "#e6f0f2", fog: "#dce8ea", ground: ["#e2cd96", "160,130,80", "250,240,200"], water: "#3f8fb8", dress: ["palms", "boats", "rocks"] },
  snow: { top: "#7f9fc4", bottom: "#e9eef4", fog: "#dfe6ee", ground: ["#eef2f6", "170,180,200", "255,255,255"], dress: ["pines", "rocks", "houses"] },
  forest: { top: "#4a86c8", bottom: "#d6e6e0", fog: "#b8cfc0", ground: ["#4f7a35", "20,50,15", "120,160,70"], tuft: "#41672b", dress: ["trees", "pines", "rocks"] },
  harbour: { top: "#5a90cc", bottom: "#e0e6ea", fog: "#d4dde4", ground: ["#9a948a", "70,65,60", "190,185,175"], water: "#2f6f98", dress: ["boats", "crates", "barrels", "lamps", "houses"] },
};
const W0 = REEL.world || {};
const SET = SETTINGS[W0.setting] || SETTINGS.field;
const G = makeWorld(document.getElementById("stage"), {
  top: SET.top, bottom: SET.bottom, fog: SET.fog, fogNear: 60, fogFar: 380,
  ground: speckle(SET.ground[0], SET.ground[1], SET.ground[2], 160),
  hemi: ["#fff6e4", "#5a5a40", 1.2], sun: ["#fff3dc", 2.5],
});
const { S, light, look, frame, stand, SHAKES } = G;
const UPDATERS = []; // per-frame animation of set dressing: (t) => void
if (W0.clouds !== false) UPDATERS.push(clouds(S, 12, 85));
if (W0.birds !== false) UPDATERS.push(birds(S, 9, 0, -40));

// action stages: each shot plays at one of these spots, so the background changes between scenes
const STAGES = [[0, 0], [36, -6], [-36, -10], [12, -42], [-22, -40], [42, -38]];
const clearOf = (x, z, r = 10) => STAGES.every(([sx, sz]) => Math.hypot(x - sx, z - sz) > r);

// ---------- set dressing and props ----------
const MAT = {};
const m = (c, o) => (MAT[c + JSON.stringify(o || {})] ||= std(c, o));
const PROP = {
  tree: (g, s = 1) => { put(g, B(0.9 * s, 5.5 * s, 0.9 * s), m("#5a4030"), 0, 2.75 * s, 0); for (let k = 0; k < 6; k++) put(g, B(4 * s, 2.4 * s, 3.8 * s), m(["#3f6a2c", "#4a7a33", "#365e27"][k % 3], { roughness: 1 }), (hash(k + s) - 0.5) * 3.4 * s, (6 + (k % 3) * 1.2) * s, (hash(k * 3 + s) - 0.5) * 3.4 * s); },
  pine: (g, s = 1) => { put(g, B(0.7 * s, 3 * s, 0.7 * s), m("#4e3826"), 0, 1.5 * s, 0); for (let k = 0; k < 4; k++) put(g, B((4 - k * 0.9) * s, 1.4 * s, (4 - k * 0.9) * s), m(["#2f5a34", "#386a3c"][k % 2], { roughness: 1 }), 0, (3 + k * 1.3) * s, 0); },
  palm: (g, s = 1) => { for (let k = 0; k < 6; k++) put(g, B(0.7 * s, 1.9 * s, 0.7 * s), m(k % 2 ? "#7a5a3a" : "#8a6a44"), k * 0.18 * s, (0.95 + k * 1.8) * s, 0);
    for (let k = 0; k < 7; k++) { const l = new THREE.Group(); l.position.set(1.1 * s, 11 * s, 0); l.rotation.y = (k / 7) * 6.283; g.add(l); put(l, B(0.9 * s, 0.15 * s, 4.6 * s), m(["#2f6a2a", "#3a7a30"][k % 2]), 0, 0, 2.2 * s).rotation.x = 0.45; } },
  cactus: (g, s = 1) => { put(g, B(1 * s, 5 * s, 1 * s), m("#4f8a3a"), 0, 2.5 * s, 0); put(g, B(0.7 * s, 2 * s, 0.7 * s), m("#4f8a3a"), 1 * s, 3 * s, 0); put(g, B(0.7 * s, 1.6 * s, 0.7 * s), m("#4f8a3a"), -1 * s, 2.4 * s, 0); },
  rock: (g, s = 1) => { put(g, B(2.6 * s, 1.6 * s, 2.2 * s), m("#8a867c"), 0, 0.8 * s, 0).rotation.y = s; put(g, B(1.4 * s, 1 * s, 1.2 * s), m("#9a958a"), 1.3 * s, 0.5 * s, 0.6 * s); },
  house: (g, s = 1, seed = 0) => { const w = 7 + hash(seed) * 3, wall = m(["#e3dccb", "#d9c9a8", "#c9a98a", "#eae4d8"][seed % 4]), roof = m(["#7a3a2a", "#5a4a3a", "#3a4a5a"][seed % 3]);
    put(g, B(w, 4.2, 6), wall, 0, 2.1, 0); put(g, B(1.4, 2.6, 0.1), m("#5a3a22"), 0, 1.3, 3.02); for (const x of [-w / 3, w / 3]) put(g, B(1.2, 1.1, 0.1), m("#3a4a5a"), x, 2.6, 3.02);
    for (const s2 of [1, -1]) { const r = put(g, B(w + 0.8, 0.3, 4.3), roof, 0, 5.1, s2 * 1.55); r.rotation.x = s2 * 0.6; } put(g, B(0.8, 1.8, 0.8), m("#6a5a4a"), w / 3, 6, -1); },
  tent: (g) => { for (const s of [-1, 1]) { const p = put(g, B(4.6, 0.12, 4.0), m("#efe8d6"), s * 1.35, 1.7, 0); p.rotation.z = s * 0.9; } put(g, B(0.18, 4.4, 0.18), m("#6a4a2a"), 0, 2.2, 2.0); },
  flag: (g, s = 1, seed = 0) => { put(g, B(0.2, 9, 0.2), m("#c9a440", { metalness: 0.5 }), 0, 4.5, 0); const f = new THREE.Group(); f.position.set(0.1, 7.8, 0); g.add(f);
    const cols = [["#c9a440", "#7a1f22"], ["#e8e0c8", "#2c4a8a"], ["#e8e0c8", "#2f6a3a"], ["#7a1f22", "#e8e0c8"]][seed % 4]; cols.forEach((c, j) => put(f, B(3, 1, 0.08), m(c), 1.5, 0.5 - j, 0)); // neutral banners, not national flags
    UPDATERS.push((t) => (f.rotation.y = Math.sin(t * 2.2 + seed) * 0.35)); },
  fence: (g) => { for (let k = 0; k < 5; k++) put(g, B(0.25, 1.6, 0.25), m("#7a5a3a"), k * 1.6 - 3.2, 0.8, 0); for (const y of [0.6, 1.2]) put(g, B(7, 0.18, 0.12), m("#8a6a44"), 0, y, 0); },
  hay: (g) => { put(g, B(1.8, 1.2, 1.2), m("#d6b85a"), 0, 0.6, 0); put(g, B(1.8, 1.2, 1.2), m("#cfae4e"), 0.4, 1.8, 0.1); },
  barrel: (g) => { put(g, new THREE.CylinderGeometry(0.6, 0.6, 1.3, 12), m("#7a5230"), 0, 0.65, 0); put(g, new THREE.CylinderGeometry(0.62, 0.62, 0.1, 12), m("#3a3a3a"), 0, 1.0, 0); },
  crate: (g) => { put(g, B(1.3, 1.3, 1.3), m("#a07a48"), 0, 0.65, 0); put(g, B(1.0, 1.0, 1.0), m("#8a6a3e"), 0.3, 1.8, 0.1); },
  cart: (g) => { put(g, B(1.8, 0.6, 2.6), m("#7b5636"), 0, 1.0, 0); for (const dx of [-1.0, 1.0]) put(g, new THREE.CylinderGeometry(0.7, 0.7, 0.15, 12), m("#3b2a1a"), dx, 0.7, 0).rotation.z = Math.PI / 2;
    for (let k = 0; k < 3; k++) put(g, B(0.7, 0.5, 0.7), m(["#c9b27c", "#a88a55", "#d6c08a"][k]), -0.4 + k * 0.4, 1.55, -0.6 + k * 0.5); },
  lamp: (g) => { put(g, B(0.25, 5, 0.25), m("#2a2a2a"), 0, 2.5, 0); put(g, B(0.7, 0.8, 0.7), m("#f4d27a", { emissive: "#c88a2a", emissiveIntensity: 0.8 }), 0, 5.2, 0); },
  boat: (g, s = 1) => { put(g, B(3 * s, 1.2 * s, 8 * s), m("#6a4428"), 0, 0.4, 0); put(g, B(0.3, 7 * s, 0.3), m("#5a3a22"), 0, 4, 0); const sail = put(g, B(0.1, 4.5 * s, 3.5 * s), m("#f2ecdc"), 0.2, 4.6, 0.4); UPDATERS.push((t) => (sail.rotation.y = Math.sin(t * 0.8 + s) * 0.1)); },
  flowers: (g, s = 1, seed = 0) => { for (let k = 0; k < 9; k++) put(g, B(0.3, 0.25, 0.3), m(["#f4e04a", "#ffffff", "#e8607a", "#a77ae0"][(k + seed) % 4]), (hash(k + seed) - 0.5) * 4, 0.4, (hash(k * 3 + seed) - 0.5) * 4, false); },
  table: (g) => { put(g, B(4, 0.25, 2), m("#8a6440"), 0, 2.2, 0); for (const [x, z] of [[-1.7, -0.8], [1.7, -0.8], [-1.7, 0.8], [1.7, 0.8]]) put(g, B(0.25, 2.1, 0.25), m("#6a4428"), x, 1.05, z); put(g, B(4.1, 0.05, 2.1), m("#f2ecdc"), 0, 2.35, 0); },
  cannon: (g) => { put(g, B(0.6, 0.6, 3.2), m("#2a2a2a", { metalness: 0.4 }), 0, 1.5, 0.4).rotation.x = -0.25; for (const dx of [-0.7, 0.7]) put(g, new THREE.CylinderGeometry(0.9, 0.9, 0.2, 12), m("#5a3a22"), dx, 0.9, 0).rotation.z = Math.PI / 2; },
  campfire: (g) => { for (let k = 0; k < 4; k++) put(g, B(0.3, 0.3, 1.8), m("#4a3020"), 0, 0.2, 0).rotation.y = k * 0.8;
    const fl = put(g, B(0.8, 1.2, 0.8), new THREE.MeshBasicMaterial({ color: "#ffa23a" }), 0, 0.9, 0, false); UPDATERS.push((t) => { fl.scale.set(1, 0.8 + 0.35 * Math.abs(Math.sin(t * 9)), 1); fl.rotation.y = t * 2; }); },
  sign: (g) => { put(g, B(0.25, 3, 0.25), m("#6a4428"), 0, 1.5, 0); put(g, B(2.6, 1.3, 0.15), m("#e8dcbc"), 0, 3, 0); },
  bell: (g) => { put(g, B(3, 0.3, 0.3), m("#5a3a22"), 0, 5, 0); for (const x of [-1.4, 1.4]) put(g, B(0.3, 5, 0.3), m("#5a3a22"), x, 2.5, 0); const b = put(g, new THREE.CylinderGeometry(0.4, 0.9, 1.3, 12), m("#c9a440", { metalness: 0.6, roughness: 0.4 }), 0, 4.1, 0); UPDATERS.push((t) => (b.rotation.z = Math.sin(t * 3) * 0.2)); },
  crops: (g) => { for (let r = 0; r < 4; r++) for (let k = 0; k < 7; k++) put(g, B(0.9, 0.6, 0.9), m(["#4f8a3a", "#5d9a42"][(r + k) % 2]), k * 1.4 - 4.2, 0.3, r * 1.6 - 2.4); },
  chest: (g) => { put(g, B(1.6, 1, 1), m("#6a4428"), 0, 0.5, 0); put(g, B(1.65, 0.15, 1.05), m("#c9a440", { metalness: 0.6 }), 0, 0.8, 0); },
  throne: (g) => { put(g, B(1.8, 1, 1.6), m("#8a1a2a"), 0, 0.5, 0); put(g, B(1.8, 3, 0.3), m("#c9a440", { metalness: 0.5 }), 0, 2, -0.7); },
};
const ALIAS = { trees: "tree", pines: "pine", palms: "palm", rocks: "rock", houses: "house", tents: "tent", flags: "flag", fences: "fence", barrels: "barrel", crates: "crate", carts: "cart", lamps: "lamp", boats: "boat", flagpole: "flag" };
const place = (kind, x, z, s = 1, ry = 0, seed = 0) => { const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = ry; S.add(g); (PROP[ALIAS[kind] || kind] || PROP.crate)(g, s, seed); return g; };

const dressing = [...new Set([...(SET.dress || []), ...(W0.dressing || [])])];
const WATERZ = -78;
if (SET.water) { const w = put(S, new THREE.PlaneGeometry(1400, 600), new THREE.MeshStandardMaterial({ color: SET.water, roughness: 0.25, metalness: 0.2 }), 0, 0.06, WATERZ - 300, false); w.rotation.x = -Math.PI / 2; }
dressing.forEach((kind, d) => {
  const k = ALIAS[kind] || kind, big = ["tree", "pine", "palm", "house"].includes(k), n = big ? 26 : k === "boat" ? 6 : 16;
  for (let i = 0; i < n; i++) {
    const seed = d * 100 + i; let x = (hash(seed * 1.7) - 0.5) * 150, z = 24 - hash(seed * 2.3) * 100;
    if (k === "boat") { if (!SET.water) continue; x = (hash(seed) - 0.5) * 120; z = WATERZ - 8 - hash(seed * 3) * 30; place(k, x, z, 1, hash(seed) * 6, seed); continue; }
    if (SET.water && z < WATERZ + 4) z = WATERZ + 4 + hash(seed * 5) * 20;
    if (!clearOf(x, z, big ? 12 : 9)) continue;
    place(k, x, z, big ? 0.9 + hash(seed * 4) * 0.6 : 1, hash(seed * 7) * 6.28, seed);
  }
});
if (SET.tuft) { const N = 2600, im = new THREE.InstancedMesh(new THREE.BoxGeometry(0.16, 0.7, 0.16), std(SET.tuft, { roughness: 1 }), N), mm = new THREE.Matrix4();
  for (let i = 0; i < N; i++) { mm.makeScale(1, 0.6 + hash(i * 3) * 0.8, 1); mm.setPosition((hash(i * 1.7) - 0.5) * 170, 0.3, 30 - hash(i * 2.3) * 120); im.setMatrixAt(i, mm); } S.add(im); }
for (let k = 0; k < 9; k++) put(S, B(110 + hash(k) * 60, 16 + hash(k * 2) * 12, 30), std(["#5e7a5a", "#6a8664", "#567050"][k % 3], { fog: false }), -340 + k * 85, 4, -380 - hash(k) * 30, false);

// ---------- characters ----------
const HATS = {
  top_hat: (n, c) => { put(n, B(1.5, 0.12, 1.5), m(c), 0, 1.33, 0); put(n, B(1.05, 1.1, 1.05), m(c), 0, 1.9, 0); },
  helmet: (n, c) => { put(n, B(1.35, 0.55, 1.35), m(c, { metalness: 0.4 }), 0, 1.4, 0); put(n, B(1.6, 0.08, 1.6), m(c, { metalness: 0.4 }), 0, 1.15, 0); },
  crown: (n) => { put(n, B(1.25, 0.35, 1.25), m("#d9b23a", { metalness: 0.7, roughness: 0.3 }), 0, 1.45, 0); for (const [x, z] of [[-0.5, 0.5], [0.5, 0.5], [0, 0.5], [-0.5, -0.5], [0.5, -0.5]]) put(n, B(0.18, 0.3, 0.18), m("#d9b23a", { metalness: 0.7 }), x, 1.75, z); },
  bearskin: (n) => put(n, B(1.4, 1.9, 1.4), m("#151212", { roughness: 1 }), 0, 1.9, 0),
};
const HOLD = {
  sword: (a) => put(a, B(0.1, 0.1, 2.2), m("#c8ccd4", { metalness: 0.8, roughness: 0.3 }), 0, -2.2, 1.0),
  flag: (a) => { put(a, B(0.12, 0.12, 4), m("#6a4428"), 0, -2.2, 0.6).rotation.x = -1.2; put(a, B(0.06, 1.2, 1.8), m("#c8102e"), 0, -0.6, 2.0); },
  lantern: (a) => put(a, B(0.5, 0.6, 0.5), m("#f4d27a", { emissive: "#c88a2a", emissiveIntensity: 0.9 }), 0, -2.6, 0),
  book: (a) => put(a, B(0.2, 0.8, 0.6), m("#7a2a22"), 0, -2.3, 0.3),
};
const BUILTIN_HATS = ["slouch", "officer", "bicorne", "bun", "cap", "kerchief"], BUILTIN_HOLD = ["rifle", "whip", "briefcase"];
function person(o, seed = 0) {
  const opts = { skin: o.skin || "#e2b48a", hair: o.hair || "#2a211b", shirt: o.shirt || "#3d4f6e", collar: o.collar, pants: o.pants || "#3a3530", shoes: o.shoes,
    hatColor: o.hat_color, beard: o.beard || undefined, glasses: !!o.glasses, dress: o.dress || undefined, apron: o.apron || undefined, belt: o.belt || undefined };
  if (BUILTIN_HATS.includes(o.hat)) opts.hat = o.hat;
  if (BUILTIN_HOLD.includes(o.holding)) opts[o.holding] = true;
  const c = makeCharacter(opts);
  if (HATS[o.hat]) HATS[o.hat](c.parts.neck, o.hat_color || "#1a1a1a");
  if (HOLD[o.holding]) HOLD[o.holding](c.parts.armR);
  const stool = put(S, B(1.6, 1.0, 1.4), m("#7a5a3a"), 0, 0.5, 0); stool.visible = false;
  c.root.scale.setScalar(o.scale || 1); S.add(c.root); c.root.visible = false; c.stool = stool; c.seed = seed; return c;
}
const CAST = {}; (REEL.characters || []).forEach((o, i) => (CAST[o.id] = person(o, i)));
const OUTFITS = {
  villagers: [["#e2b48a", "#1c1714", "#8a3b2f", "#3a3530"], ["#d9a77c", "#2a211b", "#c9b48a", "#4a3f33"], ["#e8bd95", "#141010", "#5b5d48", "#2e2b26"], ["#dcae84", "#d8d4cc", "#7b6a8f", "#3a3530"]],
  townsfolk: [["#e2b48a", "#1c1714", "#3d4f6e", "#3a3530"], ["#d9a77c", "#2a211b", "#e9e2d1", "#1f2b45"], ["#e8bd95", "#141010", "#6e2e24", "#2c2a28"], ["#c98f62", "#2a211b", "#4a6a5a", "#2e2b26"]],
  soldiers: [["#e0b08a", "#2a211b", "#25366b", "#f0ece0"], ["#efc9a4", "#2a211b", "#25366b", "#f0ece0"], ["#d39a6c", "#2a211b", "#25366b", "#f0ece0"]],
  sailors: [["#e0b08a", "#2a211b", "#f2f2ee", "#1f2b45"], ["#d39a6c", "#2a211b", "#2c4a8a", "#f2f2ee"]],
};
const soldier = W0.extras_style === "soldiers", style = OUTFITS[W0.extras_style] || OUTFITS.villagers;
const EXTRAS = [];
for (let i = 0; i < Math.min(30, W0.extras ?? 10); i++) { const [skin, hair, shirt, pants] = style[i % style.length];
  EXTRAS.push(person({ skin, hair, shirt: W0.extras_color || shirt, pants, hat: soldier || i % 3 === 0 ? "cap" : undefined, hat_color: soldier ? "#1a1a1a" : "#6a5236", holding: soldier ? "rifle" : undefined, scale: i % 7 === 3 && !soldier ? 0.7 : 1 }, 50 + i)); }

// ---------- animals ----------
function quad(kind, color, seed) {
  const P = { pig: { c: "#e8a8a0", body: [1.4, 1.1, 2.0], head: [0.9, 0.8, 0.7], h: 1.2 }, dog: { c: "#a8764a", body: [0.9, 0.8, 1.8], head: [0.7, 0.7, 0.8], h: 1.5 },
    sheep: { c: "#f2efe6", body: [1.5, 1.3, 2.0], head: [0.6, 0.7, 0.8], h: 1.5 }, cow: { c: "#f2efe6", body: [1.8, 1.6, 3.2], head: [1.0, 1.0, 1.2], h: 2.6 } }[kind];
  const col = color || P.c, root = new THREE.Group(), body = new THREE.Group(); root.add(body); body.position.y = P.h + P.body[1] / 2 - 0.2;
  put(body, B(...P.body), m(col), 0, 0, 0); const head = new THREE.Group(); head.position.set(0, P.body[1] * 0.35, P.body[2] / 2 + P.head[2] / 2 - 0.1); body.add(head);
  put(head, B(...P.head), m(kind === "sheep" ? "#3a3530" : col), 0, 0, 0);
  for (const x of [-0.2, 0.2]) put(head, B(0.1, 0.12, 0.05), m("#111"), x * P.head[0] * 2, 0.15, P.head[2] / 2 + 0.01);
  if (kind === "pig") { put(head, B(0.45, 0.32, 0.15), m("#d88a84"), 0, -0.1, P.head[2] / 2 + 0.06); for (const x of [-0.3, 0.3]) put(head, B(0.25, 0.25, 0.08), m("#d88a84"), x, 0.45, 0); }
  if (kind === "cow") { for (let k = 0; k < 4; k++) put(body, B(0.7, 0.6, 0.8), m("#2a2420"), (hash(k + seed) - 0.5) * 1.6, 0.4 + hash(k) * 0.4, (hash(k * 3) - 0.5) * 2.4); for (const x of [-0.45, 0.45]) put(head, B(0.12, 0.35, 0.12), m("#e8e0d0"), x, 0.65, -0.1); }
  if (kind === "dog") { const tail = put(body, B(0.15, 0.15, 0.8), m(col), 0, 0.35, -1.1); tail.rotation.x = -0.6; UPDATERS.push((t) => (tail.rotation.y = Math.sin(t * 14 + seed) * 0.5)); }
  const legs = []; for (const [x, z] of [[-0.4, 0.6], [0.4, 0.6], [-0.4, -0.6], [0.4, -0.6]]) { const l = new THREE.Group(); l.position.set(x * P.body[0], P.h, z * P.body[2]);
    put(l, B(0.3, P.h, 0.3), m(kind === "sheep" ? "#3a3530" : col), 0, -P.h / 2, 0); root.add(l); legs.push(l); }
  const by = body.position.y;
  return { root, pose: (e) => { root.position.set(e.pos[0], 0, e.pos[1]); root.rotation.set(0, e.yaw, 0); legs.forEach((l, i) => (l.rotation.x = Math.sin(e.phase + (i === 0 || i === 3 ? 0 : Math.PI)) * 0.7 * e.run));
    body.position.y = by + Math.abs(Math.sin(e.phase)) * 0.15 * e.run; head.rotation.x = (e.peck || 0) * 0.7; } };
}
function chicken(color, seed) {
  const root = new THREE.Group(), b = new THREE.Group(); root.add(b); b.position.y = 0.9; const c = color || ["#f4f0e4", "#c87a3a", "#3a2a1a"][seed % 3];
  put(b, B(0.8, 0.8, 1.0), m(c), 0, 0, 0); const head = new THREE.Group(); head.position.set(0, 0.6, 0.45); b.add(head); put(head, B(0.45, 0.5, 0.45), m(c), 0, 0, 0);
  put(head, B(0.15, 0.12, 0.25), m("#e8a02a"), 0, -0.05, 0.3); put(head, B(0.1, 0.25, 0.25), m("#d8302a"), 0, 0.33, 0); put(b, B(0.5, 0.6, 0.2), m(c), 0, 0.3, -0.55).rotation.x = -0.5;
  const legs = []; for (const x of [-0.18, 0.18]) { const l = new THREE.Group(); l.position.set(x, 0.55, 0); put(l, B(0.1, 0.55, 0.1), m("#e8a02a"), 0, -0.27, 0); root.add(l); legs.push(l); }
  return { root, pose: (e) => { root.position.set(e.pos[0], 0, e.pos[1]); root.rotation.set(0, e.yaw, 0); legs[0].rotation.x = Math.sin(e.phase) * 0.8 * e.run; legs[1].rotation.x = -legs[0].rotation.x;
    head.rotation.x = (e.peck || 0) * 1.0; b.position.y = 0.9 + Math.abs(Math.sin(e.phase)) * 0.1 * e.run; } };
}
function animal(kind, color, seed) {
  if (kind === "emu") { const a = makeEmu(seed); return { root: a.root, pose: (e) => a.pose(e) }; }
  if (kind === "rabbit") { const a = makeRabbit(seed); return { root: a.root, pose: (e) => a.pose({ pos: e.pos, yaw: e.yaw, phase: e.phase, hop: e.run }) }; }
  if (kind === "horse") { const a = makeHorse(color || ["#5a3a22", "#2a1a10", "#c9b48a"][seed % 3]); return { root: a.root, pose: (e) => a.pose(e) }; }
  if (kind === "chicken") return chicken(color, seed);
  return quad(["pig", "dog", "sheep", "cow"].includes(kind) ? kind : "pig", color, seed);
}
const MAXN = { horse: 10, cow: 12, emu: 60, sheep: 40, pig: 40, dog: 20, chicken: 80, rabbit: 140 };
const HERDS = {};
for (const a of REEL.animals || []) {
  const need = Math.max(1, ...REEL.shots.filter((s) => s.herd && s.herd.animal === a.id).map((s) => s.herd.count || 1));
  const n = Math.min(need, MAXN[a.kind] || 40);
  HERDS[a.id] = { kind: a.kind, list: Array.from({ length: n }, (_, i) => { const x = animal(a.kind, a.color, i); x.root.visible = false; S.add(x.root); return x; }) };
}

// ---------- per-shot props and effects ----------
const SLOTS = [[-7.5, -6], [7.5, -6], [-11, -2.5], [11, -2.5], [0, -11], [-4.5, -12.5], [4.5, -12.5], [-12, -9], [12, -9], [0, -15]];
const CASTPOS = { center: [0, 0], left: [-2.8, 0.4], right: [2.8, 0.4], back_left: [-4.5, -4], back_right: [4.5, -4], front: [0, 2.6] };
REEL.shots.forEach((s, i) => { const [sx, sz] = STAGES[s.location % STAGES.length], taken = (s.cast || []).map((c) => CASTPOS[c.spot] || CASTPOS.center);
  const free = SLOTS.filter(([x, z]) => taken.every(([cx, cz]) => Math.hypot(x - cx, z - cz) > 3.5));
  s._props = (s.props || []).slice(0, free.length).map((k, j) => { const g = place(k === "boat" ? "crate" : k, sx + free[j][0], sz + free[j][1], 1, (hash(i * 9 + j) - 0.5) * 0.8, i * 10 + j); g.visible = false; return g; }); });
const PUFF = new THREE.IcosahedronGeometry(1, 0);
const smoke = Array.from({ length: 26 }, (_, i) => { const p = put(S, PUFF, new THREE.MeshStandardMaterial({ color: i % 3 ? "#9a948c" : "#c8c2b8", roughness: 1, flatShading: true }), 0, 0, 0, false); p.visible = false; return p; });
const fire = put(S, new THREE.IcosahedronGeometry(1, 1), new THREE.MeshBasicMaterial({ color: "#ffb347" }), 0, 0, 0, false); fire.visible = false;
const PART = 900, parts = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ color: "#ffffff" }), PART); parts.visible = false; parts.frustumCulled = false; S.add(parts);
const pm = new THREE.Matrix4(), pc = new THREE.Color(), pv = new THREE.Vector3(), pq = new THREE.Quaternion(), pe = new THREE.Euler();
function particles(kind, t, cx, cz) {
  parts.visible = true; parts.material.color.set(kind === "rain" ? "#a8c0d8" : "#ffffff");
  const sc = kind === "rain" ? [0.05, 0.9, 0.05] : kind === "snow" ? [0.18, 0.18, 0.18] : [0.35, 0.05, 0.35], sp = kind === "rain" ? 28 : kind === "snow" ? 2.5 : 4;
  for (let i = 0; i < PART; i++) { const x = cx + (hash(i * 1.3) - 0.5) * 60 + (kind === "snow" ? Math.sin(t + i) * 0.6 : 0), z = cz + 10 - hash(i * 2.1) * 50, y = 30 - ((hash(i * 3.7) * 30 + t * sp) % 30);
    pq.setFromEuler(pe.set(kind === "confetti" ? t * 3 + i : 0, kind === "confetti" ? t * 2 + i : 0, 0)); pm.compose(pv.set(x, y, z), pq, new THREE.Vector3(...sc)); parts.setMatrixAt(i, pm);
    if (kind === "confetti") parts.setColorAt(i, pc.set(["#f4e04a", "#e8607a", "#4ab0e8", "#7ad05a"][i % 4])); else parts.setColorAt(i, pc.set("#ffffff")); }
  parts.instanceMatrix.needsUpdate = true; if (parts.instanceColor) parts.instanceColor.needsUpdate = true;
}

// ---------- cast actions ----------
const SPOT = { center: [0, 0], left: [-2.8, 0.4], right: [2.8, 0.4], back_left: [-4.5, -4], back_right: [4.5, -4], front: [0, 2.6] };
function act(c, a, u, d, t, x, z, yaw0, i, mood) {
  const k = cl(u / Math.max(0.5, d)), M = (dflt) => ({ mood: mood || dflt });
  switch (a) {
    case "walk": { const px = x - 3 + 6 * k; stand(c, px, z, Math.PI / 2, { walkPhase: u * 8, walkAmt: 0.9, ...M("normal") }); return [px, z]; }
    case "run": { const px = x - 8 + 16 * k; stand(c, px, z, Math.PI / 2, { walkPhase: u * 15, walkAmt: 1.3, lean: 0.25, armR: -0.3, armL: -0.3, ...M("shock") }); return [px, z]; }
    case "march": { const pz = z - 3 + 4 * k; stand(c, x, pz, 0, { walkPhase: u * 8, walkAmt: 0.8, ...M("normal") }); return [x, pz]; }
    case "talk": stand(c, x, z, yaw0, { mouth: Math.abs(Math.sin(t * 9 + i)) * (Math.sin(t * 1.7 + i) > -0.3 ? 1 : 0), armR: Math.sin(t * 2.5 + i) * 0.3 - 0.5, armRz: 0.2, ...M("normal") }); break;
    case "cheer": stand(c, x, z, yaw0, { armL: -2.6 + Math.sin(t * 7 + i) * 0.3, armR: -2.6 + Math.cos(t * 7 + i) * 0.3, armLz: -0.3, armRz: 0.3, rootY: Math.abs(Math.sin(t * 5 + i)) * 0.25, ...M("smile") }); break;
    case "celebrate": stand(c, x, z, yaw0, { armL: -2.8, armR: -2.8, armLz: -0.4, armRz: 0.4, rootY: Math.abs(Math.sin(t * 6 + i)) * 0.7, ...M("smile") }); break;
    case "panic": stand(c, x, z, yaw0, { armR: -2.4 + Math.sin(t * 13) * 0.5, armL: -2.2 + Math.cos(t * 11) * 0.5, armRz: 0.4, armLz: -0.4, lean: -0.1 + Math.sin(t * 7) * 0.06, headYaw: Math.sin(t * 6) * 0.4, ...M("shock") }); break;
    case "point": stand(c, x, z, yaw0, { armR: -1.6, armRz: 0.1, headYaw: 0.2, ...M("normal") }); break;
    case "fight": stand(c, x, z, yaw0, { armR: -1.5 - Math.max(0, Math.sin(t * 8 + i)) * 0.4, armL: -1.5 - Math.max(0, Math.sin(t * 8 + i + 3)) * 0.4, lean: 0.12, ...M("shock") }); break;
    case "sit": c.stool.visible = true; c.stool.position.set(x, 0.5, z - 0.35); stand(c, x, z, yaw0, { sit: 1, ...M("normal") }); break;
    case "fall": { const f = smooth(cl((u - 0.3) / 0.45)); stand(c, x, z, yaw0, { rootPitch: (-Math.PI / 2) * f, rootY: 0.4 * f, armR: -2.0 * f, armL: -1.6 * f, ...M("shock") }); break; }
    case "sleep": stand(c, x, z, yaw0, { rootPitch: -Math.PI / 2, rootY: 0.4, blink: true, breath: Math.sin(t * 1.5) * 0.04, ...M("normal") }); break;
    case "sad": stand(c, x, z, yaw0, { headPitch: 0.18, armR: 0.05, armL: 0.05, ...M("sad") }); break;
    default: stand(c, x, z, yaw0, { ...M("normal") });
  }
  return [x, z];
}
function herd(id, a, u, t, cx, cz, hero, count) {
  const list = HERDS[id]?.list; if (!list) return;
  const n = Math.min(count || 1, list.length);
  for (let i = 0; i < n; i++) {
    const A = list[i], ang = hash(i * 7.3) * 6.283, r = 3.5 + hash(i * 5.1) * 9, [hx, hz] = hero; A.root.visible = true;
    let x, z, yaw, run = 0, peck = 0, ph = t * 3 + i;
    if (a === "run") { x = cx - 14 + ((u * 6 + hash(i) * 10) % 28); z = cz + (hash(i * 3) - 0.5) * 8; yaw = Math.PI / 2; run = 1; ph = t * 14 + i * 1.7; }
    else if (a === "chase") { x = hx - 2.5 - hash(i) * 10; z = hz + (hash(i * 3) - 0.5) * 6; yaw = Math.PI / 2; run = 1; ph = t * 14 + i * 1.7; }
    else if (a === "swarm" || a === "flee") { const e = smooth(cl(u / 1.6)), sw = a === "swarm", r0 = sw ? 16 + hash(i) * 6 : 0.8 + hash(i) * 1.5, r1 = sw ? 1.2 + hash(i * 5) * 2.6 : 18 + hash(i) * 8, rr = r0 + (r1 - r0) * e;
      x = hx + Math.cos(ang) * rr; z = hz + Math.sin(ang) * rr * 0.8; yaw = Math.atan2(Math.cos(ang), Math.sin(ang)) + (sw ? Math.PI : 0); run = e < 1 ? 1 : 0.2; ph = t * 14 + i; }
    else { x = cx + Math.cos(ang) * r; z = cz + Math.sin(ang) * r * 0.7 - 1; yaw = hash(i * 3) * 6.28 + Math.sin(t * 0.4 + i) * 0.4; peck = a === "graze" ? Math.max(0, Math.sin(t * 1.3 + i * 2)) : 0; }
    A.pose({ pos: [x, z], yaw, phase: ph, run, peck });
  }
}

// ---------- camera ----------
// [distance, height, look-at height]
const FRAME = { establishing: [44, 19, 2], wide: [22, 7, 3], medium: [13, 4.8, 3.4], closeup: [8, 3.9, 4.1], low_hero: [9, 1.3, 4.6], overhead: [17, 13, 2], over_shoulder: [7, 5.2, 4.2] };
function camAz(s, i, k) { // horizontal camera angle for this shot (the lead character turns to face it)
  const mv = s.move || "static"; let az = (hash(i * 3.1) - 0.5) * 0.9;
  if (mv === "pan_left") az += 0.35 * k; else if (mv === "pan_right") az -= 0.35 * k; else if (mv === "orbit") az += 0.8 * k - 0.4;
  return az;
}
function camera(s, i, k, focus, hero2) {
  let [dist, h, ly] = FRAME[s.camera] || FRAME.medium; const az = camAz(s, i, k), mv = s.move || "static";
  if (mv === "push_in") dist *= 1 - 0.2 * k; else if (mv === "pull_out") dist *= 0.75 + 0.3 * k; else if (mv === "static") dist *= 1 - 0.04 * k;
  if (mv === "shake") SHAKES.push([s.t0, 0.25, s.t1 - s.t0, 33]);
  const [fx, fz] = focus;
  if (s.camera === "over_shoulder" && hero2) { const [bx, bz] = hero2, dx = fx - bx, dz = fz - bz, L = Math.hypot(dx, dz) || 1; look([bx - (dx / L) * 2.6 + 1.2, h, bz - (dz / L) * 2.6 + 2], [fx, ly, fz]); return; }
  look([fx + Math.sin(az) * dist, h, fz + Math.cos(az) * dist], [fx, ly, fz]);
}

// ---------- frame ----------
const ALL = [...Object.values(CAST), ...EXTRAS];
function renderAt(t) {
  frame(t); UPDATERS.forEach((f) => f(t));
  ALL.forEach((c) => { c.root.visible = false; c.stool.visible = false; });
  Object.values(HERDS).forEach((h) => h.list.forEach((a) => (a.root.visible = false)));
  REEL.shots.forEach((s) => s._props.forEach((g) => (g.visible = false)));
  smoke.forEach((p) => (p.visible = false)); fire.visible = false; parts.visible = false;
  let i = REEL.shots.findIndex((s) => t < s.t1); if (i < 0) i = REEL.shots.length - 1;
  const s = REEL.shots[i], u = Math.max(0, t - s.t0), d = s.t1 - s.t0, k = smooth(cl(u / d)), [cx, cz] = STAGES[s.location % STAGES.length];
  s._props.forEach((g) => (g.visible = true));
  // background extras around this stage: some chat, some stroll past
  EXTRAS.forEach((c, j) => { const a = hash(j * 4.7 + s.location) * Math.PI - Math.PI, r = 9 + hash(j * 2.9) * 8, x = cx + Math.cos(a) * r * 1.3, z = cz + Math.sin(a) * r * 0.8 - 2;
    if (j % 3 === 0) { const w = ((t * 1.6 + hash(j) * 20) % 20) - 10; stand(c, x + w, z, Math.PI / 2, { walkPhase: t * 8 + j, walkAmt: 0.8 }); }
    else stand(c, x, z, Math.atan2(cx - x, cz - z) + Math.sin(t * 0.5 + j) * 0.3, { mouth: j % 2 ? Math.abs(Math.sin(t * 8 + j)) * (Math.sin(t * 1.3 + j) > 0 ? 1 : 0) : 0, headYaw: Math.sin(t * 0.7 + j) * 0.25 }); });
  const used = {}; let hero = [cx, cz], hero2 = null;
  (s.cast || []).forEach((cm, j) => { const c = CAST[cm.who]; if (!c) return; const key = cm.spot || "center", sp = SPOT[key] || SPOT.center, n = (used[key] = (used[key] || 0) + 1) - 1;
    const x = cx + sp[0] + n * 2.2, z = cz + sp[1] + n * 0.6, yaw0 = j === 0 ? camAz(s, i, k) * 0.85 : Math.max(-0.5, Math.min(0.5, -sp[0] * 0.1)) + (hash(i + j) - 0.5) * 0.3;
    const p = act(c, cm.action, u, d, t, x, z, yaw0, j, cm.mood); if (j === 0) hero = p; else if (j === 1) hero2 = p; });
  if (s.herd) herd(s.herd.animal, s.herd.action, u, t, cx, cz, hero, s.herd.count);
  const far = s.camera === "establishing" || s.camera === "wide", fx = far ? (hero[0] + cx) / 2 : hero[0], fz = far ? (hero[1] + cz) / 2 : hero[1];
  const ef = s.effect || "none";
  if (ef === "explosion" && u < 0.7) SHAKES.push([s.t0, 0.5, 0.7, 29]);
  camera(s, i, k, [fx, fz], hero2);
  if (ef === "smoke" || ef === "explosion") { const boom = ef === "explosion";
    smoke.forEach((p, j) => { p.visible = true; const a = (j / smoke.length) * 6.283, e = boom ? smooth(cl(u / 1.2)) : 1, rise = boom ? 0 : (t * 0.8 + hash(j) * 8) % 8;
      p.position.set(cx + (boom ? Math.cos(a) * (2 + 7 * e) : -6 + hash(j) * 3 + Math.sin(t + j) * 0.5), boom ? 1 + hash(j) * 5 * e : 1 + rise * 1.6, cz - 16 + (boom ? Math.sin(a) * 4 * e : hash(j * 3) * 3));
      p.scale.setScalar(boom ? 1 + 2.2 * e : 0.5 + rise * 0.25); p.rotation.set(t * 0.2 + j, t * 0.1, 0); });
    if (boom && u < 0.5) { fire.visible = true; fire.position.set(cx, 2, cz - 16); fire.scale.setScalar(1 + 8 * u); } }
  if (ef === "rain" || ef === "snow" || ef === "confetti") particles(ef, t, fx, fz);
  light(fx, fz, ef === "night" ? 0.22 : 1, ef === "dusk" ? 0.6 : 0, ef === "night" ? 3 : 0);
  G.render();
}
window.addEventListener("hf-seek", (e) => renderAt(e.detail.time));
renderAt(window.__hfThreeTime || 0);
