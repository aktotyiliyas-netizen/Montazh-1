// Premium CGI braces animation — Three.js scene, fully deterministic per time t.
// Units: millimetres. window.renderFrame(t) renders the frame at time t (seconds).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';

const params = new URLSearchParams(location.search);
const SCALE = parseFloat(params.get('scale') || '1');
const W = Math.round(1080 * SCALE), H = Math.round(1920 * SCALE);
export const DURATION = 9.0;

// ------------------------------------------------------------------ helpers
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const ramp = (t, a, b) => clamp((t - a) / (b - a));
const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);
const easeOutBack = (t) => { const c1 = 1.9, c3 = c1 + 1; return t <= 0 ? 0 : 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); };
const bell = (t, a, b) => { const x = ramp(t, a, b); return Math.sin(Math.PI * x) ** 2; };
function rng(seed) { return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
// smooth keyframe track (Catmull-Rom on non-uniform times)
function track(keys) {
  return (t) => {
    if (t <= keys[0][0]) return keys[0][1];
    if (t >= keys[keys.length - 1][0]) return keys[keys.length - 1][1];
    let i = 0; while (t > keys[i + 1][0]) i++;
    const [t0, v0] = keys[Math.max(0, i - 1)], [t1, v1] = keys[i], [t2, v2] = keys[i + 1], [t3, v3] = keys[Math.min(keys.length - 1, i + 2)];
    const m1 = i === 0 ? 0 : (v2 - v0) / (t2 - t0) * (t2 - t1);
    const m2 = i + 2 >= keys.length ? 0 : (v3 - v1) / (t3 - t1) * (t2 - t1);
    const s = (t - t1) / (t2 - t1), s2 = s * s, s3 = s2 * s;
    return (2 * s3 - 3 * s2 + 1) * v1 + (s3 - 2 * s2 + s) * m1 + (-2 * s3 + 3 * s2) * v2 + (s3 - s2) * m2;
  };
}

// ------------------------------------------------------------------ renderer
const canvas = document.createElement('canvas');
document.body.appendChild(canvas);
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(28, W / H, 5, 3000);

// ------------------------------------------------------------------ studio environment (reflections)
function buildEnvironment() {
  const env = new THREE.Scene();
  const room = new THREE.BoxGeometry(400, 400, 400);
  const pos = room.attributes.position, cols = [];
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i);
    const c = new THREE.Color().lerpColors(new THREE.Color('#25282e'), new THREE.Color('#8a9099'), (y + 200) / 400);
    cols.push(c.r, c.g, c.b);
  }
  room.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  env.add(new THREE.Mesh(room, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
  const panel = (w, h, pos, look, color, intensity) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(intensity), side: THREE.DoubleSide }));
    m.position.set(...pos); m.lookAt(...look); env.add(m);
  };
  panel(160, 70, [0, 190, 20], [0, 0, 0], '#ffffff', 5);      // overhead softbox
  panel(40, 220, [-170, 20, 90], [0, 0, 0], '#ffffff', 7);   // left strip
  panel(40, 220, [170, 20, 90], [0, 0, 0], '#ffffff', 6);    // right strip
  panel(260, 70, [0, 45, 195], [0, 0, 0], '#ffffff', 2.4);   // frontal softbox (upper)
  panel(260, 40, [0, -55, 195], [0, 0, 0], '#ffffff', 0.9);  // frontal softbox (lower)
  panel(90, 260, [70, 0, 190], [0, 0, 0], '#ffffff', 0.6);   // frontal vertical fill
  panel(260, 22, [0, 60, -195], [0, 0, 0], '#ffffff', 4);    // back rim strip
  panel(50, 160, [185, -30, -80], [0, 0, 0], '#ff3a52', 1.3); // red accent
  panel(30, 120, [-185, -70, -40], [0, 0, 0], '#ff4a5e', 0.6); // faint red accent
  const pmrem = new THREE.PMREMGenerator(renderer);
  const rt = pmrem.fromScene(env, 0.015, 1, 1000);
  pmrem.dispose();
  return rt.texture;
}
scene.environment = buildEnvironment();
scene.environmentIntensity = 0.62;

