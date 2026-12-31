import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const FADE = 0.28; // 動きをつなぐ秒数
const HOME = { azimuth: 30, elevation: 7, zoom: 1 };
const { clamp, degToRad } = THREE.MathUtils;

const canvas = document.querySelector('canvas');
// モデルは unlit なので、ライトもトーンマッピングも使わない
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setClearColor(0xdfb97f);
renderer.setPixelRatio(Math.min(2, devicePixelRatio));
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(22, 1, 0.05, 20);
const target = new THREE.Vector3(0, 0.205, 0);

const loader = new GLTFLoader().register(embeddedTextures);
const [mouse, shadow] = await Promise.all(['models/graduate-mouse.glb', 'models/shadow.glb'].map(load));
mouse.scene.traverse((node) => {
  if (!node.isMesh) return;
  node.frustumCulled = false; // 骨で動くと、元の大きさの判定では消えることがある
  if (node.material.map) node.material.map.anisotropy = renderer.capabilities.getMaxAnisotropy();
});
scene.add(mouse.scene, shadow.scene);

async function load(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return loader.parseAsync(await response.arrayBuffer(), '');
}

// 絵をファイルの中から直接取り出す。blob の URL を許さない Web ビューでも読める
function embeddedTextures(parser) {
  return {
    name: 'embedded-textures',
    async loadTexture(index) {
      const image = parser.json.images[parser.json.textures[index].source];
      const bytes = await parser.getDependency('bufferView', image.bufferView);
      const bitmap = await createImageBitmap(new Blob([bytes], { type: image.mimeType }), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
      const texture = new THREE.Texture(bitmap);
      texture.flipY = false;
      texture.needsUpdate = true;
      parser.associations.set(texture, { textures: index });
      return texture;
    },
  };
}

/* ---------- 動き ---------- */

const mixer = new THREE.AnimationMixer(mouse.scene);
let layers = []; // 最後が今の動き。前の動きは消えきるまで残す

window.play = (name, number, loops) => {
  // 毎回新しい複製を使うと、消えかけの同じ動きを巻きもどさずに済み、何度押しても飛ばない
  const action = mixer.clipAction(THREE.AnimationClip.findByName(mouse.animations, name).clone());
  if (!loops) {
    action.setLoop(THREE.LoopOnce);
    action.clampWhenFinished = true;
  }
  layers.push({ action, number, weight: layers.length ? 0 : 1 });
  action.play();
};

mixer.addEventListener('finished', ({ action }) => {
  const now = layers[layers.length - 1];
  if (action === now.action) window.HybridWebView.SendRawMessage(`finished:${now.number}`);
});

// 今の動きの重みを増やし、残りを前の動きで分けあう。合計がいつも1なので、続けて切りかえても飛ばない
function animate(seconds) {
  if (!layers.length) return;
  const now = layers[layers.length - 1];
  const weight = Math.min(1, now.weight + seconds / FADE);
  const keep = weight < 1 ? (1 - weight) / (1 - now.weight) : 0;
  for (const layer of layers) {
    layer.weight = layer === now ? weight : layer.weight * keep;
    layer.action.setEffectiveWeight(layer.weight);
  }
  layers = layers.filter((layer) => {
    if (layer === now || layer.weight > 0.001) return true;
    mixer.uncacheClip(layer.action.getClip());
    return false;
  });
  mixer.update(seconds);
}

/* ---------- 指の操作：なぞって回す、2本指で拡大、2回たたいて元に戻す ---------- */

const view = { ...HOME };
const fingers = new Map();
let travel = 0;
let lastTap = null;

const spread = () => {
  const [a, b] = fingers.values();
  return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
};

canvas.addEventListener('pointerdown', (e) => {
  canvas.setPointerCapture(e.pointerId);
  travel = fingers.size ? Infinity : 0; // 2本目が触れたら、たたいたことにしない
  fingers.set(e.pointerId, e);
});

canvas.addEventListener('pointermove', (e) => {
  const before = fingers.get(e.pointerId);
  if (!before) return;
  const gap = fingers.size > 1 ? spread() : 0;
  fingers.set(e.pointerId, e);
  if (fingers.size > 1) {
    if (gap > 0) view.zoom = clamp((view.zoom * spread()) / gap, 0.6, 2.5);
    return;
  }
  const x = e.clientX - before.clientX;
  const y = e.clientY - before.clientY;
  travel += Math.hypot(x, y);
  view.azimuth -= x * 0.5;
  view.elevation = clamp(view.elevation + y * 0.4, -5, 45);
});

canvas.addEventListener('pointerup', (e) => {
  fingers.delete(e.pointerId);
  if (fingers.size || travel > 8) return;
  const again = lastTap && e.timeStamp - lastTap.timeStamp < 350 && Math.hypot(e.clientX - lastTap.clientX, e.clientY - lastTap.clientY) < 40;
  if (again) Object.assign(view, HOME);
  lastTap = again ? null : e;
});

canvas.addEventListener('pointercancel', (e) => fingers.delete(e.pointerId));

/* ---------- 描く ---------- */

function draw() {
  // 幅の狭い画面では、横がはみ出さないように下がる
  const distance = (1.21 * Math.max(1, 0.6 / camera.aspect)) / view.zoom;
  camera.position.setFromSphericalCoords(distance, degToRad(90 - view.elevation), degToRad(view.azimuth)).add(target);
  camera.lookAt(target);
  renderer.render(scene, camera);
}

new ResizeObserver(() => {
  const { clientWidth: width, clientHeight: height } = canvas;
  if (!width || !height) return;
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  draw();
}).observe(canvas);

// 画面が見えない間は呼ばれないので、アプリが裏にあるときは何もしない
let last = performance.now();
renderer.setAnimationLoop((time) => {
  animate(clamp((time - last) / 1000, 0, 0.1));
  last = time;
  draw();
});

window.HybridWebView.SendRawMessage('ready');
