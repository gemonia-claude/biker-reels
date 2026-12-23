// New things that block the road. Each has its own shape and its own movement.
import * as THREE from 'three';

const mat = (c) => new THREE.MeshStandardMaterial({ color: c, flatShading: true, roughness: 0.7 });
function add(g, geo, c, x, y, z) { const m = new THREE.Mesh(geo, mat(c)); m.position.set(x, y, z); m.castShadow = true; g.add(m); return m; }
const box = (g, w, h, d, c, x, y, z) => add(g, new THREE.BoxGeometry(w, h, d), c, x, y, z);
function wheel(g, x, y, z, r) { const w = add(g, new THREE.CylinderGeometry(r, r, 0.3, 12), 0x14171c, x, y, z); w.rotation.x = Math.PI / 2; }
const clamp = (v) => Math.min(1, Math.max(0, v));

// Local axes: x runs across the road, z runs back towards the rider.
export const ACTORS = {
  truck() {
    const g = new THREE.Group();
    box(g, 3.6, 2.2, 1.9, 0xe0a526, -0.9, 1.75, 0); box(g, 1.3, 1.7, 1.9, 0xc8392f, 1.7, 1.5, 0); box(g, 0.06, 0.6, 1.5, 0x9fd8ff, 2.37, 1.9, 0);
    for (const x of [-2.1, -0.9, 1.8]) for (const z of [-0.9, 0.9]) wheel(g, x, 0.5, z, 0.5);
    return { g, move: (s) => { g.position.x = -9 + 8 * clamp(s); } }; // pulls out and stops across the lane
  },
  cardoor() {
    const g = new THREE.Group(), car = new THREE.Group(); g.add(car); car.position.set(-2.8, 0, 0);
    box(car, 1.6, 0.7, 3.2, 0x2f7de1, 0, 0.75, 0); box(car, 1.45, 0.6, 1.7, 0x9fd8ff, 0, 1.38, 0.1);
    for (const x of [-0.75, 0.75]) for (const z of [-1.1, 1.1]) { const w = add(car, new THREE.CylinderGeometry(0.34, 0.34, 0.25, 12), 0x14171c, x, 0.34, z); w.rotation.z = Math.PI / 2; }
    const hinge = new THREE.Group(); hinge.position.set(0.82, 0, -0.6); car.add(hinge); box(hinge, 0.1, 0.9, 1.25, 0x66a8ff, 0, 0.95, 0.62);
    return { g, move: (s) => { hinge.rotation.y = 1.35 * clamp(s * 2.2); } };
  },
  rockfall() {
    const g = new THREE.Group(), rocks = [];
    [[-1.6, 0.9, 0], [0.2, 0.65, 0.5], [1.5, 0.5, -0.6], [-0.4, 0.4, -1.1], [2.3, 0.35, 0.7], [0.9, 0.3, 1.2]]
      .forEach(([x, r, z], i) => rocks.push({ m: add(g, new THREE.IcosahedronGeometry(r, 0), [0x8b7d72, 0x6f645c][i % 2], x, r, z), r, i }));
    return { g, move: (s) => { for (const { m, r, i } of rocks) { const k = clamp(s * 1.7 - i * 0.12); m.visible = k > 0;
      m.position.y = r + 9 * (1 - k * k) + (k === 1 ? Math.abs(Math.sin(clamp((s * 1.7 - i * 0.12 - 1) * 2) * Math.PI)) * 0.5 : 0); m.rotation.set(k * 5 + i, k * 3, 0); } } };
  },
  ball() {
    const g = new THREE.Group(), ball = add(g, new THREE.IcosahedronGeometry(0.55, 1), 0xffffff, 0, 0.55, 0);
    for (let i = 0; i < 6; i++) { const p = new THREE.Mesh(new THREE.IcosahedronGeometry(0.17, 0), mat(0x1b1b1f)); const a = i * 1.05; p.position.set(Math.cos(a) * 0.44, Math.sin(a * 2) * 0.3, Math.sin(a) * 0.44); ball.add(p); }
    const kid = new THREE.Group(); g.add(kid); box(kid, 0.35, 0.6, 0.25, 0x3ddc97, 0, 0.85, 0); box(kid, 0.34, 0.34, 0.34, 0xf1c27d, 0, 1.33, 0);
    for (const z of [-0.09, 0.09]) box(kid, 0.14, 0.55, 0.14, 0x25304a, 0, 0.28, z);
    return { g, move: (s) => { const x = -6 + 11 * clamp(s); ball.position.set(x, 0.55 + Math.abs(Math.sin(s * 11)) * 0.9 * (1 - 0.5 * s), 0); ball.rotation.z = -x * 1.6;
      kid.position.x = -7.5 + 3.6 * clamp(s * 1.4); } }; // a child runs after the ball and stops at the edge
  },
};