// ------------------------------------------------------------------ background (white → silver, subtle red accents)
const bgMat = new THREE.ShaderMaterial({
  uniforms: { uTime: { value: 0 }, uAspect: { value: W / H } },
  depthTest: false, depthWrite: false, toneMapped: false,
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
  fragmentShader: `
    varying vec2 vUv; uniform float uTime; uniform float uAspect;
    float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); }
    void main(){
      vec2 p = (vUv - 0.5) * vec2(uAspect, 1.0);
      float t = uTime;
      // base: luminous white centre falling off to soft silver
      vec3 white = vec3(1.0);
      vec3 silver = vec3(0.835, 0.851, 0.875);
      float r = length(p - vec2(0.0, 0.03)) ;
      vec3 col = mix(white, silver, smoothstep(0.08, 0.72, r));
      col *= mix(0.955, 1.0, smoothstep(-0.5, 0.2, p.y));
      // brushed-silver diagonal sheen bands
      float band = sin((p.x * 0.9 + p.y) * 5.0 - t * 0.35);
      col += vec3(0.022) * smoothstep(0.6, 1.0, band) * smoothstep(0.15, 0.6, r);
      // subtle red accent glows
      vec3 red = vec3(0.86, 0.06, 0.16);
      vec2 g1 = vec2(-0.36 + 0.02*sin(t*0.4), -0.46);
      vec2 g2 = vec2(0.34, 0.47 + 0.015*cos(t*0.5));
      col = mix(col, red, 0.20 * exp(-dot(p-g1,p-g1) / 0.035));
      col = mix(col, red, 0.11 * exp(-dot(p-g2,p-g2) / 0.025));
      // fine red light ribbons
      float y1 = -0.36 + 0.035 * sin(p.x * 6.0 + t * 0.6) + 0.12 * p.x;
      float d1 = abs(p.y - y1);
      float rib = exp(-pow(d1/0.0016, 2.0)) * 0.55 + exp(-pow(d1/0.016, 2.0)) * 0.10;
      rib *= smoothstep(-0.32, 0.05, p.x) * (1.0 - smoothstep(0.18, 0.30, p.x));
      float y2 = 0.40 + 0.03 * sin(-p.x * 5.0 + t * 0.5) - 0.1 * p.x;
      float d2 = abs(p.y - y2);
      float rib2 = (exp(-pow(d2/0.0014, 2.0)) * 0.4 + exp(-pow(d2/0.014, 2.0)) * 0.07);
      rib2 *= smoothstep(-0.05, 0.3, p.x) * (1.0 - smoothstep(-0.30, -0.15, -p.x + 0.0)) ;
      col = mix(col, red, clamp(rib + rib2, 0.0, 0.6));
      // soft bokeh orbs drifting upward
      for (int i = 0; i < 16; i++) {
        float fi = float(i);
        vec2 c = vec2(hash(vec2(fi, 1.3)) - 0.5, 0.0);
        c.x *= uAspect * 1.05;
        c.y = fract(hash(vec2(fi, 7.1)) + t * (0.012 + 0.012*hash(vec2(fi,3.3)))) * 1.2 - 0.6;
        float rad = 0.012 + 0.035 * hash(vec2(fi, 9.9));
        float d = length(p - c);
        float orb = smoothstep(rad, rad * 0.75, d) * (0.5 + 0.5 * smoothstep(rad*0.6, rad, d));
        float edgeFade = smoothstep(0.12, 0.42, length(p));
        vec3 oc = hash(vec2(fi, 4.4)) > 0.72 ? vec3(0.95, 0.55, 0.6) : vec3(1.0);
        col = mix(col, oc, orb * 0.16 * edgeFade);
      }
      // gentle silver vignette
      col *= 1.0 - 0.10 * smoothstep(0.45, 0.95, length(p * vec2(1.25, 1.0)));
      // dither against banding
      col += (hash(gl_FragCoord.xy + fract(t) * 17.0) - 0.5) / 255.0 * 1.5;
      gl_FragColor = vec4(col, 1.0);
    }`,
});
const bg = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgMat);
bg.frustumCulled = false;
const bgScene = new THREE.Scene(); bgScene.add(bg);
const bgCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

// ------------------------------------------------------------------ lights
const key = new THREE.DirectionalLight(0xfffaf4, 2.0);
key.position.set(90, 160, 170);
key.castShadow = true;
key.shadow.mapSize.set(4096, 4096);
Object.assign(key.shadow.camera, { left: -48, right: 48, top: 48, bottom: -48, near: 80, far: 500 });
key.shadow.bias = -0.0012; key.shadow.normalBias = 0.18; key.shadow.radius = 5; key.shadow.blurSamples = 16;
scene.add(key, key.target);
scene.add(new THREE.HemisphereLight(0xffffff, 0xd5d9e0, 0.25));
const fill = new THREE.DirectionalLight(0xf2f5ff, 0.45); fill.position.set(-200, 20, 120); scene.add(fill);
const rim = new THREE.DirectionalLight(0xffffff, 1.6); rim.position.set(-40, 120, -200); scene.add(rim);
const redRim = new THREE.DirectionalLight(0xff5060, 0.35); redRim.position.set(200, -20, -140); scene.add(redRim);
const sweep = new THREE.PointLight(0xffffff, 0, 0, 0); scene.add(sweep);

