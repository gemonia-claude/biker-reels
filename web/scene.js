// Calm low-poly 3D story renderer. Every frame is a pure function of time t: window.renderAt(t).
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { applyWorld, pickWorld } from './worlds.js';
import { ACTORS } from './actors.js';

const W = 720, H = 1280;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const sm = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

// ------------------------------------------------------------------ path
const R = 16, L1 = 40, ARC = R * Math.PI / 2, L2 = 80, D_SAND = L1 + ARC * 0.52, D_EXIT = L1 + ARC;
function pathAt(d) {
  if (d <= L1) return { x: d - L1, z: 0, h: 0 };
  if (d <= L1 + ARC) { const f = (d - L1) / R; return { x: R * Math.sin(f), z: R * (1 - Math.cos(f)), h: f }; }
  return { x: R, z: R + (d - L1 - ARC), h: Math.PI / 2 };
}
function curv(d) { const w = 3; return (1 / R) * Math.min(sm((d - (L1 - w)) / (2 * w)), 1 - sm((d - (L1 + ARC - w)) / (2 * w))); }

// ------------------------------------------------------------------ renderer / scene
const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('c'), antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1.5); renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.35;
const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0x2d5560, 30, 170);
const camera = new THREE.PerspectiveCamera(50, W / H, 0.1, 600);

const mat = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, flatShading: true, roughness: 0.85, metalness: 0.04, ...o });
const box = (w, h, d, c, o) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat(c, o)); m.castShadow = true; return m; };

// sky
const skyMesh = new THREE.Mesh(new THREE.SphereGeometry(400, 24, 16), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false,
  vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }',
  fragmentShader: `varying vec3 vP; void main(){ float h = normalize(vP).y;
    vec3 hor = vec3(.93,.55,.34), mid = vec3(.17,.35,.42), top = vec3(.035,.09,.14);
    vec3 c = mix(hor, mid, smoothstep(0., .16, h)); c = mix(c, top, smoothstep(.10, .7, h));
    gl_FragColor = vec4(c, 1.); }` })); scene.add(skyMesh);

function glowTex(inner = 'rgba(255,200,140,1)', outer = 'rgba(255,140,60,0)') {
  const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d');
  const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, inner); gr.addColorStop(1, outer);
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c);
}
const sunDir = new THREE.Vector3(0.25, 0.075, 1).normalize().multiplyScalar(330);
const sun = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex('rgba(255,236,190,1)', 'rgba(255,150,70,0)'), fog: false, depthWrite: false, blending: THREE.AdditiveBlending }));
sun.position.copy(sunDir); sun.scale.set(150, 150, 1); scene.add(sun);
const sunCore = new THREE.Mesh(new THREE.CircleGeometry(15, 24), new THREE.MeshBasicMaterial({ color: 0xffe2b0, fog: false }));
sunCore.position.copy(sunDir.clone().multiplyScalar(0.985)); sunCore.lookAt(0, 0, 0); scene.add(sunCore);

// stars
{ const r = rng(7), p = []; for (let i = 0; i < 140; i++) { const a = r() * Math.PI * 2, e = 0.25 + r() * 1.1; p.push(Math.cos(a) * Math.cos(e) * 380, Math.sin(e) * 380, Math.sin(a) * Math.cos(e) * 380); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  window.__stars = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xffffff, size: 1.8, sizeAttenuation: false, fog: false, transparent: true, opacity: 0.6 })); scene.add(window.__stars); }

// lights
const hemi = new THREE.HemisphereLight(0x9fd0de, 0x2a1d14, 1.5); scene.add(hemi);
const key = new THREE.DirectionalLight(0xffa766, 2.4); key.castShadow = true;
key.shadow.mapSize.set(2048, 2048); const sc = key.shadow.camera; sc.left = -12; sc.right = 12; sc.top = 12; sc.bottom = -12; sc.near = 1; sc.far = 80;
key.shadow.bias = -0.0006; key.shadow.normalBias = 0.04; scene.add(key, key.target);
const fill = new THREE.DirectionalLight(0x9ad4ff, 1.5); scene.add(fill, fill.target);

// ground, hills
const ground = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), mat(0x173a40, { flatShading: false })); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
{ const r = rng(3); for (let i = 0; i < 16; i++) { const a = (i / 16) * Math.PI * 2 + r() * 0.3, dist = 170 + r() * 70, s = 34 + r() * 40;
  const m = new THREE.Mesh(new THREE.IcosahedronGeometry(s, 1), mat(0x153a45)); m.scale.y = 0.5 + r() * 0.3; m.position.set(Math.cos(a) * dist + 30, s * 0.12, Math.sin(a) * dist + 40); scene.add(m); } }

// road
function ribbon(width, y, color, d0, d1, off = 0, step = 0.75) {
  const pos = [], idx = []; let n = 0;
  for (let d = d0; d <= d1 + 1e-6; d += step) { const p = pathAt(d), nx = -Math.sin(p.h), nz = Math.cos(p.h);
    pos.push(p.x + nx * (off - width / 2), y, p.z + nz * (off - width / 2), p.x + nx * (off + width / 2), y, p.z + nz * (off + width / 2));
    if (n > 0) { const a = (n - 1) * 2; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); } n++; }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color, roughness: 0.9, side: THREE.DoubleSide })); m.receiveShadow = true; return m;
}
const D0 = -60, D1 = L1 + ARC + L2;
scene.add(ribbon(7.4, 0.01, 0x2a3138, D0, D1)); scene.add(ribbon(0.16, 0.02, 0xe6dfc9, D0, D1, -3.35)); scene.add(ribbon(0.16, 0.02, 0xe6dfc9, D0, D1, 3.35));
{ const g = new THREE.BoxGeometry(0.16, 0.02, 1.3), im = new THREE.InstancedMesh(g, new THREE.MeshStandardMaterial({ color: 0xe6dfc9 }), 120); let i = 0, o = new THREE.Object3D();
  for (let d = D0; d < D1 && i < 120; d += 3.4) { const p = pathAt(d); o.position.set(p.x, 0.025, p.z); o.rotation.y = -p.h; o.updateMatrix(); im.setMatrixAt(i++, o.matrix); } im.count = i; scene.add(im); }

