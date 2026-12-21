import * as THREE from 'three';
import { OrbitControls } from './vendor/three/OrbitControls.js';
import { GLTFLoader } from './vendor/three/GLTFLoader.js';
import { RoomEnvironment } from './vendor/three/RoomEnvironment.js';

const PAGE_SIZE = 60;
const FEATURED_IDS = [
  { id: 'MON_0201', label: 'Obsidian Wyvern' },
  { id: 'MON_0002', label: 'Rock Golem' },
  { id: 'MON_0123', label: 'Crystal Scorpion' },
  { id: 'MON_0301', label: 'Sea Serpent' },
  { id: 'ANI_0004', label: 'Starlight Unicorn' },
  { id: 'ANI_0007', label: 'Fluffy Sheep' },
  { id: 'ANI_0061', label: 'Corgi Pup' },
  { id: 'ANI_0068', label: 'Red Fox' },
  { id: 'HUM_0001', label: 'Caveman Hunter' },
  { id: 'HUM_0101', label: 'Iron Knight' },
  { id: 'HUM_0201', label: 'Combat Bot' },
  { id: 'HUM_0401', label: 'Cat-Ear Rogue' },
  { id: 'HUM_0501', label: 'Camera-Head Scout' },
];

const ENV_PRESETS = {
  studio:   { bg: 0x111722, fog: 0x111722, key: 0xfff5e4, keyI: 2.3, fill: 0x9fc4f5, fillI: 0.9, hemiSky: 0xdbeafe, hemiGnd: 0x1e293b, hemiI: 0.85 },
  daylight: { bg: 0x243b4a, fog: 0x2d4a5e, key: 0xfff1cc, keyI: 3.0, fill: 0x8cc8ff, fillI: 1.1, hemiSky: 0xc2e9fb, hemiGnd: 0x4d6b3c, hemiI: 1.05 },
  volcanic: { bg: 0x1c1211, fog: 0x241311, key: 0xff9a5a, keyI: 2.8, fill: 0x6b7280, fillI: 0.6, hemiSky: 0x7c2d12, hemiGnd: 0x1c1917, hemiI: 0.75 },
  deepsea:  { bg: 0x071a26, fog: 0x071a26, key: 0x5eead4, keyI: 2.2, fill: 0x38bdf8, fillI: 1.1, hemiSky: 0x0e7490, hemiGnd: 0x04121b, hemiI: 0.9 },
  dusk:     { bg: 0x1e1d2b, fog: 0x242033, key: 0xfdba74, keyI: 2.5, fill: 0x7dd3fc, fillI: 0.85, hemiSky: 0x94a3b8, hemiGnd: 0x1e1b26, hemiI: 0.75 },
};

const state = {
  catalog: [],
  summary: null,
  filtered: [],
  page: 1,
  superCat: 'ALL',
  subCat: '',
  biome: '',
  size: '',
  move: '',
  search: '',
  selected: null,
  snippetLang: 'unity',
  animPlaying: true,
  autoRotate: true,
  showGrid: true,
  wireframe: false,
  showScaleRef: false,
};

// ---------------- Three.js Viewport ----------------
const canvas = document.getElementById('gl-canvas');
const wrap = document.getElementById('canvas-wrap');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;

const scene = new THREE.Scene();
scene.background = new THREE.Color(ENV_PRESETS.studio.bg);

const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const camera = new THREE.PerspectiveCamera(40, 16 / 9, 0.05, 200);
camera.position.set(3.4, 2.2, 4.4);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.autoRotate = state.autoRotate;
controls.autoRotateSpeed = 1.35;
controls.target.set(0, 0.9, 0);

const hemiLight = new THREE.HemisphereLight(0xdbeafe, 0x1e293b, 0.85);
scene.add(hemiLight);

const keyLight = new THREE.DirectionalLight(0xfff5e4, 2.3);
keyLight.position.set(5.5, 8.5, 6.0);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
keyLight.shadow.camera.near = 0.5;
keyLight.shadow.camera.far = 30;
const sd = 5;
keyLight.shadow.camera.left = -sd;
keyLight.shadow.camera.right = sd;
keyLight.shadow.camera.top = sd;
keyLight.shadow.camera.bottom = -sd;
keyLight.shadow.bias = -0.0005;
scene.add(keyLight);