// ------------------------------------------------------------------ materials
const enamelMat = new THREE.MeshPhysicalMaterial({
  color: 0xffffff, vertexColors: true, roughness: 0.28, metalness: 0,
  clearcoat: 0.8, clearcoatRoughness: 0.07, sheen: 0.35, sheenRoughness: 0.45, sheenColor: new THREE.Color('#fff8f0'),
  ior: 1.5, specularIntensity: 0.5, envMapIntensity: 0.8,
});
const gumMat = new THREE.MeshPhysicalMaterial({
  color: 0xffffff, vertexColors: true, roughness: 0.34, clearcoat: 0.7, clearcoatRoughness: 0.18,
  sheen: 0.6, sheenRoughness: 0.4, sheenColor: new THREE.Color('#ffd0d4'), side: THREE.DoubleSide, envMapIntensity: 0.8,
});
const chromeMat = new THREE.MeshStandardMaterial({ color: new THREE.Color('#eef0f4'), metalness: 1, roughness: 0.14, envMapIntensity: 1.25 });
const wireMat = new THREE.MeshStandardMaterial({ color: new THREE.Color('#f2f4f7'), metalness: 1, roughness: 0.09, envMapIntensity: 1.35 });
const ligMat = new THREE.MeshStandardMaterial({ color: new THREE.Color('#d9dde3'), metalness: 1, roughness: 0.22, envMapIntensity: 1.2 });

// ------------------------------------------------------------------ procedural tooth
const ENAMEL_CERV = new THREE.Color('#efe5d4'), ENAMEL_MID = new THREE.Color('#fbf9f5'), ENAMEL_EDGE = new THREE.Color('#eef2f6');
function makeTooth(type, w, d, h, root) {
  const g = new THREE.SphereGeometry(1, 96, 72);
  const e1 = { inc: 0.34, can: 0.42, pm: 0.42, mol: 0.38 }[type];
  const e2 = { inc: 0.62, can: 0.72, pm: 0.8, mol: 0.6 }[type];
  const pos = g.attributes.position, cols = [];
  const v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    const eta = Math.asin(clamp(v.y, -1, 1)), om = Math.atan2(v.z, v.x);
    const ce = Math.cos(eta), se = Math.sin(eta);
    const pc = Math.pow(Math.max(ce, 0), e1);
    const X = pc * Math.sign(Math.cos(om)) * Math.pow(Math.abs(Math.cos(om)), e2);
    const Z = pc * Math.sign(Math.sin(om)) * Math.pow(Math.abs(Math.sin(om)), e2);
    const Y = Math.sign(se) * Math.pow(Math.abs(se), e1);
    let y = lerp(-root, h, (Y + 1) / 2);
    const c = y / h; // crown fraction (negative in root)
    let ws, ds;
    if (c < 0) { const k = clamp(-c / (root / h)); ws = lerp(0.74, 0.42, k); ds = lerp(0.8, 0.5, k); }
    else {
      ws = lerp(0.74, 1, smooth(0, 0.6, c));
      if (type === 'inc') ds = lerp(1, 0.3, Math.pow(smooth(0.25, 1.0, c), 1.1)) * lerp(0.8, 1, smooth(0, 0.25, c));
      else if (type === 'can') { ds = lerp(1, 0.55, smooth(0.35, 1, c)) * lerp(0.8, 1, smooth(0, 0.3, c)); ws *= lerp(1, 0.86, smooth(0.6, 1, c)); }
      else ds = lerp(0.8, 1, smooth(0, 0.45, c)) * lerp(1, 0.9, smooth(0.75, 1, c));
    }
    let x = X * (w / 2) * ws, z = Z * (d / 2) * ds;
    // labial face gently convex & lingual fossa for anterior teeth
    if (type === 'inc' && c > 0) z += (z > 0 ? 0.25 : -0.35) * (1 - (x / (w / 2)) ** 2) * smooth(0.1, 0.7, c);
    const top = smooth(0.55, 1.0, c);
    if (type === 'can') y += h * 0.2 * top * Math.pow(Math.max(0, 1 - Math.abs(x) / (w * 0.45)), 1.4);
    if (type === 'pm') {
      const bx = x / (w / 2), bz = z / (d / 2);
      y += h * top * (0.12 * Math.exp(-(bx * bx + (bz - 0.45) ** 2) / 0.25) + 0.08 * Math.exp(-(bx * bx + (bz + 0.45) ** 2) / 0.22) - 0.06 * Math.exp(-(bx * bx + bz * bz) / 0.08));
    }
    if (type === 'mol') {
      const bx = x / (w / 2), bz = z / (d / 2);
      let b = 0;
      for (const [cx, cz] of [[0.45, 0.45], [-0.45, 0.45], [0.45, -0.45], [-0.45, -0.45]]) b += Math.exp(-((bx - cx) ** 2 + (bz - cz) ** 2) / 0.16);
      y += h * top * (0.1 * b - 0.07 * Math.exp(-(bx * bx + bz * bz) / 0.1));
    }
    if (type === 'inc') y -= h * 0.035 * top * (x / (w / 2)) ** 2; // softly rounded incisal corners
    pos.setXYZ(i, x, y, z);
    const col = new THREE.Color().lerpColors(ENAMEL_CERV, ENAMEL_MID, smooth(-0.05, 0.45, c));
    if (type === 'inc' || type === 'can') col.lerp(ENAMEL_EDGE, smooth(0.82, 1.0, c) * 0.8);
    cols.push(col.r, col.g, col.b);
  }
  g.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  g.deleteAttribute('normal'); g.deleteAttribute('uv');
  const m = mergeVertices(g, 1e-4);
  m.computeVertexNormals();
  return m;
}
// labial surface z at height y near x=0 (for seating brackets)
function labialZ(geo, y, w) {
  const p = geo.attributes.position; let best = -1e9;
  for (let i = 0; i < p.count; i++) if (Math.abs(p.getX(i)) < w * 0.12 && Math.abs(p.getY(i) - y) < 0.45) best = Math.max(best, p.getZ(i));
  return best;
}

