// Blocky 3D characters, animals and set pieces with rounded edges (RBox). Every frame is a pure function of t.
import * as THREE from "./three.module.min.js";

// ---------- rounded box: soft bevelled edges with smooth normals (replaces sharp BoxGeometry) ----------
const RB_CACHE = new Map();
export class RBox extends THREE.BufferGeometry {
  constructor(w = 1, h = 1, d = 1, rad) {
    super(); const r = Math.min(rad ?? 0.16, Math.min(w, h, d) * 0.22); const key = [w, h, d, r].map((v) => v.toFixed(4)).join();
    let src = RB_CACHE.get(key);
    if (!src) { src = new THREE.BoxGeometry(1, 1, 1, 4, 4, 4); const pos = src.attributes.position, nor = src.attributes.normal, hv = [w / 2, h / 2, d / 2], v = new THREE.Vector3(), q = new THREE.Vector3();
      for (let i = 0; i < pos.count; i++) { const c = [pos.getX(i), pos.getY(i), pos.getZ(i)].map((u, a) => { const m = Math.abs(u); return Math.sign(u) * (m > 0.4 ? hv[a] : m > 0.1 ? hv[a] - r : 0); });
        const inner = c.map((u, a) => Math.max(-(hv[a] - r), Math.min(hv[a] - r, u))); v.set(c[0] - inner[0], c[1] - inner[1], c[2] - inner[2]);
        if (v.lengthSq() < 1e-10) v.set(nor.getX(i), nor.getY(i), nor.getZ(i)); v.normalize(); q.set(inner[0], inner[1], inner[2]).addScaledVector(v, r);
        pos.setXYZ(i, q.x, q.y, q.z); nor.setXYZ(i, v.x, v.y, v.z); }
      src.computeBoundingBox(); src.computeBoundingSphere(); RB_CACHE.set(key, src); }
    this.copy(src); this.parameters = { width: w, height: h, depth: d };
  }
}

// ---------- time helpers ----------
export const smooth = (x) => x * x * (3 - 2 * x);
export function keys(list, t) { // [[t, value], ...] -> eased value at t (numbers or arrays)
  if (t <= list[0][0]) return list[0][1];
  for (let i = 1; i < list.length; i++) {
    const [t1, v1] = list[i], [t0, v0] = list[i - 1];
    if (t <= t1) {
      const k = smooth((t - t0) / Math.max(1e-6, t1 - t0));
      return Array.isArray(v0) ? v0.map((a, j) => a + (v1[j] - a) * k) : v0 + (v1 - v0) * k;
    }
  }
  return list[list.length - 1][1];
}
export function hash(n) { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }

// ---------- face ----------
function faceTexture(opts) {
  const c = document.createElement("canvas"); c.width = c.height = 256;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  let last = "";
  function draw(state) {
    const key = JSON.stringify(state); if (key === last) return; last = key;
    const g = c.getContext("2d");
    g.fillStyle = opts.skin; g.fillRect(0, 0, 256, 256);
    g.fillStyle = opts.hair; g.fillRect(0, 0, 256, 46); // hair fringe
    const eyeY = 108, eyeH = state.blink ? 4 : (state.mood === "shock" ? 30 : 22);
    const eyeW = state.mood === "shock" ? 26 : 22;
    g.fillStyle = "#1b1b1b";
    for (const x of [78, 178]) g.fillRect(x - eyeW / 2, eyeY - eyeH / 2, eyeW, eyeH);
    const browY = state.mood === "sad" ? 72 : state.mood === "shock" ? 60 : 70;
    g.fillRect(56, browY, 46, 8); g.fillRect(154, browY, 46, 8);
    if (opts.glasses) { g.strokeStyle = "#151515"; g.lineWidth = 7;
      g.strokeRect(46, 82, 64, 54); g.strokeRect(146, 82, 64, 54); g.beginPath(); g.moveTo(110, 104); g.lineTo(146, 104); g.stroke(); }
    const mw = 54 + 14 * state.mouth, mh = 8 + 36 * state.mouth; // mouth: open amount 0..1
    g.fillStyle = state.mouth > 0.05 ? "#4a1d1d" : "#2a1a1a";
    if (state.mood === "smile" && state.mouth < 0.1) { g.beginPath(); g.lineWidth = 8; g.strokeStyle = "#2a1a1a"; g.arc(128, 168, 30, 0.15 * Math.PI, 0.85 * Math.PI); g.stroke(); }
    else g.fillRect(128 - mw / 2, 186 - mh / 2, mw, mh);
    if (opts.bandage) { g.fillStyle = "#efe6d6"; g.fillRect(176, 140, 50, 36); g.fillStyle = "#d9cdb8"; g.fillRect(176, 154, 50, 6); }
    if (opts.wrinkles) { g.strokeStyle = "rgba(60,40,30,0.45)"; g.lineWidth = 4;
      for (const y of [30, 52]) { g.beginPath(); g.moveTo(70, y); g.lineTo(186, y); g.stroke(); } }
    tex.needsUpdate = true;
  }
  return { tex, draw };
}