const fillLight = new THREE.DirectionalLight(0x9fc4f5, 0.9);
fillLight.position.set(-5.0, 3.5, -4.5);
scene.add(fillLight);

// Ground shadow receiver + subtle grid
const groundGeo = new THREE.CircleGeometry(18, 48);
const groundMat = new THREE.ShadowMaterial({ opacity: 0.34 });
const ground = new THREE.Mesh(groundGeo, groundMat);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const grid = new THREE.GridHelper(16, 16, 0x334155, 0x1e293b);
grid.position.y = 0.001;
scene.add(grid);

// Optional 1.8m human scale reference pillar
const refGroup = new THREE.Group();
const refMat = new THREE.MeshStandardMaterial({ color: 0x14b8a6, transparent: true, opacity: 0.32, roughness: 0.4 });
const refBody = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 1.48, 12), refMat);
refBody.position.y = 0.74;
const refHead = new THREE.Mesh(new THREE.SphereGeometry(0.14, 12, 10), refMat);
refHead.position.y = 1.66;
refGroup.add(refBody, refHead);
refGroup.position.set(-1.35, 0, -0.35);
refGroup.visible = false;
scene.add(refGroup);

const loader = new GLTFLoader();
let currentModel = null;
let mixer = null;
let currentAction = null;
const clock = new THREE.Clock();

function resizeViewport() {
  const rect = wrap.getBoundingClientRect();
  const w = Math.max(1, rect.width);
  const h = Math.max(1, rect.height);
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
new ResizeObserver(resizeViewport).observe(wrap);

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  if (mixer && state.animPlaying) mixer.update(dt);
  controls.update();
  renderer.render(scene, camera);
}
animate();

function applyEnv(key) {
  const p = ENV_PRESETS[key] || ENV_PRESETS.studio;
  scene.background.setHex(p.bg);
  keyLight.color.setHex(p.key);
  keyLight.intensity = p.keyI;
  fillLight.color.setHex(p.fill);
  fillLight.intensity = p.fillI;
  hemiLight.color.setHex(p.hemiSky);
  hemiLight.groundColor.setHex(p.hemiGnd);
  hemiLight.intensity = p.hemiI;
}

function fitCameraToObject(obj) {
  const box = new THREE.Box3().setFromObject(obj);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  box.getCenter(center);

  const maxDim = Math.max(size.x, size.y, size.z, 0.5);
  const fov = camera.fov * (Math.PI / 180);
  const dist = (maxDim / (2 * Math.tan(fov / 2))) * 1.55;

  controls.target.set(center.x, center.y, center.z);
  camera.position.set(center.x + dist * 0.72, center.y + dist * 0.42, center.z + dist * 0.92);
  controls.update();

  // Place 1.8m scale reference politely beside object
  refGroup.position.set(-(size.x * 0.65 + 0.55), 0, -0.2);
}

function formatTree(obj, depth = 0) {
  const indent = '  '.repeat(depth);
  const prefix = depth === 0 ? '' : '└ ';
  let out = `${indent}${prefix}${obj.name || obj.type}\n`;
  if (obj.children) {
    for (const ch of obj.children) {
      if (ch.type === 'Mesh' && ch.name.endsWith('_Mesh')) continue;
      out += formatTree(ch, depth + 1);
    }
  }
  return out;
}

function setWireframe(on) {
  if (!currentModel) return;
  currentModel.traverse((o) => {
    if (o.isMesh && o.material) {
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach((m) => { m.wireframe = on; });
    }
  });
}

function loadModel(entry) {
  const overlay = document.getElementById('loading-overlay');
  overlay.classList.remove('hidden');

  if (currentModel) {
    scene.remove(currentModel);
    currentModel.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
    });
    currentModel = null;
    mixer = null;
    currentAction = null;
  }

  loader.load(
    `./${entry.model_path}`,
    (gltf) => {
      const root = gltf.scene;
      root.traverse((o) => {
        if (o.isMesh) {
          o.castShadow = true;
          o.receiveShadow = true;
          if (o.material) {
            const mats = Array.isArray(o.material) ? o.material : [o.material];
            mats.forEach((m) => { m.wireframe = state.wireframe; });
          }
        }
      });
      scene.add(root);
      currentModel = root;

      if (gltf.animations && gltf.animations.length > 0) {
        mixer = new THREE.AnimationMixer(root);
        currentAction = mixer.clipAction(gltf.animations[0]);
        currentAction.play();
      }

      fitCameraToObject(root);
      document.getElementById('ins-nodes').textContent = formatTree(root).trim();
      overlay.classList.add('hidden');
    },
    undefined,
    (err) => {
      console.error('GLB load failed:', entry.model_path, err);
      document.getElementById('ins-nodes').textContent = `Failed to load ${entry.model_path}`;
      overlay.classList.add('hidden');
    }
  );
}

