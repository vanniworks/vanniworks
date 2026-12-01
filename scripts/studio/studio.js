// The studio: the contributions panel's city as real 3D (rounded blocks, PBR, image-based light,
// soft shadows) on a transparent background, with VANNI in molten lava. Driven by
// scripts/studio.mjs: frame 0 is the city, frame 1 the lava's glow on its own (the panel pulses it).
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

function rng(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

function makeRenderer(W, H) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H);
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  return renderer;
}

// molten rock: plates of dark basalt crust floating on lava, the cracks between them glowing
// white-yellow at the core through orange to deep red. Returns the crust (albedo) and the glow
// (emissive), both tiling.
function lava(seed, n = 512) {
  const r = rng(seed);
  const pts = [];
  for (let i = 0; i < 4; i++) pts.push([r() * n, r() * n, r()]);
  const crust = new ImageData(n, n);
  const glow = new ImageData(n, n);
  const ramp = (t) => {
    // dark clay -> clay -> light clay -> white, by heat
    const stops = [[0, [56, 14, 8]], [0.35, [150, 45, 28]], [0.62, [188, 68, 45]], [0.85, [212, 85, 59]], [1, [255, 236, 230]]];
    for (let i = 1; i < stops.length; i++) {
      if (t <= stops[i][0]) {
        const [p0, c0] = stops[i - 1];
        const [p1, c1] = stops[i];
        const k = (t - p0) / (p1 - p0);
        return c0.map((v, j) => v + (c1[j] - v) * k);
      }
    }
    return stops[stops.length - 1][1];
  };
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      let f1 = 1e9;
      let f2 = 1e9;
      let hot = 0;
      for (const [px, py, h] of pts) {
        for (const ox of [-n, 0, n]) {
          for (const oy of [-n, 0, n]) {
            const d = Math.hypot(x - px - ox, y - py - oy);
            if (d < f1) {
              f2 = f1;
              f1 = d;
              hot = h;
            } else if (d < f2) f2 = d;
          }
        }
      }
      const e = f2 - f1; // distance to the crack between plates
      const width = 55 + 45 * Math.sin((x * 0.7 + y) * 0.011 + seed) ** 2;
      const crack = Math.max(0, 1 - e / width);
      // a few plates are still soft and glow through from below
      const soft = hot > 0.45 ? Math.max(0, 0.75 - f1 / 260) : 0;
      const heat = Math.min(1, Math.sqrt(crack) * 1.1 + soft);
      const i = (y * n + x) * 4;
      const grain = 0.75 + 0.5 * ((Math.sin(x * 12.9898 + y * 78.233) * 43758.5453) % 1);
      const c = [30 * grain, 17 * grain, 12 * grain];
      crust.data.set([c[0] * (1 - heat), c[1] * (1 - heat), c[2] * (1 - heat), 255], i);
      const g = ramp(heat).map((v) => v * Math.min(1, heat * 1.6));
      glow.data.set([g[0], g[1], g[2], 255], i);
    }
  }
  const tex = (img) => {
    const c = document.createElement('canvas');
    c.width = c.height = n;
    c.getContext('2d').putImageData(img, 0, 0);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    return t;
  };
  return { crust: tex(crust), glow: tex(glow) };
}