// ---------- character ----------
// opts: {skin, hair, shirt, collar, pants, shoes, glasses, briefcase, bandage, wrinkles}
export function makeCharacter(opts) {
  const root = new THREE.Group(); const mat = (c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.8 });
  const box = (w, h, d, m) => { const b = new THREE.Mesh(new RBox(w, h, d), m); b.castShadow = true; b.receiveShadow = true; return b; };
  const hips = new THREE.Group(); hips.position.y = 1.9; root.add(hips);
  const torso = box(1.6, 1.8, 0.9, mat(opts.shirt)); torso.position.y = 0.9; hips.add(torso);
  const collar = box(0.7, 0.18, 0.92, mat(opts.collar || "#e9e4da")); collar.position.set(0, 1.72, 0); hips.add(collar);
  const neck = new THREE.Group(); neck.position.y = 1.8; hips.add(neck);
  const face = faceTexture(opts);
  const skin = mat(opts.skin);
  const headMats = [skin, skin, mat(opts.hair), skin, new THREE.MeshStandardMaterial({ map: face.tex, roughness: 0.8 }), mat(opts.hair)];
  const head = new THREE.Mesh(new RBox(1.15, 1.15, 1.15), headMats); head.castShadow = true; head.position.y = 0.62; neck.add(head);
  const hairTop = box(1.2, 0.22, 1.2, mat(opts.hair)); hairTop.position.y = 1.25; neck.add(hairTop);
  // headwear: slouch (Aussie digger), officer (peaked cap), bicorne (Napoleon), bun (hair bun), cap (soft medieval cap), kerchief
  const hc = mat(opts.hatColor || "#7d6b48");
  if (opts.hat === "slouch") { const brim = box(2.0, 0.1, 1.9, hc); brim.position.y = 1.34; neck.add(brim); const cr = box(1.28, 0.5, 1.28, hc); cr.position.y = 1.6; neck.add(cr);
    const band = box(1.3, 0.12, 1.3, mat("#3b2f20")); band.position.y = 1.42; neck.add(band); const up = box(0.1, 0.7, 1.4, hc); up.position.set(-1.0, 1.66, 0); neck.add(up); }
  if (opts.hat === "officer") { const cr = box(1.3, 0.38, 1.3, hc); cr.position.y = 1.45; neck.add(cr); const band = box(1.32, 0.12, 1.32, mat("#7a1f1f")); band.position.y = 1.33; neck.add(band);
    const visor = box(1.0, 0.08, 0.45, mat("#1a1612")); visor.position.set(0, 1.27, 0.72); neck.add(visor); }
  if (opts.hat === "bicorne") { const bh = box(2.5, 0.75, 0.5, mat("#151515")); bh.position.y = 1.62; neck.add(bh);
    const top = box(1.6, 0.3, 0.4, mat("#151515")); top.position.y = 2.05; neck.add(top); const cock = box(0.3, 0.3, 0.06, mat("#c8102e")); cock.position.set(0.7, 1.7, 0.28); neck.add(cock); }
  if (opts.hat === "bun") { const bun = box(0.55, 0.55, 0.5, mat(opts.hair)); bun.position.set(0, 1.05, -0.75); neck.add(bun); }
  if (opts.hat === "cap") { const cp = box(1.35, 0.32, 1.35, hc); cp.position.y = 1.38; neck.add(cp); }
  if (opts.hat === "kerchief") { const k = box(1.3, 0.5, 1.3, hc); k.position.set(0, 1.2, -0.05); neck.add(k); const k2 = box(1.25, 1.0, 0.2, hc); k2.position.set(0, 0.6, -0.62); neck.add(k2); }
  if (opts.beard) { const bd = box(1.0, 0.45, 0.2, mat(opts.beard)); bd.position.set(0, 0.2, 0.6); neck.add(bd); }
  const limb = (x, y, color, len) => { const p = new THREE.Group(); p.position.set(x, y, 0); const m = box(0.72, len, 0.72, mat(color)); m.position.y = -len / 2; p.add(m); return p; };
  const armL = limb(-1.17, 1.65, opts.shirt, 1.75), armR = limb(1.17, 1.65, opts.shirt, 1.75);
  for (const a of [armL, armR]) { const hand = box(0.6, 0.5, 0.6, skin); hand.position.y = -1.95; a.add(hand); hips.add(a); }
  const legL = limb(-0.42, 0.02, opts.pants, 1.9), legR = limb(0.42, 0.02, opts.pants, 1.9);
  for (const l of [legL, legR]) { const shoe = box(0.76, 0.3, 0.95, mat(opts.shoes || "#2a2420")); shoe.position.set(0, -1.85, 0.1); l.add(shoe); hips.add(l); }
  if (opts.dress) { const d = box(2.0, 1.75, 1.35, mat(opts.dress)); d.position.y = -0.55; hips.add(d); }
  if (opts.apron) { const ap = box(1.3, 2.2, 0.1, mat(opts.apron)); ap.position.set(0, 0.0, 0.5); hips.add(ap); }
  if (opts.belt) { const bl = box(1.64, 0.2, 0.94, mat(opts.belt)); bl.position.y = 0.12; hips.add(bl); }
  if (opts.rifle) { const rf = new THREE.Group(); const stock = box(0.2, 0.3, 1.0, mat("#5a3a22")); stock.position.set(0, 0, -0.2); rf.add(stock);
    const barrel = box(0.12, 0.12, 2.2, mat("#2a2a2a")); barrel.position.set(0, 0.08, 1.2); rf.add(barrel); rf.position.set(0, -2.1, 0.2); armR.add(rf); }
  if (opts.whip) { const wh = box(0.1, 0.1, 1.8, mat("#3a2414")); wh.position.set(0, -2.2, 0.8); armR.add(wh); }
  if (opts.briefcase) { const bc = box(0.25, 0.8, 1.1, mat("#6b4428")); bc.position.set(0, -2.45, 0); armL.add(bc); }
  const fingers = new THREE.Group(); for (const dx of [-0.13, 0.13]) { const f = box(0.16, 0.55, 0.16, skin); f.position.set(dx, -2.45, 0); fingers.add(f); }
  fingers.visible = false; armR.add(fingers);

  // s = {pos:[x,z], yaw, walkPhase, walkAmt, mouth, mood, blink, armR, armL, armRz, armLz, lean, tilt, headYaw, headPitch, fingers, breath}
  function pose(s) {
    root.rotation.order = "YXZ"; root.position.set(s.pos[0], s.rootY || 0, s.pos[1]); root.rotation.set(s.rootPitch || 0, s.yaw, s.rootRoll || 0);
    const sw = Math.sin(s.walkPhase) * 0.75 * s.walkAmt;
    const sit = s.sit || 0; legL.rotation.x = sw - sit * 1.45; legR.rotation.x = -sw - sit * 1.45;
    armL.rotation.x = -sw * 0.8 + (s.armL || 0); armR.rotation.x = sw * 0.8 + (s.armR || 0);
    armR.rotation.z = s.armRz || 0; armL.rotation.z = s.armLz || 0;
    hips.position.y = 1.9 - sit * 0.95 + Math.abs(Math.cos(s.walkPhase)) * 0.12 * s.walkAmt + (s.breath || 0);
    hips.rotation.x = s.lean || 0; hips.rotation.z = s.tilt || 0;
    neck.rotation.y = s.headYaw || 0; neck.rotation.x = s.headPitch || 0;
    fingers.visible = !!s.fingers;
    face.draw({ mouth: Math.round((s.mouth || 0) * 6) / 6, mood: s.mood || "normal", blink: !!s.blink });
  }
  return { root, pose, parts: { hips, neck, armL, armR, legL, legR } };
}