// ------------------------------------------------------------------ bracket
function makeBracketGeo() {
  const parts = [];
  const add = (g, x, y, z) => { g.translate(x, y, z); parts.push(g); };
  add(new RoundedBoxGeometry(3.5, 3.1, 0.38, 2, 0.16), 0, 0, 0.19);         // mesh pad
  add(new RoundedBoxGeometry(2.7, 2.3, 0.7, 2, 0.18), 0, 0, 0.7);           // stem / slot floor
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) add(new RoundedBoxGeometry(1.1, 1.0, 1.25, 3, 0.24), sx * 0.76, sy * 0.87, 1.42); // tie wings
  return mergeGeometries(parts);
}
const bracketGeo = makeBracketGeo();
const ligGeo = new THREE.TorusGeometry(1.0, 0.17, 12, 40);
const SLOT_Z = 1.3;

// ------------------------------------------------------------------ arch
const UPPER = [['inc', 8.6, 7.0, 10.6], ['inc', 6.6, 6.1, 9.2], ['can', 7.6, 8.0, 10.0], ['pm', 7.0, 9.0, 8.4], ['pm', 6.7, 9.0, 7.8], ['mol', 10.2, 11.0, 7.4], ['mol', 9.2, 10.8, 6.9]];
const LOWER = [['inc', 5.4, 6.0, 9.0], ['inc', 5.9, 6.3, 9.2], ['can', 6.9, 7.6, 10.0], ['pm', 7.0, 7.8, 8.2], ['pm', 7.1, 8.2, 7.8], ['mol', 11.0, 10.4, 7.3], ['mol', 10.4, 10.2, 6.8]];
const ARCH_PTS = [[0, 0], [7, -1.8], [14, -7], [21, -17], [25.5, -30], [27, -44], [27.6, -54]];

