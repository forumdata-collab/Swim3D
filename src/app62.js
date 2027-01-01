import * as THREE from 'three';
import { OrbitControls } from './vendor/controls/OrbitControls.js';
import { GLTFLoader } from './vendor/loaders/GLTFLoader.js';

window.__errors = [];
window.addEventListener('error', (e) => {
  window.__errors.push(String(e.message || e.error || e));
  const el = document.getElementById('err');
  el.style.display = 'block';
  el.textContent = '發生錯誤：' + window.__errors.join('\n');
});

const DATA = window.SWIM_DATA;
const NFRAMES = 256, FPS = 64; // 1x = 4 s per cycle
const params = new URLSearchParams(location.search);
const state = {
  stroke: params.get('stroke') || 'breast',
  t: Math.max(0, Math.min(255.99, parseFloat(params.get('frame') || '1') - 1)),
  playing: params.get('paused') !== '1',
  speed: 0.5,
  view: params.get('view') || 'iso',
};
const opt = {
  wet: params.get('wet') !== '0',
  particles: params.get('particles') !== '0',
  guides: params.get('guides') === '1',
  skeleton: params.get('skeleton') === '1',
  ghost: params.get('ghost') === '1',
};
if (!DATA.strokes[state.stroke]) state.stroke = 'breast';

// ---------- renderer / scene ----------
const canvas = document.getElementById('gl');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0; // agy fine-v2: was 1.05/1.08 chalky
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, 1.6, 0.05, 50);
scene.add(new THREE.HemisphereLight(0xdff3ff, 0x267494, 0.62));
const sun = new THREE.DirectionalLight(0xfff7ea, 1.75);
sun.position.set(2.4, 4.6, 2.8);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
sun.shadow.camera.left = -2.2; sun.shadow.camera.right = 2.2;
sun.shadow.camera.top = 1.6; sun.shadow.camera.bottom = -1.6;
sun.shadow.camera.near = 1.5; sun.shadow.camera.far = 9.5;
sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.025; sun.shadow.radius = 2.8;
scene.add(sun);
const fill = new THREE.DirectionalLight(0x78d1ee, 0.45);
fill.position.set(-2.5, -1.8, -2.0); // cyan pool-floor bounce
scene.add(fill);
const rim = new THREE.DirectionalLight(0xffe4c4, 0.55); // warm SSS-ish rim
rim.position.set(-2.2, 1.4, 2.6);
scene.add(rim);
// procedural pool-hall IBL (0 KB): skylight strips + cyan water bounce
{
  const c = document.createElement('canvas'); c.width = 512; c.height = 256;
  const g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, '#eaf6ff'); grad.addColorStop(0.45, '#bfe0f2');
  grad.addColorStop(0.55, '#5fb6d9'); grad.addColorStop(1, '#1d6f96');
  g.fillStyle = grad; g.fillRect(0, 0, 512, 256);
  g.fillStyle = '#ffffff';
  for (const x of [40, 150, 260, 370]) g.fillRect(x, 18, 70, 26);
  g.fillStyle = 'rgba(255,240,210,0.85)'; g.fillRect(0, 96, 512, 10);
  const tex = new THREE.CanvasTexture(c);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromEquirectangular(tex).texture;
  tex.dispose(); pmrem.dispose();
}

const controls = new OrbitControls(camera, canvas);
controls.target.set(0.1, -0.12, 0);
controls.enableDamping = true;
controls.minDistance = 0.3;
controls.maxDistance = 9;
const VIEWS = { iso: [2.3, 1.5, 2.7], side: [0.1, 0.05, 3.9], front: [3.9, 0.05, 0], top: [0.1, 3.9, 0.85] };
function setView(name) {
  state.view = name;
  const p = (VIEWS[name] || VIEWS.iso).slice();
  const zoom = parseFloat(params.get('zoom') || '1');
  const tg = [parseFloat(params.get('tx') || '0.1'), parseFloat(params.get('ty') || '-0.12'),
              parseFloat(params.get('tz') || '0')];
  for (let i = 0; i < 3; i++) p[i] = tg[i] + (p[i] - tg[i]) * zoom;
  camera.position.set(p[0], p[1], p[2]);
  controls.target.set(tg[0], tg[1], tg[2]);
  controls.update();
  document.querySelectorAll('#viewBtns button[data-view]').forEach(b =>
    b.classList.toggle('on', b.dataset.view === name));
}
function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);

