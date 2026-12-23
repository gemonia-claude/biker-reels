// 8 places with their own camera angle. A new one for every reel, so 4 a day look different.
import * as THREE from 'three';

// sky: horizon, middle, top. cam: [turn (radians), distance, extra height]
const WORLDS = {
  city_night:  { sky: [0x3b2a6b, 0x14163a, 0x05060f], ground: 0x15161f, sun: 0x8fa6ff, amb: 0x8090d0, prop: 'building', trees: false, stars: true, cam: [0, 1, 0] },
  desert_noon: { sky: [0xf6d9a0, 0x9fcbe6, 0x4f90c8], ground: 0xc9a066, sun: 0xfff2d0, amb: 0xffe8c0, prop: 'cactus', trees: false, cam: [0.5, 1.25, 1.4] },
  snow_hills:  { sky: [0xe8eef6, 0xb4c6dc, 0x7891b4], ground: 0xdfe8f0, sun: 0xffffff, amb: 0xbfd0e8, prop: 'peak', trees: true, fall: 'snow', cam: [-0.4, 0.8, -0.4] },
  rain_dusk:   { sky: [0x4a5866, 0x2b3743, 0x111820], ground: 0x1b2a2c, sun: 0x9fb4c8, amb: 0x8fa6b8, prop: 'pole', trees: true, fall: 'rain', cam: [0.15, 1.0, -0.4] },
  market_eve:  { sky: [0xffb36b, 0xc0607a, 0x3a2a55], ground: 0x6a4a3a, sun: 0xffc080, amb: 0xffc0a0, prop: 'stall', trees: false, cam: [-0.3, 0.85, 0.3] },
  coast_day:   { sky: [0xcdeefa, 0x6fc3ee, 0x2a7ac8], ground: 0x1f8fb0, sun: 0xfff6e0, amb: 0xcfeaff, prop: 'palm', trees: false, cam: [-0.6, 1.2, 0.9] },
  top_drone:   { sky: [0xbfe0c0, 0x7fb8c8, 0x3a6a90], ground: 0x3f7a3a, sun: 0xfff0c8, amb: 0xd0f0d0, prop: 'rock', trees: true, cam: [0.2, 1.1, 6.5] },
  red_canyon:  { sky: [0xffa45c, 0x9a4a5a, 0x2a1a3a], ground: 0x7a3524, sun: 0xff9a60, amb: 0xffb090, prop: 'cliff', trees: false, stars: true, cam: [0.35, 1.08, -0.1] },
};
export const NAMES = Object.keys(WORLDS);

// 4 runs a day (about 10, 14, 19 and 22 India time) get 4 places, the next day gets the other 4.
export function pickWorld(now = new Date()) {
  const ist = new Date(now.getTime() + 5.5 * 3600e3), h = ist.getUTCHours();
  const slot = h < 12 ? 0 : h < 17 ? 1 : h < 21 ? 2 : 3;
  const day = Math.floor(ist.getTime() / 86400e3);
  return NAMES[(day * 4 + slot) % NAMES.length];
}

const lambert = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, flatShading: true, roughness: 0.9, ...o });
function mesh(geo, color, x, y, z, o) { const m = new THREE.Mesh(geo, lambert(color, o)); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; return m; }
const box = (w, h, d, c, x, y, z, o) => mesh(new THREE.BoxGeometry(w, h, d), c, x, y, z, o);
const cyl = (a, b, h, n, c, x, y, z) => mesh(new THREE.CylinderGeometry(a, b, h, n), c, x, y, z);
const cone = (r, h, n, c, x, y, z) => mesh(new THREE.ConeGeometry(r, h, n), c, x, y, z);