function buildArch({ spec, scale, seed, crook, torque }) {
  const group = new THREE.Group();
  const half = ARCH_PTS.slice(1).map(([x, z]) => new THREE.Vector3(-x * scale, 0, z * scale)).reverse();
  const pts = [...half, new THREE.Vector3(0, 0, 0), ...half.slice().reverse().map((p) => new THREE.Vector3(-p.x, 0, p.z))];
  const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  const L = curve.getLength();
  const at = (s) => clamp(0.5 + s / L, 0, 1);
  const up = new THREE.Vector3(0, 1, 0);
  const frame = (s) => { const u = at(s); const P = curve.getPointAt(u); const T = curve.getTangentAt(u); const N = T.clone().cross(up).normalize(); return { P, T, N }; };

  // tooth centres along half-arch
  const centers = []; let acc = 0;
  for (const [, w] of spec) { centers.push(acc + w / 2 + 0.05); acc += w + 0.1; }
  const R = rng(seed);
  const teeth = [];
  for (let i = 0; i < spec.length; i++) {
    const [type, w, d, h] = spec[i];
    for (const side of [-1, 1]) {
      const geo = makeTooth(type, w, d, h, h * 0.7);
      const { P, T, N } = frame(side * centers[i]);
      const pivot = new THREE.Group();
      pivot.position.copy(P);
      pivot.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(T, up, N));
      const crookG = new THREE.Group();
      const incline = new THREE.Group();
      incline.position.y = h;
      incline.rotation.x = -(torque[i] || 0);
      const mesh = new THREE.Mesh(geo, enamelMat);
      mesh.rotation.z = Math.PI;
      mesh.castShadow = mesh.receiveShadow = true;
      incline.add(mesh); crookG.add(incline); pivot.add(crookG); group.add(pivot);
      // crowding
      const amt = (crook[i] ?? 0.2) * (0.6 + 0.4 * R());
      const sgn = () => (R() < 0.5 ? -1 : 1);
      const off = {
        p: new THREE.Vector3((R() - 0.5) * 0.8 * amt, sgn() * (0.35 + R() * 0.6) * amt, sgn() * (0.7 + R() * 1.1) * amt),
        r: new THREE.Euler(sgn() * (0.04 + R() * 0.07) * amt, sgn() * (0.18 + R() * 0.25) * amt, sgn() * (0.04 + R() * 0.08) * amt),
      };
      const tooth = { type, w, d, h, i, side, pivot, crookG, mesh, off };
      if (i <= 5) {
        const by = h * (type === 'mol' ? 0.5 : 0.56);
        const z0 = labialZ(geo, by, w);
        const dz = labialZ(geo, by + 0.9, w) - labialZ(geo, by - 0.9, w);
        const holder = new THREE.Group();
        holder.position.set(0, by, z0 - 0.05);
        holder.rotation.x = Math.atan2(dz, 1.8);
        const bs = type === 'inc' ? (w > 7 ? 1.0 : 0.86) : type === 'mol' ? 1.05 : 0.95;
        const bracket = new THREE.Group();
        const bm = new THREE.Mesh(bracketGeo, chromeMat); bm.castShadow = true; bm.receiveShadow = true;
        bracket.add(bm); bracket.scale.setScalar(bs);
        const lig = new THREE.Mesh(ligGeo, ligMat); lig.scale.set(1.28, 1.2, 1); lig.position.z = 1.55; lig.castShadow = true;
        bracket.add(lig);
        const slot = new THREE.Object3D(); slot.position.z = SLOT_Z; bracket.add(slot);
        holder.add(bracket); mesh.add(holder);
        Object.assign(tooth, { holder, bracket, lig, slot, bs });
      }
      teeth.push(tooth);
    }
  }

  // gums — swept scalloped band
  const n = spec.length;
  const sTail = acc, sEnd = acc + 3.6;
  const interp = (s, f) => {
    s = Math.abs(s);
    if (s <= centers[0]) return f(0);
    for (let i = 0; i < n - 1; i++) if (s <= centers[i + 1]) return lerp(f(i), f(i + 1), (s - centers[i]) / (centers[i + 1] - centers[i]));
    return f(n - 1);
  };
  const uLocal = (s) => {
    s = Math.abs(s);
    for (let i = 0; i < n; i++) if (s <= centers[i] + spec[i][1] / 2 + 0.05) return (s - centers[i]) / (spec[i][1] / 2 + 0.05);
    return 1;
  };
  const NS = 420, NP = 44, gp = [], gc = [], gi = [];
  const gumTop = new THREE.Color('#f6b9bd'), gumEdge = new THREE.Color('#e88e99');
  for (let a = 0; a <= NS; a++) {
    const s = lerp(-sEnd, sEnd, a / NS);
    const { P, N } = frame(s);
    const hc = interp(s, (i) => spec[i][3]);
    const dd = interp(s, (i) => spec[i][2]);
    const hcS = interp(s, (i) => spec[i][3] * 0.6 + 4);
    const pap = interp(s, (i) => lerp(2.6, 1.2, i / (n - 1)));
    let k = 1;
    if (Math.abs(s) > sTail) k = Math.sqrt(Math.max(0, 1 - ((Math.abs(s) - sTail) / (sEnd - sTail)) ** 2));
    const ul = Math.abs(uLocal(s));
    const margin = hc - 0.35 - pap * (0.55 * Math.pow(ul, 2.2) + 0.45 * (1 - Math.cos(Math.PI * ul)) / 2) + (1 - k) * 4;
    const T2 = (dd / 2 + 1.5) * k, G = 12.5 * Math.max(k, 0.0001);
    for (let b = 0; b <= NP; b++) {
      const ph = Math.PI * b / NP;
      const cs = Math.cos(ph), sn = Math.sin(ph);
      const nn = T2 * Math.sign(cs) * Math.pow(Math.abs(cs), 0.45) * (1 + 0.12 * sn) + 0.6 * sn * k;
      const topY = hcS + 12.5 * k - (1 - k) * 2;
      const yy = lerp(margin, Math.max(topY, margin + 0.01), Math.pow(sn, 0.6));
      gp.push(P.x + N.x * nn, yy, P.z + N.z * nn);
      const c = new THREE.Color().lerpColors(gumEdge, gumTop, smooth(0, 0.5, Math.pow(sn, 0.6)));
      gc.push(c.r, c.g, c.b);
    }
  }
  for (let a = 0; a < NS; a++) for (let b = 0; b < NP; b++) {
    const i0 = a * (NP + 1) + b, i1 = i0 + NP + 1;
    gi.push(i0, i1, i0 + 1, i1, i1 + 1, i0 + 1);
  }
  const gg = new THREE.BufferGeometry();
  gg.setAttribute('position', new THREE.Float32BufferAttribute(gp, 3));
  gg.setAttribute('color', new THREE.Float32BufferAttribute(gc, 3));
  gg.setIndex(gi); gg.computeVertexNormals();
  const gum = new THREE.Mesh(gg, gumMat); gum.receiveShadow = true; gum.castShadow = true;
  group.add(gum);

  // wires (two halves drawn from the midline outward)
  const wires = [-1, 1].map(() => { const m = new THREE.Mesh(new THREE.BufferGeometry(), wireMat); m.castShadow = true; m.frustumCulled = false; group.add(m); return m; });
  return { group, teeth, wires, curve };
}