// ---------- pool environment (own procedural geometry) ----------
function buildPool() {
  const g = new THREE.Group();
  // fine-v2 water surface: vertex ripple + fresnel/glint/foam shader
  const waterMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    uniforms: { uTime: sharedUniforms.uTime, uWet: sharedUniforms.uWet },
    vertexShader: `
      varying vec3 vW; uniform float uTime;
      void main(){
        vec4 wp = modelMatrix * vec4(position, 1.0);
        wp.y += 0.006*sin(wp.x*9.0 + uTime*2.2) * sin(wp.z*11.0 - uTime*1.7)
              + 0.003*sin(wp.x*23.0 - uTime*3.1 + wp.z*17.0);
        vW = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }`,
    fragmentShader: `
      varying vec3 vW; uniform float uTime; uniform float uWet;
      void main(){
        vec3 V = normalize(cameraPosition - vW);
        float fres = pow(1.0 - abs(V.y), 2.0);
        float rip = sin(vW.x*42.0 + uTime*2.6 + sin(vW.z*36.0))
                  * sin(vW.z*48.0 - uTime*2.1 + sin(vW.x*30.0));
        float glint = pow(max(rip, 0.0), 6.0);
        // foam collar around the swimmer lane (body axis z=0)
        float lane = exp(-pow(vW.z*3.2, 2.0)) * smoothstep(1.35, 0.55, abs(vW.x-0.05));
        float foamN = sin(vW.x*55.0 - uTime*3.4)*sin(vW.z*70.0 + uTime*2.3);
        float foam = lane * smoothstep(0.55, 0.95, foamN) * 0.35;
        vec3 col = mix(vec3(0.16,0.48,0.66), vec3(0.62,0.85,0.95), fres*0.75);
        col += glint * vec3(0.35,0.42,0.45);
        col = mix(col, vec3(0.96,0.99,1.0), foam);
        float a = (0.20 + fres*0.30 + glint*0.25 + foam*0.55) * (0.35 + 0.65*uWet);
        gl_FragColor = vec4(col, clamp(a, 0.0, 0.82));
      }`,
  });
  const water = new THREE.Mesh(new THREE.PlaneGeometry(4.6, 2.2, 92, 44), waterMat);
  water.rotation.x = -Math.PI / 2;
  water.name = 'water';
  water.renderOrder = 4;
  g.add(water);
  // tiled pool floor with lane line + T (procedural canvas, 0 KB asset)
  const fc = document.createElement('canvas'); fc.width = 1024; fc.height = 512;
  const fg = fc.getContext('2d');
  fg.fillStyle = '#cfe9f4'; fg.fillRect(0, 0, 1024, 512);
  fg.strokeStyle = 'rgba(90,150,180,0.45)'; fg.lineWidth = 2;
  for (let x = 0; x <= 1024; x += 64) { fg.beginPath(); fg.moveTo(x, 0); fg.lineTo(x, 512); fg.stroke(); }
  for (let y = 0; y <= 512; y += 64) { fg.beginPath(); fg.moveTo(0, y); fg.lineTo(1024, y); fg.stroke(); }
  fg.fillStyle = 'rgba(18,70,110,0.85)';
  fg.fillRect(60, 246, 904, 20); fg.fillRect(60, 186, 20, 140); fg.fillRect(944, 186, 20, 140);
  const floorTex = new THREE.CanvasTexture(fc);
  floorTex.colorSpace = THREE.SRGBColorSpace;
  floorTex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(4.6, 2.2),
    new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.85 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -1.15;
  floor.receiveShadow = true;
  g.add(floor);
  // soft contact shadow under swimmer (cheap, no shadow map)
  const sc = document.createElement('canvas'); sc.width = 256; sc.height = 128;
  const sg = sc.getContext('2d');
  const grad = sg.createRadialGradient(128, 64, 8, 128, 64, 120);
  grad.addColorStop(0, 'rgba(10,45,70,0.42)'); grad.addColorStop(1, 'rgba(10,45,70,0)');
  sg.fillStyle = grad; sg.save(); sg.scale(1, 0.5); sg.fillRect(0, 0, 256, 256); sg.restore();
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 1.1),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false }));
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.set(0.05, -1.14, 0);
  g.add(shadow);
  // lane ropes: segmented floats (instanced, alternating colours)
  const floatGeo = new THREE.SphereGeometry(0.038, 10, 8);
  const floatMat = new THREE.MeshStandardMaterial({ roughness: 0.45 });
  const per = 46, floats = new THREE.InstancedMesh(floatGeo, floatMat, per * 2);
  const m4 = new THREE.Matrix4(), col = new THREE.Color();
  const palette = [0xe8730c, 0xf4f7f8, 0x0b6fa4, 0xf4f7f8];
  let fi = 0;
  for (const z of [-0.85, 0.85]) {
    for (let i = 0; i < per; i++) {
      const x = -2.25 + i * (4.5 / (per - 1));
      m4.makeScale(1.25, 0.82, 1);
      m4.setPosition(x, 0.012 + Math.sin(i * 1.7 + z) * 0.004, z);
      floats.setMatrixAt(fi, m4);
      floats.setColorAt(fi, col.setHex(palette[i % 4]));
      fi++;
    }
  }
  floats.instanceMatrix.needsUpdate = true;
  if (floats.instanceColor) floats.instanceColor.needsUpdate = true;
  g.add(floats);
  scene.add(g);
}

// ---------- wet skin shader (SSS wrap, caustics, underwater fog) ----------
const sharedUniforms = { uTime: { value: 0 }, uWet: { value: opt.wet ? 1 : 0 }, uMuscle: { value: 0.3 },
  uSdf: { value: new THREE.DataTexture(new Uint8Array([255,255,0,255]), 1, 1) } };
sharedUniforms.uSdf.value.needsUpdate = true;
// SDF orientation contract (audit 2027-01-01): bake_sdf.py writes the
// image in glTF UV orientation (row 0 = v=0, top), sampled here with
// flipY=false against raw TEXCOORD_0. The old build flipud'ed in the
// bake AND used flipY=false, sampling (u,1-v): jammer displaced onto
// the abdomen, cap reduced to a forehead patch. Do not change one
// side without the other; bake_sdf.py gates sign agreement >=99.5%.
window.__sdfReady = window.SWIM_SDF
  ? new THREE.TextureLoader().loadAsync(window.SWIM_SDF).then((t) => {
      t.colorSpace = THREE.NoColorSpace; t.flipY = false;
      // SDF data texture (agy notch audit): keep mipmaps (no-mip
      // sampling sparkles at phone zoom-out, ~12 texels/px breaks
      // fwidth AA on the 4mm hem band); high anisotropy instead
      // protects the zero crossing at grazing hip/cap angles.
      t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
      t.needsUpdate = true;
      sharedUniforms.uSdf.value = t;
      window.__sdfSize = [t.image.width, t.image.height];
      return true;
    }).catch(() => false)
  : Promise.resolve(false);