// mouth openness from voice word timings
export function mouthAt(words, t) {
  for (const w of words) if (t >= w.start && t <= w.end) return 0.35 + 0.65 * Math.abs(Math.sin((t - w.start) * 17 + w.start));
  return 0;
}
export const blinkAt = (t, seed = 1) => { const k = Math.floor(t / 2.7); const at = k * 2.7 + 0.4 + hash(k + seed) * 1.8; return t > at && t < at + 0.12; };

// ---------- sets ----------
const M = (c, r = 0.9) => new THREE.MeshStandardMaterial({ color: c, roughness: r });
export function boxAt(scene, w, h, d, x, y, z, color, ry = 0) {
  const b = new THREE.Mesh(new RBox(w, h, d), M(color)); b.position.set(x, y, z); b.rotation.y = ry;
  b.castShadow = true; b.receiveShadow = true; scene.add(b); return b;
}
// ---------- procedural textures (deterministic) ----------
function canvasTex(w, h, draw, rx = 1, ry = 1) {
  const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry);
  t.magFilter = THREE.NearestFilter; return t;
}
const TEX = {};
function tex(name) {
  if (TEX[name]) return TEX[name];
  const noise = (g, w, h, n, a, seed) => { for (let i = 0; i < n; i++) { g.fillStyle = `rgba(0,0,0,${a * hash(i + seed)})`; g.fillRect(hash(i * 3 + seed) * w, hash(i * 7 + seed) * h, 2 + hash(i) * 3, 2 + hash(i * 5) * 3); } };
  const wood = (base, line, seed) => (g, w, h) => { g.fillStyle = base; g.fillRect(0, 0, w, h);
    for (let x = 0; x < w; x += 16) { g.fillStyle = line; g.fillRect(x, 0, 2, h); g.fillStyle = `rgba(255,255,255,${0.04 + 0.05 * hash(x + seed)})`; g.fillRect(x + 2, 0, 14, h); }
    noise(g, w, h, 500, 0.18, seed); };
  const makers = {
    wood1: wood("#6b4a30", "#3b2818", 1), wood2: wood("#7b5636", "#46301c", 2), wood3: wood("#5a3d28", "#2e1f14", 3),
    plaster: (g, w, h) => { g.fillStyle = "#e3dccb"; g.fillRect(0, 0, w, h); noise(g, w, h, 400, 0.08, 9); g.fillStyle = "#4a3422"; g.fillRect(0, h - 10, w, 10); g.fillRect(0, 0, w, 8); },
    lattice: (g, w, h) => { g.fillStyle = "#efe7d2"; g.fillRect(0, 0, w, h); g.fillStyle = "#3a2717";
      for (let x = 0; x <= w; x += w / 6) g.fillRect(x - 3, 0, 6, h); for (let y = 0; y <= h; y += h / 4) g.fillRect(0, y - 3, w, 6); },
    door: (g, w, h) => { g.fillStyle = "#3a2717"; g.fillRect(0, 0, w, h); g.fillStyle = "#e9dfc6";
      for (let x = 10; x < w - 10; x += 22) for (let y = 10; y < h * 0.55; y += 22) g.fillRect(x, y, 16, 16); g.fillStyle = "#2a1c10"; g.fillRect(w / 2 - 3, 0, 6, h); },
    tiles: (g, w, h) => { g.fillStyle = "#3c3d42"; g.fillRect(0, 0, w, h);
      for (let y = 0; y < h; y += 12) { g.fillStyle = "#55575e"; g.fillRect(0, y, w, 3); for (let x = (y / 12) % 2 * 8; x < w; x += 16) { g.fillStyle = "#2c2d31"; g.fillRect(x, y, 2, 12); } } },
    dirt: (g, w, h) => { g.fillStyle = "#a8957a"; g.fillRect(0, 0, w, h); noise(g, w, h, 900, 0.10, 4);
      g.fillStyle = "rgba(90,70,50,0.25)"; g.fillRect(w * 0.28, 0, 10, h); g.fillRect(w * 0.68, 0, 10, h); },
    stone: (g, w, h) => { g.fillStyle = "#8f8a80"; g.fillRect(0, 0, w, h);
      for (let y = 0; y < h; y += 16) for (let x = (y / 16 % 2) * 12; x < w; x += 24) { { const v = 112 + hash(x * 0.37 + y * 1.13) * 38 | 0; g.fillStyle = `rgb(${v},${v - 4},${v - 10})`; } g.fillRect(x + 1, y + 1, 22, 14); } },
    grass: (g, w, h) => { g.fillStyle = "#6f7f4a"; g.fillRect(0, 0, w, h); noise(g, w, h, 1500, 0.25, 6); },
  };
  return (TEX[name] = canvasTex(128, 128, makers[name]));
}
const MT = (name, rx = 1, ry = 1) => { const t = tex(name).clone(); t.needsUpdate = true; t.repeat.set(rx, ry); if (['dirt', 'grass', 'stone'].includes(name)) { t.magFilter = THREE.LinearFilter; t.anisotropy = 8; } return new THREE.MeshStandardMaterial({ map: t, roughness: 0.92 }); };
function signTex(ch, bg, fg) {
  return canvasTex(64, 160, (g, w, h) => { g.fillStyle = bg; g.fillRect(0, 0, w, h); g.strokeStyle = fg; g.lineWidth = 4; g.strokeRect(4, 4, w - 8, h - 8);
    g.fillStyle = fg; g.font = "bold 44px serif"; g.textAlign = "center"; g.textBaseline = "middle"; [...ch].forEach((c, i) => g.fillText(c, w / 2, 40 + i * 52)); });
}
const mesh = (geo, mat, x, y, z, parent) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; parent.add(m); return m; };