// sand patch
{ const r = rng(11); const p = pathAt(D_SAND); const g = new THREE.Group();
  const patch = new THREE.Mesh(new THREE.CircleGeometry(2.1, 7), mat(0xdcb97f, { flatShading: true })); patch.rotation.x = -Math.PI / 2; patch.scale.set(1.5, 1.0, 1); patch.position.y = 0.035; patch.receiveShadow = true; g.add(patch);
  for (let i = 0; i < 9; i++) { const b = new THREE.Mesh(new THREE.CircleGeometry(0.25 + r() * 0.45, 6), mat(0xd1ac72)); b.rotation.x = -Math.PI / 2; b.position.set((r() - .5) * 4.4, 0.04, (r() - .5) * 3); g.add(b); }
  g.position.set(p.x, 0, p.z); g.rotation.y = -p.h; scene.add(g); window.__patch = g; }

// trees
{ const r = rng(5), cones = new THREE.InstancedMesh(new THREE.ConeGeometry(1.15, 3.2, 6), new THREE.MeshStandardMaterial({ flatShading: true, roughness: .9 }), 170),
    trunks = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.16, 0.2, 1.0, 5), new THREE.MeshStandardMaterial({ color: 0x3a2a22, flatShading: true }), 170);
  cones.castShadow = true; trunks.castShadow = true; const pts = []; for (let d = D0; d < D1; d += 2) pts.push(pathAt(d));
  const o = new THREE.Object3D(), cols = [0x1e5a55, 0x23695f, 0x2c7a66, 0x1a4c4d]; let n = 0;
  for (let k = 0; k < 900 && n < 170; k++) { const d = D0 + r() * (D1 - D0), p = pathAt(d), side = r() < 0.5 ? -1 : 1, off = 7 + r() * 46;
    const x = p.x - Math.sin(p.h) * off * side * -1, z = p.z + Math.cos(p.h) * off * side * -1;
    let ok = true; for (const q of pts) { if ((q.x - x) ** 2 + (q.z - z) ** 2 < 42) { ok = false; break; } } if (!ok) continue;
    const s = 0.8 + r() * 1.1; o.position.set(x, 0.5 * s + 1.45 * s, z); o.scale.setScalar(s); o.rotation.y = r() * 6; o.updateMatrix(); cones.setMatrixAt(n, o.matrix); cones.setColorAt(n, new THREE.Color(cols[(r() * 4) | 0]));
    o.position.set(x, 0.5 * s, z); o.updateMatrix(); trunks.setMatrixAt(n, o.matrix); n++; }
  cones.count = trunks.count = n; scene.add(cones, trunks); }

// street lamps (outside of the road)
const lampGlow = glowTex('rgba(255,210,140,.9)', 'rgba(255,170,80,0)');
for (let d = -50; d < D1 - 10; d += 16) { const p = pathAt(d), nx = -Math.sin(p.h) * -1, nz = Math.cos(p.h) * -1, x = p.x + nx * 4.6, z = p.z + nz * 4.6;
  const pole = box(0.12, 4.4, 0.12, 0x20262c); pole.position.set(x, 2.2, z); scene.add(pole);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.2, 8, 6), new THREE.MeshBasicMaterial({ color: 0xffd9a0 })); bulb.position.set(x - nx * 0.5, 4.45, z - nz * 0.5); scene.add(bulb);
  const gl = new THREE.Sprite(new THREE.SpriteMaterial({ map: lampGlow, depthWrite: false, blending: THREE.AdditiveBlending, opacity: .8 })); gl.position.copy(bulb.position); gl.scale.set(5, 5, 1); scene.add(gl); }

// guide line + exit ring (shown in the "what to do" part)
const guide = new THREE.Group(); { const g = new THREE.BoxGeometry(0.22, 0.02, 0.7); const im = new THREE.InstancedMesh(g, new THREE.MeshBasicMaterial({ color: 0x7fe7ff, transparent: true, opacity: .9 }), 90); const o = new THREE.Object3D(); let i = 0;
  for (let d = L1 - 12; d < D_EXIT + 14 && i < 90; d += 1.5) { const p = pathAt(d); o.position.set(p.x, 0.05, p.z); o.rotation.y = -p.h; o.updateMatrix(); im.setMatrixAt(i++, o.matrix); } im.count = i; guide.add(im); }
guide.visible = false; scene.add(guide);
const ring = new THREE.Mesh(new THREE.TorusGeometry(1.5, 0.07, 8, 32), new THREE.MeshBasicMaterial({ color: 0x7fe7ff, transparent: true, opacity: 0.9 }));
{ const p = pathAt(D_EXIT + 5); ring.position.set(p.x, 1.4, p.z); ring.rotation.y = -p.h + Math.PI / 2; } ring.visible = false; scene.add(ring);