function wetShader(mat, kind) {
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = sharedUniforms.uTime;
    shader.uniforms.uWet = sharedUniforms.uWet;
    shader.uniforms.uMuscle = sharedUniforms.uMuscle;
    shader.uniforms.uSdf = sharedUniforms.uSdf;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWPos; varying vec3 vWNormal; varying vec2 vRawUv;')
      .replace('#include <worldpos_vertex>',
        '#include <worldpos_vertex>\n' +
        'vWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\n' +
        'vWNormal = inverseTransformDirection(transformedNormal, viewMatrix);\nvRawUv = uv;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>',
        '#include <common>\nvarying vec3 vWPos; varying vec3 vWNormal; varying vec2 vRawUv;\nuniform float uTime; uniform float uWet; uniform float uMuscle; uniform sampler2D uSdf;')
      .replace('#include <color_fragment>',
        '#include <color_fragment>\n' + (kind === 'skin' ? `
        vec3 Vv = normalize(cameraPosition - vWPos);
        float ndv = abs(dot(normalize(vWNormal), Vv));
        // jammer/cap from UV-baked SDF (per-fragment smooth hem, fwidth AA)
        vec4 sdf = texture2D(uSdf, vRawUv);
        float dJam = (sdf.r - 0.5) * 0.10;
        float dCap = (sdf.g - 0.5) * 0.10;
        float mJam = 1.0 - smoothstep(-max(fwidth(dJam)*0.5,0.0004), max(fwidth(dJam)*0.5,0.0004), dJam);
        float mCap = 1.0 - smoothstep(-max(fwidth(dCap)*0.5,0.0004), max(fwidth(dCap)*0.5,0.0004), dCap);
        float mGear = clamp(mJam + mCap, 0.0, 1.0);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.012,0.045,0.15), mJam);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.50,0.13,0.010), mCap);
        diffuseColor.rgb *= 1.0 - sdf.b * 0.18 * mGear;
        float sss = pow(1.0 - ndv, 2.2);
        vec3 sunDir = normalize(vec3(0.45, 0.75, 0.55));
        float backlit = pow(clamp(dot(-sunDir, Vv), 0.0, 1.0), 3.0);
        diffuseColor.rgb += (sss * vec3(0.13,0.045,0.024) +
          backlit * vec3(0.10,0.035,0.018)) * (0.55 + 0.45*uWet) * (1.0 - mGear);
        float fres = pow(1.0 - ndv, 3.0);
        // matte Lycra: additive fresnel bleached the navy jammer pastel
        diffuseColor.rgb += fres * vec3(0.09,0.12,0.14) * (0.4 + 0.9*uWet)
          * (1.0 - 0.75*mJam - 0.35*mCap);
        float wetBand = smoothstep(0.15, 0.0, abs(vWPos.y));
        diffuseColor.rgb *= 1.0 - wetBand*0.06*uWet;
        diffuseColor.rgb += wetBand * fres * vec3(0.10,0.13,0.15) * uWet;
        float drop = sin(vWPos.x*620.0)*sin(vWPos.y*590.0+2.1)*sin(vWPos.z*640.0+0.4);
        diffuseColor.rgb += smoothstep(0.985, 1.0, drop) * 0.35 * uWet * smoothstep(-0.02, 0.12, vWPos.y);
        // fine-v2: beaded droplets (cell hash, sun-side sparkle only
        // above waterline) + exertion flush tied to morph activation
        vec3 cell = floor(vWPos * 180.0);
        float bead = fract(sin(dot(cell, vec3(12.9898,78.233,37.719))) * 43758.5453);
        float beadMask = smoothstep(0.965, 0.995, bead) * uWet
          * smoothstep(-0.01, 0.10, vWPos.y) * (1.0 - mGear);
        diffuseColor.rgb += beadMask * (0.18 + 0.30 * fres) * vec3(0.85,0.95,1.0);
        diffuseColor.rgb *= 1.0 + uMuscle * 0.05 * (1.0 - mGear);
        diffuseColor.rgb += uMuscle * vec3(0.030,0.006,0.004) * (1.0 - mGear);
        // anisotropic wet sheen band (grazing, above water)
        float sheen = pow(1.0 - ndv, 5.0) * smoothstep(-0.02, 0.14, vWPos.y);
        diffuseColor.rgb += sheen * vec3(0.10,0.13,0.15) * uWet * (1.0 - 0.7*mGear);
        float ca = sin(vWPos.x*38.0 + uTime*1.4 + sin(vWPos.z*33.0 + uTime*0.7))
                 * sin(vWPos.z*44.0 - uTime*1.1 + sin(vWPos.y*30.0));
        float caust = pow(max(ca, 0.0), 3.0) * smoothstep(0.03, -0.18, vWPos.y);
        diffuseColor.rgb += caust * vec3(0.10,0.16,0.18) * uWet * clamp(vWNormal.y, 0.0, 1.0);
        float fogF = smoothstep(0.0, -0.60, vWPos.y) * 0.24 * uWet;
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.10,0.34,0.44), fogF);
        ` : `
        vec3 Vv = normalize(cameraPosition - vWPos);
        float ndv = abs(dot(normalize(vWNormal), Vv));
        float fres = pow(1.0 - ndv, 3.0);
        diffuseColor.rgb *= 1.0 - 0.22*uWet*smoothstep(0.15, -0.05, vWPos.y);
        diffuseColor.rgb += fres * vec3(0.07,0.10,0.12) * uWet;
        float ca = sin(vWPos.x*38.0 + uTime*1.4 + sin(vWPos.z*33.0 + uTime*0.7))
                 * sin(vWPos.z*44.0 - uTime*1.1 + sin(vWPos.y*30.0));
        diffuseColor.rgb += pow(max(ca,0.0),3.0) * smoothstep(0.03,-0.18,vWPos.y) * vec3(0.08,0.13,0.15) * uWet;
        float fogF = smoothstep(0.0, -0.60, vWPos.y) * 0.42 * uWet;
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.10,0.34,0.44), fogF);
        `))
      .replace('#include <roughnessmap_fragment>',
        '#include <roughnessmap_fragment>\n' + (kind === 'skin'
          // zone roughness first (same fwidth AA as colour), then a
          // softer wet multiplier on gear than on skin
          ? 'vec4 sdfR = texture2D(uSdf, vRawUv);' +
            'float dJR = (sdfR.r-0.5)*0.10; float dCR = (sdfR.g-0.5)*0.10;' +
            'float mJR = 1.0 - smoothstep(-max(fwidth(dJR)*0.5,0.0004), max(fwidth(dJR)*0.5,0.0004), dJR);' +
            'float mCR = 1.0 - smoothstep(-max(fwidth(dCR)*0.5,0.0004), max(fwidth(dCR)*0.5,0.0004), dCR);' +
            'roughnessFactor = mix(roughnessFactor, 0.62, mJR);' +
            'roughnessFactor = mix(roughnessFactor, 0.28, mCR);' +
            'float wetK = mix(0.45, 0.22, mJR); wetK = mix(wetK, 0.40, mCR);' +
            'roughnessFactor = clamp(roughnessFactor * (1.0 - wetK*uWet*smoothstep(0.18,-0.05,vWPos.y)), 0.06, 1.0);'
          : 'roughnessFactor = clamp(roughnessFactor * (1.0 - 0.45*uWet*smoothstep(0.18,-0.05,vWPos.y)), 0.06, 1.0);'))
      // skin pore normal map must not leak onto jammer/cap fabric
      .replace('#include <normal_fragment_maps>',
        '#include <normal_fragment_maps>\n' + (kind === 'skin'
          ? 'vec4 sdfN = texture2D(uSdf, vRawUv);' +
            'float mJN = 1.0 - smoothstep(-0.002, 0.002, (sdfN.r-0.5)*0.10);' +
            'float mCN = 1.0 - smoothstep(-0.002, 0.002, (sdfN.g-0.5)*0.10);' +
            'normal = normalize(mix(normal, normalize(vNormal), clamp(0.85*mJN + mCN, 0.0, 1.0)));'
          : ''));
  };
  mat.customProgramCacheKey = () => 'wet62-' + kind;
  return mat;
}
const SKIN_RE = /skin|body|head|face|arm|leg|torso|muscle|hand|foot|neck|chest|back|thigh|calf|shoulder/i;
const GEAR_RE = /cap|goggle|jammer|brief|suit|trunk|waist|strap/i;
function classifyMaterials(root) {
  const seen = new Set();
  root.traverse(o => {
    if (!o.isMesh) return;
    o.frustumCulled = false;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m || seen.has(m)) continue;
      seen.add(m);
      const tag = (o.name || '') + ' ' + (m.name || '');
      if (/water|pool|lane/i.test(tag)) continue;
      // strap shares the Goggles object: classify by material name so
      // the silicone band does not inherit the metallic lens finish
      if (/strap/i.test(m.name || '')) {
        m.roughness = 0.38; m.metalness = 0.0; wetShader(m, 'fabric');
      } else if (/goggle/i.test(tag)) {
        m.roughness = 0.07; m.metalness = 0.35; m.envMapIntensity = 1.8;
        wetShader(m, 'fabric');
      } else if (GEAR_RE.test(tag)) { m.roughness = Math.min(m.roughness ?? 0.5, 0.42); wetShader(m, 'fabric'); }
      else if (SKIN_RE.test(tag) || m.map) {
        m.roughness = Math.min(m.roughness ?? 0.4, 0.38);
        // COLOR_0 jammer/cap vertex colours are the fallback until the
        // SDF texture is confirmed loaded (then SDF takes over)
        m.vertexColors = !window.__sdfLoaded; m.envMapIntensity = 0.55;
        wetShader(m, 'skin');
      }
    }
  });
}