// ------------------------------------------------------------------ jaw assembly
const jaw = new THREE.Group(); scene.add(jaw);
const jawInner = new THREE.Group(); jawInner.position.z = 22; jaw.add(jawInner);
const upper = buildArch({ spec: UPPER, scale: 1, seed: 11, crook: [1.0, 1.25, 1.0, 0.6, 0.45, 0.2, 0.1], torque: [0.2, 0.18, 0.1] });
upper.group.position.y = 1.6;
jawInner.add(upper.group);
const hinge = new THREE.Group(); hinge.position.set(0, -1.6, -46); hinge.rotation.x = 0.085; jawInner.add(hinge);
const lower = buildArch({ spec: LOWER, scale: 0.925, seed: 29, crook: [1.2, 1.1, 0.9, 0.55, 0.4, 0.2, 0.1], torque: [0.12, 0.1, 0.05] });
lower.group.position.set(0, 0, 46 - 1.2);
lower.group.rotation.z = Math.PI;
hinge.add(lower.group);
const arches = [upper, lower];

// ------------------------------------------------------------------ sparkles
function starTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const g = c.getContext('2d'); g.globalCompositeOperation = 'lighter';
  const rg = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  rg.addColorStop(0, 'rgba(255,255,255,0.95)'); rg.addColorStop(0.08, 'rgba(255,255,255,0.55)'); rg.addColorStop(0.3, 'rgba(255,245,245,0.12)'); rg.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = rg; g.fillRect(0, 0, 256, 256);
  const ray = (ang, len, wid) => {
    g.save(); g.translate(128, 128); g.rotate(ang);
    const lg = g.createLinearGradient(-len, 0, len, 0);
    lg.addColorStop(0, 'rgba(255,255,255,0)'); lg.addColorStop(0.5, 'rgba(255,255,255,1)'); lg.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = lg; g.beginPath(); g.moveTo(-len, 0); g.lineTo(0, -wid); g.lineTo(len, 0); g.lineTo(0, wid); g.closePath(); g.fill(); g.restore();
  };
  ray(0, 126, 3.2); ray(Math.PI / 2, 126, 3.2); ray(Math.PI / 4, 62, 2); ray(-Math.PI / 4, 62, 2);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
const starTex = starTexture();
const sprites = [];
for (let i = 0; i < 40; i++) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: starTex, transparent: true, depthWrite: false, depthTest: false, toneMapped: false, blending: THREE.AdditiveBlending }));
  s.visible = false; s.renderOrder = 10; scene.add(s); sprites.push(s);
}