// ------------------------------------------------------------------ characters
let stickerTex = null;
function makeBike() {
  const root = new THREE.Group(), lean = new THREE.Group(); root.add(lean); const wheels = [];
  for (const x of [-0.85, 0.85]) { const wg = new THREE.Group(); wg.position.set(x, 0.42, 0);
    const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.17, 14), mat(0x14171b)); tire.rotation.x = Math.PI / 2; tire.castShadow = true;
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.19, 8), mat(0xff7a3d)); hub.rotation.x = Math.PI / 2;
    const mark = box(0.5, 0.05, 0.2, 0xd8d2c0); wg.add(tire, hub, mark); lean.add(wg); wheels.push(wg); }
  const eng = box(0.85, 0.5, 0.36, 0x2b3139); eng.position.set(0.0, 0.68, 0);
  const tank = new THREE.Mesh(new THREE.IcosahedronGeometry(0.5, 1), mat(0xff7a3d)); tank.scale.set(1.0, 0.55, 0.62); tank.position.set(0.3, 1.0, 0); tank.castShadow = true;
  const seat = box(0.85, 0.14, 0.34, 0x15181c); seat.position.set(-0.42, 0.99, 0);
  const tailBody = box(0.55, 0.1, 0.28, 0xff7a3d); tailBody.position.set(-1.0, 1.04, 0); tailBody.rotation.z = 0.2;
  const tailMat = new THREE.MeshStandardMaterial({ color: 0x551111, emissive: 0xff2222, emissiveIntensity: 0 }); const tail = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.22), tailMat); tail.position.set(-1.28, 1.08, 0);
  const fork = box(0.08, 0.9, 0.08, 0x9aa3ad); fork.position.set(0.7, 0.81, 0); fork.rotation.z = 0.35;
  const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.66, 6), mat(0x15181c)); bar.rotation.x = Math.PI / 2; bar.position.set(0.55, 1.22, 0);
  const hl = new THREE.Mesh(new THREE.SphereGeometry(0.15, 8, 6), new THREE.MeshBasicMaterial({ color: 0xfff1c0 })); hl.position.set(0.86, 1.1, 0);
  const hlg = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex('rgba(255,240,190,.9)', 'rgba(255,200,120,0)'), depthWrite: false, blending: THREE.AdditiveBlending })); hlg.position.set(0.95, 1.1, 0); hlg.scale.set(0.9, 0.9, 1); hlg.material.opacity = 0.6;
  const fender = box(0.5, 0.06, 0.24, 0x2b3139); fender.position.set(0.85, 0.95, 0);
  const hazL = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex('rgba(255,170,40,1)', 'rgba(255,140,0,0)'), depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 })); hazL.scale.set(1.3, 1.3, 1); hazL.position.set(0.95, 1.1, 0);
  const hazR = hazL.clone(); hazR.material = hazL.material.clone(); hazR.position.set(-1.28, 1.08, 0);
  lean.add(eng, tank, seat, tailBody, tail, fork, bar, hl, hlg, fender, hazL, hazR);
  return { root, lean, wheels, tailMat, hazL, hazR };
}
function makeRider() {
  const root = new THREE.Group(); root.rotation.order = 'YXZ';
  const torso = new THREE.Group(); root.add(torso);
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.21, 0.46, 3, 8), mat(0x2b3d52)); body.position.y = 0.36; body.scale.set(0.8, 1, 1.25); body.castShadow = true; torso.add(body);
  const stripe = box(0.3, 0.1, 0.62, 0xffc23d); stripe.position.y = 0.62; torso.add(stripe);
  const pack = box(0.18, 0.34, 0.34, 0x20303f); pack.position.set(-0.22, 0.4, 0); torso.add(pack);
  const hips = box(0.3, 0.2, 0.42, 0x1c2430); root.add(hips);
  const head = new THREE.Group(); head.position.y = 0.98; torso.add(head);
  const helm = new THREE.Mesh(new THREE.IcosahedronGeometry(0.31, 1), mat(0xf3e9d2, { emissive: 0x4a4030 })); helm.scale.set(1.08, 1.0, 0.97); helm.castShadow = true; head.add(helm);
  const visor = box(0.2, 0.13, 0.46, 0x0f141a, { roughness: 0.25, metalness: 0.4 }); visor.position.set(0.22, 0.02, 0); head.add(visor);
  if (stickerTex) for (const s of [1, -1]) { const st = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.3), new THREE.MeshBasicMaterial({ map: stickerTex, transparent: true, depthWrite: false })); st.position.set(-0.04, 0.08, 0.322 * s); if (s < 0) st.rotation.y = Math.PI; head.add(st); }
  const arm = (z) => { const up = new THREE.Group(); up.position.set(0, 0.72, z); torso.add(up);
    const ub = box(0.13, 0.4, 0.13, 0x2b3d52); ub.position.y = -0.2; up.add(ub); const fo = new THREE.Group(); fo.position.y = -0.4; up.add(fo);
    const fb = box(0.11, 0.38, 0.11, 0x2b3d52); fb.position.y = -0.19; fo.add(fb); const glove = new THREE.Mesh(new THREE.SphereGeometry(0.09, 6, 5), mat(0x15181c)); glove.position.y = -0.4; fo.add(glove); return { up, fo }; };
  const aL = arm(-0.29), aR = arm(0.29);
  const leg = (z) => { const th = new THREE.Group(); th.position.set(0, 0, z); root.add(th); const tb = box(0.18, 0.52, 0.18, 0x1c2430); tb.position.y = -0.26; th.add(tb);
    const sh = new THREE.Group(); sh.position.y = -0.52; th.add(sh); const sb = box(0.16, 0.5, 0.16, 0x1c2430); sb.position.y = -0.25; sh.add(sb); const boot = box(0.3, 0.13, 0.19, 0x15181c); boot.position.set(0.06, -0.54, 0); sh.add(boot); return { th, sh }; };
  const lL = leg(-0.16), lR = leg(0.16);
  return { root, torso, head, aL, aR, lL, lR };
}
function poseRider(r, pose, hand = 0, headYaw = 0) {
  const L = (a, b) => lerp(a, b, pose);
  r.torso.rotation.z = L(-0.55, 0); r.head.rotation.z = L(0.35, 0); r.head.rotation.y = headYaw;
  for (const l of [r.lL, r.lR]) { l.th.rotation.z = L(1.2, 0.02); l.sh.rotation.z = L(-1.3, 0); }
  for (const a of [r.aL, r.aR]) { a.up.rotation.z = L(1.5, 0.06); a.fo.rotation.z = L(-0.2, 0.1); }
  r.aR.up.rotation.z = lerp(L(1.5, 0.06), 2.5, hand); r.aR.fo.rotation.z = lerp(L(-0.2, 0.1), 1.6, hand);
}