function makeProp(kind, r) {
  const g = new THREE.Group(), pick = (a) => a[Math.floor(r() * a.length)];
  if (kind === 'building') {
    const h = 5 + r() * 13, w = 3 + r() * 2.5;
    g.add(box(w, h, w, pick([0x232742, 0x2b2f52, 0x1c2038]), 0, h / 2, 0));
    const col = pick([0xffd27a, 0x7fe7ff, 0xff7ac8]), lit = new THREE.MeshBasicMaterial({ color: col });
    for (let y = 1.4; y < h - 0.8; y += 1.5) for (const s of [-1, 1]) {
      if (r() < 0.45) continue;
      const a = new THREE.Mesh(new THREE.BoxGeometry(w * 0.6, 0.45, 0.06), lit); a.position.set(0, y, s * (w / 2 + 0.02)); g.add(a);
      const b = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.45, w * 0.6), lit); b.position.set(s * (w / 2 + 0.02), y, 0); g.add(b);
    }
  } else if (kind === 'cactus') {
    const h = 2 + r() * 2.5; g.add(cyl(0.3, 0.35, h, 7, 0x3f7d4a, 0, h / 2, 0));
    g.add(cyl(0.18, 0.18, 1.2, 6, 0x3f7d4a, 0.6, h * 0.62, 0), box(0.6, 0.25, 0.3, 0x3f7d4a, 0.3, h * 0.45, 0));
    if (r() < 0.6) g.add(mesh(new THREE.IcosahedronGeometry(0.8 + r(), 0), 0xb08050, 2, 0.4, 1));
  } else if (kind === 'peak') {
    const h = 6 + r() * 9; g.add(cone(h * 0.55, h, 5, 0x6f87a6, 0, h / 2, 0), cone(h * 0.2, h * 0.36, 5, 0xf6fbff, 0, h * 0.83, 0));
  } else if (kind === 'pole') {
    g.add(cyl(0.12, 0.16, 6, 6, 0x2b2620, 0, 3, 0), box(1.8, 0.14, 0.14, 0x2b2620, 0, 5.6, 0));
    g.add(box(2 + r() * 2, 1.8, 2, pick([0x394a55, 0x4a3f48]), 3, 0.9, 0));
  } else if (kind === 'stall') {
    g.add(box(2.6, 1.0, 1.8, 0x7a5236, 0, 0.5, 0));
    for (const x of [-1.25, 1.25]) g.add(cyl(0.07, 0.07, 2.6, 5, 0x3a2a20, x, 1.3, 0));
    g.add(box(3.1, 0.18, 2.3, pick([0xd8433b, 0x2f9e78, 0xe8a82c, 0x3b6fd8]), 0, 2.65, 0));
    for (let i = 0; i < 6; i++) g.add(mesh(new THREE.IcosahedronGeometry(0.17, 0), pick([0xff8c1a, 0xc62f2f, 0x8ac926]), -1 + i * 0.4, 1.15, 0.4));
  } else if (kind === 'palm') {
    const h = 3.5 + r() * 2; g.add(cyl(0.16, 0.28, h, 6, 0x8a6a45, 0, h / 2, 0));
    for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3, l = box(2.2, 0.08, 0.55, 0x2f9e5a, Math.cos(a), h - 0.15, -Math.sin(a)); l.rotation.set(0, a, -0.25); g.add(l); }
    g.add(mesh(new THREE.IcosahedronGeometry(0.9 + r() * 0.8, 0), 0xe6d3a0, 2.2, 0.2, 0));
  } else if (kind === 'rock') {
    const s = 0.8 + r() * 2.2; g.add(mesh(new THREE.IcosahedronGeometry(s, 0), 0x8a8f86, 0, s * 0.45, 0));
    if (r() < 0.5) g.add(box(2.4, 1.6, 2, 0xe8dcc0, 4, 0.8, 0), cone(2.0, 1.2, 4, 0xb8452f, 4, 2.2, 0));
  } else {
    const h = 5 + r() * 9; g.add(cyl(2 + r() * 2, 3 + r() * 2.5, h, 6, pick([0x8f3b24, 0xa84a2a, 0x702c22]), 0, h / 2, 0));
  }
  return g;
}