// ------------------------------------------------------------------ timeline
const bracketTeeth = [];
for (let i = 0; i <= 5; i++) for (const a of [0, 1]) for (const side of [-1, 1]) bracketTeeth.push(arches[a].teeth.find((t) => t.i === i && t.side === side));
const B_START = 1.25, B_STEP = 0.098, B_DUR = 0.42;
bracketTeeth.forEach((t, k) => { t.tb = B_START + k * B_STEP; });
const WIRE = [[3.75, 4.75], [3.95, 4.95]]; // [upper, lower] draw windows
const ALIGN = [5.55, 7.35];
const yaw = track([[0, -0.78], [2.4, -0.3], [4.4, 0.2], [5.9, 0.2], [7.4, 0.0], [9, -0.035]]);
const R2 = rng(77);
const glints = [];
for (let k = 0; k < 14; k++) {
  const t = bracketTeeth[Math.floor(R2() * bracketTeeth.length)];
  glints.push({ t0: 4.95 + k * 0.07 + R2() * 0.08, dur: 0.42 + R2() * 0.2, size: 4 + R2() * 4, tooth: t, local: new THREE.Vector3((R2() < 0.5 ? -1 : 1) * 1.2, (R2() < 0.5 ? -1 : 1) * 1.25, 2.0) });
}
const smileGlints = [
  { t0: 7.45, dur: 0.75, size: 13, tooth: upper.teeth.find((t) => t.i === 0 && t.side === 1), loc: [0.2, 0.86] },
  { t0: 7.7, dur: 0.7, size: 10, tooth: upper.teeth.find((t) => t.i === 2 && t.side === -1), loc: [0.0, 0.8] },
  { t0: 7.95, dur: 0.7, size: 9, tooth: lower.teeth.find((t) => t.i === 1 && t.side === 1), loc: [0.1, 0.82] },
  { t0: 8.35, dur: 0.6, size: 11, tooth: upper.teeth.find((t) => t.i === 1 && t.side === 1), bracket: true },
];

const tmpV = new THREE.Vector3(), camDir = new THREE.Vector3();
function wirePoints(arch, side) {
  const inv = new THREE.Matrix4().copy(arch.group.matrixWorld).invert();
  const toLocal = (o) => o.getWorldPosition(new THREE.Vector3()).applyMatrix4(inv);
  const a = toLocal(arch.teeth.find((t) => t.i === 0 && t.side === -1).slot);
  const b = toLocal(arch.teeth.find((t) => t.i === 0 && t.side === 1).slot);
  const pts = [a.clone().add(b).multiplyScalar(0.5)];
  for (let i = 0; i <= 5; i++) pts.push(toLocal(arch.teeth.find((t) => t.i === i && t.side === side).slot));
  const last = pts[pts.length - 1], prev = pts[pts.length - 2];
  pts.push(last.clone().add(last.clone().sub(prev).normalize().multiplyScalar(2.6)));
  return pts;
}

let spriteIdx = 0;
function spark(worldPos, size, alpha, rot) {
  const s = sprites[spriteIdx++]; if (!s) return;
  s.visible = true;
  camDir.copy(camera.position).sub(worldPos).normalize();
  s.position.copy(worldPos).addScaledVector(camDir, 3);
  s.scale.set(size, size, 1);
  s.material.opacity = alpha; s.material.rotation = rot;
}