let bolt, screenMesh, screenCtx, screenTex, lastTip = -1;
function makeBolt() {
  const root = new THREE.Group();
  const dome = new THREE.Mesh(new THREE.IcosahedronGeometry(0.36, 1), mat(0xffc23d, { emissive: 0x3a2a00 })); dome.scale.set(1.05, 0.95, 1); dome.castShadow = true; root.add(dome);
  const white = new THREE.MeshBasicMaterial({ color: 0xffffff }), black = new THREE.MeshBasicMaterial({ color: 0x0a0a0a });
  const eyes = [], pups = [];
  for (const z of [-0.15, 0.15]) { const g = new THREE.Group(); g.position.set(0.3, 0.17, z); const ball = new THREE.Mesh(new THREE.SphereGeometry(0.125, 14, 10), white); const pu = new THREE.Mesh(new THREE.SphereGeometry(0.06, 10, 8), black); pu.position.set(0.1, 0, 0); g.add(ball, pu); root.add(g); eyes.push(g); pups.push(pu); }
  const mouth = new THREE.Group(); mouth.position.set(0.355, -0.07, 0); root.add(mouth);
  const cavity = new THREE.Mesh(new THREE.BoxGeometry(0.05, 1, 0.36), new THREE.MeshBasicMaterial({ color: 0x1a0606 })); mouth.add(cavity);
  const toothM = new THREE.MeshBasicMaterial({ color: 0xfaf6e8 }); const lower = new THREE.Group(); mouth.add(lower);
  for (const z of [-0.13, -0.065, 0, 0.065, 0.13]) { const u = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.055, 0.055), toothM); u.position.set(0.012, -0.027, z); mouth.add(u); const l = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 0.055), toothM); l.position.set(0.012, 0, z); lower.add(l); }
  for (const z of [-1, 1]) { const ear = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.06, 8), mat(0xff7a3d)); ear.rotation.x = Math.PI / 2; ear.position.set(-0.02, -0.02, 0.37 * z); root.add(ear); }
  const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.2, 5), mat(0x9aa3ad)); ant.position.set(-0.05, 0.42, 0); root.add(ant);
  const tip = new THREE.Mesh(new THREE.SphereGeometry(0.045, 8, 6), new THREE.MeshBasicMaterial({ color: 0xffffff })); tip.position.set(-0.05, 0.54, 0); root.add(tip);
  root.scale.setScalar(1.2);
  return { root, eyes, pups, cavity, lower };
}
const MOODS = { ride: { e: 1, p: 1 }, slip_in: { e: 1.25, p: 0.7 }, slip: { e: 1.5, p: 0.5, m: 0.12 }, after: { e: 0.85, p: 1 }, intro: { e: 1, p: 1 }, lesson1: { e: 1, p: 1 }, lesson2: { e: 1.1, p: 1 }, lesson3: { e: 1, p: 1 }, outro: { e: 0.55, p: 1, m: 0.06 } };
let SCREEN_TITLE = 'KEY TIP  |  SAND ON A BEND';
const TIPS = ['Slow down BEFORE the bend', 'Eyes on the EXIT', 'Sand? Stay upright. No hard brake.'];
function drawScreen(active) {
  const g = screenCtx; g.clearRect(0, 0, 1024, 600);
  const rr = (x, y, w, h, r) => { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); };
  rr(14, 14, 996, 572, 38); g.fillStyle = 'rgba(6,18,26,0.92)'; g.fill(); g.lineWidth = 7; g.strokeStyle = '#7fe7ff'; g.stroke();
  g.fillStyle = '#7fe7ff'; g.font = '700 32px Poppins'; g.fillText(SCREEN_TITLE, 56, 86);
  TIPS.forEach((txt, i) => { const y = 150 + i * 140, on = active === i + 1;
    if (on) { rr(40, y - 6, 944, 112, 26); g.fillStyle = 'rgba(127,231,255,0.18)'; g.fill(); }
    g.beginPath(); g.arc(104, y + 50, 34, 0, 7); g.fillStyle = on ? '#7fe7ff' : 'rgba(255,255,255,0.18)'; g.fill();
    g.fillStyle = on ? '#06121a' : 'rgba(255,255,255,0.6)'; g.font = '700 38px Poppins'; g.textAlign = 'center'; g.fillText(String(i + 1), 104, y + 63); g.textAlign = 'left';
    g.fillStyle = on ? '#ffffff' : 'rgba(255,255,255,0.5)'; g.font = '700 40px Poppins'; g.fillText(txt, 164, y + 63); });
  screenTex.needsUpdate = true;
}
function makeScreen() {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 600; screenCtx = c.getContext('2d');
  screenTex = new THREE.CanvasTexture(c); screenTex.colorSpace = THREE.SRGBColorSpace;
  screenMesh = new THREE.Mesh(new THREE.PlaneGeometry(2.3, 1.348), new THREE.MeshBasicMaterial({ map: screenTex, transparent: true, depthTest: false, toneMapped: false, fog: false }));
  screenMesh.renderOrder = 20; screenMesh.visible = false; camera.add(screenMesh); scene.add(camera); drawScreen(0);
}
const INC_MAP = { truck: 'dog', cardoor: 'dog', rockfall: 'dog', ball: 'dog',  cow: 'dog', speedbreaker: 'pothole' };
const bikeA = makeBike(), bikeB = makeBike(); let riderA, riderB, dog;
function makeDog() {
  const root = new THREE.Group(), c = 0xc9a26b, d2 = 0x8a6a40;
  const body = box(0.95, 0.38, 0.4, c); body.position.set(0, 0.62, 0);
  const head = box(0.36, 0.3, 0.32, c); head.position.set(0.62, 0.8, 0);
  const snout = box(0.2, 0.14, 0.18, d2); snout.position.set(0.86, 0.74, 0);
  const ear1 = box(0.1, 0.18, 0.08, d2); ear1.position.set(0.58, 1.02, 0.12); const ear2 = ear1.clone(); ear2.position.z = -0.12;
  const tail = box(0.4, 0.08, 0.08, d2); tail.position.set(-0.62, 0.84, 0); tail.rotation.z = 0.7;
  root.add(body, head, snout, ear1, ear2, tail);
  const legs = [];
  for (const [x, z] of [[0.35, 0.14], [0.35, -0.14], [-0.35, 0.14], [-0.35, -0.14]]) { const g = new THREE.Group(); g.position.set(x, 0.45, z); const l = box(0.11, 0.45, 0.11, d2); l.position.y = -0.22; g.add(l); root.add(g); legs.push(g); }
  root.scale.setScalar(1.7); root.visible = false; return { root, legs, body, head };
}
function applyPalette(pal) {  // recolor bike, jacket and helmet so reels do not look like clones
  if (!pal) return; const map = { 0xff7a3d: pal.bike, 0x2b3d52: pal.jacket, 0xf3e9d2: pal.helmet };
  scene.traverse(o => { if (o.material && o.material.color && !o.isSprite) { const h = o.material.color.getHex(); if (map[h]) { o.material = o.material.clone(); o.material.color.set(map[h]); } } });
}

// dust puffs
const dustTex = glowTex('rgba(225,200,160,.9)', 'rgba(225,200,160,0)'); const dust = [];
for (let i = 0; i < 40; i++) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: dustTex, depthWrite: false, transparent: true, opacity: 0 })); s.visible = false; scene.add(s); dust.push(s); }

// ------------------------------------------------------------------ story logic
let ST = null; const capEl = document.getElementById('cap'), fadeEl = document.getElementById('fade'), mascotEl = document.getElementById('mascot');
const tmpFrame = new THREE.Object3D(); scene.add(tmpFrame);
const V = (x, y, z) => new THREE.Vector3(x, y, z);

function leanAt(d, v) { return clamp(0.55 * curv(d + 1.2) * v * v, 0, 0.55); }

// slide kinematics after the slip (slow motion): distance along tangent
const V0 = 4.6, AB = 2.1, AR = 3.0;
const slideD = (tau, a) => { const ts = V0 / a; const t = Math.min(tau, ts); return V0 * t - 0.5 * a * t * t; };

function placeBike(b, d, lean, pitch, spinD) {
  const p = pathAt(d); b.root.position.set(p.x, 0, p.z); b.root.rotation.y = -p.h; b.lean.rotation.x = lean; b.lean.rotation.z = pitch;
  for (const w of b.wheels) w.rotation.z = -spinD / 0.42;
}