// a two-storey wooden shop-house; local +z is the street front
function house(parent, x, z, side, i) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = side < 0 ? Math.PI / 2 : -Math.PI / 2; parent.add(g);
  const W = 7 + hash(i * 1.7 + side) * 2.5, D = 7, h1 = 3.4, h2 = 2.8 + hash(i * 2.3) * 0.8, two = hash(i * 4.1 + side) > 0.25;
  const woods = ["wood1", "wood2", "wood3"], wood = woods[(i + (side > 0)) % 3];
  mesh(new RBox(W, h1, D), MT(wood, W / 3, 1), 0, h1 / 2, 0, g);
  const front = D / 2 + 0.02;
  mesh(new THREE.PlaneGeometry(W * 0.5, h1 * 0.78), new THREE.MeshStandardMaterial({ map: tex("door"), roughness: 0.9 }), -W * 0.12, h1 * 0.39, front, g);
  mesh(new THREE.PlaneGeometry(W * 0.22, 1.1), new THREE.MeshStandardMaterial({ map: tex("lattice"), roughness: 0.9 }), W * 0.32, 1.9, front, g);
  // eave over the ground floor
  const eave = mesh(new RBox(W + 0.6, 0.18, 1.6), MT("tiles", W / 2, 1), 0, h1 + 0.2, D / 2 + 0.6, g); eave.rotation.x = 0.35;
  let top = h1;
  if (two) {
    const upper = mesh(new RBox(W - 0.4, h2, D - 1), hash(i * 9.1) > 0.5 ? MT("plaster", 1, 1) : MT(wood, W / 3, 1), 0, h1 + h2 / 2, -0.5, g);
    mesh(new THREE.PlaneGeometry(W * 0.6, h2 * 0.5), new THREE.MeshStandardMaterial({ map: tex("lattice"), roughness: 0.9 }), 0, h1 + h2 * 0.5, (D - 1) / 2 - 0.5 + 0.02, g);
    top = h1 + h2; upper.receiveShadow = true;
  }
  // gable roof, ridge along the street
  const rd = (two ? D - 1 : D) / 2 + 0.9, ang = 0.5, roofMat = MT("tiles", W / 2, 2);
  for (const s of [1, -1]) { const r = mesh(new RBox(W + 0.9, 0.3, rd / Math.cos(ang)), roofMat, 0, top + Math.tan(ang) * rd / 2, (two ? -0.5 : 0) + s * rd / 2, g); r.rotation.x = s * ang; }
  mesh(new RBox(W + 1.0, 0.35, 0.35), new THREE.MeshStandardMaterial({ color: "#2a2b2f" }), 0, top + Math.tan(ang) * rd + 0.05, two ? -0.5 : 0, g);
  // shop details: noren curtain, vertical sign, lantern, barrel
  const kind = Math.floor(hash(i * 5.3 + side * 2) * 4);
  if (kind < 3) {
    const colors = ["#24375e", "#6b2a24", "#2f4a33"], words = ["米屋", "茶店", "薬局"];
    const noren = mesh(new THREE.PlaneGeometry(W * 0.5, 0.9), new THREE.MeshStandardMaterial({ color: colors[kind], side: THREE.DoubleSide }), -W * 0.12, h1 * 0.78 - 0.1, front + 0.25, g);
    noren.castShadow = false;
    mesh(new RBox(0.6, 1.6, 0.12), new THREE.MeshStandardMaterial({ map: signTex(words[kind], "#efe4c8", "#2a1c10") }), W * 0.42, h1 + 1.2, front + 0.8, g);
  }
  if (hash(i * 7.7 + side) > 0.45) { const lan = mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.8, 8), new THREE.MeshStandardMaterial({ color: "#d9452f", emissive: "#5a1208", roughness: 0.6 }), -W * 0.42, h1 - 0.4, front + 0.6, g); lan.castShadow = false; }
  if (hash(i * 3.9 - side) > 0.5) mesh(new THREE.CylinderGeometry(0.45, 0.5, 1.1, 10), new THREE.MeshStandardMaterial({ color: "#6a4a2c" }), W * 0.38, 0.55, front + 0.8, g);
  if (hash(i * 6.1 + side) > 0.6) for (let k = 0; k < 2; k++) mesh(new RBox(0.9, 0.7, 0.9), new THREE.MeshStandardMaterial({ color: "#8a6a42" }), W * 0.22 + k * 0.4, 0.35 + k * 0.7, front + 0.9, g);
  return W;
}
function tree(parent, x, z, s = 1) {
  mesh(new RBox(0.5 * s, 3.2 * s, 0.5 * s), new THREE.MeshStandardMaterial({ color: "#4e3826" }), x, 1.6 * s, z, parent);
  const greens = ["#4f6b35", "#5d7a3c", "#46602f"];
  for (let k = 0; k < 4; k++) mesh(new RBox(2.4 * s, 1.8 * s, 2.4 * s), new THREE.MeshStandardMaterial({ color: greens[k % 3], roughness: 1 }),
    x + (hash(k + x) - 0.5) * 1.6 * s, (3.6 + k * 0.7) * s, z + (hash(k * 3 + z) - 0.5) * 1.6 * s, parent);
}
function bicycle(parent, x, z, ry) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = ry; parent.add(g); const dark = new THREE.MeshStandardMaterial({ color: "#1e1e1e" });
  for (const dz of [-0.9, 0.9]) { const w = mesh(new THREE.TorusGeometry(0.55, 0.07, 6, 16), dark, 0, 0.6, dz, g); w.rotation.y = Math.PI / 2; }
  const f = mesh(new RBox(0.08, 0.08, 1.9), new THREE.MeshStandardMaterial({ color: "#2c3e50" }), 0, 0.95, 0, g); f.rotation.x = 0.1;
  mesh(new RBox(0.08, 0.8, 0.08), dark, 0, 1.1, -0.5, g); mesh(new RBox(0.7, 0.06, 0.06), dark, 0, 1.5, 0.75, g);
}
function cart(parent, x, z, ry) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = ry; parent.add(g);
  mesh(new RBox(1.8, 0.6, 2.6), MT("wood2", 1, 1), 0, 1.0, 0, g);
  for (const dx of [-1.0, 1.0]) { const w = mesh(new THREE.CylinderGeometry(0.7, 0.7, 0.15, 12), new THREE.MeshStandardMaterial({ color: "#3b2a1a" }), dx, 0.7, 0, g); w.rotation.z = Math.PI / 2; }
  for (const dx of [-0.7, 0.7]) mesh(new RBox(0.12, 0.12, 2.2), MT("wood3"), dx, 1.0, 2.3, g);
  for (let k = 0; k < 3; k++) mesh(new RBox(0.7, 0.5, 0.7), new THREE.MeshStandardMaterial({ color: ["#c9b27c", "#a88a55", "#d6c08a"][k] }), -0.4 + k * 0.4, 1.55, -0.6 + k * 0.5, g);
}