export function applyWorld(name, { scene, ground, skyMesh, hemi, key, rng, pathAt, d0, d1 }) {
  const w = WORLDS[name] || WORLDS.city_night;
  const col = (c) => new THREE.Color(c);
  skyMesh.material = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { a: { value: col(w.sky[0]) }, b: { value: col(w.sky[1]) }, c: { value: col(w.sky[2]) } },
    vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }',
    fragmentShader: 'uniform vec3 a,b,c; varying vec3 vP; void main(){ float h = normalize(vP).y; vec3 k = mix(a,b,smoothstep(0.,.16,h)); gl_FragColor = vec4(mix(k,c,smoothstep(.1,.7,h)),1.); \n#include <colorspace_fragment>\n }' });
  scene.fog = new THREE.Fog(col(w.sky[0]).lerp(col(w.sky[1]), 0.5), 40, 190);
  ground.material = lambert(w.ground, { flatShading: false });
  hemi.color.set(w.amb); hemi.groundColor.set(w.ground); key.color.set(w.sun);
  if (window.__stars) window.__stars.visible = !!w.stars;
  // hide the old sunset sun, the far hills and (in some places) the pine trees
  scene.traverse((o) => {
    if (o.isSprite && o.scale.x > 100) o.visible = false;
    if (o.geometry?.type === 'CircleGeometry' && o.geometry.parameters.radius === 15) o.visible = false;
    if (o.geometry?.type === 'IcosahedronGeometry' && o.geometry.parameters.radius > 30) o.visible = false;
    if (!w.trees && o.isInstancedMesh && ['ConeGeometry', 'CylinderGeometry'].includes(o.geometry.type)) o.visible = false;
  });
  scene.traverse((o) => { // lamp poles can cross in front of the camera, so they are removed
    const g = o.geometry;
    if ((o.isSprite && o.scale.x < 20) || (g?.type === 'BoxGeometry' && g.parameters.height === 4.4) || (g?.type === 'SphereGeometry' && g.parameters.radius === 0.2)) o.visible = false;
  });
  // props along both sides, never closer than 13 units to any part of the road
  const r = rng(21 + NAMES.indexOf(name)), road = [];
  for (let d = d0; d <= d1; d += 2) road.push(pathAt(d));
  let n = 0;
  for (let k = 0; k < 1500 && n < 90; k++) {
    const p = pathAt(d0 + r() * (d1 - d0)), off = (13 + r() * 30) * (r() < 0.5 ? -1 : 1);
    const x = p.x - Math.sin(p.h) * off, z = p.z + Math.cos(p.h) * off;
    if (road.some((q) => (q.x - x) ** 2 + (q.z - z) ** 2 < 169)) continue;
    const g = makeProp(w.prop, r); g.position.set(x, 0, z); g.rotation.y = -p.h; scene.add(g); n++;
  }
  // rain or snow around the camera
  let drops = null;
  if (w.fall) {
    const rain = w.fall === 'rain', count = rain ? 500 : 350, geo = new THREE.BoxGeometry(rain ? 0.015 : 0.06, rain ? 0.5 : 0.06, rain ? 0.015 : 0.06);
    drops = new THREE.InstancedMesh(geo, new THREE.MeshBasicMaterial({ color: rain ? 0xb8d4e8 : 0xffffff, transparent: true, opacity: rain ? 0.55 : 0.9 }), count);
    drops.frustumCulled = false; drops.userData = { rain, seeds: Array.from({ length: count }, () => [r() * 24 - 12, r() * 12, r() * 24 - 12]) }; scene.add(drops);
  }
  const o = new THREE.Object3D();
  return (t, camPos, camLook, lesson) => {
    const [turn, dist, up] = lesson ? [0, 1.1, Math.min(w.cam[2], 3)] : w.cam; // the tips part keeps a steady view
    const off = camPos.clone().sub(camLook).applyAxisAngle(new THREE.Vector3(0, 1, 0), turn).multiplyScalar(dist);
    camPos.copy(camLook).add(off); camPos.y = Math.max(0.6, camPos.y + up);
    if (drops) {
      const { rain, seeds } = drops.userData;
      seeds.forEach(([x, y, z], i) => {
        const yy = (((y - t * (rain ? 14 : 1.6)) % 12) + 12) % 12;
        o.position.set(camLook.x + x + (rain ? 0 : Math.sin(t + i) * 0.3), yy, camLook.z + z); o.updateMatrix(); drops.setMatrixAt(i, o.matrix);
      });
      drops.instanceMatrix.needsUpdate = true;
    }
  };
}