function tankWorld(b) { b.root.updateMatrixWorld(true); return b.lean.localToWorld(V(0.35, 1.5, 0)); }


// ------------------------------------------------------------------ look themes (same story, different style)
function applyTheme(style) {
  if (style === 'bright_day') {
    skyMesh.material = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false,
      vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }',
      fragmentShader: 'varying vec3 vP; void main(){ float h = normalize(vP).y; vec3 c = mix(vec3(.86,.95,1.), vec3(.30,.62,.92), smoothstep(0., .55, h)); gl_FragColor = vec4(c, 1.); }' });
    scene.fog = new THREE.Fog(0xcfe9f7, 40, 200);
    sun.visible = false; sunCore.visible = false; if (window.__stars) window.__stars.visible = false;
    hemi.color.set(0xffffff); hemi.groundColor.set(0xa9c79a); hemi.intensity = 2.3;
    key.color.set(0xfff0d0); key.intensity = 2.6; fill.intensity = 0.6;
    renderer.toneMappingExposure = 1.0;
    ground.material.color.set(0x7cc06a);
  } else if (style === 'neon_wire') {
    renderer.toneMapping = THREE.NoToneMapping;
    scene.background = new THREE.Color(0x020308); scene.fog = new THREE.Fog(0x020308, 25, 120);
    skyMesh.visible = false; sun.visible = false; sunCore.visible = false;
    const cols = [0x7fe7ff, 0xff3df0, 0x7fe7ff, 0xb6ff3d], dark = 0x03040a; let n = 0;
    scene.traverse(o => {
      if (!o.isMesh || o === skyMesh || o === sunCore) return;
      if (o.material && (o.material.isMeshBasicMaterial || o.material.isShaderMaterial)) return;
      o.geometry.computeBoundingSphere();
      const big = o.geometry.boundingSphere.radius > 60;
      o.material = new THREE.MeshBasicMaterial({ color: dark });
      o.castShadow = false; o.receiveShadow = false;
      if (big || o.isInstancedMesh) return;
      const c = cols[(n++) % cols.length];
      o.add(new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 25), new THREE.LineBasicMaterial({ color: c, toneMapped: false })));
    });
    ground.material = new THREE.MeshBasicMaterial({ color: 0x03040a });
  }
}
let worldCam = null, actor = null;
window.initStory = async (story) => {
  ST = story;
  if (ST.badge) { const b = document.createElement('div'); b.textContent = ST.badge;
    b.style.cssText = 'position:absolute;top:70px;left:50%;transform:translateX(-50%);z-index:30;padding:8px 20px;border-radius:30px;background:rgba(0,0,0,.6);color:#fff;font:700 26px Poppins,sans-serif;white-space:nowrap';
    capEl.parentElement.appendChild(b); }
  if (ST.screen) { SCREEN_TITLE = ST.screen.title; ST.screen.tips.forEach((x, i) => { TIPS[i] = x; }); }
  if (ST.patch_color) window.__patch.traverse(o => { if (o.material) o.material.color.set(ST.patch_color); });
  const img = new Image(); img.src = 'mascot.jpg'; await img.decode();
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'); g.drawImage(img, 0, 0, 256, 256);
  const id = g.getImageData(0, 0, 256, 256); for (let i = 0; i < id.data.length; i += 4) { const l = id.data[i]; id.data[i] = id.data[i + 1] = id.data[i + 2] = 255; id.data[i + 3] = l > 120 ? 255 : 0; }
  g.putImageData(id, 0, 0); stickerTex = new THREE.CanvasTexture(c);
  riderA = makeRider(); riderB = makeRider(); scene.add(bikeA.root, bikeB.root, riderA.root, riderB.root); dog = makeDog(); scene.add(dog.root);
  if (ACTORS[ST.incident]) { const made = ACTORS[ST.incident](); const hold = new THREE.Group(); hold.add(made.g); actor = { g: hold, move: made.move }; scene.add(hold); }
  await document.fonts.load('700 40px Poppins'); await document.fonts.ready; bolt = makeBolt(); scene.add(bolt.root); makeScreen();
  const L = ST.lines; const S0 = (n) => L.find(l => l.scene === n).start; ST.T = { ride0: 0, slipIn: S0('slip_in'), slip: S0('slip'), after: S0('after'), intro: S0('intro'), lesson: S0('lesson1'), l8: S0('lesson2'), l9: S0('lesson3'), outro: S0('outro'), end: ST.total };
  applyPalette(ST.palette); applyTheme(ST.style); document.body.classList.add(ST.style || 'lowpoly3d');
  if (ST.style !== 'neon_wire') worldCam = applyWorld(ST.world || pickWorld(), { scene, ground, skyMesh, hemi, key, rng, pathAt, d0: D0, d1: D1 });
};

function lineAt(t) { let cur = -1; ST.lines.forEach((l, i) => { if (l.start - 0.15 <= t) cur = i; }); return cur; }