// NPC crowd: [{opts, x, z0, dir, speed}] or standing {x, z0, yaw, talk:true}
export function crowd(scene, list) {
  const people = list.map((p, i) => { const c = makeCharacter(p.opts); c.root.scale.setScalar(p.scale || 1); scene.add(c.root); return { ...p, c, i }; });
  return (t, mode = "normal", freezeT = 0, fallDur = 0.35) => { for (const p of people) {
    p.c.root.visible = mode !== "none";
    if (mode === "fallen") { const tt = Math.min(t, freezeT), d = (p.speed || 0) * tt, k = Math.min(1, Math.max(0, (t - freezeT) / fallDur));
      p.c.pose({ pos: [p.x, p.z0 + (p.dir || 0) * d], yaw: p.speed ? (p.dir > 0 ? 0 : Math.PI) : (p.yaw || 0), walkPhase: 0, walkAmt: 0,
        rootPitch: -Math.PI / 2 * smooth(k) * (p.i % 2 ? 1 : 0.92), rootRoll: (p.i % 3 - 1) * 0.3 * k, mood: "shock", blink: false, armR: -1.2 * k, armL: -0.8 * k });
      continue; }
    if (p.speed) { const d = p.speed * t; p.c.pose({ pos: [p.x, p.z0 + p.dir * d], yaw: p.dir > 0 ? 0 : Math.PI, walkPhase: d * 1.9 + p.i, walkAmt: 1, blink: blinkAt(t, p.i + 3), breath: 0 }); }
    else p.c.pose({ pos: [p.x, p.z0], yaw: p.yaw || 0, walkPhase: 0, walkAmt: 0, mouth: p.talk ? Math.abs(Math.sin(t * 9 + p.i)) * (Math.sin(t * 1.3 + p.i) > 0 ? 1 : 0) : 0,
      blink: blinkAt(t, p.i + 7), breath: Math.sin(t * 2 + p.i) * 0.02, headYaw: Math.sin(t * 0.7 + p.i) * 0.25, armR: p.talk ? Math.sin(t * 2.5 + p.i) * 0.25 - 0.3 : 0 });
  } };
}
const OUTFITS = [
  { skin: "#e2b48a", hair: "#1c1714", shirt: "#3d4f6e", collar: "#2f3e57", pants: "#3a3530" },
  { skin: "#d9a77c", hair: "#2a211b", shirt: "#8a3b2f", collar: "#6e2e24", pants: "#2c2a28" },
  { skin: "#e8bd95", hair: "#141010", shirt: "#c9b48a", collar: "#a89366", pants: "#4a3f33" },
  { skin: "#dcae84", hair: "#d8d4cc", shirt: "#5b5d48", collar: "#474936", pants: "#2e2b26" },
  { skin: "#e5b78e", hair: "#1a1512", shirt: "#e9e2d1", collar: "#1f2b45", pants: "#1f2b45" },
  { skin: "#d6a57b", hair: "#241c16", shirt: "#7b6a8f", collar: "#5e4f70", pants: "#3a3530" },
];
export const outfit = (i, extra = {}) => ({ ...OUTFITS[i % OUTFITS.length], ...extra });

