// Shared scene kit: sky, ground, light, clouds, birds, camera helpers. Pure functions of t.
import { THREE, RBox, makeCharacter, makeRenderer, keys, blinkAt, hash } from "./blocky.js";
export { THREE, RBox, makeCharacter, keys, blinkAt, hash };
export const W = 1080, H = 1920;
export const prog = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
export const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
export const std = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.85, ...o });
export const B = (w, h, d) => new RBox(w, h, d);
export const put = (p, geo, mat, x, y, z, sh = true) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = sh; p.add(m); return m; };
export function canvasTex(base, rep, draw) { const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d"); g.fillStyle = base; g.fillRect(0, 0, 256, 256); draw(g);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); t.anisotropy = 8; return t; }
export const speckle = (base, a, b, rep, n = 2600) => canvasTex(base, rep, (g) => { for (let i = 0; i < n; i++) { g.fillStyle = `rgba(${hash(i) > 0.5 ? a : b},${0.06 + hash(i * 3) * 0.16})`; g.fillRect(hash(i * 7) * 256, hash(i * 11) * 256, 2 + hash(i) * 3, 2 + hash(i * 5) * 5); } });

// o: {top, bottom, fog, fogNear, fogFar, ground (texture|color), hemi:[sky,ground,int], sun:[color,int]}
export function makeWorld(canvas, o) {
  const renderer = makeRenderer(canvas, W, H), cam = new THREE.PerspectiveCamera(38, W / H, 0.1, 1400), S = new THREE.Scene();
  const U = { top: { value: new THREE.Color(o.top) }, bot: { value: new THREE.Color(o.bottom) }, k: { value: 1 }, red: { value: 0 } };
  S.add(new THREE.Mesh(new THREE.SphereGeometry(1000, 16, 8), new THREE.ShaderMaterial({ side: THREE.BackSide, fog: false, depthWrite: false, uniforms: U,
    vertexShader: "varying vec3 p; void main(){ p=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }",
    fragmentShader: "uniform vec3 top; uniform vec3 bot; uniform float k; uniform float red; varying vec3 p; void main(){ float h=clamp(p.y/1000.,0.,1.); vec3 c=mix(bot,top,pow(h,0.5)); vec3 n=mix(vec3(0.08,0.1,0.2),vec3(0.02,0.03,0.08),h); vec3 d=mix(vec3(1.0,0.58,0.32),vec3(0.38,0.3,0.55),pow(h,0.6)); c=mix(n,c,k); gl_FragColor=vec4(mix(c,d,red),1.); }" })));
  S.fog = new THREE.Fog(o.fog, o.fogNear ?? 90, o.fogFar ?? 450);
  if (o.ground) { const gm = o.ground.isTexture ? new THREE.MeshStandardMaterial({ map: o.ground, roughness: 1 }) : std(o.ground, { roughness: 1 }); const gr = put(S, new THREE.PlaneGeometry(3000, 3000), gm, 0, 0, 0); gr.rotation.x = -Math.PI / 2; }
  const hemi = new THREE.HemisphereLight(...(o.hemi || ["#fff6e4", "#5a5a40", 1.2])); S.add(hemi);
  const sun = new THREE.DirectionalLight(...(o.sun || ["#fff3dc", 2.5])); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -45, right: 45, top: 45, bottom: -45, far: 240 }); sun.shadow.normalBias = 0.05; S.add(sun, sun.target);
  const fill = new THREE.PointLight("#ffab4a", 0, 60, 1.6); S.add(fill);
  const FOG = new THREE.Color(o.fog), NIGHT = new THREE.Color("#141a2a"), DUSK = new THREE.Color("#d89a7a"), hemiI = hemi.intensity, sunI = sun.intensity, sunC = sun.color.clone();
  const light = (x, z, day = 1, red = 0, torch = 0) => { U.k.value = day; U.red.value = red; hemi.intensity = hemiI * (0.25 + 0.75 * day) + red * 0.25; sun.intensity = sunI * (0.06 + 0.94 * day);
    sun.color.copy(sunC).lerp(new THREE.Color("#ffa060"), red); S.fog.color.copy(NIGHT).lerp(FOG, day).lerp(DUSK, red * 0.8); sun.position.set(x - 40, 60 - red * 25, z + 30); sun.target.position.set(x, 0, z);
    fill.intensity = torch; fill.position.set(x + 4, 6, z + 4); };
  let TT = 0; const SHAKES = [];
  const look = (p, l) => { cam.position.set(...p); let sx = 0, sy = 0; for (const [a, amp, d, f] of SHAKES) if (TT >= a && TT < a + d) { sx += Math.sin(TT * (f || 61)) * 0.3 * amp; sy += Math.sin(TT * (f || 61) * 0.77 + 1) * 0.25 * amp; }
    cam.position.x += sx; cam.position.y += sy; cam.lookAt(...l); };
  const frame = (t) => { TT = t; SHAKES.length = 0; };
  const stand = (c, x, z, yaw, extra = {}) => { c.root.visible = true; c.pose({ pos: [x, z], yaw, walkPhase: 0, walkAmt: 0, blink: blinkAt(TT, x * 3 + z), breath: Math.sin(TT * 2 + x) * 0.02, ...extra }); };
  const walk = (c, x, z, yaw, t, speed = 1, extra = {}) => stand(c, x, z, yaw, { walkPhase: t * 9 * speed, walkAmt: Math.min(1.3, speed), ...extra });
  return { renderer, cam, S, light, look, frame, stand, walk, SHAKES, fill, render: () => renderer.render(S, cam) };
}
export function clouds(S, n = 12, y = 80, color = "#ffffff") { const g = new THREE.Group(); S.add(g); for (let k = 0; k < n; k++) { const c = new THREE.Group(); c.position.set(-320 + hash(k) * 640, y + hash(k * 2) * 40, -300 - hash(k * 3) * 220);
    for (let j = 0; j < 5; j++) put(c, B(20 + hash(j + k) * 14, 7 + hash(j * k) * 4, 12), new THREE.MeshStandardMaterial({ color, roughness: 1, emissive: "#9aa8b8", emissiveIntensity: 0.35, fog: false }), j * 9 - 18, hash(j * 7 + k) * 4, hash(j * 3) * 6, false); g.add(c); }
  return (t) => g.children.forEach((c, k) => (c.position.x = -320 + hash(k) * 640 + t * (1 + hash(k * 5)))); }
export function birds(S, n = 8, cx = 0, cz = -50, color = "#2a2a2a") { const list = []; for (let k = 0; k < n; k++) { const g = new THREE.Group(); for (const s of [-1, 1]) put(g, B(0.9, 0.08, 0.3), std(color), s * 0.45, 0, 0, false); S.add(g); list.push(g); }
  return (t) => list.forEach((b, k) => { const a = t * 0.25 + k * 0.7; b.position.set(cx + Math.cos(a) * (40 + k * 3), 34 + Math.sin(t + k) * 2 + k, cz + Math.sin(a) * 30); b.rotation.y = -a; b.children.forEach((w, j) => (w.rotation.z = (j ? -1 : 1) * Math.sin(t * 10 + k) * 0.5)); }); }