// ------------------------------------------------------------------ "tips" format: no bike, a big tip card over a calm moving backdrop
function renderTips(t) {
  const T = ST.T, L = ST.lines;
  bikeA.root.visible = riderA.root.visible = bikeB.root.visible = riderB.root.visible = false; window.__patch.visible = false;
  guide.visible = ring.visible = false; for (const s of dust) s.visible = false; if (bolt) bolt.root.visible = false;
  const d = lerp(-20, 30, t / T.end), p = pathAt(d), q = pathAt(d + 8);
  camera.position.set(p.x + 0.8 * Math.sin(t * 0.5), 2.4 + 0.15 * Math.sin(t * 0.7), p.z); camera.lookAt(q.x, 1.4, q.z); camera.updateMatrixWorld();
  const liS = lineAt(t), scN = liS >= 0 ? L[liS].scene : '';
  const tipN = { lesson1: 1, lesson2: 2, lesson3: 3, outro: 3 }[scN] || 0;
  if (tipN !== lastTip) { drawScreen(tipN); lastTip = tipN; }
  const so = sm((t - 0.5) / 0.6) * (1 - sm((t - (T.end - 1.0)) / 0.6));
  screenMesh.visible = so > 0.01; screenMesh.material.opacity = so;
  screenMesh.position.set(0, -0.15 + 0.04 * Math.sin(t * 1.3), -3.7); screenMesh.scale.setScalar(0.8); screenMesh.rotation.set(0, 0.05 * Math.sin(t * 0.9), 0);
  key.position.set(p.x + 9, 7, p.z + 15); key.target.position.set(p.x, 0, p.z); key.target.updateMatrixWorld();
  fill.position.set(p.x - 8, 6, p.z - 10); fill.target.position.set(p.x, 0, p.z);
  renderer.render(scene, camera);
  const li = lineAt(t); let html = '', op = 0;
  if (li >= 0) { const l = L[li], a = clamp((t - l.start + 0.15) / 0.3), b = clamp((l.end + 0.35 - t) / 0.35); op = Math.min(a, li === L.length - 1 ? 1 : b);
    const em = new Set((l.emph || []).map(x => x.toLowerCase())); html = l.text.split(' ').map(w => em.has(w.toLowerCase().replace(/[.,!?']/g, '')) ? `<span class="e">${w}</span>` : w).join(' '); }
  if (capEl.innerHTML !== html) capEl.innerHTML = html; capEl.className = ''; capEl.style.opacity = op; capEl.style.transform = `translateY(${(1 - op) * 10}px)`;
  fadeEl.style.opacity = Math.max(1 - clamp(t / 0.5), clamp((t - (T.end - 0.8)) / 0.8)); mascotEl.style.opacity = 0;
}

window.renderAt = (t) => {
  if (ST.format === 'tips') return renderTips(t);
  const T = ST.T, L = ST.lines; const focus = V(0, 0, 0); let camPos = V(0, 2, 6), camLook = V(0, 1, 0);
  const showA = t < T.lesson - 0.05, showB = !showA;
  bikeA.root.visible = riderA.root.visible = showA; bikeB.root.visible = riderB.root.visible = showB;
  guide.visible = ring.visible = false; let hazard = 0, skPos = null; for (const s of dust) s.visible = false;

  if (showA) {
    // ---- story bike
    const inc = INC_MAP[ST.incident] || ST.incident || 'slip';
    const slipT = T.slip; let d, v, lean, pitch = 0, bikeFell = inc === 'slip' && t >= slipT;
    let dAt = (tt) => tt < T.slipIn ? lerp(16, 41, tt / T.slipIn) : lerp(41, D_SAND - 0.3, 1 - Math.pow(1 - clamp((tt - T.slipIn) / (slipT - T.slipIn)), 1.6));
    if (inc === 'pothole') { const vP = (D_SAND - 0.3 - 41) / (slipT - T.slipIn), dur = T.intro - slipT;
      dAt = (tt) => tt < T.slipIn ? lerp(16, 41, tt / T.slipIn) : tt <= slipT ? 41 + (tt - T.slipIn) * vP : (D_SAND - 0.3) + vP * dur * 0.5 * (1 - Math.pow(1 - clamp((tt - slipT) / dur), 2)); }
    const tEnd = inc === 'pothole' ? T.lesson : slipT;
    const tc = Math.min(t, tEnd); d = dAt(tc); v = (dAt(Math.min(tc + 0.05, tEnd)) - dAt(Math.max(tc - 0.05, 0))) / 0.1;
    const brakeT = T.slipIn + 0.55 * (slipT - T.slipIn); const braking = inc !== 'pothole' && t > brakeT && (inc === 'dog' ? t < T.after + 0.5 : t < slipT);
    const bu = clamp((t - slipT) / 0.6), bounce = inc === 'pothole' ? Math.sin(Math.PI * bu) : 0;
    pitch = inc === 'pothole' ? 0.16 * bounce * Math.cos(bu * 9) : -0.11 * sm((tc - brakeT) / 0.4) * (inc === 'dog' ? 1 - sm((t - T.after) / 0.8) : 1);
    lean = leanAt(d, Math.max(v, 2.5)) + (inc === 'pothole' ? 0.05 * bounce : 0.06 * sm((tc - brakeT) / 0.4));
    const bob = Math.sin(t * 6) * 0.012 + 0.3 * bounce;
    bikeA.tailMat.emissiveIntensity = braking || bikeFell ? 2.2 : 0.1;
    if (window.__patch) window.__patch.visible = inc !== 'dog';
    const pS = pathAt(D_SAND - 0.3), hS = pS.h; const tan = V(Math.cos(hS), 0, Math.sin(hS));
    if (!bikeFell) {
      placeBike(bikeA, d, lean, pitch, d); bikeA.root.position.y = bob; poseRider(riderA, 0, inc === 'slip' ? 0 : sm((t - (inc === 'dog' ? T.after : T.after - 0.6)) / 0.6) * (1 - sm((t - T.intro - 1.0) / 0.6)), 0); riderA.root.rotation.set(0, 0, 0);
      bikeA.lean.add(riderA.root); riderA.root.rotation.set(0, 0, 0); riderA.root.position.set(-0.42, 1.14, 0);
      const bp = pathAt(d), a = lerp(1.32, 1.80, clamp(t / T.slipIn)) * Math.PI;
      // blend to the incident frame during the approach
      const wB = sm((t - (T.slipIn - 0.5)) / (slipT - T.slipIn + 0.5));
      const orb = V(bp.x + Math.cos(a) * 7.4, 2.2, bp.z + Math.sin(a) * 7.4);
      tmpFrame.position.set(pS.x, 0, pS.z); tmpFrame.rotation.y = -hS; tmpFrame.updateMatrixWorld(); const fp = tmpFrame.localToWorld(V(-3.2, 2.8, -11.8));
      camPos = orb.lerp(fp, wB); camLook = V(bp.x, 1.0, bp.z).lerp(tmpFrame.localToWorld(V(-0.5, 0.6, 0)), wB); focus.set(bp.x, 0, bp.z); skPos = tankWorld(bikeA);
      if (inc === 'pothole' && t > slipT) { const wF = sm((t - slipT) / 0.9); tmpFrame.position.set(bp.x, 0, bp.z); tmpFrame.rotation.y = -bp.h; tmpFrame.updateMatrixWorld();
        camPos.lerp(tmpFrame.localToWorld(V(-3.0 + 2.0 * clamp((t - slipT) / 6), 1.9, -8.0 + 2.0 * clamp((t - slipT) / 6))), wF); camLook.lerp(V(bp.x, 1.0, bp.z), wF); }
    } else {
      const tau = (t - slipT) * 0.65; const dB = slideD(tau, AB), dR = slideD(tau, AR);
      const spin = 0.7 * sm(tau / 2.2) * (-1); const slideAng = -hS + spin;
      const bPos = V(pS.x, 0, pS.z).addScaledVector(tan, dB); const lat = V(-Math.sin(hS), 0, Math.cos(hS)); // right side
      bikeA.root.position.copy(bPos); bikeA.root.rotation.y = slideAng; bikeA.root.position.y = 0;
      bikeA.lean.rotation.x = lerp(0.3, 1.46, sm(tau / 0.9)); bikeA.lean.rotation.z = lerp(-0.11, 0, sm(tau / 0.9));
      for (const w of bikeA.wheels) w.rotation.z = -(d + slideD(tau, 6)) / 0.42;
      const rPos = V(pS.x, 0, pS.z).addScaledVector(tan, dR * 0.92 + 0.3).addScaledVector(lat, -0.9 - 0.5 * sm(tau / 1.5));
      scene.add(riderA.root);
      const standT = (t - T.after) / 1.9, rise = sm(standT);
      const faceBike = Math.atan2(bPos.x - rPos.x, bPos.z - rPos.z) - Math.PI / 2; // yaw so local +x faces bike
      const slidingYaw = -hS + Math.PI + 0.4 * sm(tau / 1.5);
      const yaw = t < T.after ? slidingYaw : lerp(slidingYaw, faceBike, rise);
      const roll = t < T.after ? 1.5 : lerp(1.5, 0, rise);
      riderA.root.rotation.set(0, yaw, roll); riderA.root.position.set(rPos.x, lerp(0.3, 1.06, t < T.after ? 0 : rise), rPos.z);
      const handT = clamp((t - (T.after + 2.2)) / 0.8);
      poseRider(riderA, t < T.after ? 0.85 : lerp(0.85, 1, rise), sm(handT) * (t < T.intro ? 1 : 1 - sm((t - T.intro - 1.2) / 0.6)), 0);
      hazard = clamp((t - (slipT + 2.0)) / 0.4);
      // dust
      for (let i = 0; i < dust.length; i++) { const tau_i = 0.045 * i; if (tau_i > V0 / AB) continue; const age = (tau - tau_i) / 1.5; if (age < 0 || age > 1) continue;
        const bp2 = V(pS.x, 0, pS.z).addScaledVector(tan, slideD(tau_i, AB)); const r2 = rng(i * 13 + 1); const s = dust[i];
        s.position.set(bp2.x + (r2() - .5) * 1.2, 0.25 + 0.9 * age, bp2.z + (r2() - .5) * 1.2); s.scale.setScalar(0.8 + 2.2 * age); s.material.opacity = 0.45 * (1 - age) * Math.min(1, age * 8 + 0.2); s.visible = true; }
      tmpFrame.position.set(pS.x, 0, pS.z); tmpFrame.rotation.y = -hS; tmpFrame.updateMatrixWorld();
      if (t < T.after) { // slow-motion witness shot
        const p = clamp((t - slipT) / (T.after - slipT));
        camPos = tmpFrame.localToWorld(V(-1.6 + 2.6 * p, 2.4 - 0.3 * p, -11.0 + 1.6 * p)); camLook = bPos.clone().lerp(rPos, 0.45).add(V(0, 0.55, 0)); focus.copy(bPos);
      } else if (t < T.intro) {
        const p = clamp((t - T.after) / (T.intro - T.after)); camPos = tmpFrame.localToWorld(V(7.0 - 1.6 * p, 1.8, -7.4 + 1.0 * p)); camLook = rPos.clone().add(V(0, 0.95, 0)); focus.copy(rPos);
      } else {
        const p = clamp((t - T.intro) / (T.lesson - T.intro));
        const fwd = V(Math.cos(faceBike), 0, -Math.sin(faceBike)); // direction the rider faces
        const right = V(-fwd.z, 0, fwd.x);
        camPos = rPos.clone().addScaledVector(fwd, 4.8 - 1.5 * p).addScaledVector(right, 1.1).add(V(0, 1.75, 0));
        camLook = rPos.clone().add(V(0, 1.42, 0)); focus.copy(rPos); }
      { const tankS = V(pS.x, 1.4, pS.z).addScaledVector(tan, 0.35);
        const hs = tmpFrame.localToWorld(V(1.0, 2.3, -3.8));
        const dC = camPos.clone().sub(rPos); dC.y = 0; dC.normalize(); const perp = V(-dC.z, 0, dC.x);
        const hr = rPos.clone().addScaledVector(dC, 1.4).addScaledVector(perp, 0.4).add(V(0, 1.85, 0));
        const s1 = sm((t - slipT) / 0.9);
        skPos = tankS.clone().lerp(hs, s1); if (t < slipT + 0.9) skPos.y += Math.sin(Math.PI * s1);
        if (t >= T.after) skPos = hs.clone().lerp(hr, sm((t - T.after) / 0.9)); }
    }
    bikeA.hazL.material.opacity = hazard * (Math.sin(t * 7) > 0 ? 0.95 : 0.1); bikeA.hazR.material.opacity = bikeA.hazL.material.opacity;
  } else {
    // ---- lesson replay: gentle, correct line
    const k = [T.lesson, T.l8, T.l9, T.outro, T.end];
    const dk = [24, 33, 44, 66, 100]; let d = dk[0];
    for (let i = 0; i < 4; i++) if (t >= k[i]) d = lerp(dk[i], dk[i + 1], clamp((t - k[i]) / (k[i + 1] - k[i])));
    // soften the corners of the speed profile
    const dd = (tt) => { let x = dk[0]; for (let i = 0; i < 4; i++) if (tt >= k[i]) x = lerp(dk[i], dk[i + 1], clamp((tt - k[i]) / (k[i + 1] - k[i]))); return x; };
    const v = (dd(t + 0.1) - dd(t - 0.1)) / 0.2; const lean = leanAt(d, Math.max(v, 1.2)) * (0.85 + 0.15 * Math.sin(t));
    placeBike(bikeB, d, lean, 0, d); bikeB.root.position.y = Math.sin(t * 5) * 0.01; bikeB.tailMat.emissiveIntensity = t < T.l8 ? 1.6 : 0.1;
    bikeB.hazL.material.opacity = bikeB.hazR.material.opacity = 0; hazard = 0;
    poseRider(riderB, 0, 0, -0.55 * sm((t - T.l8) / 0.8) * (1 - sm((t - T.l9 - 3) / 1.0))); riderB.root.rotation.set(0, 0, 0); bikeB.lean.add(riderB.root); riderB.root.position.set(-0.42, 1.14, 0);
    const bp = pathAt(d), hp = pathAt(d - 3).h;
    tmpFrame.position.set(bp.x, 0, bp.z); tmpFrame.rotation.y = -hp; tmpFrame.updateMatrixWorld();
    const far = 1 + 1.2 * sm((t - T.outro) / (T.end - T.outro));
    camPos = tmpFrame.localToWorld(V(-6.8 * far, 2.3 + 0.8 * (far - 1), -5.0 * far)); camLook = tmpFrame.localToWorld(V(1.2, 0.95, 0)); focus.set(bp.x, 0, bp.z); skPos = tankWorld(bikeB);
    guide.visible = t >= T.lesson + 0.4; ring.visible = t >= T.l8 && t < T.outro; ring.material.opacity = 0.55 + 0.35 * Math.sin(t * 3) ; ring.scale.setScalar(1 + 0.06 * Math.sin(t * 3));
  }

  if (worldCam) worldCam(t, camPos, camLook, showB);
  // things that block the road get a view from behind the rider, so both are in the picture
  if (showA && t > T.slipIn && t < T.intro && (actor || ST.incident === 'cow')) {
    const k = clamp((t - T.slipIn) / (T.intro - T.slipIn)), a1 = pathAt(D_SAND - 8.5 + 1.5 * k), a2 = pathAt(D_SAND + 3), side = 1.8;
    camPos = V(a1.x - Math.sin(a1.h) * side, 3.6, a1.z + Math.cos(a1.h) * side); camLook = V(a2.x, 0.7, a2.z);
  }
  camera.position.copy(camPos); camera.lookAt(camLook);
  const liS = lineAt(t), spk = liS >= 0 ? (L[liS].speaker || 'S') : 'S';
  if (skPos && ST.bolt) { bolt.root.visible = true; bolt.root.position.set(skPos.x, skPos.y + 0.05 * Math.sin(t * 2.2), skPos.z);
    bolt.root.rotation.y = Math.atan2(-(camPos.z - skPos.z), camPos.x - skPos.x);
    const mo = MOODS[liS >= 0 ? L[liS].scene : 'ride'] || MOODS.ride;
    const amp = spk === 'S' ? ((ST.mouth && ST.mouth[Math.floor(t * 30)]) || 0) : 0;
    const open = clamp(0.03 + 0.2 * amp + (mo.m || 0), 0, 0.26);
    bolt.cavity.scale.y = open; bolt.cavity.position.y = -open / 2; bolt.lower.position.y = -open + 0.02;
    const blink = (t % 3.1) < 0.1 ? 0.12 : 1;
    for (const e of bolt.eyes) e.scale.set(1, mo.e * blink, 1);
    const px = 0.03 * Math.sin(t * 1.7), py = 0.02 * Math.sin(t * 2.3);
    for (const p of bolt.pups) { p.position.set(0.1, py, px); p.scale.setScalar(mo.p); }
  } else bolt.root.visible = false;
  const scN = liS >= 0 ? L[liS].scene : ''; const tipN = showB ? ({ lesson1: 1, lesson2: 2, lesson3: 3 }[scN] || 0) : 0;
  if (tipN > 0 && tipN !== lastTip) { drawScreen(tipN); lastTip = tipN; }
  const so = showB ? sm((t - T.lesson) / 0.6) * (1 - sm((t - (T.outro - 0.3)) / 0.5)) : 0;
  screenMesh.visible = so > 0.01; screenMesh.material.opacity = so;
  screenMesh.position.set(0, -1.24 + 0.04 * Math.sin(t * 1.3), -5.2); screenMesh.scale.setScalar(0.9); screenMesh.rotation.set(-0.03, 0.05 * Math.sin(t * 0.9), 0);
  { const incD = INC_MAP[ST.incident] || ST.incident || 'slip'; const su = clamp((t - (T.slip - 1.0)) / 2.4);
    dog.root.visible = !actor && incD === 'dog' && showA && su > 0 && su < 1;
    if (actor) { const pA = pathAt(D_SAND + 4.2); actor.g.visible = showA && su > 0; actor.g.position.set(pA.x, 0, pA.z); actor.g.rotation.y = -pA.h - Math.PI / 2;
      actor.move(su); }
    if (dog.root.visible) { const pD = pathAt(D_SAND + 4.2), nL = V(-Math.sin(pD.h), 0, Math.cos(pD.h)), off = lerp(-5.5, 5.5, su);
      dog.root.position.set(pD.x + nL.x * off, 0, pD.z + nL.z * off); dog.root.rotation.y = Math.atan2(-nL.z, nL.x);
      const cow = ST.incident === 'cow'; dog.root.scale.setScalar(cow ? 2.9 : 1.7); if (cow && !dog.cow) { dog.cow = 1; dog.root.traverse(o => { if (o.material) { o.material = o.material.clone(); o.material.color.set(o.material.color.getHex() === 0xc9a26b ? 0xf2efe6 : 0x3a3330); } }); }
      dog.legs.forEach((l, i) => { l.rotation.z = Math.sin(t * 17 + (i % 2) * Math.PI) * 0.95; }); dog.root.position.y = Math.abs(Math.sin(t * 17)) * 0.08; } }
  key.position.set(focus.x + 9, 7, focus.z + 15); key.target.position.copy(focus); key.target.updateMatrixWorld();
  fill.position.set(focus.x - 8, 6, focus.z - 10); fill.target.position.copy(focus);
  renderer.render(scene, camera);

  // ---- overlays: caption, fade, mascot
  const li = lineAt(t); let html = '', op = 0;
  if (li >= 0) { const l = L[li], a = clamp((t - l.start + 0.15) / 0.3), b = clamp((l.end + 0.35 - t) / 0.35); op = Math.min(a, li === L.length - 1 ? 1 : b);
    const em = new Set((l.emph || []).map(s => s.toLowerCase())); html = l.text.split(' ').map(w => em.has(w.toLowerCase().replace(/[.,!?']/g, '')) ? `<span class="e">${w}</span>` : w).join(' '); }
  if (capEl.innerHTML !== html) capEl.innerHTML = html; capEl.className = (li >= 0 && L[li].speaker === 'A') ? 'a' : ''; capEl.style.opacity = op; capEl.style.transform = `translateY(${(1 - op) * 10}px)`;
  let f = Math.max(1 - clamp(t / 0.5), clamp((t - (T.end - 0.8)) / 0.8)); const cut = T.lesson; f = Math.max(f, 1 - clamp(Math.abs(t - cut) / 0.4));
  fadeEl.style.opacity = f;
  mascotEl.style.opacity = 0;
};

// Cold open: the first second shows the dangerous moment, then the story starts from the beginning.
const storyFrame = window.renderAt;
window.renderAt = (t) => {
  if (t >= 1.0 || ST.format === 'tips') return storyFrame(t);
  storyFrame(ST.T.slip + 0.15 + t * 0.55);
  capEl.textContent = ST.lines[0].text; capEl.className = ''; capEl.style.opacity = 1; fadeEl.style.opacity = 0;
};