export function streetSet(scene) {
  // sky gradient, far mountains, clouds
  scene.background = canvasTex(4, 256, (g, w, h) => { const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, "#5f95d6"); gr.addColorStop(0.7, "#a9c9ea"); gr.addColorStop(1, "#e4ddcc"); g.fillStyle = gr; g.fillRect(0, 0, w, h); });
  scene.background.magFilter = THREE.LinearFilter;
  const hill = ["#53708a", "#62809a", "#4a6680"];
  for (let k = 0; k < 9; k++) { const m = new THREE.Mesh(new THREE.ConeGeometry(45 + hash(k) * 40, 28 + hash(k * 3) * 26, 6), new THREE.MeshStandardMaterial({ color: hill[k % 3], roughness: 1, flatShading: true, fog: false }));
    m.position.set(-160 + k * 40 + hash(k * 7) * 20, 10, -230 - hash(k * 5) * 40); scene.add(m); }
  for (let k = 0; k < 7; k++) { const cl = new THREE.Group(); cl.position.set(-90 + k * 32, 55 + hash(k) * 15, -150 - hash(k * 2) * 50);
    for (let j = 0; j < 4; j++) { const b = new THREE.Mesh(new RBox(10 + hash(j + k) * 8, 4 + hash(j * k + 1) * 3, 8), new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 1, emissive: "#9aa8b8", emissiveIntensity: 0.35 }));
      b.position.set(j * 7 - 10, hash(j * 9 + k) * 3, hash(j + k * 4) * 4); cl.add(b); } scene.add(cl); }
  // ground, road, gutters, sidewalks
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), MT("grass", 60, 60)); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  const road = new THREE.Mesh(new THREE.PlaneGeometry(9, 300), MT("dirt", 3, 90)); road.rotation.x = -Math.PI / 2; road.position.set(0, 0.02, -60); road.receiveShadow = true; scene.add(road);
  for (const s of [-1, 1]) {
    const walk = new THREE.Mesh(new RBox(3.4, 0.25, 300), MT("stone", 2, 160)); walk.position.set(s * 6.2, 0.12, -60); walk.receiveShadow = true; scene.add(walk);
    const gut = new THREE.Mesh(new RBox(0.5, 0.1, 300), new THREE.MeshStandardMaterial({ color: "#4c4740" })); gut.position.set(s * 4.6, 0.06, -60); scene.add(gut);
  }
  // houses
  for (const side of [-1, 1]) { let z = 20;
    for (let i = 0; z > -200; i++) { const W = 7 + hash(i * 1.7 + side) * 2.5; house(scene, side * 11.5, z - W / 2, side, i + (side > 0 ? 100 : 0)); z -= W + 0.4 + hash(i * 2.2 + side) * 0.8; } }
  // poles + sagging wires
  const pole = new THREE.MeshStandardMaterial({ color: "#5a4632" }), wireMat = new THREE.LineBasicMaterial({ color: "#2b2622" });
  const tops = [];
  for (let i = 0; i < 16; i++) { const z = 16 - i * 14; mesh(new RBox(0.35, 11, 0.35), pole, 7.9, 5.5, z, scene); mesh(new RBox(3.2, 0.22, 0.22), pole, 7.9, 10.2, z, scene); tops.push(z); }
  for (let i = 0; i < tops.length - 1; i++) for (const dx of [-1.3, 0, 1.3]) {
    const pts = []; for (let k = 0; k <= 8; k++) { const u = k / 8; pts.push(new THREE.Vector3(7.9 + dx, 10.3 - Math.sin(u * Math.PI) * 0.7, tops[i] + (tops[i + 1] - tops[i]) * u)); }
    scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), wireMat)); }
  // props
  tree(scene, -7.5, -14); tree(scene, 7.4, -38, 1.1); tree(scene, -7.6, -62, 0.9); tree(scene, 7.6, -88);
  bicycle(scene, -5.4, -4, 0.15); bicycle(scene, 5.6, -24, -0.2); cart(scene, -3.2, -46, 0.1); cart(scene, 5.2, -70, Math.PI);
  return crowd(scene, [
    { opts: outfit(0), x: 3.0, z0: -12, dir: -1, speed: 2.6 },
    { opts: outfit(1), x: -3.2, z0: -6, dir: -1, speed: 2.2 },
    { opts: outfit(2), x: 3.4, z0: -18, dir: -1, speed: 1.8, scale: 0.7 },   // child
    { opts: outfit(3, { glasses: true }), x: -5.8, z0: -16, yaw: Math.PI / 2, talk: true }, // old man chatting at a shop
    { opts: outfit(4), x: -5.4, z0: -19, yaw: Math.PI / 2 + 0.6 },
    { opts: outfit(5), x: 5.8, z0: -30, yaw: -Math.PI / 2, talk: true },
    { opts: outfit(1), x: -2.6, z0: -60, dir: 1, speed: 2.0 },
    { opts: outfit(2), x: 2.4, z0: -50, dir: -1, speed: 2.4 },
  ]);
}
export function lights(scene, o = {}) {
  scene.add(new THREE.HemisphereLight(o.sky || "#bcd7ff", o.groundLight || "#6b5a44", o.hemi ?? 1.45));
  const sun = new THREE.DirectionalLight(o.sun || "#ffe2b8", o.sunI ?? 2.4);
  sun.position.set(o.sx ?? -30, o.sy ?? 40, o.sz ?? 20); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); const sc = sun.shadow.camera; sc.left = -40; sc.right = 40; sc.top = 40; sc.bottom = -40; sc.far = 200;
  sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.05; scene.add(sun); scene.add(sun.target); return sun;
}
export function makeRenderer(canvas, w, h) {
  const r = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  r.setPixelRatio(1); r.setSize(w, h, false); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
  r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.08;
  return r;
}
export { THREE };