// ---------- model loading ----------
function b64ToBuffer(b64) {
  const bin = atob(b64);
  const buf = new ArrayBuffer(bin.length);
  const view = new Uint8Array(buf);
  for (let i = 0; i < bin.length; i++) view[i] = bin.charCodeAt(i);
  return buf;
}
async function gunzipToBuffer(b64) {
  if (typeof DecompressionStream === 'undefined') {
    throw new Error('此瀏覽器唔支援 DecompressionStream，請用較新版本 Chrome/Safari 開啟');
  }
  const stream = new Blob([b64ToBuffer(b64)]).stream()
    .pipeThrough(new DecompressionStream('gzip'));
  return await new Response(stream).arrayBuffer();
}

let model = null, mixer = null, actions = {}, boneByName = {};
let ghostModel = null, ghostMixer = null, ghostActions = {};
let skeletonHelper = null;
const STROKE_KEYS = ['breast', 'back', 'fly', 'free'];
function pickActions(gltf, mx) {
  const out = {};
  for (const clip of gltf.animations) {
    const key = STROKE_KEYS.find(k => clip.name.toLowerCase().includes(k));
    if (key && !out[key]) {
      const a = mx.clipAction(clip);
      a.setLoop(THREE.LoopRepeat, Infinity);
      a.enabled = true;
      out[key] = a;
    }
  }
  return out;
}
function findBones(root) {
  const map = {};
  root.traverse(o => { if (o.isBone) map[o.name] = o; });
  return map;
}
function boneMatching(re) {
  for (const n in boneByName) if (re.test(n)) return boneByName[n];
  return null;
}

async function loadModel() {
  window.__sdfLoaded = await window.__sdfReady;
  const buf = await gunzipToBuffer(window.SWIM_MODEL62);
  const loader = new GLTFLoader();
  const gltf = await loader.parseAsync(buf.slice(0), '');
  model = gltf.scene;
  model.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  classifyMaterials(model);
  scene.add(model);
  mixer = new THREE.AnimationMixer(model);
  actions = pickActions(gltf, mixer);
  boneByName = findBones(model);
  window.__boneCount = Object.keys(boneByName).length;
  window.__clips = gltf.animations.map(a => a.name + ':' + a.duration.toFixed(2));
  skeletonHelper = new THREE.SkeletonHelper(model);
  skeletonHelper.material.depthTest = false;
  skeletonHelper.renderOrder = 7;
  skeletonHelper.visible = opt.skeleton;
  scene.add(skeletonHelper);
  // ghost: second parse, translucent orange, error-posture offset
  const g2 = await loader.parseAsync(buf.slice(0), '');
  ghostModel = g2.scene;
  const ghostMat = new THREE.MeshBasicMaterial({
    color: 0xe8540c, transparent: true, opacity: 0.13, depthWrite: false });
  ghostModel.traverse(o => {
    if (o.isMesh) {
      if (o.geometry) o.geometry.morphAttributes = {};
      if (o.morphTargetInfluences) o.morphTargetInfluences = o.morphTargetInfluences.map(() => 0);
      o.material = ghostMat;
      o.frustumCulled = false;
      o.renderOrder = 5;
      if (/water|pool|lane/i.test(o.name || '')) o.visible = false;
    }
  });
  ghostModel.visible = opt.ghost;
  scene.add(ghostModel);
  ghostMixer = new THREE.AnimationMixer(ghostModel);
  ghostActions = pickActions(g2, ghostMixer);
}

const GHOST_ERR = {
  breast: { label: '錯誤對照：抬頭過高、髖下沉', pitch: 0.16, dy: -0.07 },
  back:   { label: '錯誤對照：坐姿屈髖、頭抬高', pitch: -0.14, dy: -0.05 },
  fly:    { label: '錯誤對照：抬頭出水、腰塌髖沉', pitch: 0.15, dy: -0.09 },
  free:   { label: '錯誤對照：抬頭望前、肘下沉', pitch: 0.10, dy: -0.04 },
};
function setStrokeAction() {
  for (const k in actions) actions[k].stop();
  for (const k in ghostActions) ghostActions[k].stop();
  if (actions[state.stroke]) actions[state.stroke].play();
  if (ghostActions[state.stroke]) ghostActions[state.stroke].play();
  const err = GHOST_ERR[state.stroke];
  if (ghostModel) {
    ghostModel.rotation.z = err.pitch;
    ghostModel.position.y = err.dy;
  }
  const gl = document.getElementById('ghostLabel');
  if (gl) gl.textContent = err.label;
}
function applyTime() {
  const time = state.t / FPS;
  if (mixer) { mixer.setTime(time); }
  if (ghostMixer) { ghostMixer.setTime(time); }
  // fine-v2: feed mean morph activation to wet-skin flush/normal detail
  if (model) {
    let sum = 0, cnt = 0;
    model.traverse(o => {
      if (o.morphTargetInfluences) for (const v of o.morphTargetInfluences) { sum += v; cnt++; }
    });
    sharedUniforms.uMuscle.value = cnt ? Math.min(1, (sum / cnt) * 2.2) : 0.3;
  }
  if (model) model.updateMatrixWorld(true);
  updateGuides();
}