function update(t) {
  // jaw motion
  jaw.rotation.y = yaw(t);
  jaw.rotation.x = 0.05 + 0.015 * Math.sin(t * 0.9);
  jaw.position.y = 0.8 * Math.sin(t * 1.1);
  const intro = easeOutCubic(ramp(t, 0, 1.6));
  jaw.scale.setScalar(lerp(0.93, 1, intro));

  // alignment
  const al = easeInOut(ramp(t, ALIGN[0], ALIGN[1]));
  for (const arch of arches) for (const tooth of arch.teeth) {
    const k = 1 - al;
    tooth.crookG.position.copy(tooth.off.p).multiplyScalar(k);
    tooth.crookG.rotation.set(tooth.off.r.x * k, tooth.off.r.y * k, tooth.off.r.z * k);
  }

  // brackets appear
  for (const tooth of bracketTeeth) {
    const a = ramp(t, tooth.tb, tooth.tb + B_DUR);
    tooth.bracket.visible = a > 0;
    const sc = easeOutBack(a);
    tooth.bracket.scale.setScalar(tooth.bs * Math.max(sc, 1e-4));
    tooth.bracket.position.z = (1 - easeOutCubic(a)) * 6;
    tooth.bracket.rotation.z = (1 - easeOutCubic(a)) * 1.3;
  }

  // camera
  const cam = easeInOut(ramp(t, 6.4, 9.0));
  const push = ramp(t, 0, 9);
  const dist = lerp(lerp(285, 262, push), 108, cam);
  const az = lerp(0, 0.3, cam), el = lerp(0.1, 0.035, cam);
  scene.updateMatrixWorld(true);
  const focusStart = new THREE.Vector3(0, -2.5, 0);
  const ft = upper.teeth.find((x) => x.i === 1 && x.side === 1);
  const focusEnd = ft.holder.getWorldPosition(new THREE.Vector3());
  focusEnd.y -= 6.5; focusEnd.x -= 3.5;
  const target = focusStart.clone().lerp(focusEnd, cam);
  camera.position.set(target.x + dist * Math.sin(az) * Math.cos(el), target.y + dist * Math.sin(el), target.z + dist * Math.cos(az) * Math.cos(el));
  camera.lookAt(target);
  camera.updateMatrixWorld();

  // wires
  arches.forEach((arch, ai) => {
    const p = easeInOut(ramp(t, WIRE[ai][0], WIRE[ai][1]));
    arch.wires.forEach((m, si) => {
      m.geometry.dispose();
      if (p <= 0) { m.geometry = new THREE.BufferGeometry(); m.userData.curve = null; return; }
      const curve = new THREE.CatmullRomCurve3(wirePoints(arch, si === 0 ? -1 : 1), false, 'centripetal');
      const SEG = 220, RAD = 12;
      const g = new THREE.TubeGeometry(curve, SEG, 0.25, RAD, false);
      g.setDrawRange(0, Math.ceil(p * SEG) * RAD * 6);
      m.geometry = g; m.userData.curve = curve; m.userData.p = p;
    });
    // ligatures pop as the wire passes
    for (const tooth of arch.teeth) if (tooth.lig) {
      const tw = WIRE[ai][0] + (WIRE[ai][1] - WIRE[ai][0]) * (0.12 + 0.13 * tooth.i) + 0.12;
      const a = ramp(t, tw, tw + 0.3);
      tooth.lig.visible = a > 0;
      const s = Math.max(easeOutBack(a), 1e-4);
      tooth.lig.scale.set(1.28 * s, 1.2 * s, 1);
    }
  });

  // sweep light across chrome
  const sw = ramp(t, 4.7, 6.3);
  sweep.position.set(lerp(-140, 140, sw), 25, 110);
  sweep.intensity = 2.2 * bell(t, 4.7, 6.3);

  scene.updateMatrixWorld(true);

  // sparkles
  spriteIdx = 0;
  for (const s of sprites) s.visible = false;
  for (const tooth of bracketTeeth) {
    const a = ramp(t, tooth.tb + 0.12, tooth.tb + 0.6);
    if (a > 0 && a < 1) spark(tooth.bracket.localToWorld(tmpV.set(0, 0, 1.5)), 9 * Math.sin(Math.PI * a), Math.sin(Math.PI * a), a * 1.2);
  }
  for (const arch of arches) for (const m of arch.wires) {
    const p = m.userData.p;
    if (m.userData.curve && p > 0 && p < 1) {
      const head = m.userData.curve.getPointAt(p).applyMatrix4(arch.group.matrixWorld);
      const fade = Math.min(1, p * 6, (1 - p) * 6);
      spark(head, 6.5 + 1.2 * Math.sin(t * 40), fade, t * 3);
    }
  }
  for (const g of glints) {
    const a = ramp(t, g.t0, g.t0 + g.dur);
    if (a > 0 && a < 1) spark(g.tooth.bracket.localToWorld(tmpV.copy(g.local)), g.size * Math.sin(Math.PI * a), Math.sin(Math.PI * a), 0.3 + a * 0.9);
  }
  for (const g of smileGlints) {
    const a = ramp(t, g.t0, g.t0 + g.dur);
    if (!(a > 0 && a < 1)) continue;
    const p = g.bracket ? g.tooth.bracket.localToWorld(tmpV.set(1.2, 1.3, 2.0))
      : g.tooth.mesh.localToWorld(tmpV.set(g.loc[0] * g.tooth.w / 2, g.tooth.h * g.loc[1], labialZ(g.tooth.mesh.geometry, g.tooth.h * g.loc[1], g.tooth.w)));
    spark(p, g.size * Math.sin(Math.PI * a), Math.sin(Math.PI * a), 0.2 + a * 1.1);
  }

  bgMat.uniforms.uTime.value = t;
  key.target.position.set(0, 0, 0);
}

renderer.autoClear = false;
window.renderFrame = (t) => {
  update(t);
  renderer.clear(true, true, true);
  renderer.render(bgScene, bgCam);
  renderer.clearDepth();
  renderer.render(scene, camera);
  return true;
};
window.SIZE = [W, H];
window.READY = true;