// ---------- animals ----------
const am = (c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.9 });
const abox = (p, w, h, d, c, x, y, z) => { const b = new THREE.Mesh(new RBox(w, h, d), am(c)); b.position.set(x, y, z); b.castShadow = b.receiveShadow = true; p.add(b); return b; };
export function makeEmu(seed = 0) {
  const root = new THREE.Group(), body = new THREE.Group(); root.add(body); body.position.y = 2.3;
  const feathers = ["#4a3a2c", "#5a4532", "#3e3226"][seed % 3];
  abox(body, 1.5, 1.2, 2.2, feathers, 0, 0.3, 0); abox(body, 1.2, 0.5, 1.0, feathers, 0, 0.0, -1.2);
  const neck = new THREE.Group(); neck.position.set(0, 0.6, 0.9); body.add(neck);
  abox(neck, 0.38, 2.0, 0.38, "#6f7f9a", 0, 1.0, 0); const head = new THREE.Group(); head.position.y = 2.0; neck.add(head);
  abox(head, 0.5, 0.48, 0.62, "#6f7f9a", 0, 0.1, 0.1); abox(head, 0.2, 0.14, 0.42, "#2c2622", 0, 0.05, 0.6);
  for (const x of [-0.2, 0.2]) abox(head, 0.08, 0.12, 0.08, "#c8501e", x, 0.2, 0.36);
  const legs = []; for (const x of [-0.35, 0.35]) { const l = new THREE.Group(); l.position.set(x, 2.25, 0.1); abox(l, 0.2, 2.2, 0.2, "#8a7a5e", 0, -1.1, 0); abox(l, 0.5, 0.12, 0.7, "#6a5a40", 0, -2.2, 0.2); root.add(l); legs.push(l); }
  // e = {pos:[x,z], yaw, phase, run (0..1), peck (0..1), fall (0..1)}
  function pose(e) {
    root.position.set(e.pos[0], 0, e.pos[1]); root.rotation.set(0, e.yaw, 0);
    const sw = Math.sin(e.phase) * 0.9 * e.run; legs[0].rotation.x = sw; legs[1].rotation.x = -sw;
    body.position.y = 2.3 + Math.abs(Math.cos(e.phase)) * 0.25 * e.run; body.rotation.x = 0.15 * e.run;
    neck.rotation.x = (e.peck || 0) * 1.6 + Math.sin(e.phase * 2) * 0.12 * e.run - 0.1 * e.run;
    head.rotation.x = -(e.peck || 0) * 0.6;
  }
  return { root, pose };
}
export function makeRabbit(seed = 0) {
  const root = new THREE.Group(), b = new THREE.Group(); root.add(b);
  const fur = ["#f2efe8", "#a8896a", "#8c8c8c", "#d9c3a5", "#5e4a3a"][seed % 5];
  abox(b, 0.7, 0.6, 1.0, fur, 0, 0.42, 0); const head = abox(b, 0.5, 0.48, 0.5, fur, 0, 0.75, 0.55);
  for (const x of [-0.13, 0.13]) { abox(b, 0.13, 0.55, 0.09, fur, x, 1.25, 0.5); abox(b, 0.07, 0.07, 0.03, "#111", x * 1.3, 0.82, 0.81); }
  abox(b, 0.08, 0.06, 0.03, "#e08a9a", 0, 0.7, 0.81); abox(b, 0.25, 0.25, 0.2, "#ffffff", 0, 0.5, -0.55);
  // r = {pos:[x,z], y, yaw, phase, hop (0..1)}
  function pose(r) { root.position.set(r.pos[0], (r.y || 0) + Math.abs(Math.sin(r.phase)) * 0.5 * r.hop, r.pos[1]); root.rotation.set(Math.sin(r.phase) * 0.25 * r.hop, r.yaw, 0); }
  return { root, pose };
}
export function makeHorse(color = "#5a3a22") {
  const root = new THREE.Group();
  abox(root, 1.3, 1.5, 3.4, color, 0, 3.0, 0); const neck = abox(root, 0.7, 1.8, 0.8, color, 0, 4.0, 1.6); neck.rotation.x = 0.5;
  abox(root, 0.6, 0.6, 1.3, color, 0, 4.8, 2.3); abox(root, 0.2, 1.2, 0.5, "#1a1410", 0, 4.3, 1.4);
  const legs = []; for (const [x, z] of [[-0.45, 1.3], [0.45, 1.3], [-0.45, -1.3], [0.45, -1.3]]) { const l = new THREE.Group(); l.position.set(x, 2.3, z); abox(l, 0.35, 2.3, 0.35, color, 0, -1.15, 0); abox(l, 0.4, 0.3, 0.45, "#1a1410", 0, -2.2, 0); root.add(l); legs.push(l); }
  abox(root, 0.2, 1.4, 0.2, "#1a1410", 0, 2.6, -1.8);
  function pose(h) { root.position.set(h.pos[0], 0, h.pos[1]); root.rotation.y = h.yaw; legs.forEach((l, i) => (l.rotation.x = Math.sin(h.phase + (i % 3 ? Math.PI : 0)) * 0.6 * h.run)); }
  return { root, pose };
}