// ---------- guides: force arrows + roll axis ----------
let guideGroup, rollAxisLine, rollAxisEnds = [];
const forceArrows = {};
const _v1 = new THREE.Vector3(), _v2 = new THREE.Vector3();
function buildGuides() {
  guideGroup = new THREE.Group();
  for (const [tag, color] of [['handL', 0xe8730c], ['handR', 0xe8730c],
                              ['footL', 0x0b8fa4], ['footR', 0x0b8fa4]]) {
    const arrow = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0), new THREE.Vector3(), 0.3, color, 0.09, 0.05);
    forceArrows[tag] = arrow;
    guideGroup.add(arrow);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(6), 3));
  rollAxisLine = new THREE.Line(geo,
    new THREE.LineBasicMaterial({ color: 0x7b3fa0, transparent: true, opacity: 0.95, depthTest: false }));
  rollAxisLine.frustumCulled = false;
  rollAxisLine.renderOrder = 7;
  guideGroup.add(rollAxisLine);
  for (let i = 0; i < 2; i++) {
    const s = new THREE.Mesh(new THREE.SphereGeometry(0.022, 12, 8),
      new THREE.MeshBasicMaterial({ color: 0x7b3fa0 }));
    guideGroup.add(s);
    rollAxisEnds.push(s);
  }
  guideGroup.visible = opt.guides;
  scene.add(guideGroup);
}
const prevPos = {}, jointVel = {};
function boneWorld(re, out) {
  const b = boneMatching(re);
  if (!b) return null;
  return b.getWorldPosition(out);
}
function updateGuides() {
  if (!guideGroup || !model) return;
  const specs = {
    handL: /(hand|wrist|palm).*(_?l|left)/i, handR: /(hand|wrist|palm).*(_?r|right)/i,
    footL: /(foot|ankle).*(_?l|left)/i, footR: /(foot|ankle).*(_?r|right)/i,
  };
  // velocity by sampling pose at t-2 and t+2 frames (deterministic, scrub-safe)
  const saved = state.t;
  const poseCache = {};
  const posAt = (tt, re) => {
    const key = ((tt % NFRAMES) + NFRAMES) % NFRAMES;
    if (!poseCache[key]) {
      if (mixer) mixer.setTime(key / FPS);
      model.updateMatrixWorld(true);
      poseCache[key] = {};
      for (const t2 in specs) poseCache[key][t2] = boneWorld(specs[t2], new THREE.Vector3());
    }
    const tag2 = Object.keys(specs).find(k => specs[k] === re);
    return poseCache[key][tag2];
  };
  for (const tag in specs) {
    const arrow = forceArrows[tag];
    const p = posAt(saved, specs[tag]);
    if (!p) { arrow.visible = false; continue; }
    const pa = posAt(saved - 2, specs[tag]);
    const pb = posAt(saved + 2, specs[tag]);
    _v1.copy(pb).sub(pa).multiplyScalar(FPS / 4); // m/s at 1x
    jointVel[tag] = _v1.clone();
    prevPos[tag] = p.clone();
    const speed = _v1.length();
    const show = opt.guides && p.y < 0.06 && speed > 0.45;
    arrow.visible = show;
    if (show) {
      arrow.position.copy(p);
      arrow.setDirection(_v2.copy(_v1).multiplyScalar(-1).normalize());
      arrow.setLength(Math.min(0.95, 0.22 + speed * 0.30), 0.13, 0.075);
    }
  }
  if (mixer) mixer.setTime(saved / FPS);
  model.updateMatrixWorld(true);
  const pelvis = boneWorld(/pelvis|hips|root/i, new THREE.Vector3());
  const head = boneWorld(/^head|head$/i, new THREE.Vector3());
  if (pelvis && head) {
    _v1.copy(head).sub(pelvis).normalize();
    const pos = rollAxisLine.geometry.attributes.position;
    pos.setXYZ(0, pelvis.x - _v1.x * 0.55, pelvis.y - _v1.y * 0.55, pelvis.z - _v1.z * 0.55);
    pos.setXYZ(1, head.x + _v1.x * 0.35, head.y + _v1.y * 0.35, head.z + _v1.z * 0.35);
    pos.needsUpdate = true;
    rollAxisEnds[0].position.set(pos.getX(0), pos.getY(0), pos.getZ(0));
    rollAxisEnds[1].position.set(pos.getX(1), pos.getY(1), pos.getZ(1));
  }
}