// ---------------- UI Rendering ----------------
function renderSnippet(entry) {
  const p = entry.model_path;
  const h = entry.height_m;
  const snippets = {
    unity: `// Unity (with glTFast package)\nusing GLTFast;\nvar gltf = new GltfImport();\nbool ok = await gltf.Load("${p}");\nif (ok) await gltf.InstantiateMainSceneAsync(transform);\n// Foot origin is already aligned to Y = 0 (${h}m tall)`,
    godot: `# Godot 4 (native .glb import)\nvar scene: PackedScene = load("res://${p}")\nvar instance = scene.instantiate()\nadd_child(instance)\nif instance.has_node("AnimationPlayer"):\n    instance.get_node("AnimationPlayer").play("Idle")`,
    unreal: `// Unreal Engine 5\n// Drag & drop ${p} into Content Browser\n// Enable: Import Uniform Scale = 1.0, Import Animations = true\n// Origin sits cleanly at feet (Z=0 in UE after glTF Y-up conversion)`,
    blender: `# Blender 4.x Python (bpy)\nimport bpy\nbpy.ops.import_scene.gltf(filepath="${p}")\n# Scale: ${h}m tall | Rig: ${entry.rig_type}`,
    three: `// Three.js ES Module\nimport { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';\nnew GLTFLoader().load('./${p}', (gltf) => {\n  scene.add(gltf.scene);\n  const mixer = new THREE.AnimationMixer(gltf.scene);\n  mixer.clipAction(gltf.animations[0]).play();\n});`,
  };
  document.getElementById('snippet-code').textContent = snippets[state.snippetLang] || snippets.unity;
}

function selectCharacter(entry) {
  if (!entry) return;
  state.selected = entry;

  // Update active highlight
  document.querySelectorAll('.char-item').forEach((el) => {
    el.classList.toggle('active', el.dataset.id === entry.id);
  });

  // Top HUD
  document.getElementById('hud-id').textContent = entry.id;
  document.getElementById('hud-cat').textContent = entry.category;
  document.getElementById('hud-size').textContent = entry.size_class;
  document.getElementById('hud-name').textContent = entry.name;
  const dlBtn = document.getElementById('btn-dl-glb');
  dlBtn.href = `./${entry.model_path}`;
  dlBtn.download = entry.model_path.split('/').pop();

  // Metrics overlay
  const [w, h, d] = entry.dimensions_m || [0, entry.height_m || 0, 0];
  document.getElementById('stat-tris').textContent = entry.triangles.toLocaleString();
  document.getElementById('stat-verts').textContent = entry.vertices.toLocaleString();
  document.getElementById('stat-dims').textContent = `${w.toFixed(2)} × ${h.toFixed(2)} × ${d.toFixed(2)} m`;
  document.getElementById('stat-nodes').textContent = entry.nodes;
  document.getElementById('stat-kb').textContent = `${(entry.file_size_bytes / 1024).toFixed(1)} KB`;

  // Inspector
  document.getElementById('ins-desc').textContent = entry.description;
  const specs = [
    ['Archetype', entry.archetype],
    ['Sub-Category', entry.sub_category],
    ['Movement', entry.movement_type],
    ['Role', entry.combat_role],
    ['Temperament', entry.temperament],
    ['Rig Type', entry.rig_type],
    ['Body Plan', entry.body_plan],
    ['Animation', entry.has_idle_animation ? 'Idle (Embedded)' : 'Static'],
  ];
  document.getElementById('ins-specs').innerHTML = specs
    .map(([k, v]) => `<div class="spec-item"><dt>${k}</dt><dd>${v}</dd></div>`)
    .join('');

  const c = entry.colors;
  const swatchEl = document.getElementById('ins-swatches');
  swatchEl.innerHTML = Object.entries(c)
    .map(
      ([label, hex]) =>
        `<button class="swatch-card" data-hex="${hex}" title="Copy ${label}: ${hex}">
          <div class="swatch-color" style="background:${hex}"></div>
          <div class="swatch-hex">${hex}</div>
        </button>`
    )
    .join('');
  swatchEl.querySelectorAll('.swatch-card').forEach((btn) => {
    btn.addEventListener('click', () => {
      navigator.clipboard?.writeText(btn.dataset.hex);
      const lbl = btn.querySelector('.swatch-hex');
      const prev = lbl.textContent;
      lbl.textContent = 'COPIED';
      setTimeout(() => { lbl.textContent = prev; }, 900);
    });
  });

  const biomesEl = document.getElementById('ins-biomes');
  biomesEl.innerHTML = entry.biomes
    .map((b) => `<button class="tag biome" data-biome="${b}">${b}</button>`)
    .join('');
  biomesEl.querySelectorAll('.biome').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.biome = btn.dataset.biome;
      document.getElementById('filter-biome').value = state.biome;
      applyFilters(true);
    });
  });
  document.getElementById('ins-spawn').textContent = `Zone: ${entry.world_spawn_zone}`;

  document.getElementById('ins-tags').innerHTML = entry.tags
    .map((t) => `<span class="tag">${t}</span>`)
    .join('');
  document.getElementById('ins-node-count').textContent = `${entry.nodes} nodes`;

  renderSnippet(entry);
  loadModel(entry);
}