// ------------------------------------------------------------------ the contributions city
// the grid from scripts/contrib.py as rounded blocks in GitHub's greens, seen through the same
// pinhole camera contrib.py uses, so the render lands exactly where the panel expects it. The
// letter cells (level 5) are molten lava.
async function city(job, renderer) {
  const { grid, cols, rows, levelH, rowP, barD, cam } = job.city;
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.45;
  const greens = ['#161b22', '#0e4429', '#006d32', '#26a641', '#39d353'];
  const mats = greens.map(
    (c, lv) => new THREE.MeshPhysicalMaterial({ color: c, roughness: lv ? 0.36 : 0.7, clearcoat: lv ? 0.5 : 0, clearcoatRoughness: 0.25 })
  );
  const lavas = [3, 8, 13, 21, 34, 55].map((seed) => {
    const { crust, glow } = lava(seed);
    return {
      lit: new THREE.MeshStandardMaterial({ map: crust, roughness: 0.6, emissive: 0xffffff, emissiveMap: glow, emissiveIntensity: 2.0 }),
      glow: new THREE.MeshBasicMaterial({ map: glow, toneMapped: false }),
    };
  });
  const black = new THREE.MeshBasicMaterial({ color: 0x000000 });
  const pick = rng(99);
  const size = 0.8;
  const blocks = [];
  const lavaCells = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const lv = grid[rows - 1 - r][c];
      const h = levelH[lv];
      const L = lv === 5 ? lavas[Math.floor(pick() * lavas.length)] : null;
      const m = new THREE.Mesh(new RoundedBoxGeometry(size, h, barD, 3, Math.min(0.07, h / 2.2)), L ? L.lit : mats[lv]);
      // contrib.py's world: z runs away from the camera; three's runs toward it
      m.position.set(c - cols / 2 + size / 2, h / 2, -(r * rowP + barD / 2));
      m.castShadow = true;
      m.receiveShadow = true;
      m.userData = { lit: m.material, glow: L ? L.glow : black };
      scene.add(m);
      blocks.push(m);
      if (L) lavaCells.push(m.position);
    }
  }
  // the lava lights the grid around it: a warm light over each cluster of letter cells
  const clusters = new Map();
  for (const p of lavaCells) {
    const k = Math.round(p.x / 6);
    if (!clusters.has(k)) clusters.set(k, []);
    clusters.get(k).push(p);
  }
  for (const ps of clusters.values()) {
    const c = ps.reduce((a, p) => a.add(p), new THREE.Vector3()).divideScalar(ps.length);
    const l = new THREE.PointLight(0xd4553b, 40, 8, 2);
    l.position.set(c.x, 2.0, c.z);
    scene.add(l);
  }

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.ShadowMaterial({ opacity: 0.6 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);
  const sun = new THREE.DirectionalLight(0xffffff, 2.4);
  sun.position.set(-14, 26, 10);
  sun.target.position.set(0, 0, -4);
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.radius = 6;
  sun.shadow.blurSamples = 16;
  sun.shadow.bias = -0.0004;
  Object.assign(sun.shadow.camera, { left: -32, right: 32, top: 14, bottom: -14, near: 1, far: 80 });
  scene.add(sun, sun.target);
  const rim = new THREE.DirectionalLight(0xd8ffe2, 0.8);
  rim.position.set(10, 12, -30);
  scene.add(rim);

  // contrib.py's Cam: focal f px, principal point (cx, cy), at pos, pitched down
  const { f, cx, cy, pos, pitch } = cam;
  const fullH = 2 * Math.max(cy, job.h - cy);
  const camera = new THREE.PerspectiveCamera(THREE.MathUtils.radToDeg(2 * Math.atan(fullH / 2 / f)), job.w / fullH, 0.1, 200);
  camera.setViewOffset(job.w, fullH, 0, fullH / 2 - cy, job.w, job.h);
  camera.position.set(pos[0], pos[1], -pos[2]);
  camera.rotation.set(-THREE.MathUtils.degToRad(pitch), 0, 0);
  // the glow pass: only the lava's light, everything else black (it still hides what's behind it)
  const glowPass = (on) => {
    for (const m of blocks) m.material = on ? m.userData.glow : m.userData.lit;
    floor.visible = !on;
  };
  return { scene, camera, glowPass };
}

export async function setup(job) {
  const ss = job.ss ?? 2;
  const W = job.w;
  const H = job.h;
  const renderer = makeRenderer(W * ss, H * ss);
  const sc = await city(job, renderer);
  renderer.toneMappingExposure = job.exposure ?? 1;
  const out = document.createElement('canvas');
  out.width = W;
  out.height = H;
  const g = out.getContext('2d', { willReadFrequently: true });
  g.imageSmoothingQuality = 'high';
  // frame 0: the city. frame 1: the lava's glow, blurred wide and tight, alpha = brightness
  return (i) => {
    sc.glowPass(i === 1);
    renderer.render(sc.scene, sc.camera);
    g.clearRect(0, 0, W, H);
    if (i !== 1) {
      g.drawImage(renderer.domElement, 0, 0, W, H);
      return out.toDataURL('image/png');
    }
    g.globalCompositeOperation = 'lighter';
    g.filter = `blur(${W / 60}px)`;
    g.drawImage(renderer.domElement, 0, 0, W, H);
    g.filter = `blur(${W / 220}px)`;
    g.drawImage(renderer.domElement, 0, 0, W, H);
    g.filter = 'none';
    g.globalCompositeOperation = 'source-over';
    const img = g.getImageData(0, 0, W, H);
    const d = img.data;
    for (let k = 0; k < d.length; k += 4) {
      // colour by heat, not by the blurred pixel (whose faint edges are only a few levels deep):
      // clay at the rim, light clay, then near white in the hottest places
      const t = Math.min(1, (0.3 * d[k] + 0.59 * d[k + 1] + 0.11 * d[k + 2]) / 150);
      const c = t < 0.5 ? [188 + 48 * t, 68 + 34 * t, 45 + 28 * t] : [212 + 86 * (t - 0.5), 85 + 270 * (t - 0.5), 59 + 302 * (t - 0.5)];
      d[k] = Math.min(255, c[0]);
      d[k + 1] = Math.min(255, c[1]);
      d[k + 2] = c[2];
      d[k + 3] = t < 0.08 ? 0 : 255 * Math.min(1, (t - 0.08) * (t - 0.08) * 1.7);
    }
    g.putImageData(img, 0, 0);
    return out.toDataURL('image/png');
  };
}