// ---------- splash + bubble particles ----------
const PMAX = 1500;
const pPos = new Float32Array(PMAX * 3), pVel = new Float32Array(PMAX * 3);
const pLife = new Float32Array(PMAX), pKind = new Float32Array(PMAX), pSize = new Float32Array(PMAX);
let pCursor = 0, particlePoints = null;
function buildParticles() {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pPos, 3).setUsage(THREE.DynamicDrawUsage));
  geo.setAttribute('aSize', new THREE.BufferAttribute(pSize, 1).setUsage(THREE.DynamicDrawUsage));
  geo.setAttribute('aKind', new THREE.BufferAttribute(pKind, 1).setUsage(THREE.DynamicDrawUsage));
  geo.setAttribute('aLife', new THREE.BufferAttribute(pLife, 1).setUsage(THREE.DynamicDrawUsage));
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    vertexShader: `
      attribute float aSize; attribute float aKind; attribute float aLife;
      varying float vKind; varying float vFade;
      void main(){
        vKind = aKind;
        vFade = clamp(aLife * 2.0, 0.0, 1.0);
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = aSize * 720.0 / max(0.4, -mv.z);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      varying float vKind; varying float vFade;
      void main(){
        vec2 uv = gl_PointCoord - 0.5;
        float d = length(uv);
        if (d > 0.5) discard;
        float ring = smoothstep(0.5, 0.42, d) - smoothstep(0.34, 0.10, d) * 0.55;
        vec3 col = vKind > 1.5 ? vec3(0.97,0.99,1.0)
          : mix(vec3(0.75,0.92,1.0), vec3(0.95,0.99,1.0), vKind);
        float a = (vKind > 1.5 ? smoothstep(0.5,0.05,d) * 0.38
          : vKind < 0.5 ? ring * 0.85 : smoothstep(0.5,0.15,d) * 0.8) * vFade;
        gl_FragColor = vec4(col, a);
      }`,
  });
  particlePoints = new THREE.Points(geo, mat);
  particlePoints.frustumCulled = false;
  particlePoints.renderOrder = 6;
  for (let i = 0; i < PMAX; i++) pPos[i * 3 + 1] = -10;
  particlePoints.visible = opt.particles;
  scene.add(particlePoints);
}
function emitParticles(seedOnly) {
  if (!opt.particles) return;
  for (const tag of ['handL', 'handR', 'footL', 'footR']) {
    const p = prevPos[tag], v = jointVel[tag];
    if (!p || !v) continue;
    const speed = v.length();
    const underwater = p.y < -0.02, nearSurface = Math.abs(p.y) < 0.16;
    let rate = 0;
    if (underwater && speed > 0.7) rate = (speed - 0.7) * 55;
    if (nearSurface && speed > 1.1) rate = Math.max(rate, (speed - 1.1) * 70);
    if (seedOnly) rate = Math.max(rate, underwater ? 26 : 10);
    let n = rate * (seedOnly ? 3.0 : 0.05);
    while (n > 0) {
      if (n < 1 && Math.random() > n) break;
      n -= 1;
      const k = pCursor; pCursor = (pCursor + 1) % PMAX;
      pPos.set([p.x + (Math.random() - 0.5) * 0.09,
                Math.max(p.y, underwater ? p.y : 0) + (Math.random() - 0.5) * 0.05,
                p.z + (Math.random() - 0.5) * 0.09], k * 3);
      pVel.set([v.x * 0.3, underwater ? 0.25 + Math.random() * 0.35 : 0.7 + Math.random() * 1.1,
                v.z * 0.3], k * 3);
      const foam = !underwater && nearSurface && Math.random() < 0.45;
      pKind[k] = underwater ? 0 : (foam ? 2 : 1);
      if (foam) { pPos[k*3+1] = 0.004; pVel[k*3+1] = 0; }
      pLife[k] = underwater ? 0.9 + Math.random() * 1.1
        : foam ? 0.9 + Math.random() * 0.9 : 0.45 + Math.random() * 0.5;
      pSize[k] = foam ? 0.035 + Math.random() * 0.05
        : 0.012 + Math.random() * 0.024;
    }
  }
}
function updateParticles(dt) {
  if (!particlePoints) return;
  for (let i = 0; i < PMAX; i++) {
    if (pLife[i] <= 0) continue;
    pLife[i] -= dt;
    const k = i * 3;
    if (pKind[i] > 1.5) { // surface foam: drift + expand + fade
      pPos[k] += (pVel[k] * 0.4 - 0.05) * dt;
      pPos[k + 2] += pVel[k + 2] * 0.4 * dt;
      pSize[i] += dt * 0.045;
      if (pLife[i] <= 0) pPos[k + 1] = -10;
      continue;
    }
    if (pKind[i] < 0.5) {
      pVel[k + 1] += 1.6 * dt;
      pPos[k] += Math.sin((i % 17) + pLife[i] * 9.0) * 0.10 * dt; // bubble wobble
      pPos[k] += pVel[k] * dt; pPos[k + 1] += pVel[k + 1] * dt; pPos[k + 2] += pVel[k + 2] * dt;
      if (pPos[k + 1] > -0.01) pLife[i] = Math.min(pLife[i], 0.05);
    } else {
      pVel[k + 1] -= 5.5 * dt;
      pPos[k] += pVel[k] * dt; pPos[k + 1] += pVel[k + 1] * dt; pPos[k + 2] += pVel[k + 2] * dt;
      if (pPos[k + 1] < -0.03) pLife[i] = 0;
    }
    if (pLife[i] <= 0) pPos[k + 1] = -10;
  }
  for (const a of ['position', 'aLife', 'aSize', 'aKind']) {
    particlePoints.geometry.attributes[a].needsUpdate = true;
  }
}

// ---------- captions / UI (data256) ----------
const $ = (id) => document.getElementById(id);
const BREATH = {
  breast: { win: [0.44, 0.59], amp: 0.055 }, back: { win: [0.58, 0.82], amp: 0.045 },
  fly: { win: [0.44, 0.63], amp: 0.060 }, free: { win: [0.08, 0.33], amp: 0.050 },
};
function breathAmount() {
  const b = BREATH[state.stroke];
  const p = ((state.t % NFRAMES) + NFRAMES) % NFRAMES / NFRAMES;
  const [a, c] = b.win;
  if (p >= a && p <= c) return Math.sin((p - a) / (c - a) * Math.PI);
  const d = p < a ? (a - p) : (p - c);
  return Math.max(0, 0.35 - d * 1.4);
}
let lastFrameShown = -1;
function eventAt(stroke, pct) {
  let ev = stroke.events[stroke.events.length - 1];
  for (const e of stroke.events) if (pct >= e[0]) ev = e;
  return ev;
}
function updateCaption(force) {
  const stroke = DATA.strokes[state.stroke];
  const idx = Math.floor(state.t) % NFRAMES;
  if (!force && idx === lastFrameShown) return;
  lastFrameShown = idx;
  const m = stroke.frames256[idx];
  const fr = stroke.frames[m.anchor];
  const pct = idx / NFRAMES * 100;
  const ev = eventAt(stroke, pct);
  $('frameTag').textContent = `${stroke.label} · 第 ${idx + 1}/256 幀 · ${fr.name}`;
  $('capTitle').textContent = `${stroke.label} 第 ${idx + 1}/256 幀（週期 ${pct.toFixed(0)}%）：${ev[1]}（${ev[2]}）`;
  $('capTip').textContent = `關鍵相位「${fr.name}」：${fr.tip}`;
  $('capMeta').textContent =
    `呼吸：${fr.breath}　|　手腳位置：${fr.pos}　|　設計：軀幹俯仰 ${fr.pitch}°、滾轉 ${fr.roll}、髖部 ${fr.hip}cm`;
  const a = m.angles, fg = m.fingers;
  const chips = [
    `左肩 ${a.L.shoulder}° / 左肘 ${a.L.elbow}°`,
    `右肩 ${a.R.shoulder}° / 右肘 ${a.R.elbow}°`,
    `左髖 ${a.L.hip}° / 左膝 ${a.L.knee}°`,
    `右髖 ${a.R.hip}° / 右膝 ${a.R.knee}°`,
    `軀幹俯仰 ${m.pitch}°`,
    `肩滾轉 ${Math.abs(m.rollUp)}° / 髖滾轉 ${Math.abs(m.rollLo)}°`,
    `髖高 ${m.hipCm}cm`,
    `左手指張開 ${fg.L.spread}° 屈曲 ${fg.L.curl}° 掌面 ${fg.L.palm_pitch}°`,
    `右手指張開 ${fg.R.spread}° 屈曲 ${fg.R.curl}° 掌面 ${fg.R.palm_pitch}°`,
    `胸廓擴張 ${(breathAmount() * BREATH[state.stroke].amp * 100).toFixed(1)}%`,
  ];
  if (m.headYaw) chips.push(`頭側轉 ${m.headYaw}°`);
  $('capChips').innerHTML = chips.map(c => `<span class="chip">${c}</span>`).join('');
}
function buildTicks() {
  const stroke = DATA.strokes[state.stroke];
  $('ticks').innerHTML = stroke.anchorPhasePct.map((pct, i) =>
    `<button class="tick" style="left:${pct}%" data-pct="${pct}" ` +
    `title="${stroke.frames[i].name}">${i + 1}<span>${stroke.frames[i].name.split('／')[0]}</span></button>`
  ).join('');
  document.querySelectorAll('#ticks .tick').forEach(b =>
    b.addEventListener('click', () => {
      setPlaying(false);
      state.t = parseFloat(b.dataset.pct) / 100 * NFRAMES;
    }));
}