function renderList() {
  const listEl = document.getElementById('char-list');
  const total = state.filtered.length;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  state.page = Math.min(state.page, totalPages);

  const start = (state.page - 1) * PAGE_SIZE;
  const slice = state.filtered.slice(start, start + PAGE_SIZE);

  listEl.innerHTML = slice
    .map((e) => {
      const c = e.colors;
      const em = c.emissive !== '#000000' ? c.emissive : c.detail;
      const act = state.selected && state.selected.id === e.id ? 'active' : '';
      return `<button class="char-item ${act}" data-id="${e.id}" role="option">
        <div class="mini-swatch">
          <div style="background:${c.primary}"></div>
          <div style="background:${c.secondary}"></div>
          <div style="background:${c.accent}"></div>
          <div style="background:${em}"></div>
        </div>
        <div class="char-info">
          <div class="char-name">${e.name}</div>
          <div class="char-sub">${e.id} &bull; ${e.sub_category} &bull; ${e.height_m.toFixed(1)}m</div>
        </div>
        <div class="char-stats">${e.triangles}t</div>
      </button>`;
    })
    .join('');

  listEl.querySelectorAll('.char-item').forEach((btn) => {
    btn.addEventListener('click', () => {
      const found = state.catalog.find((x) => x.id === btn.dataset.id);
      selectCharacter(found);
    });
  });

  document.getElementById('filtered-count').textContent = `Showing ${total} character${total === 1 ? '' : 's'}`;
  document.getElementById('page-label').textContent = `${state.page} / ${totalPages}`;
  document.getElementById('btn-prev-page').disabled = state.page <= 1;
  document.getElementById('btn-next-page').disabled = state.page >= totalPages;
}