// ---------- detailed breakdown (Gemini standards + leg audit 2027-01-01) ----------
const BREAKDOWN = {
  breast: { title: '蛙腳四步拆分：收・翻・蹬・夾（＋滑行）', items: [
    '節奏總綱：外划時雙腿不動保持流線；內划抱水時開始收腿；雙手前伸過半才翻腳；手臂伸直鎖定後才爆發蹬夾。',
    '① 收腿（約57–72%）：慢收，腳跟貼臀，大腿與軀幹夾角120–135°（模型實測最細123°），膝距約肩寬（實測膝距最大0.40m≈肩寬0.41m），忌膝外張、忌大腿前頂增阻。',
    '② 翻腳（約69–78%）：勾腳（踝內角78–85°，實測83°）＋腳掌外翻，膝窄過踝——實測翻腳時膝距0.40m、踝距0.64m，腳掌在膝外側成完整蹬面。',
    '③ 蹬腿（約78–87%）：弧形向外向後蹬掃，踝距峰值0.66m，腳掌全程對水，忌直線向後踢、忌蹬一半鬆腳。',
    '④ 夾水（約87–95%）：小腿內扣鞭打，雙踝急夾併攏，末端繃直腳尖（踝內角回到165°+），轉入流線。',
    '⑤ 滑行（約95–26%）：手臂前伸、頭低、腿併直，滑行0.5–1秒（本模型約佔週期三成），速度跌至接近划速才開始外划。',
  ]},
  fly: { title: '蝶泳五階段＋海豚腿拆分', items: [
    '① 入水：雙手肩寬入水，掌面45°向外下，指尖先切水，同步第一次打腿下打，頭早過手入水。',
    '② 外掃抓水：雙手外掃至約1.5倍肩寬（實測腕距峰值約1.58倍肩寬），高肘EVF——肘高於手、前臂垂直對水。',
    '③ 內掃：高肘抱水向內向後，肘屈約90°，雙掌在腹下靠攏成鎖匙孔，忌肘下沉、忌手過中線。',
    '④ 推水出水：推至大腿旁，小指先出水，同步第二次打腿（更大更深）；吸氣早——推水時下巴貼水快吸，頭早回水，忌抬頭過高沉髖。',
    '⑤ 低空移臂：雙臂貼水面低空前移（實測腕高最高+13cm），放鬆肩頸，頭先入水帶動壓胸波浪。',
    '海豚腿：髖→膝→踝波浪傳遞；下打前屈髖屈膝60–70°再爆發伸膝鞭打；上抬腳跟貼近水面不出水；每週期兩次打腿，第二次（推水出水時）更大更深。',
  ]},
  back: { title: '背泳打腿方向（2027-01-01 audit 修正）', items: [
    '仰臥打腿與自由式方向相反：上打是推進段——大腿帶動小腿向上鞭打，腳背推水，腳尖在水面「沸水」不出水；下打放鬆伸直回落。',
    '膝方向：仰臥時膝蓋（髕骨）朝上，屈膝時小腿向下滯後，膝點在髖–踝連線之上。舊版誤用俯臥打腿極性（膝點全程在連線之下、等同膝反鉸），已修正（實測膝點偏移由平均-7cm改為+5cm）。',
    '幅度：髖部發力、膝微屈（內角約147–168°）、踝放鬆繃腳尖；忌屈髖坐姿打腿（膝出水）、忌腳掌踢出水花。',
    '配合：六拍打腿配左右臂交替，身體滾轉約44°，頭穩定、耳貼水線、面出水。',
  ]},
  free: { title: '自由式打腿方向', items: [
    '俯臥打腿：下打是推進段，髖部發力、大腿帶小腿向下鞭打；膝蓋朝下，屈膝時小腿向上滯後。',
    '與背泳對照：同一條腿，俯臥膝點在髖–踝連線之下、仰臥在之上——方向搞反就會變成膝反鉸。',
    '幅度細密連續，腳尖繃直、踝放鬆，配合長軸滾轉30–45°（實測約44°）。',
  ]},
};
function buildBreakdown() {
  const b = BREAKDOWN[state.stroke];
  $('breakTitle').textContent = b.title;
  $('breakList').innerHTML = b.items.map(e => `<li>${e}</li>`).join('');
}
function buildErrors() {
  const stroke = DATA.strokes[state.stroke];
  $('errTitle').textContent = `${stroke.label}常見錯誤`;
  $('errList').innerHTML = stroke.errors.map(e => `<li>${e}</li>`).join('') +
    stroke.velocityNotes.map(e => `<li>節奏：${e}</li>`).join('');
}
$('tipList').innerHTML = DATA.tips.map(e => `<li>${e}</li>`).join('');

function showStroke(key) {
  state.stroke = key;
  document.querySelectorAll('#strokeTabs button').forEach(b =>
    b.classList.toggle('on', b.dataset.stroke === key));
  buildTicks(); buildErrors(); buildBreakdown(); updateCaption(true);
  setStrokeAction();
  applyTime();
  emitParticles(true);
  updateParticles(0.001);
  window.__ready = true;
}
document.querySelectorAll('#strokeTabs button').forEach(b =>
  b.addEventListener('click', () => { state.t = 0; showStroke(b.dataset.stroke); }));
document.querySelectorAll('#speedBtns button').forEach(b =>
  b.addEventListener('click', () => {
    state.speed = parseFloat(b.dataset.speed);
    document.querySelectorAll('#speedBtns button').forEach(x =>
      x.classList.toggle('on', x === b));
  }));
document.querySelectorAll('#viewBtns button[data-view]').forEach(b =>
  b.addEventListener('click', () => setView(b.dataset.view)));
document.querySelectorAll('#organicBtns button[data-opt]').forEach(b => {
  const k = b.dataset.opt;
  b.classList.toggle('on', !!opt[k]);
  b.addEventListener('click', () => {
    opt[k] = !opt[k];
    b.classList.toggle('on', opt[k]);
    if (k === 'wet') sharedUniforms.uWet.value = opt.wet ? 1 : 0;
    if (k === 'guides' && guideGroup) guideGroup.visible = opt.guides;
    if (k === 'skeleton' && skeletonHelper) skeletonHelper.visible = opt.skeleton;
    if (k === 'ghost' && ghostModel) ghostModel.visible = opt.ghost;
    if (k === 'particles' && particlePoints) {
      particlePoints.visible = opt.particles;
      if (opt.particles) { applyTime(); emitParticles(true); }
    }
  });
});
const playBtn = $('playBtn');
function setPlaying(p) {
  state.playing = p;
  playBtn.textContent = p ? '暫停' : '播放';
}
playBtn.addEventListener('click', () => setPlaying(!state.playing));
$('prevBtn').addEventListener('click', () => {
  setPlaying(false);
  state.t = (Math.floor(state.t) + NFRAMES - 1) % NFRAMES;
});
$('nextBtn').addEventListener('click', () => {
  setPlaying(false);
  state.t = (Math.floor(state.t) + 1) % NFRAMES;
});
$('scrub').addEventListener('input', (e) => { state.t = parseInt(e.target.value, 10) / 100; });
$('printBtn').addEventListener('click', () => window.print());

// ---------- print sheet (incl. LGPL notice) ----------
(function buildPrint() {
  let html = '<h1>蛙式・背式・蝶式・自由式動作教學表</h1>' +
    '<p>每式 256 幀連續動作（全 Rigify 918 骨源檔、171 DEF 變形骨 SkinnedMesh），下表列 8 個關鍵相位及其週期位置。角度定義：肩角 0°＝手臂貼身指向腳、' +
    '180°＝伸直指向頭前方；肘／膝／髖角 180°＝完全伸直。手指：入水併攏指尖先、抓水微張、移臂放鬆微屈。</p>' +
    '<p>3D swimmer model and freestyle animation based on Swim3D by René (rene78), ' +
    'https://github.com/rene78/Swim3D , licensed under the GNU Lesser General Public ' +
    'License v2.1 (LGPL-2.1). Full license text: ' +
    'https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html<br>' +
    'Base mesh: &quot;Free Base Mesh&quot; by angelaxiotis (https://skfb.ly/YZ9Z), ' +
    'licensed under Creative Commons Attribution 4.0 (CC BY 4.0), ' +
    'https://creativecommons.org/licenses/by/4.0/<br>' +
    'Modifications (2026-12-31/2027-01-01): added breaststroke/backstroke/butterfly and reworked ' +
    'freestyle as 256-frame animations, full Rigify rig (918-bone source, 171 DEF deform joints), ' +
    'corrective/muscle morphs (41, fine-v2 forearm/trap/oblique/hamstring/armpit/knee), muscle/skin textures, jammer/cap SDF audit fix, goggle strap, fine-v2 wet-skin beading/muscle flush, shader water/foam/lane floats, ' +
    'teaching interface with captions and guides. Corresponding source ' +
    '(modified Swimmer.blend and frontend source) is provided with this file\'s ' +
    'distribution under LGPL-2.1. No warranty (LGPL-2.1 §§15–16).</p>';
  for (const key of STROKE_KEYS) {
    const s = DATA.strokes[key];
    html += `<h2>${s.label}（打腿 ${s.kick.beats} 拍／週期）</h2>` +
      '<table><tr><th>相位</th><th>週期%</th><th>階段</th><th>俯仰°</th><th>滾轉</th>' +
      '<th>髖高cm</th><th>頭部與呼吸</th><th>左肩/肘</th><th>右肩/肘</th><th>左髖/膝/踝</th>' +
      '<th>右髖/膝/踝</th><th>手腳位置</th><th>教學要點</th></tr>';
    s.frames.forEach((f, i) => {
      html += `<tr><td>${f.n}</td><td>${s.anchorPhasePct[i]}</td><td>${f.name}</td><td>${f.pitch}</td>` +
        `<td>${f.roll}</td><td>${f.hip}</td><td>${f.breath}</td><td>${f.armL}</td><td>${f.armR}</td>` +
        `<td>${f.legL}</td><td>${f.legR}</td><td>${f.pos}</td><td>${f.tip}</td></tr>`;
    });
    html += '</table><p><b>' + BREAKDOWN[key].title + '</b></p><ol>' + BREAKDOWN[key].items.map(e => `<li>${e}</li>`).join('') + '</ol><p><b>256 幀節奏</b>：' + s.velocityNotes.join(' ') + '</p>' +
      '<p><b>子事件</b>：' + s.events.map(e => `${e[0]}% ${e[1]}`).join(' → ') + '</p>' +
      '<p><b>常見錯誤</b></p><ol>' + s.errors.map(e => `<li>${e}</li>`).join('') + '</ol>' +
      '<p>' + GHOST_ERR[key].label + '（頁面開「錯誤對照」可見半透明橙影）</p>';
  }
  html += '<h2>整體教學提示</h2><ol>' + DATA.tips.map(e => `<li>${e}</li>`).join('') + '</ol>';
  $('print-area').innerHTML = html;
})();

// ---------- main loop ----------
let last = performance.now();
function loop(now) {
  requestAnimationFrame(loop);
  const dt = Math.min((now - last) / 1000, 0.1);
  last = now;
  sharedUniforms.uTime.value += dt;
  if (state.playing) state.t = (state.t + dt * FPS * state.speed) % NFRAMES;
  if (document.activeElement !== $('scrub')) $('scrub').value = Math.floor(state.t * 100);
  document.body.dataset.t = state.t.toFixed(2);
  applyTime();
  if (state.playing) emitParticles(false);
  updateParticles(state.playing ? dt : dt * 0.25);
  updateCaption(false);
  controls.update();
  renderer.render(scene, camera);
}

resize();
setView(state.view);
setPlaying(state.playing);
buildPool();
buildGuides();
buildParticles();
loadModel()
  .then(() => { showStroke(state.stroke); resize(); requestAnimationFrame(loop); })
  .catch((e) => {
    window.__errors.push(String(e && e.message || e));
    $('err').style.display = 'block';
    $('err').textContent = '載入模型失敗：' + window.__errors.join('\n');
  });
window.__state = state;
window.__opt = opt;