function applyFilters(selectFirst = false) {
  const q = state.search.trim().toLowerCase();
  state.filtered = state.catalog.filter((e) => {
    if (state.superCat !== 'ALL' && e.super_category !== state.superCat) return false;
    if (state.subCat && e.sub_category !== state.subCat) return false;
    if (state.biome && !e.biomes.includes(state.biome)) return false;
    if (state.size && e.size_class !== state.size) return false;
    if (state.move && e.movement_type !== state.move) return false;
    if (q) {
      const hay = `${e.id} ${e.name} ${e.category} ${e.sub_category} ${e.archetype} ${e.combat_role} ${e.biomes.join(' ')} ${e.tags.join(' ')}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  state.page = 1;
  renderList();
  if (selectFirst && state.filtered.length > 0) {
    selectCharacter(state.filtered[0]);
  }
}

function populateDropdowns() {
  const subs = [...new Set(state.catalog.map((e) => e.sub_category))].sort();
  const biomes = [...new Set(state.catalog.flatMap((e) => e.biomes))].sort();
  const moves = [...new Set(state.catalog.map((e) => e.movement_type))].sort();

  const fill = (id, items, defaultText) => {
    const el = document.getElementById(id);
    el.innerHTML = `<option value="">${defaultText}</option>` + items.map((v) => `<option value="${v}">${v}</option>`).join('');
  };
  fill('filter-sub', subs, 'All Sub-Categories');
  fill('filter-biome', biomes, 'All Biomes');
  fill('filter-move', moves, 'All Movement');
}

function buildWorldAndPipeline() {
  const s = state.summary;
  if (!s) return;

  document.getElementById('pack-meta').textContent =
    `${s.total_characters.toLocaleString()} glTF 2.0 (.glb) characters • ${s.total_glb_size_mb} MB • 50×50 km World + 25 km Sea`;
  document.getElementById('cnt-all').textContent = s.total_characters;
  document.getElementById('cnt-mon').textContent = s.counts_by_super_category.Monster || 0;
  document.getElementById('cnt-ani').textContent = s.counts_by_super_category.Animal || 0;
  document.getElementById('cnt-hum').textContent = s.counts_by_super_category.Humanoid || 0;

  // Biome cards
  const bWrap = document.getElementById('biome-cards');
  bWrap.innerHTML = Object.entries(s.counts_by_biome)
    .map(
      ([name, cnt]) =>
        `<button class="biome-card" data-biome="${name}">
          <div><strong>${name}</strong><small>Click to inspect assets</small></div>
          <span class="biome-cnt">${cnt}</span>
        </button>`
    )
    .join('');

  const jumpToBiome = (biomeName) => {
    state.superCat = 'ALL';
    state.subCat = '';
    state.size = '';
    state.move = '';
    state.search = '';
    state.biome = biomeName;
    document.getElementById('search-input').value = '';
    document.getElementById('filter-sub').value = '';
    document.getElementById('filter-size').value = '';
    document.getElementById('filter-move').value = '';
    document.getElementById('filter-biome').value = biomeName;
    document.querySelectorAll('#cat-pills .pill').forEach((p) => p.classList.toggle('active', p.dataset.super === 'ALL'));
    switchView('studio');
    applyFilters(true);
  };

  bWrap.querySelectorAll('.biome-card').forEach((b) => b.addEventListener('click', () => jumpToBiome(b.dataset.biome)));
  document.querySelectorAll('#world-svg .biome-shape').forEach((sh) => sh.addEventListener('click', () => jumpToBiome(sh.dataset.biome)));

  // Pipeline KPIs
  document.getElementById('pipeline-kpis').innerHTML = [
    [s.total_characters.toLocaleString(), 'Total 3D Models'],
    [s.total_triangles.toLocaleString(), 'Total Triangles'],
    [`${s.total_glb_size_mb} MB`, 'Total GLB Size'],
    [`${Object.keys(s.counts_by_biome).length}`, 'Biome Zones'],
  ].map(([val, lbl]) => `<div class="kpi"><strong>${val}</strong><span>${lbl}</span></div>`).join('');

  // Breakdown bars
  const maxCnt = Math.max(...Object.values(s.counts_by_sub_category));
  document.getElementById('breakdown-bars').innerHTML = Object.entries(s.counts_by_sub_category)
    .map(
      ([k, v]) =>
        `<div class="bar-item">
          <div class="bar-top"><span>${k}</span><strong class="mono">${v}</strong></div>
          <div class="bar-track"><div class="bar-fill" style="width:${(v / maxCnt) * 100}%"></div></div>
        </div>`
    )
    .join('');
}

function switchView(name) {
  document.querySelectorAll('.nav-tab').forEach((t) => {
    const active = t.dataset.view === name;
    t.classList.toggle('active', active);
    t.setAttribute('aria-selected', String(active));
  });
  document.querySelectorAll('.view').forEach((v) => v.classList.toggle('active', v.id === `view-${name}`));
  if (name === 'studio') resizeViewport();
}

function bindEvents() {
  document.querySelectorAll('.nav-tab').forEach((btn) => btn.addEventListener('click', () => switchView(btn.dataset.view)));

  document.getElementById('search-input').addEventListener('input', (e) => {
    state.search = e.target.value;
    applyFilters(false);
  });

  document.querySelectorAll('#cat-pills .pill').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.superCat = btn.dataset.super;
      document.querySelectorAll('#cat-pills .pill').forEach((p) => p.classList.toggle('active', p === btn));
      applyFilters(false);
    });
  });

  document.getElementById('filter-sub').addEventListener('change', (e) => { state.subCat = e.target.value; applyFilters(false); });
  document.getElementById('filter-biome').addEventListener('change', (e) => { state.biome = e.target.value; applyFilters(false); });
  document.getElementById('filter-size').addEventListener('change', (e) => { state.size = e.target.value; applyFilters(false); });
  document.getElementById('filter-move').addEventListener('change', (e) => { state.move = e.target.value; applyFilters(false); });

  document.getElementById('btn-reset-filters').addEventListener('click', () => {
    state.superCat = 'ALL'; state.subCat = ''; state.biome = ''; state.size = ''; state.move = ''; state.search = '';
    document.getElementById('search-input').value = '';
    document.getElementById('filter-sub').value = '';
    document.getElementById('filter-biome').value = '';
    document.getElementById('filter-size').value = '';
    document.getElementById('filter-move').value = '';
    document.querySelectorAll('#cat-pills .pill').forEach((p) => p.classList.toggle('active', p.dataset.super === 'ALL'));
    applyFilters(false);
  });

  document.getElementById('btn-prev-page').addEventListener('click', () => { state.page--; renderList(); });
  document.getElementById('btn-next-page').addEventListener('click', () => { state.page++; renderList(); });

  // Viewport controls
  document.getElementById('btn-anim').addEventListener('click', (e) => {
    state.animPlaying = !state.animPlaying;
    e.currentTarget.classList.toggle('active', state.animPlaying);
  });
  document.getElementById('btn-rotate').addEventListener('click', (e) => {
    state.autoRotate = !state.autoRotate;
    controls.autoRotate = state.autoRotate;
    e.currentTarget.classList.toggle('active', state.autoRotate);
  });
  document.getElementById('btn-grid').addEventListener('click', (e) => {
    state.showGrid = !state.showGrid;
    grid.visible = state.showGrid;
    e.currentTarget.classList.toggle('active', state.showGrid);
  });
  document.getElementById('btn-wire').addEventListener('click', (e) => {
    state.wireframe = !state.wireframe;
    setWireframe(state.wireframe);
    e.currentTarget.classList.toggle('active', state.wireframe);
  });
  document.getElementById('btn-scale-ref').addEventListener('click', (e) => {
    state.showScaleRef = !state.showScaleRef;
    refGroup.visible = state.showScaleRef;
    e.currentTarget.classList.toggle('active', state.showScaleRef);
  });
  document.getElementById('btn-cam-reset').addEventListener('click', () => {
    if (currentModel) fitCameraToObject(currentModel);
  });
  document.getElementById('lighting-select').addEventListener('change', (e) => applyEnv(e.target.value));

  document.querySelectorAll('.snip-tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      state.snippetLang = tab.dataset.lang;
      document.querySelectorAll('.snip-tab').forEach((t) => t.classList.toggle('active', t === tab));
      if (state.selected) renderSnippet(state.selected);
    });
  });

  // Featured lineup
  const chipsEl = document.getElementById('featured-chips');
  chipsEl.innerHTML = FEATURED_IDS.map((f) => `<button class="chip" data-id="${f.id}">${f.label}</button>`).join('');
  chipsEl.querySelectorAll('.chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      const found = state.catalog.find((x) => x.id === chip.dataset.id);
      if (found) selectCharacter(found);
    });
  });

  // Arrow key navigation inside studio
  window.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    if (!state.selected || !state.filtered.length) return;
    e.preventDefault();
    const idx = state.filtered.findIndex((x) => x.id === state.selected.id);
    const next = Math.max(0, Math.min(state.filtered.length - 1, idx + (e.key === 'ArrowDown' ? 1 : -1)));
    selectCharacter(state.filtered[next]);
  });
}

async function init() {
  bindEvents();
  const [catRes, sumRes] = await Promise.all([
    fetch('./catalog/characters.json'),
    fetch('./catalog/summary.json'),
  ]);
  state.catalog = await catRes.json();
  state.summary = await sumRes.json();
  state.filtered = [...state.catalog];

  populateDropdowns();
  buildWorldAndPipeline();
  renderList();
  resizeViewport();

  // Start on the iconic Obsidian Wyvern or first character
  const initial = state.catalog.find((c) => c.id === 'MON_0201') || state.catalog[0];
  selectCharacter(initial);
}

init();
