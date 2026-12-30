import * as THREE from "three";
import { OrbitControls } from "../assets/vendor/three/OrbitControls.js";
import { GLTFLoader } from "../assets/vendor/three/GLTFLoader.js";
import { aviationAudio, getAircraftFcomProfile } from "./audio_engine.js";
import { METAR_PRESETS, MetarWeatherStage } from "./metar_weather.js";

// ---------------------------------------------------------------------------
// Application State (v8.0 Open-Source Acoustics, FCOM Timings, 3D High-Lift & METAR Studio)
// ---------------------------------------------------------------------------
const state = {
  catalog: null,
  airframeMap: new Map(),
  airlineMap: new Map(),
  variantMap: new Map(),

  viewMode: "studio",   // "studio" | "tiled" | "special"
  pivotMode: "airline", // "airline" | "airframe"
  railRegion: "ALL",
  selectedAirline: "MU",
  selectedAirframe: "C919",
  currentVariant: null,

  atmosphere: "golden", // "golden" | "day" | "night" | "clay" | "metar"
  metarOpen: false,
  metarPresetId: "golden_sct",
  wireframe: false,
  cockpitOpen: true,
  timeScale: 1,         // 1 = 1:1 authentic FCOM seconds; 4 = 4x quick preview
  thrustMode: "cruise", // "idle" | "cruise"
  flashPhaseOverride: null, // Optional deterministic phase in seconds via ?flashPhase=
  reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,

  // Independent Cockpit Overhead & Pedestal Systems
  lights: {
    strobe: true,
    beacon: true,
    wing: false,
    navLogo: true,
    landing: true,
    nose: false,
    cabin: true,
  },
  gear: {
    targetDown: false,
    pos: 0.0, // 0.0 = UP & locked, (0..1) = hydraulic transit UNLK, 1.0 = DOWN & 3 GREEN
    frozenOverride: false,
  },
  engines: {
    leftMaster: true,
    rightMaster: true,
    n1Left: 86.4,
    n1Right: 86.4,
  },
  engSim: {
    left:  { n1: 86.4, n2: 91.2, egt: 540, elapsed: 999, phase: "RUN", combusting: true },
    right: { n1: 86.4, n2: 91.2, egt: 540, elapsed: 999, phase: "RUN", combusting: true },
  },
  apu: {
    master: false,
    rpm: 0.0, // 0..100%
  },
  apuSim: {
    elapsed: 0,
    phase: "OFF",
  },
  highLift: {
    detentIdx: 0,
    detentNorm: 0.0,
    targetSlatDeg: 0.0,
    targetFlapDeg: 0.0,
    targetFowler: 0.0,
    slatDeg: 0.0,
    flapDeg: 0.0,
    fowlerFrac: 0.0,
    maxSlatDeg: 27.0,
    maxFlapDeg: 34.0,
    spoilerMode: "ret", // "ret" | "half" | "flt" | "gnd"
    targetSpFlt: 0.0,
    targetSpGnd: 0.0,
    spFltDeg: 0.0,
    spGndDeg: 0.0,
  },
};

const CRUISE_N1 = 86.4;

const imageCache = new Map();
const pbrTexCache = new Map();
const glbCache = new Map();
const liveryTexCache = new Map();
const titleDecalTexCache = new Map();
let sharedGearMaterialsPromise = null;

// ---------------------------------------------------------------------------
// Utilities: Gliding Segmented Pill, Modern Theme Toggle & Bidirectional Toast
// ---------------------------------------------------------------------------
function syncSegmentedPill(navEl, pillEl) {
  const activeBtn = navEl?.querySelector(".seg-btn.is-active");
  if (!activeBtn || !pillEl) return;
  const navRect = navEl.getBoundingClientRect();
  const btnRect = activeBtn.getBoundingClientRect();
  if (btnRect.width === 0) return;
  const offsetX = btnRect.left - navRect.left - 3;
  navEl.style.setProperty("--pill-w", `${btnRect.width}px`);
  navEl.style.setProperty("--pill-x", `${offsetX}px`);
}

function initColorSchemeToggle() {
  const meta = document.querySelector('meta[name="color-scheme"]');
  const btn = document.getElementById("themeToggleBtn");
  const mq = window.matchMedia("(prefers-color-scheme: dark)");

  btn.addEventListener("click", () => {
    const stored = localStorage.getItem("color-scheme");
    const sysDark = mq.matches;
    const currentDark = stored ? stored === "dark" : sysDark;
    const target = currentDark ? "light" : "dark";
    const sysScheme = sysDark ? "dark" : "light";

    if (target === sysScheme) {
      localStorage.removeItem("color-scheme");
      meta.content = "light dark";
    } else {
      localStorage.setItem("color-scheme", target);
      meta.content = target;
    }
  });
}

function syncRangeSliderCSS(inputEl) {
  if (!inputEl) return;
  inputEl.style.setProperty("--attr-min", inputEl.min || "0");
  inputEl.style.setProperty("--attr-max", inputEl.max || "100");
  inputEl.style.setProperty("--control-value", inputEl.value);
}

function showToast(message) {
  const host = document.getElementById("toastHost");
  const item = document.createElement("div");
  item.className = "toast-item";
  item.dataset.state = "enter";
  item.textContent = message;
  host.appendChild(item);

  setTimeout(() => {
    item.dataset.state = "exit";
    setTimeout(() => item.remove(), state.reducedMotion ? 0 : 160);
  }, 2400);
}

function loadImage(url) {
  if (imageCache.has(url)) return imageCache.get(url);
  const p = new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = url;
  });
  imageCache.set(url, p);
  return p;
}

// ---------------------------------------------------------------------------
// Three.js WebGL2 PBR 3D Hangar Engine
// ---------------------------------------------------------------------------
let renderer, scene, camera, controls, pmremGenerator;
let aircraftGroup, currentModelRoot, wireframeGroup;
let metarStage = null;
let activeFuselageMat = null;
let activeWindowGlassMat = null;
let activeWindowShadeMat = null;
let leftRotors = [];
let rightRotors = [];
let gearNodes = {
  nose: null,
  port: null,
  starboard: null,
  portBogie: null,
  starboardBogie: null,
  noseDoorL: null,
  noseDoorR: null,
  portDoor: null,
  starboardDoor: null,
  wheelWells: null,
};
let highLiftNodes = {
  flaps: [],
  slats: [],
  spoilers: [],
  coves: null,
  spoilerBays: null,
};
const _hlQuat = new THREE.Quaternion();
let sunLight, rimLight, bounceLight, ambientLight;
let cameraAnim = null;
const clock = new THREE.Clock();
const gltfLoader = new GLTFLoader();
const texLoader = new THREE.TextureLoader();

const ATMOSPHERES = {
  golden: {
    zenith: "#0E2224", mid: "#2C4B4A", horizon: "#E5A96C", ground: "#35443F",
    sunColor: 0xFFE2B8, sunInt: 2.85, rimColor: 0xFFA566, rimInt: 1.55,
    ambColor: 0x7A948E, ambInt: 1.05, emissiveInt: 0.42, cloudOpacity: 0.85, cloudTint: 0xFCE3CC,
  },
  day: {
    zenith: "#10323E", mid: "#2C646E", horizon: "#B5D8D6", ground: "#5C7D7A",
    sunColor: 0xFFFDF8, sunInt: 2.95, rimColor: 0xB8E6F2, rimInt: 1.35,
    ambColor: 0x9BBBC0, ambInt: 1.22, emissiveInt: 0.14, cloudOpacity: 0.90, cloudTint: 0xF8FCFC,
  },
  night: {
    zenith: "#050B0C", mid: "#0B1B1C", horizon: "#173432", ground: "#091413",
    sunColor: 0x9CC4D8, sunInt: 1.05, rimColor: 0x6BA8BE, rimInt: 1.10,
    ambColor: 0x2B4444, ambInt: 0.72, emissiveInt: 1.38, cloudOpacity: 0.42, cloudTint: 0x355054,
  },
  clay: {
    zenith: "#1B2623", mid: "#273632", horizon: "#3B4F49", ground: "#1A2421",
    sunColor: 0xFFFFFF, sunInt: 2.70, rimColor: 0xCBE5D8, rimInt: 1.45,
    ambColor: 0x9EB2AA, ambInt: 1.15, emissiveInt: 0.0, cloudOpacity: 0.0, cloudTint: 0xFFFFFF,
  },
};

const envCache = new Map();

function makeSkyEquirectTexture(mode) {
  const cfg = ATMOSPHERES[mode];
  const W = mode === "night" ? 2048 : 1024;
  const H = mode === "night" ? 1024 : 512;
  const c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const ctx = c.getContext("2d");
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0.0, cfg.zenith);
  g.addColorStop(0.46, cfg.mid);
  g.addColorStop(0.55, cfg.horizon);
  g.addColorStop(0.68, cfg.ground);
  g.addColorStop(1.0, cfg.zenith);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  if (mode === "golden") {
    const sg = ctx.createRadialGradient(740, 278, 8, 740, 278, 190);
    sg.addColorStop(0, "rgba(255, 246, 218, 0.92)");
    sg.addColorStop(0.4, "rgba(246, 184, 110, 0.35)");
    sg.addColorStop(1, "rgba(246, 184, 110, 0)");
    ctx.fillStyle = sg;
    ctx.fillRect(0, 0, W, H);
  } else if (mode === "night") {
    ctx.fillStyle = "rgba(255,255,255,0.62)";
    for (let i = 0; i < 160; i++) {
      const sx = (i * 347 + 59) % (W - 20);
      const sy = (i * 193 + 27) % Math.floor(H * 0.46);
      const r = i % 7 === 0 ? 1.05 : 0.65;
      ctx.beginPath();
      ctx.arc(sx, sy, r, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  const tex = new THREE.CanvasTexture(c);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeCloudPuffTexture() {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 256;
  const ctx = c.getContext("2d");
  const puffs = [
    [256, 150, 145, 0.58], [160, 160, 112, 0.48], [356, 158, 118, 0.50],
    [220, 115, 92, 0.72], [300, 118, 88, 0.70], [100, 175, 78, 0.36], [416, 174, 80, 0.36],
  ];
  puffs.forEach(([x, y, r, a]) => {
    const g = ctx.createRadialGradient(x, y - r * 0.12, 4, x, y, r);
    g.addColorStop(0, `rgba(255,255,255,${a})`);
    g.addColorStop(0.55, `rgba(236,243,242,${a * 0.48})`);
    g.addColorStop(1, "rgba(225,235,234,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 512, 256);
  });
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function initThreeStage() {
  const canvas = document.getElementById("threeCanvas");
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance", preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;

  scene = new THREE.Scene();
  pmremGenerator = new THREE.PMREMGenerator(renderer);
  pmremGenerator.compileEquirectangularShader();

  camera = new THREE.PerspectiveCamera(31, 16 / 10, 0.15, 220);
  camera.position.set(6.75, 1.48, 4.65);

  controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.07;
  controls.minDistance = 1.45;
  controls.maxDistance = 14.5;
  controls.maxPolarAngle = Math.PI * 0.74;
  controls.target.set(0, 0.06, -0.04);

  // Three-point physically balanced aerial lighting
  sunLight = new THREE.DirectionalLight(0xFFE2B8, 2.85);
  sunLight.position.set(6.4, 5.4, 5.0);
  scene.add(sunLight);

  rimLight = new THREE.DirectionalLight(0xFFA566, 1.55);
  rimLight.position.set(-5.8, 3.0, -5.2);
  scene.add(rimLight);

  bounceLight = new THREE.DirectionalLight(0xDCEBE6, 0.85);
  bounceLight.position.set(0.8, -5.0, 1.2);
  scene.add(bounceLight);

  ambientLight = new THREE.AmbientLight(0x7A948E, 1.05);
  scene.add(ambientLight);

  aircraftGroup = new THREE.Group();
  // Subtle realistic cruise pitch (+2.2 deg nose-up) & gentle bank
  aircraftGroup.rotation.set(-0.036, 0, -0.028);
  scene.add(aircraftGroup);

  wireframeGroup = new THREE.Group();
  wireframeGroup.visible = false;
  aircraftGroup.add(wireframeGroup);

  // ICAO METAR 3-Strata Volumetric Cloud Decks, GPU Rain/Snow, Fog & Lightning Engine
  metarStage = new MetarWeatherStage(
    scene,
    pmremGenerator,
    { sunLight, rimLight, bounceLight, ambientLight },
    (boomInt) => aviationAudio.playThunderBoom(boomInt)
  );

  applyAtmosphere("golden");
  resizeRenderer();
  window.addEventListener("resize", resizeRenderer);

  renderer.setAnimationLoop(renderFrame);
}

function resizeRenderer() {
  const card = document.querySelector(".viewport-card");
  if (!card || !renderer) return;
  const w = card.clientWidth;
  const h = card.clientHeight;
  if (w === 0 || h === 0) return;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

function syncMetarConsoleDOM(parsed) {
  if (!parsed || !metarStage) return;
  const catBadge = document.getElementById("metarCatBadge");
  if (catBadge) {
    catBadge.textContent = parsed.flightCategory;
    catBadge.dataset.cat = parsed.flightCategory;
  }
  const sumEl = document.getElementById("metarSummaryText");
  if (sumEl) sumEl.textContent = parsed.summaryZh;

  const rawIn = document.getElementById("metarRawInput");
  if (rawIn && document.activeElement !== rawIn) rawIn.value = parsed.raw;

  const windStr = parsed.gustKt > 0
    ? `${parsed.isVariableWind ? "VRB" : String(parsed.windDirDeg).padStart(3, "0") + "°"} / ${parsed.windKt}G${parsed.gustKt}KT`
    : `${parsed.isVariableWind ? "VRB" : String(parsed.windDirDeg).padStart(3, "0") + "°"} / ${parsed.windKt}KT`;
  const visStr = parsed.visMeters >= 9999 ? "≥ 10 km (CAVOK)" : `${parsed.visMeters} m`;
  const cldStr = parsed.clouds.length > 0
    ? parsed.clouds.map((c) => `${c.cover}${String(Math.round(c.baseFt / 100)).padStart(3, "0")}${c.type}`).join(" · ")
    : (parsed.cavok ? "CAVOK 无低云" : "SKC 碧空");
  const tdStr = `${parsed.tempC}°/${parsed.dewC}°C · ${parsed.altimeterText}`;

  const elWind = document.getElementById("mcWind");
  const elVis  = document.getElementById("mcVis");
  const elCld  = document.getElementById("mcClouds");
  const elQnh  = document.getElementById("mcQnh");
  if (elWind) elWind.textContent = windStr;
  if (elVis)  elVis.textContent = visStr;
  if (elCld)  elCld.textContent = cldStr;
  if (elQnh)  elQnh.textContent = tdStr;

  const hudShort = document.getElementById("metarHudShort");
  const hudDot   = document.getElementById("metarHudDot");
  if (hudShort) hudShort.textContent = `${parsed.station} · ${parsed.flightCategory}`;
  if (hudDot) hudDot.dataset.cat = parsed.flightCategory;

  const solIn = document.getElementById("solarElevSlider");
  const solOut = document.getElementById("solarElevVal");
  if (solIn) {
    solIn.value = String(metarStage.solarElevDeg);
    syncRangeSliderCSS(solIn);
  }
  if (solOut) {
    const sVal = metarStage.solarElevDeg;
    solOut.textContent = `${sVal >= 0 ? "+" : ""}${sVal.toFixed(1)}°`;
  }

  document.querySelectorAll("#metarPresetGrid .metar-preset-chip").forEach((chip) => {
    chip.classList.toggle("is-active", chip.dataset.preset === state.metarPresetId);
  });
}

function applyMetarPresetById(presetId, customMetar = null, customSolar = null) {
  const preset = METAR_PRESETS.find((p) => p.id === presetId) || null;
  state.metarPresetId = preset ? preset.id : "custom";
  const metarStr = customMetar || preset?.metar || METAR_PRESETS[1].metar;
  const solarDeg = customSolar !== null && customSolar !== undefined
    ? customSolar
    : (preset ? preset.solarElevDeg : (metarStage?.solarElevDeg ?? 18));

  if (state.metarPresetId === "golden_sct" && !customMetar) state.atmosphere = "golden";
  else if (state.metarPresetId === "cavok_day" && !customMetar) state.atmosphere = "day";
  else if (state.metarPresetId === "night_clear" && !customMetar) state.atmosphere = "night";
  else state.atmosphere = "metar";

  document.querySelectorAll("#atmoBar [data-atmo]").forEach((b) => {
    b.classList.toggle("is-active", b.dataset.atmo === state.atmosphere);
  });

  if (metarStage) {
    const parsed = metarStage.applyMetarAndSolar(metarStr, solarDeg, false);
    syncMetarConsoleDOM(parsed);
  }
  if (currentModelRoot && state.currentVariant) {
    refreshCurrentModelMaterial();
  }
}

function applyAtmosphere(mode) {
  state.atmosphere = mode;
  if (mode === "clay") {
    if (metarStage) {
      metarStage.applyMetarAndSolar(null, metarStage.solarElevDeg, true);
    }
    if (currentModelRoot && state.currentVariant) {
      refreshCurrentModelMaterial();
    }
    return;
  }

  const mapPreset = {
    golden: "golden_sct",
    day:    "cavok_day",
    night:  "night_clear",
  };
  applyMetarPresetById(mapPreset[mode] || "golden_sct");
}

function loadSharedGearPBRMaterials() {
  if (sharedGearMaterialsPromise) return sharedGearMaterialsPromise;
  const loadRepeatTex = (url, srgb = false, repU = 1, repV = 1) =>
    new Promise((resolve) => {
      texLoader.load(
        url,
        (t) => {
          t.wrapS = THREE.RepeatWrapping;
          t.wrapT = THREE.RepeatWrapping;
          t.repeat.set(repU, repV);
          t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
          t.anisotropy = Math.min(16, renderer?.capabilities?.getMaxAnisotropy?.() || 8);
          resolve(t);
        },
        undefined,
        () => resolve(null)
      );
    });

  sharedGearMaterialsPromise = Promise.all([
    loadRepeatTex("assets/textures/pbr/gear_rubber_albedo.jpg", true, 2, 1),
    loadRepeatTex("assets/textures/pbr/gear_rubber_normal.jpg", false, 2, 1),
    loadRepeatTex("assets/textures/pbr/gear_rubber_rough.jpg", false, 2, 1),
    loadRepeatTex("assets/textures/pbr/gear_metal_albedo.jpg", true, 2, 2),
    loadRepeatTex("assets/textures/pbr/gear_metal_normal.jpg", false, 2, 2),
    loadRepeatTex("assets/textures/pbr/gear_metal_rough.jpg", false, 2, 2),
  ]).then(([rubAlb, rubNrm, rubRgh, metAlb, metNrm, metRgh]) => ({
    GearPBR_TireRubber: new THREE.MeshPhysicalMaterial({
      name: "GearPBR_TireRubber",
      map: rubAlb,
      normalMap: rubNrm,
      normalScale: new THREE.Vector2(1.45, 1.45),
      roughnessMap: rubRgh,
      roughness: 0.94,
      metalness: 0.02,
      clearcoat: 0.03,
      envMapIntensity: 0.72,
    }),
    GearPBR_WheelRimBrake: new THREE.MeshPhysicalMaterial({
      name: "GearPBR_WheelRimBrake",
      map: metAlb,
      normalMap: metNrm,
      normalScale: new THREE.Vector2(0.85, 0.85),
      roughnessMap: metRgh,
      color: new THREE.Color(0xE6ECF3),
      metalness: 0.66,
      roughness: 0.34,
      clearcoat: 0.32,
      clearcoatRoughness: 0.18,
      envMapIntensity: 1.24,
      side: THREE.DoubleSide,
    }),
    GearPBR_OleoChrome: new THREE.MeshPhysicalMaterial({
      name: "GearPBR_OleoChrome",
      color: new THREE.Color(0xF3F7FB),
      metalness: 0.99,
      roughness: 0.045,
      clearcoat: 1.0,
      clearcoatRoughness: 0.03,
      envMapIntensity: 1.88,
    }),
    GearPBR_ForgedStrut: new THREE.MeshPhysicalMaterial({
      name: "GearPBR_ForgedStrut",
      map: metAlb,
      normalMap: metNrm,
      normalScale: new THREE.Vector2(0.72, 0.72),
      roughnessMap: metRgh,
      color: new THREE.Color(0xE3E9F0),
      metalness: 0.50,
      roughness: 0.32,
      clearcoat: 0.54,
      clearcoatRoughness: 0.18,
      envMapIntensity: 1.28,
      side: THREE.DoubleSide,
    }),
  }));
  return sharedGearMaterialsPromise;
}

async function loadAirframePBRMaps(code) {
  if (pbrTexCache.has(code)) return pbrTexCache.get(code);
  const af = state.airframeMap.get(code);

  const loadTex = (url, srgb = false) =>
    url
      ? new Promise((resolve) => {
          texLoader.load(
            url,
            (t) => {
              t.flipY = false;
              t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
              t.anisotropy = Math.min(16, renderer.capabilities.getMaxAnisotropy());
              resolve(t);
            },
            undefined,
            () => resolve(null)
          );
        })
      : Promise.resolve(null);

  const [whiteTex, emissiveMap, normalMap, ormMap] = await Promise.all([
    loadTex(af.whiteTexturePath, true),
    loadTex(af.emissiveMapPath, true),
    loadTex(af.normalMapPath || `assets/textures/pbr/${code}_NORMAL.png`, false),
    loadTex(af.ormMapPath || `assets/textures/pbr/${code}_ORM.png`, false),
  ]);

  const bundle = { whiteTex, emissiveMap, normalMap, ormMap };
  pbrTexCache.set(code, bundle);
  return bundle;
}

function loadAirframeGLB(code) {
  if (glbCache.has(code)) return glbCache.get(code);
  const af = state.airframeMap.get(code);
  const ver = encodeURIComponent(state.catalog?.version || "9.2.0");
  const url = `${af.glbPath}?v=${ver}`;
  const p = new Promise((resolve, reject) => {
    gltfLoader.load(url, (gltf) => resolve(gltf.scene), undefined, reject);
  });
  glbCache.set(code, p);
  return p;
}

async function build3DTitleDecalTextures(variant, af) {
  const spec = variant?.decal3D;
  if (!spec || !variant.eraseBoxes) return null;
  const cacheKey = `${variant.id}::${af?.code || variant.airframe}`;
  if (titleDecalTexCache.has(cacheKey)) return titleDecalTexCache.get(cacheKey);

  const [wingImg, decalImg, emblemImg] = await Promise.all([
    spec.wingUrl ? loadImage(spec.wingUrl).catch(() => null) : Promise.resolve(null),
    spec.decalUrl ? loadImage(spec.decalUrl).catch(() => null) : Promise.resolve(null),
    spec.emblemUrl ? loadImage(spec.emblemUrl).catch(() => null) : Promise.resolve(null),
  ]);

  const CW = 2048;
  const CH = 256;
  const aspect = af?.titleDecalAspect || 12.2;
  const metricScaleX = (CW / CH) / aspect;
  const VW = CW / metricScaleX; // Virtual 1:1 isotropic metric canvas width (~3100px x 256px!)

  const renderSide = (isStarboard) => {
    const c = document.createElement("canvas");
    c.width = CW;
    c.height = CH;
    const ctx = c.getContext("2d");
    ctx.clearRect(0, 0, CW, CH);
    ctx.save();
    ctx.scale(metricScaleX, 1.0);
    ctx.textBaseline = "middle";
    const cy = CH * 0.56;
    const padNose = spec.is747 ? VW * 0.045 : VW * 0.125;

    if (spec.mode === "cx") {
      // 1) Official Cathay Pacific Jade Brushwing Emblem facing Nose
      if (wingImg) {
        const wh = CH * 0.72;
        const ww = wh * (wingImg.width / Math.max(1, wingImg.height));
        const wx = isStarboard
          ? (VW - (spec.is747 ? VW * 0.015 : VW * 0.022) - ww)
          : (spec.is747 ? VW * 0.015 : VW * 0.022);
        ctx.save();
        if (isStarboard) {
          ctx.translate(wx + ww, cy - wh * 0.52);
          ctx.scale(-1, 1);
          ctx.drawImage(wingImg, 0, 0, ww, wh);
        } else {
          ctx.drawImage(wingImg, wx, cy - wh * 0.52, ww, wh);
        }
        ctx.restore();
      }
      // 2) Flared-Serif Optima Bold "CATHAY PACIFIC" Vector Typography (`124px` cap height!)
      ctx.font = '700 120px "Optima", "Avenir Next", "Helvetica Neue", sans-serif';
      ctx.fillStyle = spec.color || "#005D63";
      const chars = Array.from(spec.text || "CATHAY PACIFIC");
      const track = 13.5;
      const widths = chars.map((ch) => ctx.measureText(ch).width);
      const totalW = widths.reduce((a, b) => a + b, 0) + track * Math.max(0, chars.length - 1);
      let tx = isStarboard ? (VW - padNose - totalW) : padNose;
      chars.forEach((ch, idx) => {
        ctx.fillText(ch, tx, cy);
        tx += widths[idx] + track;
      });
    } else if (spec.mode === "decal" && decalImg) {
      const maxW = VW * Math.min(0.62, spec.widthFrac || 0.45);
      const maxH = CH * 0.66;
      const sc = Math.min(maxW / Math.max(1, decalImg.width), maxH / Math.max(1, decalImg.height));
      const dw = decalImg.width * sc;
      const dh = decalImg.height * sc;
      const dx = isStarboard ? (VW - padNose - dw) : padNose;
      ctx.drawImage(decalImg, dx, cy - dh * 0.5, dw, dh);
    } else if (spec.mode === "text") {
      const zh = spec.zh || "";
      const en = spec.en || "";
      const fEnFam = spec.fontKind === "optima"
        ? '"Optima", "Avenir Next", sans-serif'
        : '"Avenir Next", "Helvetica Neue", sans-serif';
      const szZh = spec.fontKind === "ke" ? 148 : (zh ? 116 : 132);
      const szEn = spec.fontKind === "ke" ? 148 : (zh ? 92 : 132);
      const fontZh = `600 ${szZh}px "PingFang SC", "Hiragino Sans GB", "Heiti SC", sans-serif`;
      const fontEn = `700 ${szEn}px ${fEnFam}`;

      ctx.font = fontZh;
      const wZh = zh ? ctx.measureText(zh).width : 0;
      ctx.font = fontEn;
      const wEn = en ? ctx.measureText(en).width : 0;

      const emH = emblemImg ? szZh * 1.12 : 0;
      const emW = emblemImg ? emH * (emblemImg.width / Math.max(1, emblemImg.height)) : 0;
      const gapEm = emW > 0 ? 34 : 0;
      const gapMid = (zh && en) ? 52 : 0;
      let totalW = emW + gapEm + wZh + gapMid + wEn;

      const maxAllowed = VW * 0.68;
      if (totalW > maxAllowed) {
        const shrink = maxAllowed / totalW;
        ctx.translate(isStarboard ? (VW - padNose) : padNose, cy);
        ctx.scale(shrink, shrink);
        ctx.translate(isStarboard ? -(VW - padNose) : -padNose, -cy);
      }

      let curX = isStarboard ? (VW - padNose - totalW) : padNose;
      if (!isStarboard) {
        if (emblemImg) {
          ctx.drawImage(emblemImg, curX, cy - emH * 0.52, emW, emH);
          curX += emW + gapEm;
        }
        if (zh) {
          ctx.font = fontZh;
          ctx.fillStyle = spec.zhColor || "#16202A";
          ctx.fillText(zh, curX, cy);
          curX += wZh + gapMid;
        }
        if (en) {
          ctx.font = fontEn;
          ctx.fillStyle = spec.enColor || "#1A2430";
          ctx.fillText(en, curX, cy + 3);
          curX += wEn;
        }
        if (spec.stamp === "全球首架") {
          const sx = curX + 44;
          ctx.fillStyle = "#CC182A";
          ctx.beginPath();
          ctx.roundRect(sx, cy - 58, 224, 112, 16);
          ctx.fill();
          ctx.font = '600 46px "PingFang SC", sans-serif';
          ctx.fillStyle = "#FFFFFF";
          ctx.fillText("全球首架", sx + 20, cy);
        } else if (spec.stamp === "A350-1000") {
          ctx.font = '700 124px "Avenir Next", sans-serif';
          ctx.fillStyle = "#D0102C";
          ctx.fillText("A350-1000", curX + 180, cy);
        }
      } else {
        if (spec.stamp === "全球首架") {
          const sx = curX - 268;
          ctx.fillStyle = "#CC182A";
          ctx.beginPath();
          ctx.roundRect(sx, cy - 58, 224, 112, 16);
          ctx.fill();
          ctx.font = '600 46px "PingFang SC", sans-serif';
          ctx.fillStyle = "#FFFFFF";
          ctx.fillText("全球首架", sx + 20, cy);
        } else if (spec.stamp === "A350-1000") {
          ctx.font = '700 124px "Avenir Next", sans-serif';
          ctx.fillStyle = "#D0102C";
          ctx.fillText("A350-1000", Math.max(24, curX - 780), cy);
        }
        if (en) {
          ctx.font = fontEn;
          ctx.fillStyle = spec.enColor || "#1A2430";
          ctx.fillText(en, curX, cy + 3);
          curX += wEn + gapMid;
        }
        if (zh) {
          ctx.font = fontZh;
          ctx.fillStyle = spec.zhColor || "#16202A";
          ctx.fillText(zh, curX, cy);
          curX += wZh + gapEm;
        }
        if (emblemImg) {
          ctx.save();
          if (spec.mirrorEmblem) {
            ctx.translate(curX + emW, cy - emH * 0.52);
            ctx.scale(-1, 1);
            ctx.drawImage(emblemImg, 0, 0, emW, emH);
          } else {
            ctx.drawImage(emblemImg, curX, cy - emH * 0.52, emW, emH);
          }
          ctx.restore();
        }
      }
    }

    ctx.restore();
    const tex = new THREE.CanvasTexture(c);
    tex.flipY = false;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer?.capabilities?.getMaxAnisotropy?.() || 16;
    tex.needsUpdate = true;
    return tex;
  };

  const pair = { port: renderSide(false), starboard: renderSide(true) };
  if (titleDecalTexCache.size >= 24) {
    const k0 = titleDecalTexCache.keys().next().value;
    const old = titleDecalTexCache.get(k0);
    old?.port?.dispose();
    old?.starboard?.dispose();
    titleDecalTexCache.delete(k0);
  }
  titleDecalTexCache.set(cacheKey, pair);
  return pair;
}

async function getLiveryTexture(variant) {
  const key = variant.id;
  if (liveryTexCache.has(key)) return liveryTexCache.get(key);

  const texUrl = variant.texturePath || `assets/textures/liveries/${variant.id}.png`;
  const has3DDecal = Boolean(variant.decal3D && variant.eraseBoxes?.length);
  const tex = await new Promise((resolve) => {
    if (has3DDecal) {
      const af = state.airframeMap.get(variant.airframe);
      const whiteUrl = af?.whiteTexturePath || `assets/textures/white/${variant.airframe}_WHITE.png`;
      Promise.all([loadImage(texUrl), loadImage(whiteUrl).catch(() => null)])
        .then(([img, whiteImg]) => {
          const c = document.createElement("canvas");
          c.width = img.width;
          c.height = img.height;
          const ctx = c.getContext("2d");
          ctx.drawImage(img, 0, 0);
          for (const [u0, v0, u1, v1, r, g, b] of variant.eraseBoxes) {
            const px = Math.max(0, Math.floor(u0 * c.width));
            const py = Math.max(0, Math.floor(v0 * c.height));
            const pw = Math.min(c.width - px, Math.ceil((u1 - u0) * c.width));
            const ph = Math.min(c.height - py, Math.ceil((v1 - v0) * c.height));
            if (r < 0 && whiteImg && whiteImg.width === c.width && whiteImg.height === c.height) {
              // Blit spotless `<CODE>_WHITE.png` preserving 100% of fuselage panel seams, rivets & door lines!
              ctx.drawImage(whiteImg, px, py, pw, ph, px, py, pw, ph);
            } else if (r >= 0) {
              ctx.fillStyle = `rgb(${r},${g},${b})`;
              ctx.fillRect(px, py, pw, ph);
            }
          }
          const ct = new THREE.CanvasTexture(c);
          ct.flipY = false;
          ct.colorSpace = THREE.SRGBColorSpace;
          ct.anisotropy = renderer.capabilities.getMaxAnisotropy();
          ct.needsUpdate = true;
          resolve(ct);
        })
        .catch(async () => {
          const maps = await loadAirframePBRMaps(variant.airframe);
          resolve(maps.whiteTex);
        });
      return;
    }
    texLoader.load(
      texUrl,
      (t) => {
        t.flipY = false;
        t.colorSpace = THREE.SRGBColorSpace;
        t.anisotropy = renderer.capabilities.getMaxAnisotropy();
        resolve(t);
      },
      undefined,
      async () => {
        const maps = await loadAirframePBRMaps(variant.airframe);
        resolve(maps.whiteTex);
      }
    );
  });

  if (liveryTexCache.size >= 32) {
    const oldestKey = liveryTexCache.keys().next().value;
    liveryTexCache.get(oldestKey)?.dispose();
    liveryTexCache.delete(oldestKey);
  }
  liveryTexCache.set(key, tex);
  return tex;
}

async function displayVariantIn3D(variant) {
  state.currentVariant = variant;
  state.selectedAirframe = variant.airframe;
  state.selectedAirline = variant.airline;

  updateHUDAndInspector(variant);
  renderRailList();
  renderFleetStrip();

  const code = variant.airframe;
  const [glbTemplate, pbrMaps, liveryTex] = await Promise.all([
    loadAirframeGLB(code),
    loadAirframePBRMaps(code),
    getLiveryTexture(variant),
  ]);

  // Guard against rapid clicks out-of-order
  if (state.currentVariant?.id !== variant.id) return;

  if (!currentModelRoot || currentModelRoot.userData.code !== code) {
    if (currentModelRoot) aircraftGroup.remove(currentModelRoot);
    wireframeGroup.clear();

    currentModelRoot = glbTemplate.clone(true);
    currentModelRoot.userData.code = code;
    currentModelRoot.userData.hasBogieTilt = [
      "A359", "A35K", "A388", "A339", "A333", "A332", "A346",
      "B77W", "B789", "B788", "B78X", "B748", "B744", "B763", "B752",
    ].includes(code);
    leftRotors = [];
    rightRotors = [];
    gearNodes = {
      nose: null,
      port: null,
      starboard: null,
      portBogie: null,
      starboardBogie: null,
      noseDoorL: null,
      noseDoorR: null,
      portDoor: null,
      starboardDoor: null,
      wheelWells: null,
    };
    highLiftNodes = {
      flaps: [],
      slats: [],
      spoilers: [],
      coves: null,
      spoilerBays: null,
    };

    const af = state.airframeMap.get(code);
    const surfMeta = af?.highLift?.surfaces || {};
    for (const ch of currentModelRoot.children) {
      const cnm = ch.name || "";
      if (cnm === "HighLiftCoves") {
        highLiftNodes.coves = ch;
      } else if (cnm === "WingSpoilerBays") {
        highLiftNodes.spoilerBays = ch;
      } else if (surfMeta[cnm]) {
        const sm = surfMeta[cnm];
        const origin = new THREE.Vector3(...sm.origin);
        const axis = new THREE.Vector3(...sm.axis).normalize();
        if (sm.kind === "flap") {
          highLiftNodes.flaps.push({
            node: ch,
            origin,
            axis,
            fowlerVec: new THREE.Vector3(...(sm.fowlerVec || [0, 0, 0])),
          });
        } else if (sm.kind === "slat") {
          highLiftNodes.slats.push({
            node: ch,
            origin,
            axis,
            slatVec: new THREE.Vector3(...(sm.slatVec || [0, 0, 0])),
          });
        } else if (sm.kind === "spoiler") {
          highLiftNodes.spoilers.push({
            node: ch,
            origin,
            axis,
            role: sm.role || "flight",
          });
        }
      }
    }

    const wfMat = new THREE.LineBasicMaterial({
      color: 0x7AE5B8,
      transparent: true,
      opacity: 0.28,
    });

    currentModelRoot.traverse((node) => {
      const nm = node.name || "";
      if (nm.startsWith("EngineRotor_L")) {
        leftRotors.push(node);
      } else if (nm.startsWith("EngineRotor_R")) {
        rightRotors.push(node);
      } else if (nm.startsWith("TurbofanRotor_")) {
        leftRotors.push(node);
      } else if (nm === "NoseGear") {
        gearNodes.nose = node;
      } else if (nm === "PortMainGear") {
        gearNodes.port = node;
      } else if (nm === "StarboardMainGear") {
        gearNodes.starboard = node;
      } else if (nm === "PortMainGearBogie") {
        gearNodes.portBogie = node;
      } else if (nm === "StarboardMainGearBogie") {
        gearNodes.starboardBogie = node;
      } else if (nm === "NoseGearDoorL") {
        gearNodes.noseDoorL = node;
      } else if (nm === "NoseGearDoorR") {
        gearNodes.noseDoorR = node;
      } else if (nm === "PortMainGearDoor") {
        gearNodes.portDoor = node;
      } else if (nm === "StarboardMainGearDoor") {
        gearNodes.starboardDoor = node;
      } else if (nm === "WheelWellGearBays") {
        gearNodes.wheelWells = node;
      }

      if (node.isMesh) {
        if (node.material?.name?.startsWith("GearPBR_")) {
          node.userData.gearMatKey = node.material.name;
        }
        if (node.material?.name?.startsWith("AirframePBR_")) {
          node.userData.airframeMatKey = node.material.name;
        }
        const pName = node.parent?.name || "";
        const skipWireframe =
          nm.includes("Gear") ||
          nm === "EngineIntakeDucts" ||
          nm === "EngineExhaustNozzles" ||
          nm === "Airframe3DWindowsDoors" ||
          nm === "Airframe3DCockpitAndProbes" ||
          nm === "AirframeTitleDecals" ||
          nm === "HighLiftCoves" ||
          nm === "WingSpoilerBays" ||
          pName.includes("Gear") ||
          pName === "Airframe3DWindowsDoors" ||
          pName === "Airframe3DCockpitAndProbes" ||
          pName === "AirframeTitleDecals" ||
          pName === "EngineExhaustNozzles" ||
          pName === "HighLiftCoves" ||
          pName === "WingSpoilerBays" ||
          Boolean(surfMeta[nm]) ||
          Boolean(surfMeta[pName]) ||
          node.parent?.parent?.name?.includes("Gear");
        if (!skipWireframe) {
          const wfGeo = new THREE.WireframeGeometry(node.geometry);
          const wfLines = new THREE.LineSegments(wfGeo, wfMat);
          wfLines.position.copy(node.parent?.isGroup ? node.parent.position : node.position);
          wireframeGroup.add(wfLines);
        }
      }
    });

    // Apply current gear hydraulic position & FCOM high-lift detent schedule immediately
    applyLandingGearKinematics(state.gear.pos);
    syncAirframeHighLiftSchedule(af, true);

    // Sync steady engine N1 to this aircraft's real FCOM idle/cruise profile if running
    const prof = getAircraftFcomProfile(code);
    const steadyN1 = state.thrustMode === "idle" ? prof.idleN1 : prof.cruiseN1;
    if (state.engines.leftMaster && state.engSim.left.phase === "RUN") {
      state.engSim.left.n1 = state.engines.n1Left = steadyN1;
    }
    if (state.engines.rightMaster && state.engSim.right.phase === "RUN") {
      state.engSim.right.n1 = state.engines.n1Right = steadyN1;
    }
    const gearLegend = document.getElementById("gearLegendSpan");
    if (gearLegend) gearLegend.textContent = `LDG GEAR · ${prof.gearExtSec.toFixed(1)}s`;

    // Build Realistic Commercial Aviation Exterior Lighting, Engine Exhaust & APU Plume Rig
    buildAircraftExteriorLights(currentModelRoot, af);

    aircraftGroup.add(currentModelRoot);
  }

  await refreshCurrentModelMaterial(pbrMaps, liveryTex);
}

// ---------------------------------------------------------------------------
// Authentic Commercial Aviation Exterior Lighting, Engine Core & APU Rig
//   1. Steady Optical Nav + Vertical Tail Fin Logo Floodlights (NAV & LOGO)
//   2. Wingtip & Tailcone Xenon Strobes: Airbus Double-Flash / Boeing Single-Flash (STROBE)
//   3. Physical 3D Ruby Dorsal Spine & Ventral Belly Red Beacons + Dual-Layer Halo (BEACON)
//   4. Exact Wing-Root Slat Leading-Edge High-Intensity Landing Projectors (LAND)
//   5. Forward Fuselage Outward Wing & Engine Ice-Inspection Floodlights (WING)
//   6. Nose-Gear Strut Taxi & Takeoff Projector tracking Nose Gear extension (NOSE)
//   7. Engine Turbine Exhaust Core Glow & Tailcone APU Shimmer Plume
// ---------------------------------------------------------------------------
let activeLightsRig = null;
const flareTexCache = new Map();

function getOpticalFlareTexture(kind, coreCss, midCss, outerCss) {
  if (flareTexCache.has(kind)) return flareTexCache.get(kind);
  const S = 128;
  const c = document.createElement("canvas");
  c.width = S;
  c.height = S;
  const ctx = c.getContext("2d");
  const cx = S * 0.5;

  const g = ctx.createRadialGradient(cx, cx, 0, cx, cx, cx);
  g.addColorStop(0.0, coreCss);
  g.addColorStop(0.13, coreCss);
  g.addColorStop(0.30, midCss);
  g.addColorStop(0.62, outerCss);
  g.addColorStop(1.0, "rgba(0,0,0,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, S, S);

  if (kind === "strobe" || kind === "landing") {
    ctx.save();
    ctx.translate(cx, cx);
    for (let rot = 0; rot < 2; rot++) {
      const sg = ctx.createLinearGradient(-cx * 0.92, 0, cx * 0.92, 0);
      sg.addColorStop(0.0, "rgba(255,255,255,0)");
      sg.addColorStop(0.42, outerCss);
      sg.addColorStop(0.50, "#FFFFFF");
      sg.addColorStop(0.58, outerCss);
      sg.addColorStop(1.0, "rgba(255,255,255,0)");
      ctx.fillStyle = sg;
      ctx.fillRect(-cx * 0.92, -1.6, S * 0.92, 3.2);
      ctx.rotate(Math.PI * 0.5);
    }
    ctx.restore();
  }

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  flareTexCache.set(kind, tex);
  return tex;
}

function getCrimsonBeaconHaloTexture() {
  if (flareTexCache.has("crimsonHalo")) return flareTexCache.get("crimsonHalo");
  const S = 128;
  const c = document.createElement("canvas");
  c.width = S;
  c.height = S;
  const ctx = c.getContext("2d");
  const cx = S * 0.5;
  // Saturated aviation crimson radial halo for NormalBlending so bright white fuselages stay deep red!
  const g = ctx.createRadialGradient(cx, cx, 0, cx, cx, cx);
  g.addColorStop(0.0, "rgba(255, 56, 28, 0.96)");
  g.addColorStop(0.24, "rgba(228, 16, 8, 0.85)");
  g.addColorStop(0.56, "rgba(186, 6, 2, 0.34)");
  g.addColorStop(1.0, "rgba(140, 0, 0, 0.0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, S, S);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  flareTexCache.set("crimsonHalo", tex);
  return tex;
}

function getBeamGradientTexture(key, topRgba, midRgba, lowRgba) {
  if (flareTexCache.has(key)) return flareTexCache.get(key);
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 256;
  const ctx = c.getContext("2d");
  const vg = ctx.createLinearGradient(0, 0, 0, 256);
  vg.addColorStop(0.0, topRgba);
  vg.addColorStop(0.26, midRgba);
  vg.addColorStop(0.68, lowRgba);
  vg.addColorStop(1.0, "rgba(0, 0, 0, 0.0)");
  ctx.fillStyle = vg;
  ctx.fillRect(0, 0, 64, 256);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  flareTexCache.set(key, tex);
  return tex;
}

function makeGlowSprite(tex, posArr, baseScale, initialOpacity = 1.0, blending = THREE.AdditiveBlending) {
  const mat = new THREE.SpriteMaterial({
    map: tex,
    transparent: true,
    opacity: initialOpacity,
    blending,
    depthWrite: false,
    depthTest: true,
  });
  const sp = new THREE.Sprite(mat);
  sp.position.set(posArr[0], posArr[1], posArr[2]);
  sp.scale.set(baseScale, baseScale, 1);
  sp.userData.baseScale = baseScale;
  return sp;
}

function makeAimedBeamCone(beamTex, originArr, targetArr, beamLen, radiusNear, radiusFar, initialOpacity = 0.36) {
  const coneGeo = new THREE.CylinderGeometry(radiusNear, radiusFar, beamLen, 16, 1, true);
  // Apex at origin (0,0,0), expanding along +Z so mesh.lookAt(target) aims the beam!
  coneGeo.translate(0, -beamLen * 0.5, 0);
  coneGeo.rotateX(-Math.PI * 0.5);
  const coneMat = new THREE.MeshBasicMaterial({
    map: beamTex,
    transparent: true,
    opacity: initialOpacity,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const cone = new THREE.Mesh(coneGeo, coneMat);
  cone.userData.isLightFixture = true;
  cone.position.set(originArr[0], originArr[1], originArr[2]);
  cone.lookAt(targetArr[0], targetArr[1], targetArr[2]);
  return cone;
}

function buildAircraftExteriorLights(parent, af) {
  const L = af.lights;
  if (!L) return;

  const rigGroup = new THREE.Group();
  rigGroup.name = "ExteriorAviationLights";

  const texNavRed = getOpticalFlareTexture("navRed", "#FFF2EE", "rgba(255,44,24,0.88)", "rgba(255,24,10,0.16)");
  const texNavGrn = getOpticalFlareTexture("navGrn", "#EEFFF4", "rgba(20,242,108,0.86)", "rgba(10,210,84,0.15)");
  const texNavWht = getOpticalFlareTexture("navWht", "#FFFFFF", "rgba(255,246,228,0.75)", "rgba(255,240,215,0.12)");
  const texStrobe = getOpticalFlareTexture("strobe", "#FFFFFF", "rgba(225,242,255,0.92)", "rgba(170,215,255,0.22)");
  const texBeaconHot = getOpticalFlareTexture("beaconHot", "#FFF3EE", "rgba(255,38,14,0.95)", "rgba(245,16,6,0.28)");
  const texBeaconCrimson = getCrimsonBeaconHaloTexture();
  const texLanding = getOpticalFlareTexture("landing", "#FFFFFF", "rgba(255,244,208,0.94)", "rgba(255,228,168,0.24)");
  const texTurbine = getOpticalFlareTexture("turbine", "#FFF6E5", "rgba(255,164,68,0.82)", "rgba(255,112,32,0.18)");

  const warmBeamTex = getBeamGradientTexture(
    "warmBeam",
    "rgba(255, 248, 224, 0.46)",
    "rgba(255, 245, 214, 0.22)",
    "rgba(255, 242, 205, 0.06)"
  );
  const heatPlumeTex = getBeamGradientTexture(
    "heatPlume",
    "rgba(255, 186, 98, 0.48)",
    "rgba(164, 218, 255, 0.20)",
    "rgba(140, 195, 240, 0.04)"
  );

  // 1. Steady Optical Nav Position Lights + Physical 3D Wingtip/Tail Light Housings & Logo Floodlights
  const navLogoGroup = new THREE.Group();
  const bezelGeo = new THREE.CylinderGeometry(0.0055, 0.0072, 0.0075, 14);
  const lensGeo  = new THREE.SphereGeometry(0.0068, 14, 10);
  const fixtureAluMat = new THREE.MeshPhysicalMaterial({
    color: 0xCFD6DE, metalness: 0.88, roughness: 0.24, clearcoat: 0.55,
  });
  const clearLensMat = new THREE.MeshPhysicalMaterial({
    color: 0xEAF4FF, metalness: 0.05, roughness: 0.05, clearcoat: 1.0,
    transparent: true, opacity: 0.48, envMapIntensity: 1.85,
  });
  const buildPhysicalLightPod = (pos, emitHex, scaleXYZ = [0.75, 0.72, 1.35], isNav = false) => {
    const pod = new THREE.Group();
    pod.position.set(pos[0], pos[1], pos[2]);
    const bezel = new THREE.Mesh(bezelGeo, fixtureAluMat);
    bezel.userData.isLightFixture = true;
    bezel.rotation.x = Math.PI * 0.5;
    bezel.scale.set(scaleXYZ[0] * 0.96, scaleXYZ[1] * 0.70, scaleXYZ[2] * 0.82);
    const coreMat = new THREE.MeshPhysicalMaterial({
      color: emitHex,
      emissive: new THREE.Color(emitHex),
      emissiveIntensity: isNav ? 1.4 : 0.08,
      roughness: 0.16,
      metalness: 0.1,
    });
    const core = new THREE.Mesh(lensGeo, coreMat);
    core.userData.isLightFixture = true;
    core.scale.set(scaleXYZ[0] * 0.58, scaleXYZ[1] * 0.58, scaleXYZ[2] * 0.58);
    const dome = new THREE.Mesh(lensGeo, clearLensMat);
    dome.userData.isLightFixture = true;
    dome.scale.set(...scaleXYZ);
    pod.add(bezel, core, dome);
    return { pod, coreMat };
  };

  // Permanent sleek physical 3D nav & strobe teardrop pods (visible even between flashes / when OFF!)
  const navPodL = buildPhysicalLightPod(L.navPort, 0xFF2818, [0.70, 0.60, 1.28], true);
  const navPodR = buildPhysicalLightPod(L.navStarboard, 0x16EE6E, [0.70, 0.60, 1.28], true);
  const navPodT = buildPhysicalLightPod(L.navTail, 0xFFF7E8, [0.64, 0.64, 1.10], true);
  rigGroup.add(navPodL.pod, navPodR.pod, navPodT.pod);

  const navSprites = [
    makeGlowSprite(texNavRed, L.navPort, 0.064, 0.92),
    makeGlowSprite(texNavGrn, L.navStarboard, 0.064, 0.92),
    makeGlowSprite(texNavWht, L.navTail, 0.040, 0.84),
  ];
  navSprites.forEach((s) => navLogoGroup.add(s));

  // Subtle tailcone apex rim glow + Flush Horizontal-Stabilizer Logo Floodlights (ZERO giant sky cones!)
  const tailApexLight = new THREE.PointLight(0xFFF6E8, 0.0, 0.36, 2.0);
  tailApexLight.position.set(L.navTail[0], L.navTail[1], L.navTail[2] - 0.02);

  const tailTopY = af.bounds?.yMax ?? 0.72;
  const logoPosL = L.logoPort || [0.28, (L.navTail?.[1] ?? 0.04) + 0.06, (af.bounds?.zMin ?? -2.1) + 0.34];
  const logoPosR = L.logoStarboard || [-logoPosL[0], logoPosL[1], logoPosL[2]];
  const logoLamps = [
    makeGlowSprite(texNavWht, logoPosL, 0.026, 0.0),
    makeGlowSprite(texNavWht, logoPosR, 0.026, 0.0),
  ];
  const finTarget = new THREE.Object3D();
  finTarget.position.set(0.0, tailTopY * 0.66, logoPosL[2] - 0.10);
  navLogoGroup.add(finTarget);

  const logoLightL = new THREE.SpotLight(0xFFF6E8, 0.0, 2.15, 0.96, 0.96, 1.05);
  logoLightL.position.set(0.68, logoPosL[1] + 0.08, logoPosL[2] + 0.04);
  logoLightL.target = finTarget;
  const logoLightR = new THREE.SpotLight(0xFFF6E8, 0.0, 2.15, 0.96, 0.96, 1.05);
  logoLightR.position.set(-0.68, logoPosR[1] + 0.08, logoPosR[2] + 0.04);
  logoLightR.target = finTarget;

  navLogoGroup.add(tailApexLight, logoLightL, logoLightR, ...logoLamps);
  rigGroup.add(navLogoGroup);

  // Wingtip vapor contrails (independently scaled by Left / Right Engine N1%)
  const contrails = { left: null, right: null };
  [
    ["left", L.strobePort],
    ["right", L.strobeStarboard],
  ].forEach(([sideKey, tip]) => {
    if (!tip) return;
    const cGeo = new THREE.CylinderGeometry(0.0022, 0.009, 2.5, 8);
    cGeo.rotateX(Math.PI * 0.5);
    const cMat = new THREE.MeshBasicMaterial({
      color: 0xFFFFFF,
      transparent: true,
      opacity: 0.10,
      depthWrite: false,
    });
    const contrail = new THREE.Mesh(cGeo, cMat);
    contrail.userData.isLightFixture = true;
    contrail.position.set(tip[0] * 0.995, tip[1], tip[2] - 1.30);
    rigGroup.add(contrail);
    contrails[sideKey] = contrail;
  });

  // 2. Wingtip & Tailcone Physical 3D Xenon Strobe Light Assemblies + Bursts (visible even between flashes!)
  const strobePodL = buildPhysicalLightPod(L.strobePort, 0xF0F8FF, [0.76, 0.66, 1.38], false);
  const strobePodR = buildPhysicalLightPod(L.strobeStarboard, 0xF0F8FF, [0.76, 0.66, 1.38], false);
  const strobePodT = buildPhysicalLightPod(L.strobeTail, 0xF0F8FF, [0.68, 0.64, 1.22], false);
  rigGroup.add(strobePodL.pod, strobePodR.pod, strobePodT.pod);
  const strobeCoreMats = [strobePodL.coreMat, strobePodR.coreMat, strobePodT.coreMat];

  const strobeSprites = [
    makeGlowSprite(texStrobe, L.strobePort, 0.150, 0.0),
    makeGlowSprite(texStrobe, L.strobeStarboard, 0.150, 0.0),
    makeGlowSprite(texStrobe, L.strobeTail, 0.096, 0.0),
  ];
  const strobePointL = new THREE.PointLight(0xE8F4FF, 0.0, 2.0, 2.0);
  strobePointL.position.set(L.strobePort[0], L.strobePort[1] + 0.04, L.strobePort[2]);
  const strobePointR = new THREE.PointLight(0xE8F4FF, 0.0, 2.0, 2.0);
  strobePointR.position.set(L.strobeStarboard[0], L.strobeStarboard[1] + 0.04, L.strobeStarboard[2]);
  strobeSprites.forEach((s) => rigGroup.add(s));
  rigGroup.add(strobePointL, strobePointR);

  // 3. Dorsal Spine (Top) & Ventral Belly (Bottom) Physical Ruby Beacon Domes + Dual-Layer Red Flash!
  const beaconDomeGeo = new THREE.SphereGeometry(0.015, 14, 10);
  const beaconDomeMat = new THREE.MeshPhysicalMaterial({
    color: 0xC81006,
    emissive: new THREE.Color(0xFF1A06),
    emissiveIntensity: 0.35,
    roughness: 0.14,
    metalness: 0.05,
    clearcoat: 1.0,
  });
  const beaconDomeTop = new THREE.Mesh(beaconDomeGeo, beaconDomeMat);
  beaconDomeTop.userData.isLightFixture = true;
  beaconDomeTop.position.set(L.beaconTop[0], L.beaconTop[1] - 0.004, L.beaconTop[2]);
  beaconDomeTop.scale.set(0.82, 0.72, 1.35);

  const beaconDomeBot = new THREE.Mesh(beaconDomeGeo, beaconDomeMat);
  beaconDomeBot.userData.isLightFixture = true;
  beaconDomeBot.position.set(L.beaconBottom[0], L.beaconBottom[1] + 0.004, L.beaconBottom[2]);
  beaconDomeBot.scale.set(0.82, 0.72, 1.35);
  rigGroup.add(beaconDomeTop, beaconDomeBot);

  // Saturated NormalBlending crimson halo + Additive hot core so dorsal beacon is vivid in bright daylight!
  const beaconCrimsonSprites = [
    makeGlowSprite(texBeaconCrimson, [L.beaconTop[0], L.beaconTop[1] + 0.005, L.beaconTop[2]], 0.145, 0.0, THREE.NormalBlending),
    makeGlowSprite(texBeaconCrimson, [L.beaconBottom[0], L.beaconBottom[1] - 0.005, L.beaconBottom[2]], 0.135, 0.0, THREE.NormalBlending),
  ];
  const beaconHotSprites = [
    makeGlowSprite(texBeaconHot, [L.beaconTop[0], L.beaconTop[1] + 0.006, L.beaconTop[2]], 0.118, 0.0, THREE.AdditiveBlending),
    makeGlowSprite(texBeaconHot, [L.beaconBottom[0], L.beaconBottom[1] - 0.006, L.beaconBottom[2]], 0.110, 0.0, THREE.AdditiveBlending),
  ];
  const beaconTopLight = new THREE.PointLight(0xFF1E0A, 0.0, 1.8, 1.7);
  beaconTopLight.position.set(L.beaconTop[0], L.beaconTop[1] + 0.06, L.beaconTop[2]);
  const beaconBotLight = new THREE.PointLight(0xFF1E0A, 0.0, 0.68, 2.0);
  beaconBotLight.position.set(L.beaconBottom[0], L.beaconBottom[1] - 0.04, L.beaconBottom[2]);
  rigGroup.add(...beaconCrimsonSprites, ...beaconHotSprites, beaconTopLight, beaconBotLight);

  // 4. Exact Wing-Root Slat Leading-Edge High-Intensity Landing Projectors (LAND)
  const wingLandingGroup = new THREE.Group();
  const buildForwardProjector = (group, pos, flareScale, beamLen, beamRadius) => {
    const lamp = makeGlowSprite(texLanding, pos, flareScale, 0.96);
    const cone = makeAimedBeamCone(
      warmBeamTex,
      pos,
      [pos[0], pos[1] - beamLen * 0.08, pos[2] + beamLen],
      beamLen,
      0.009,
      beamRadius,
      0.38
    );
    group.add(lamp, cone);
    return { lamp, cone, basePos: [...pos] };
  };

  const landProjL = buildForwardProjector(wingLandingGroup, L.landingPort, 0.094, 1.62, 0.165);
  const landProjR = buildForwardProjector(wingLandingGroup, L.landingStarboard, 0.094, 1.62, 0.165);
  const landBezelL = buildPhysicalLightPod(L.landingPort, 0xFFF5DE, [1.10, 0.85, 0.65], true);
  const landBezelR = buildPhysicalLightPod(L.landingStarboard, 0xFFF5DE, [1.10, 0.85, 0.65], true);
  rigGroup.add(landBezelL.pod, landBezelR.pod);
  const landingWashLight = new THREE.PointLight(0xFFF1D0, 0.90, 2.4, 1.8);
  landingWashLight.position.set(0, L.landingPort[1] - 0.03, L.landingPort[2] + 0.36);
  wingLandingGroup.add(landingWashLight);
  rigGroup.add(wingLandingGroup);

  // 5. Nose-Gear Strut-Mounted Taxi & Takeoff Projector (NOSE — physically bolted to NoseGear strut!)
  const noseTaxiGroup = new THREE.Group();
  const noseProj = buildForwardProjector(noseTaxiGroup, [0, 0, 0], 0.078, 1.18, 0.125);
  const noseWashLight = new THREE.PointLight(0xFFF2D6, 0.75, 1.8, 1.8);
  noseWashLight.position.set(0, -0.02, 0.25);
  noseTaxiGroup.add(noseWashLight);
  // Start hidden unless nose gear is deployed & switched ON
  noseTaxiGroup.visible = false;
  rigGroup.add(noseTaxiGroup);

  // 6. Forward-Fuselage Outward Wing & Engine Ice-Inspection Lights (WING)
  const wingInspectGroup = new THREE.Group();
  const wPortPos = L.wingInspectPort || [L.landingPort[0] * 0.72, L.landingPort[1] + 0.05, L.landingPort[2] + 0.22];
  const wStarPos = L.wingInspectStarboard || [-wPortPos[0], wPortPos[1], wPortPos[2]];
  const wTargetL = [L.navPort[0] * 0.52, (L.landingPort[1] + L.navPort[1]) * 0.5, L.landingPort[2] - 0.28];
  const wTargetR = [L.navStarboard[0] * 0.52, (L.landingStarboard[1] + L.navStarboard[1]) * 0.5, L.landingStarboard[2] - 0.28];

  const wingLampL = makeGlowSprite(texLanding, wPortPos, 0.062, 0.88);
  const wingLampR = makeGlowSprite(texLanding, wStarPos, 0.062, 0.88);
  const wingConeL = makeAimedBeamCone(warmBeamTex, wPortPos, wTargetL, 1.12, 0.008, 0.22, 0.26);
  const wingConeR = makeAimedBeamCone(warmBeamTex, wStarPos, wTargetR, 1.12, 0.008, 0.22, 0.26);
  const wingLightL = new THREE.PointLight(0xFFF5E4, 0.85, 1.65, 1.7);
  wingLightL.position.set(wPortPos[0] + 0.08, wPortPos[1] + 0.02, wPortPos[2] - 0.06);
  const wingLightR = new THREE.PointLight(0xFFF5E4, 0.85, 1.65, 1.7);
  wingLightR.position.set(wStarPos[0] - 0.08, wStarPos[1] + 0.02, wStarPos[2] - 0.06);
  wingInspectGroup.add(wingLampL, wingLampR, wingConeL, wingConeR, wingLightL, wingLightR);
  rigGroup.add(wingInspectGroup);

  // 7. Left & Right Engine Turbine Exhaust Core Glow & Jet Plumes
  const engineExhausts = { left: [], right: [] };
  (af.engines || []).forEach((eng) => {
    if (!eng.exhaust) return;
    const ex = eng.exhaust;
    const er = eng.radius || 0.065;
    const core = makeGlowSprite(texTurbine, [ex[0], ex[1], ex[2] + 0.01], er * 1.45, 0.42);
    const plume = makeAimedBeamCone(
      heatPlumeTex,
      ex,
      [ex[0], ex[1], ex[2] - 0.55],
      0.52,
      er * 0.58,
      er * 1.18,
      0.22
    );
    rigGroup.add(core, plume);
    const bucket = eng.side === "R" ? engineExhausts.right : engineExhausts.left;
    bucket.push({ core, plume, baseScale: er * 1.45 });
  });

  // 8. Tailcone APU Exhaust Core & Shimmer Plume (APU MASTER / AVAIL)
  const apuPos = af.apuExhaust || [0.0, L.navTail[1] - 0.006, L.navTail[2] - 0.012];
  const apuGroup = new THREE.Group();
  const apuCore = makeGlowSprite(texTurbine, apuPos, 0.072, 0.0);
  const apuCone = makeAimedBeamCone(
    heatPlumeTex,
    apuPos,
    [apuPos[0], apuPos[1] - 0.01, apuPos[2] - 0.55],
    0.48,
    0.012,
    0.068,
    0.0
  );
  const apuLight = new THREE.PointLight(0xFFAE52, 0.0, 0.95, 1.8);
  apuLight.position.set(apuPos[0], apuPos[1], apuPos[2] - 0.06);
  apuGroup.add(apuCore, apuCone, apuLight);
  rigGroup.add(apuGroup);

  parent.add(rigGroup);

  activeLightsRig = {
    group: rigGroup,
    isAirbus: af.manufacturer === "Airbus",
    navLogoGroup,
    navSprites,
    navCoreMats: [navPodL.coreMat, navPodR.coreMat, navPodT.coreMat],
    tailApexLight,
    logoLights: [logoLightL, logoLightR],
    logoLamps,
    contrails,
    strobeSprites,
    strobeCoreMats,
    strobeLights: [strobePointL, strobePointR],
    beaconDomeMat,
    beaconDomes: [beaconDomeTop, beaconDomeBot],
    beaconCrimsonSprites,
    beaconHotSprites,
    beaconLights: [beaconTopLight, beaconBotLight],
    wingLandingGroup,
    landingCones: [landProjL.cone, landProjR.cone],
    landingLamps: [landProjL.lamp, landProjR.lamp],
    landCoreMats: [landBezelL.coreMat, landBezelR.coreMat],
    landingWashLight,
    noseTaxiGroup,
    noseProj,
    noseWashLight,
    taxiNoseFallback: L.taxiNose,
    wingInspectGroup,
    wingCones: [wingConeL, wingConeR],
    wingLights: [wingLightL, wingLightR],
    engineExhausts,
    apuGroup,
    apuCore,
    apuCone,
    apuLight,
  };
  updateExteriorLightsFrame(0);
}

function computeStrobePulse(timeSec, isAirbus) {
  if (isAirbus) {
    // Authentic Airbus Double-Flash (two 44ms xenon bursts separated by 74ms, every 1.06s)
    const phase = timeSec % 1.06;
    if (phase < 0.044) return Math.sin((phase / 0.044) * Math.PI);
    if (phase >= 0.118 && phase < 0.162) return Math.sin(((phase - 0.118) / 0.044) * Math.PI);
    return 0.0;
  }
  // Boeing / COMAC / Regional Single High-Energy Xenon Flash (54ms burst every 1.12s)
  const phase = timeSec % 1.12;
  if (phase < 0.054) return Math.sin((phase / 0.054) * Math.PI);
  return 0.0;
}

function computeBeaconPulse(timeSec) {
  // Red Anti-Collision Beacon (offset +0.52s from white strobes; 210ms rich LED/rotating pulse!)
  const phase = (timeSec + 0.52) % 1.16;
  if (phase < 0.21) return Math.sin((phase / 0.21) * Math.PI);
  return 0.0;
}

function smoothStage(val, t0, t1) {
  if (val <= t0) return 0.0;
  if (val >= t1) return 1.0;
  const u = (val - t0) / (t1 - t0);
  return u * u * (3.0 - 2.0 * u);
}

function applyLandingGearKinematics(pos) {
  // Authentic 3-Stage Commercial Airliner Hydraulic Gear Sequence (1:1 Physical CAD Geometry, ZERO Toy Scaling!):
  //   Stage 1 (0.00..0.19): Nose clamshell doors & inboard belly main wheel-bay doors unlock & swing open (~85 deg)
  //   Stage 2 (0.12..0.87): Nose gear & heavy Port/Starboard main oleo legs swing out with multi-axle bogie hang-tilt
  //   Stage 3 (0.84..1.00): 3-Green downlock engages & inboard main belly wheel-bay doors close back flush!
  const noseDoorOpen = smoothStage(pos, 0.01, 0.18);
  const mainDoorOpen = smoothStage(pos, 0.02, 0.20) * (1.0 - smoothStage(pos, 0.84, 0.99));

  if (gearNodes.wheelWells) {
    gearNodes.wheelWells.visible = pos > 0.015;
  }

  if (gearNodes.noseDoorL) {
    gearNodes.noseDoorL.visible = noseDoorOpen > 0.005;
    gearNodes.noseDoorL.rotation.z = noseDoorOpen * 1.48;
  }
  if (gearNodes.noseDoorR) {
    gearNodes.noseDoorR.visible = noseDoorOpen > 0.005;
    gearNodes.noseDoorR.rotation.z = -noseDoorOpen * 1.48;
  }
  if (gearNodes.portDoor) {
    gearNodes.portDoor.visible = mainDoorOpen > 0.005;
    gearNodes.portDoor.rotation.z = -mainDoorOpen * 1.46;
  }
  if (gearNodes.starboardDoor) {
    gearNodes.starboardDoor.visible = mainDoorOpen > 0.005;
    gearNodes.starboardDoor.rotation.z = mainDoorOpen * 1.46;
  }

  const noseExt = smoothStage(pos, 0.11, 0.78);
  if (gearNodes.nose) {
    gearNodes.nose.visible = pos > 0.08;
    gearNodes.nose.rotation.x = (1.0 - noseExt) * 1.50;
  }

  const portExt = smoothStage(pos, 0.17, 0.85);
  if (gearNodes.port) {
    gearNodes.port.visible = pos > 0.13;
    gearNodes.port.rotation.z = -(1.0 - portExt) * 1.48;
  }

  const starExt = smoothStage(pos, 0.19, 0.87);
  if (gearNodes.starboard) {
    gearNodes.starboard.visible = pos > 0.15;
    gearNodes.starboard.rotation.z = (1.0 - starExt) * 1.48;
  }

  const hasTilt = Boolean(currentModelRoot?.userData?.hasBogieTilt);
  if (gearNodes.portBogie) {
    gearNodes.portBogie.rotation.x = hasTilt ? Math.sin(portExt * Math.PI) * 0.31 : 0.0;
  }
  if (gearNodes.starboardBogie) {
    gearNodes.starboardBogie.rotation.x = hasTilt ? Math.sin(starExt * Math.PI) * 0.31 : 0.0;
  }
}

function applyHighLiftKinematics() {
  const hl = state.highLift;

  // 1. Trailing-Edge Slotted Fowler Flaps (axis.x > 0 -> -deg droops downward, + fowlerVec aft-translation!)
  const flapActive = hl.flapDeg > 0.15 || hl.fowlerFrac > 0.008;
  const flapRad = -THREE.MathUtils.degToRad(hl.flapDeg);
  for (const item of highLiftNodes.flaps) {
    item.node.visible = flapActive;
    if (flapActive) {
      _hlQuat.setFromAxisAngle(item.axis, flapRad);
      item.node.quaternion.copy(_hlQuat);
      item.node.position.copy(item.origin).addScaledVector(item.fowlerVec, hl.fowlerFrac);
    }
  }

  // 2. Leading-Edge Slats — translate FORWARD first along curved roller track before drooping!
  //    (Prevents the aft slat cove lip from rotating backward into the static wing leading edge!)
  const slatActive = hl.slatDeg > 0.15;
  const slatFrac = hl.maxSlatDeg > 0.1 ? Math.min(1.0, hl.slatDeg / hl.maxSlatDeg) : 0.0;
  const slatTransFrac = Math.pow(slatFrac, 0.68);
  const slatRotDeg = hl.slatDeg * Math.pow(slatFrac, 0.28);
  const slatRad = THREE.MathUtils.degToRad(slatRotDeg);
  for (const item of highLiftNodes.slats) {
    item.node.visible = slatActive;
    if (slatActive) {
      _hlQuat.setFromAxisAngle(item.axis, slatRad);
      item.node.quaternion.copy(_hlQuat);
      item.node.position.copy(item.origin).addScaledVector(item.slatVec, slatTransFrac);
    }
  }

  // 3. Multi-Panel Upper-Wing Spoilers (axis.x > 0 -> +deg raises aft edge upward; GND deploys inboard higher!)
  for (const item of highLiftNodes.spoilers) {
    const spDeg = item.role === "ground" ? hl.spGndDeg : hl.spFltDeg;
    item.node.visible = spDeg > 0.15;
    if (item.node.visible) {
      _hlQuat.setFromAxisAngle(item.axis, THREE.MathUtils.degToRad(spDeg));
      item.node.quaternion.copy(_hlQuat);
    }
  }

  // 4. Recessed Dark Structural Wing Coves & Spoiler Wing-Box Cavities (hidden at 0° clean cruise)
  if (highLiftNodes.coves) {
    highLiftNodes.coves.visible = flapActive || slatActive;
  }
  if (highLiftNodes.spoilerBays) {
    highLiftNodes.spoilerBays.visible = hl.spFltDeg > 0.25 || hl.spGndDeg > 0.25;
  }
}

function updateHighLiftReadoutDOM() {
  const af = state.airframeMap.get(state.selectedAirframe);
  const hlMeta = af?.highLift;
  const detents = hlMeta?.detents || [];
  const det = detents[state.highLift.detentIdx] || detents[0];
  const hlOut = document.getElementById("highLiftReadout");
  if (hlOut) {
    const slatPart = hlMeta?.hasSlats === false
      ? "SLATLESS"
      : `SLAT ${Math.round(state.highLift.slatDeg)}°`;
    hlOut.textContent = `${slatPart} · FLAP ${Math.round(state.highLift.flapDeg)}° · ${det?.usage || "CRUISE"}`;
  }

  const spOut = document.getElementById("spoilerReadout");
  if (spOut) {
    const labels = { ret: "RET", half: "1/2 SPD BRK", flt: "FLT DETENT", gnd: "GND LIFT DUMP" };
    const maxNow = Math.round(Math.max(state.highLift.spFltDeg, state.highLift.spGndDeg));
    spOut.textContent = `${labels[state.highLift.spoilerMode] || "RET"} · ${maxNow}°`;
  }
}

function selectFlapDetentIndex(idx, snapImmediate = false) {
  const af = state.airframeMap.get(state.selectedAirframe);
  const detents = af?.highLift?.detents || [];
  if (!detents.length) return;
  const clamped = Math.max(0, Math.min(detents.length - 1, idx));
  const det = detents[clamped];

  state.highLift.detentIdx = clamped;
  state.highLift.detentNorm = detents.length > 1 ? clamped / (detents.length - 1) : 0.0;
  state.highLift.targetSlatDeg = det.slatDeg;
  state.highLift.targetFlapDeg = det.flapDeg;
  state.highLift.targetFowler = det.fowler;

  if (snapImmediate || state.reducedMotion) {
    state.highLift.slatDeg = det.slatDeg;
    state.highLift.flapDeg = det.flapDeg;
    state.highLift.fowlerFrac = det.fowler;
    applyHighLiftKinematics();
  }

  document.querySelectorAll("#flapDetentRail .detent-btn").forEach((b, bIdx) => {
    const active = bIdx === clamped;
    b.classList.toggle("is-active", active);
    b.setAttribute("aria-checked", String(active));
  });
  updateHighLiftReadoutDOM();
}

function setSpoilerDetentMode(mode, snapImmediate = false) {
  const af = state.airframeMap.get(state.selectedAirframe);
  const maxFlt = af?.highLift?.maxSpoilerFltDeg ?? 35.0;
  const maxGnd = af?.highLift?.maxSpoilerGndDeg ?? 52.0;

  state.highLift.spoilerMode = mode;
  if (mode === "half") {
    state.highLift.targetSpFlt = maxFlt * 0.5;
    state.highLift.targetSpGnd = 0.0; // Inboard ground spoilers stay locked in flight speedbrake!
  } else if (mode === "flt") {
    state.highLift.targetSpFlt = maxFlt;
    state.highLift.targetSpGnd = maxFlt * 0.35;
  } else if (mode === "gnd") {
    state.highLift.targetSpFlt = maxGnd * 0.88;
    state.highLift.targetSpGnd = maxGnd;
  } else {
    state.highLift.spoilerMode = "ret";
    state.highLift.targetSpFlt = 0.0;
    state.highLift.targetSpGnd = 0.0;
  }

  if (snapImmediate || state.reducedMotion) {
    state.highLift.spFltDeg = state.highLift.targetSpFlt;
    state.highLift.spGndDeg = state.highLift.targetSpGnd;
    applyHighLiftKinematics();
  }

  document.querySelectorAll("#spoilerDetentRail .detent-btn").forEach((b) => {
    const active = b.dataset.sp === state.highLift.spoilerMode;
    b.classList.toggle("is-active", active);
    b.setAttribute("aria-checked", String(active));
  });
  updateHighLiftReadoutDOM();
}

function syncAirframeHighLiftSchedule(af, snapImmediate = false) {
  const rail = document.getElementById("flapDetentRail");
  const detents = af?.highLift?.detents || [];
  if (!rail || !detents.length) return;

  const maxSlat = Math.max(0, ...detents.map((d) => d.slatDeg));
  const maxFlap = Math.max(1, ...detents.map((d) => d.flapDeg));
  state.highLift.maxSlatDeg = maxSlat;
  state.highLift.maxFlapDeg = maxFlap;

  rail.innerHTML = "";
  const mappedIdx = Math.round(state.highLift.detentNorm * (detents.length - 1));

  detents.forEach((d, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "detent-btn";
    btn.setAttribute("role", "radio");
    btn.textContent = d.label;
    btn.title = `${af.highLift.system} · 档位 ${d.label}: SLAT ${d.slatDeg}° / FLAP ${d.flapDeg}° (${d.usage})`;
    btn.addEventListener("click", () => {
      aviationAudio.playCockpitClick(1.08);
      selectFlapDetentIndex(idx, false);
    });
    rail.appendChild(btn);
  });

  selectFlapDetentIndex(mappedIdx, snapImmediate);
  setSpoilerDetentMode(state.highLift.spoilerMode, snapImmediate);
}

function updateExteriorLightsFrame(elapsedSec) {
  if (!activeLightsRig) return;
  const isClay = state.atmosphere === "clay";
  activeLightsRig.group.visible = !isClay;

  const atmoMetrics = metarStage
    ? metarStage.getDerivedAtmosphereMetrics()
    : { isNightLike: state.atmosphere === "night", isGoldenLike: state.atmosphere === "golden", cabinEmissiveInt: 0.42, wetFactor: 0.0, tyndallBeamBoost: 1.0 };

  // Cabin Window Interior Lighting (CABIN toggle drives both UV emissive & 3D sculpted sapphire-glass windows!)
  const baseEmissive = atmoMetrics.cabinEmissiveInt;
  const cabinOn = !isClay && state.lights.cabin;
  if (activeFuselageMat) {
    activeFuselageMat.emissiveIntensity = cabinOn ? baseEmissive : 0.0;
  }
  if (activeWindowGlassMat) {
    activeWindowGlassMat.emissiveIntensity = cabinOn ? baseEmissive * 0.76 : 0.0;
  }
  if (activeWindowShadeMat) {
    activeWindowShadeMat.emissiveIntensity = cabinOn ? baseEmissive * 0.22 : 0.0;
  }

  if (isClay) return;

  const isNight = atmoMetrics.isNightLike;
  const isGolden = atmoMetrics.isGoldenLike;
  const tyndall = atmoMetrics.tyndallBeamBoost || 1.0;
  const envMult = (isNight ? 1.34 : (isGolden ? 1.10 : 0.96)) * Math.min(1.35, 0.92 + tyndall * 0.12);

  const t = state.flashPhaseOverride !== null ? state.flashPhaseOverride : elapsedSec;
  const rawStrobeP = state.reducedMotion && state.flashPhaseOverride === null
    ? 0.0
    : computeStrobePulse(t, activeLightsRig.isAirbus);
  const rawBeaconP = state.reducedMotion && state.flashPhaseOverride === null
    ? 0.65
    : computeBeaconPulse(t);

  const strobeP = state.lights.strobe ? rawStrobeP : 0.0;
  const beaconP = state.lights.beacon ? rawBeaconP : 0.0;

  // 1. White Anti-Collision Strobes (STROBE) — drive both physical xenon arc-tube lens & flash bloom!
  activeLightsRig.strobeSprites.forEach((sp) => {
    sp.material.opacity = strobeP;
    const sc = sp.userData.baseScale * (0.75 + 0.45 * strobeP) * envMult;
    sp.scale.set(sc, sc, 1);
  });
  activeLightsRig.strobeCoreMats?.forEach((cm) => {
    cm.emissiveIntensity = state.lights.strobe ? (0.14 + 3.8 * strobeP) : 0.04;
  });
  activeLightsRig.strobeLights.forEach((pl) => {
    pl.intensity = strobeP * (isNight ? 3.2 : 1.6);
  });

  // 2. Dorsal Spine & Ventral Belly Red Beacons (BEACON)
  activeLightsRig.beaconDomeMat.emissiveIntensity = state.lights.beacon
    ? 0.32 + 2.45 * beaconP
    : 0.05;
  activeLightsRig.beaconCrimsonSprites.forEach((sp) => {
    sp.material.opacity = beaconP * (isNight ? 0.86 : 0.94);
    const sc = sp.userData.baseScale * (0.74 + 0.46 * beaconP) * envMult;
    sp.scale.set(sc, sc, 1);
  });
  activeLightsRig.beaconHotSprites.forEach((sp) => {
    sp.material.opacity = beaconP;
    const sc = sp.userData.baseScale * (0.72 + 0.44 * beaconP) * envMult;
    sp.scale.set(sc, sc, 1);
  });
  activeLightsRig.beaconLights.forEach((pl) => {
    pl.intensity = beaconP * (isNight ? 3.1 : 1.65);
  });

  // 3. Steady Nav Position Lights & Flush Horizontal-Stabilizer Tail Fin Floodlights (NAV & LOGO)
  activeLightsRig.navLogoGroup.visible = state.lights.navLogo;
  activeLightsRig.navCoreMats?.forEach((cm) => {
    cm.emissiveIntensity = state.lights.navLogo ? (isNight ? 1.9 : 1.3) : 0.08;
  });
  if (state.lights.navLogo) {
    activeLightsRig.navSprites.forEach((sp, i) => {
      sp.material.opacity = i === 2 ? (isNight ? 0.94 : 0.76) : (isNight ? 0.98 : 0.86);
      const sc = sp.userData.baseScale * (isNight ? 1.12 : 0.92);
      sp.scale.set(sc, sc, 1);
    });
    if (activeLightsRig.tailApexLight) {
      activeLightsRig.tailApexLight.intensity = isNight ? 0.42 : (isGolden ? 0.14 : 0.0);
    }
    const logoInt = isNight ? 2.15 : (isGolden ? 0.55 : 0.0);
    const logoLampOp = isNight ? 0.82 : (isGolden ? 0.32 : 0.0);
    activeLightsRig.logoLights.forEach((sl) => { sl.intensity = logoInt; });
    activeLightsRig.logoLamps.forEach((sp) => {
      sp.material.opacity = logoLampOp;
      const sc = sp.userData.baseScale * (isNight ? 1.08 : 0.85);
      sp.scale.set(sc, sc, 1);
    });
  }

  // 4. Wing-Root Slat Leading-Edge High-Intensity Landing Projectors (LAND + METAR Fog/Rain Tyndall Scatter!)
  activeLightsRig.wingLandingGroup.visible = state.lights.landing;
  activeLightsRig.landCoreMats?.forEach((cm) => {
    cm.emissiveIntensity = state.lights.landing ? (isNight ? 2.8 : 1.8) : 0.06;
  });
  if (state.lights.landing) {
    const beamOp = Math.min(0.84, (isNight ? 0.50 : (isGolden ? 0.24 : 0.14)) * tyndall);
    activeLightsRig.landingCones.forEach((c) => { c.material.opacity = beamOp; });
    activeLightsRig.landingLamps.forEach((l) => {
      const sc = l.userData.baseScale * (isNight ? 1.22 : 1.02) * Math.min(1.35, 0.9 + 0.15 * tyndall);
      l.scale.set(sc, sc, 1);
    });
    activeLightsRig.landingWashLight.intensity = (isNight ? 1.55 : 0.85) * Math.min(1.5, 0.88 + 0.2 * tyndall);
  }

  // 5. Nose-Gear Strut-Mounted Taxi & Takeoff Light (NOSE)
  //    Authentic gear-up proximity switch: cuts OFF completely when retracted (pos <= 0.34),
  //    and tracks the exact rotated NoseGear strut lamp coordinates during transit & downlock!
  const noseGearFade = smoothStage(state.gear.pos, 0.34, 0.82);
  const noseVisible = state.lights.nose && noseGearFade > 0.02;
  activeLightsRig.noseTaxiGroup.visible = noseVisible;
  if (noseVisible) {
    if (gearNodes.nose) {
      const npBase = gearNodes.nose.position;
      const rx = gearNodes.nose.rotation.x; // 1.50 rad retracted -> 0.0 rad deployed
      const strutOffY = -0.105;
      const strutOffZ = 0.026;
      // Rotate local lamp offset around X axis to stay physically bolted onto NoseGear shock strut!
      const ly = strutOffY * Math.cos(rx) - strutOffZ * Math.sin(rx);
      const lz = strutOffY * Math.sin(rx) + strutOffZ * Math.cos(rx);
      activeLightsRig.noseTaxiGroup.position.set(npBase.x, npBase.y + ly, npBase.z + lz);
      activeLightsRig.noseTaxiGroup.rotation.x = rx;
    } else if (activeLightsRig.taxiNoseFallback) {
      const fb = activeLightsRig.taxiNoseFallback;
      activeLightsRig.noseTaxiGroup.position.set(fb[0], fb[1], fb[2]);
      activeLightsRig.noseTaxiGroup.rotation.x = 0;
    }
    const np = activeLightsRig.noseProj;
    np.cone.material.opacity = Math.min(0.82, (isNight ? 0.48 : (isGolden ? 0.22 : 0.13)) * tyndall * noseGearFade);
    const nSc = np.lamp.userData.baseScale * (isNight ? 1.18 : 0.96) * noseGearFade;
    np.lamp.scale.set(nSc, nSc, 1);
    activeLightsRig.noseWashLight.intensity = (isNight ? 1.25 : 0.72) * noseGearFade;
  }

  // 6. Forward-Fuselage Wing & Engine Ice-Inspection Floodlights (WING)
  activeLightsRig.wingInspectGroup.visible = state.lights.wing;
  if (state.lights.wing) {
    const wConeOp = Math.min(0.72, (isNight ? 0.34 : (isGolden ? 0.20 : 0.11)) * tyndall);
    const wLightInt = isNight ? 1.50 : (isGolden ? 0.85 : 0.45);
    activeLightsRig.wingCones.forEach((c) => { c.material.opacity = wConeOp; });
    activeLightsRig.wingLights.forEach((l) => { l.intensity = wLightInt; });
  }

  // 7. Engine Exhaust Core Glow & Contrails proportional to Left / Right N1%
  const leftRatio = Math.max(0, state.engines.n1Left / CRUISE_N1);
  const rightRatio = Math.max(0, state.engines.n1Right / CRUISE_N1);
  const shimmer = 0.94 + 0.06 * Math.sin(elapsedSec * 23.0);

  if (activeLightsRig.contrails.left) {
    activeLightsRig.contrails.left.material.opacity = 0.10 * leftRatio;
    activeLightsRig.contrails.left.visible = leftRatio > 0.12;
  }
  if (activeLightsRig.contrails.right) {
    activeLightsRig.contrails.right.material.opacity = 0.10 * rightRatio;
    activeLightsRig.contrails.right.visible = rightRatio > 0.12;
  }

  const updateEngSide = (items, ratio, masterOn) => {
    const heat = masterOn ? Math.pow(ratio, 1.3) : Math.pow(ratio, 2.2) * 0.35;
    items.forEach(({ core, plume, baseScale }) => {
      core.visible = heat > 0.02;
      plume.visible = heat > 0.02;
      core.material.opacity = heat * (isNight ? 0.58 : 0.36) * shimmer;
      const sc = baseScale * (0.75 + 0.35 * heat);
      core.scale.set(sc, sc, 1);
      plume.material.opacity = heat * (isNight ? 0.28 : 0.14) * shimmer;
      plume.scale.set(1, 1, 0.45 + 0.55 * heat);
    });
  };
  updateEngSide(activeLightsRig.engineExhausts.left, leftRatio, state.engines.leftMaster);
  updateEngSide(activeLightsRig.engineExhausts.right, rightRatio, state.engines.rightMaster);

  // 8. Tailcone APU Exhaust Core & Shimmer Plume (APU)
  const apuRatio = state.apu.rpm / 100.0;
  activeLightsRig.apuGroup.visible = apuRatio > 0.02;
  if (apuRatio > 0.02) {
    const apuShim = 0.90 + 0.10 * Math.sin(elapsedSec * 31.0);
    activeLightsRig.apuCore.material.opacity = apuRatio * (isNight ? 0.78 : 0.56) * apuShim;
    const asc = activeLightsRig.apuCore.userData.baseScale * (0.65 + 0.45 * apuRatio);
    activeLightsRig.apuCore.scale.set(asc, asc, 1);
    activeLightsRig.apuCone.material.opacity = apuRatio * (isNight ? 0.42 : 0.26) * apuShim;
    activeLightsRig.apuCone.scale.set(1, 1, 0.4 + 0.6 * apuRatio);
    activeLightsRig.apuLight.intensity = apuRatio * (isNight ? 1.15 : 0.65) * apuShim;
  }
}

async function refreshCurrentModelMaterial(preloadedMaps = null, preloadedLivery = null) {
  if (!currentModelRoot || !state.currentVariant) return;
  const variant = state.currentVariant;
  const af = state.airframeMap.get(variant.airframe);
  const isClay = state.atmosphere === "clay";
  const [pbrMaps, gearMats, decalPair] = await Promise.all([
    preloadedMaps ? Promise.resolve(preloadedMaps) : loadAirframePBRMaps(variant.airframe),
    loadSharedGearPBRMaterials(),
    !isClay && variant.decal3D ? build3DTitleDecalTextures(variant, af) : Promise.resolve(null),
  ]);

  const baseMap = isClay
    ? pbrMaps.whiteTex
    : (preloadedLivery || (await getLiveryTexture(variant)));

  const atmoMetrics = metarStage
    ? metarStage.getDerivedAtmosphereMetrics()
    : { cabinEmissiveInt: 0.42, wetFactor: 0.0 };
  const wet = isClay ? 0.0 : (atmoMetrics.wetFactor || 0.0);
  const emInt = atmoMetrics.cabinEmissiveInt;
  const hasOrm = Boolean(pbrMaps.ormMap);
  const physMat = new THREE.MeshPhysicalMaterial({
    map: baseMap,
    normalMap: pbrMaps.normalMap || null,
    normalScale: new THREE.Vector2(0.85, 0.85),
    aoMap: pbrMaps.ormMap || null,
    aoMapIntensity: 0.86,
    roughness: isClay ? 0.34 : Math.max(0.08, 0.21 - wet * 0.11),
    metalness: isClay ? 0.04 : 0.06,
    clearcoat: isClay ? 0.32 : Math.min(1.0, 0.86 + wet * 0.14),
    clearcoatRoughness: Math.max(0.02, 0.085 - wet * 0.055),
    envMapIntensity: 1.24 + wet * 0.28,
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 1,
    emissiveMap: pbrMaps.emissiveMap,
    emissive: new THREE.Color(0xFFFFFF),
    emissiveIntensity: (!isClay && state.lights.cabin) ? emInt : 0.0,
  });
  activeFuselageMat = physMat;

  const winGlassMat = new THREE.MeshPhysicalMaterial({
    name: "AirframePBR_WindowGlass",
    color: isClay ? new THREE.Color(0xC5CED5) : new THREE.Color(0x0B1420),
    metalness: isClay ? 0.05 : 0.18,
    roughness: isClay ? 0.28 : 0.025,
    clearcoat: isClay ? 0.28 : 1.0,
    clearcoatRoughness: 0.02,
    envMapIntensity: isClay ? 0.95 : 2.08,
    emissive: new THREE.Color(0xFFC67A),
    emissiveIntensity: (!isClay && state.lights.cabin) ? (emInt * 0.76) : 0.0,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
  });
  activeWindowGlassMat = winGlassMat;

  const cockpitGlassMat = new THREE.MeshPhysicalMaterial({
    name: "AirframePBR_CockpitGlass",
    color: isClay ? new THREE.Color(0xBCC6CE) : new THREE.Color(0x07101B),
    metalness: isClay ? 0.05 : 0.24,
    roughness: isClay ? 0.24 : 0.02,
    clearcoat: isClay ? 0.30 : 1.0,
    clearcoatRoughness: 0.015,
    envMapIntensity: isClay ? 1.0 : 2.35,
    emissive: new THREE.Color(0x3A6E82),
    emissiveIntensity: (!isClay && state.lights.cabin) ? (emInt * 0.26) : 0.0,
    polygonOffset: true,
    polygonOffsetFactor: -3,
    polygonOffsetUnits: -3,
  });

  const winShadeMat = new THREE.MeshPhysicalMaterial({
    name: "AirframePBR_WindowShade",
    color: isClay ? new THREE.Color(0xE1E5E8) : new THREE.Color(0xDFD9CE),
    metalness: 0.02,
    roughness: 0.56,
    clearcoat: 0.16,
    emissive: new THREE.Color(0xFFB868),
    emissiveIntensity: (!isClay && state.lights.cabin) ? (emInt * 0.22) : 0.0,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
  });
  activeWindowShadeMat = winShadeMat;

  const doorRedMat = new THREE.MeshPhysicalMaterial({
    name: "AirframePBR_DoorStencil",
    color: isClay ? new THREE.Color(0xCBD2D8) : new THREE.Color(0xC62626),
    metalness: 0.05,
    roughness: 0.34,
    clearcoat: 0.62,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
  });

  const makeDecalMat = (sideTex) =>
    new THREE.MeshPhysicalMaterial({
      map: sideTex,
      transparent: true,
      alphaTest: 0.015,
      depthWrite: false,
      roughness: 0.17,
      metalness: 0.06,
      clearcoat: 0.92,
      clearcoatRoughness: 0.07,
      envMapIntensity: 1.26,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
    });
  const portDecalMat = decalPair ? makeDecalMat(decalPair.port) : null;
  const starDecalMat = decalPair ? makeDecalMat(decalPair.starboard) : null;

  currentModelRoot.traverse((node) => {
    if (!node.isMesh) return;
    if (
      node.userData?.isLightFixture ||
      node.parent?.name?.includes("ExteriorAviationLights") ||
      node.parent?.parent?.name?.includes("ExteriorAviationLights")
    ) {
      return;
    }
    const matName = node.material?.name || "";
    const afKey = node.userData?.airframeMatKey || (matName.startsWith("AirframePBR_") ? matName : null);
    if (afKey) {
      node.userData.airframeMatKey = afKey;
      if (afKey === "AirframePBR_WindowGlass") {
        const isCockpitNode =
          node.name === "Airframe3DCockpitAndProbes" ||
          node.parent?.name === "Airframe3DCockpitAndProbes";
        node.material = isCockpitNode ? cockpitGlassMat : winGlassMat;
        return;
      }
      if (afKey === "AirframePBR_WindowShade") {
        node.material = winShadeMat;
        return;
      }
      if (afKey === "AirframePBR_DoorStencil") {
        node.material = doorRedMat;
        return;
      }
      if (afKey === "AirframePBR_TitleDecalPort") {
        node.visible = Boolean(portDecalMat);
        if (portDecalMat) node.material = portDecalMat;
        return;
      }
      if (afKey === "AirframePBR_TitleDecalStarboard") {
        node.visible = Boolean(starDecalMat);
        if (starDecalMat) node.material = starDecalMat;
        return;
      }
    }
    if (matName.startsWith("RotorPBR_")) {
      node.userData.origRotorMat = node.material;
      const envIntMap = {
        RotorPBR_TitaniumBlades:  1.65,
        RotorPBR_BrushedTitanium: 1.42,
        RotorPBR_InletDiffuser:   1.38,
        RotorPBR_CarbonBlade:     1.14,
        RotorPBR_SpinnerCone:     1.06,
        RotorPBR_WhiteSpiral:     0.96,
        RotorPBR_AcousticBarrel:  0.58,
        RotorPBR_AcousticDuct:    0.18,
      };
      node.material.envMapIntensity = envIntMap[matName] ?? 1.35;
      if (
        matName === "RotorPBR_InletDiffuser" ||
        matName === "RotorPBR_AcousticBarrel" ||
        matName === "RotorPBR_AcousticDuct" ||
        matName === "RotorPBR_BrushedTitanium"
      ) {
        node.material.side = THREE.DoubleSide;
      }
      if (
        node.name === "Airframe3DWindowsDoors" ||
        node.parent?.name === "Airframe3DWindowsDoors" ||
        node.name === "Airframe3DCockpitAndProbes" ||
        node.parent?.name === "Airframe3DCockpitAndProbes"
      ) {
        node.material.polygonOffset = true;
        node.material.polygonOffsetFactor = -2;
        node.material.polygonOffsetUnits = -2;
      }
      return;
    }
    if (node.userData?.origRotorMat) {
      node.material = node.userData.origRotorMat;
      return;
    }
    // Apply CC0 Open-Source Ribbed Tire Rubber, Forged Wheel Rim/Carbon Brake, Hard-Chrome Oleo & Forged Strut PBR!
    const gearKey = node.userData?.gearMatKey || (matName.startsWith("GearPBR_") ? matName : null);
    if (gearKey && gearMats[gearKey]) {
      node.userData.gearMatKey = gearKey;
      node.material = gearMats[gearKey];
      return;
    }
    // Ensure uv1 exists for Three.js aoMap sampling if needed
    if (pbrMaps.ormMap && node.geometry && !node.geometry.attributes.uv1 && node.geometry.attributes.uv) {
      node.geometry.setAttribute("uv1", node.geometry.attributes.uv);
    }
    node.material = physMat;
  });
}

function glideCameraToPreset(preset) {
  const af = state.airframeMap.get(state.selectedAirframe);
  const isNarrow = ["A320", "A321", "A319", "A223", "B738", "B739", "B752", "C919", "E190", "CRJ9", "AT72"].includes(af?.code);
  const dScale = isNarrow ? 0.88 : 1.0;
  const tip = af?.lights?.navPort || af?.portWingtip || [2.1, 0.15, -0.4];

  const presets = {
    hero:    { pos: [6.75 * dScale, 1.48 * dScale, 4.65 * dScale],  target: [0.0, 0.06, -0.04] },
    front:   { pos: [0.0, 0.05, 5.15 * dScale],                     target: [0.0, -0.05, 0.35] },
    profile: { pos: [8.40 * dScale, 0.22, 0.0],                     target: [0.0, 0.08, 0.0] },
    wing:    { pos: [3.12 * dScale, 1.06 * dScale, -2.48 * dScale], target: [1.02 * dScale, -0.03, -0.18 * dScale] },
    tail:    { pos: [2.95 * dScale, 0.68, -2.52 * dScale],          target: [0.0, 0.38, -1.66 * dScale] },
    wingtip: { pos: [tip[0] + 0.92, tip[1] + 0.34, tip[2] + 0.98],  target: [tip[0] * 0.96, tip[1] + 0.10, tip[2] - 0.08] },
    engine:  { pos: [1.95 * dScale, 0.02, 2.58 * dScale],           target: [0.54 * dScale, -0.20, 0.56 * dScale] },
    gear:    { pos: [2.48 * dScale, -0.44, 2.65 * dScale],          target: [0.05 * dScale, -0.26, 0.20] },
    top:     { pos: [2.10 * dScale, 5.80 * dScale, 2.65 * dScale],  target: [0.0, 0.12, 0.18] },
  };

  const p = presets[preset] || presets.hero;
  if (state.reducedMotion) {
    camera.position.set(...p.pos);
    controls.target.set(...p.target);
    controls.update();
    return;
  }

  cameraAnim = {
    startPos: camera.position.clone(),
    endPos: new THREE.Vector3(...p.pos),
    startTarget: controls.target.clone(),
    endTarget: new THREE.Vector3(...p.target),
    elapsed: 0,
    duration: 0.42,
  };
}

// ---------------------------------------------------------------------------
// Flight Deck Panel Synchronization & 60/120fps Simulation Step
// ---------------------------------------------------------------------------
let lastCockpitDomSignature = "";

function syncCockpitDOM(force = false) {
  const prof = getAircraftFcomProfile(state.selectedAirframe);
  // 1. Landing Gear Annunciators & Lever
  const gearState = state.gear.pos <= 0.008 ? "up" : (state.gear.pos >= 0.992 ? "down" : "transit");
  const leverPos = state.gear.targetDown ? "down" : "up";

  // 2. Engine 1 & Engine 2 Korry Modes & FCOM Multi-Spool EICAS Telemetry
  const simL = state.engSim.left;
  const simR = state.engSim.right;
  const engMode = (master, sim) => {
    if (!master) return "off";
    return sim.phase === "RUN" ? "run" : "start";
  };
  const e1Mode = engMode(state.engines.leftMaster, simL);
  const e2Mode = engMode(state.engines.rightMaster, simR);
  const n1LText = `${state.engines.n1Left.toFixed(1)}%`;
  const n1RText = `${state.engines.n1Right.toFixed(1)}%`;

  const activeSim = simL.phase !== "RUN" && simL.phase !== "OFF" ? simL : simR;
  const hdrText = (activeSim.phase !== "RUN" && activeSim.phase !== "OFF")
    ? `${activeSim.phase} · ${Math.min(prof.startSec, Math.round(activeSim.elapsed))}s/${prof.startSec}s`
    : `EICAS · ${state.thrustMode === "idle" ? "GND IDLE" : "CRZ THR"}`;
  const maxN2 = Math.round(Math.max(simL.n2, simR.n2));
  const maxEgt = Math.round(Math.max(simL.egt, simR.egt));
  const coreDetailText = `N2 ${maxN2}% · EGT ${maxEgt}°C`;

  // 3. APU Korry Mode & FCOM Timed Status
  const apuMode = !state.apu.master ? "off" : (state.apuSim.phase === "AVAIL" ? "avail" : "start");
  const apuText = !state.apu.master
    ? (state.apu.rpm > 1.5 ? `APU COOLDOWN ${Math.round(state.apu.rpm)}%` : "APU OFF")
    : (apuMode === "avail"
        ? "APU AVAIL · 100%"
        : `APU ${state.apuSim.phase} ${Math.round(state.apu.rpm)}% (${Math.round(state.apuSim.elapsed)}/${prof.apuStartSec}s)`);

  const sig = `${gearState}|${leverPos}|${e1Mode}|${e2Mode}|${n1LText}|${n1RText}|${hdrText}|${coreDetailText}|${apuMode}|${apuText}`;
  if (!force && sig === lastCockpitDomSignature) return;
  lastCockpitDomSignature = sig;

  const annEl = document.getElementById("gearAnnunciators");
  const levEl = document.getElementById("gearLeverBtn");
  if (annEl) annEl.dataset.gear = gearState;
  if (levEl) {
    levEl.dataset.pos = leverPos;
    levEl.setAttribute("aria-pressed", String(state.gear.targetDown));
  }

  const updateEngKorry = (btnId, topId, botId, mode, master) => {
    const btn = document.getElementById(btnId);
    const top = document.getElementById(topId);
    const bot = document.getElementById(botId);
    if (!btn) return;
    btn.dataset.mode = mode;
    btn.setAttribute("aria-pressed", String(master));
    if (top) top.textContent = mode === "start" ? "START" : "RUN";
    if (bot) bot.textContent = master ? "ON" : "OFF";
  };
  updateEngKorry("eng1MasterBtn", "eng1TopLegend", "eng1BotLegend", e1Mode, state.engines.leftMaster);
  updateEngKorry("eng2MasterBtn", "eng2TopLegend", "eng2BotLegend", e2Mode, state.engines.rightMaster);

  const hdrEl = document.getElementById("eicasPhaseHdr");
  const coreEl = document.getElementById("eicasCoreDetail");
  if (hdrEl) hdrEl.textContent = hdrText;
  if (coreEl) coreEl.textContent = coreDetailText;

  const e1ValEl = document.getElementById("eicasN1Left");
  const e2ValEl = document.getElementById("eicasN1Right");
  if (e1ValEl) {
    e1ValEl.textContent = n1LText;
    e1ValEl.style.color = e1Mode === "run" ? "#30F284" : (state.engines.n1Left > 0.4 ? "#FFB627" : "#6E8291");
  }
  if (e2ValEl) {
    e2ValEl.textContent = n1RText;
    e2ValEl.style.color = e2Mode === "run" ? "#30F284" : (state.engines.n1Right > 0.4 ? "#FFB627" : "#6E8291");
  }

  const apuBtn = document.getElementById("apuMasterBtn");
  const apuTop = document.getElementById("apuTopLegend");
  const apuBot = document.getElementById("apuBotLegend");
  const apuSub = document.getElementById("eicasApuStatus");
  if (apuBtn) {
    apuBtn.dataset.mode = apuMode;
    apuBtn.setAttribute("aria-pressed", String(state.apu.master));
  }
  if (apuTop) apuTop.textContent = apuMode === "start" ? "START" : "AVAIL";
  if (apuBot) apuBot.textContent = state.apu.master ? "ON" : "OFF";
  if (apuSub) {
    apuSub.textContent = apuText;
    apuSub.classList.toggle("is-avail", apuMode === "avail");
    apuSub.classList.toggle("is-start", apuMode === "start");
  }
}

function stepSingleEngineFcom(sim, masterOn, simDt, prof) {
  const targetRunN1 = state.thrustMode === "idle" ? prof.idleN1 : prof.cruiseN1;
  const targetRunN2 = state.thrustMode === "idle" ? 61.5 : 91.4;
  const targetRunEgt = state.thrustMode === "idle" ? 415 : 542;

  if (state.reducedMotion) {
    sim.n1 = masterOn ? targetRunN1 : 0.0;
    sim.n2 = masterOn ? targetRunN2 : 0.0;
    sim.egt = masterOn ? targetRunEgt : 24.0;
    sim.phase = masterOn ? "RUN" : "OFF";
    sim.combusting = masterOn;
    sim.elapsed = masterOn ? prof.startSec : 0.0;
    return sim.n1;
  }

  if (masterOn) {
    if (sim.phase === "OFF" || sim.phase === "SPOOL DOWN") {
      // Resume start sequence from current residual N2 fraction
      sim.elapsed = Math.min(0.45, (sim.n2 / 60.0) * 0.45) * prof.startSec;
      sim.phase = prof.starter === "electric"
        ? "VFSG START"
        : (prof.starter === "bowed_dry_crank" ? "DRY CRANK" : "SAV OPEN");
    }

    if (sim.phase !== "RUN") {
      sim.elapsed += simDt;
      const u = Math.min(1.0, sim.elapsed / prof.startSec);
      const isBowed = prof.starter === "bowed_dry_crank";
      const ignU = isBowed ? 0.34 : 0.22;
      const lightU = isBowed ? 0.44 : 0.32;

      if (u < 0.14) {
        sim.phase = prof.starter === "electric" ? "VFSG START" : (isBowed ? "DRY CRANK" : "SAV OPEN");
        sim.n2 = (u / 0.14) * 16.5;
        sim.n1 = (u / 0.14) * 2.4;
        sim.egt = 28 + (u / 0.14) * 14;
        sim.combusting = false;
      } else if (u < ignU) {
        sim.phase = isBowed ? "DRY CRANK" : "MOTORING";
        const k = (u - 0.14) / (ignU - 0.14);
        sim.n2 = 16.5 + k * 7.8; // LEAP/GTF bowed-rotor dry-crank plateau ~24.3% N2
        sim.n1 = 2.4 + k * 2.6;
        sim.egt = 42 + k * 10;
        sim.combusting = false;
      } else if (u < lightU) {
        sim.phase = "IGNITION";
        const k = (u - ignU) / (lightU - ignU);
        sim.n2 = 24.3 + k * 3.5;
        sim.n1 = 5.0 + k * 1.8;
        sim.egt = 52 + k * 48;
        sim.combusting = false;
      } else if (u < 0.64) {
        sim.phase = "LIGHT-OFF";
        const k = (u - lightU) / (0.64 - lightU);
        sim.n2 = 27.8 + k * 23.5;
        sim.n1 = 6.8 + Math.pow(k, 1.2) * (prof.idleN1 * 0.64 - 6.8);
        sim.egt = 100 + Math.sin(k * Math.PI * 0.85) * 535; // Realistic start EGT peak ~635°C!
        sim.combusting = true;
      } else if (u < 0.84) {
        sim.phase = "STARTER CUT";
        const k = (u - 0.64) / 0.20;
        sim.n2 = 51.3 + k * 8.2;
        sim.n1 = prof.idleN1 * (0.64 + 0.28 * k);
        sim.egt = 615 - k * 175;
        sim.combusting = true;
      } else if (u < 1.0) {
        sim.phase = "IDLE STAB";
        const k = (u - 0.84) / 0.16;
        sim.n2 = 59.5 + k * 2.0;
        sim.n1 = prof.idleN1 * (0.92 + 0.08 * k);
        sim.egt = 440 - k * 25;
        sim.combusting = true;
      } else {
        sim.phase = "RUN";
        sim.combusting = true;
      }
    }

    if (sim.phase === "RUN") {
      // Smooth turbofan spool response between Ground Idle (~20% N1) & Cruise/Takeoff (~86% N1)
      const slew = (cur, tgt, rate) =>
        cur < tgt ? Math.min(tgt, cur + simDt * rate) : Math.max(tgt, cur - simDt * rate);
      sim.n1 = slew(sim.n1, targetRunN1, 13.5);
      sim.n2 = slew(sim.n2, targetRunN2, 9.5);
      sim.egt = slew(sim.egt, targetRunEgt, 38.0);
      sim.combusting = true;
    }
  } else {
    sim.combusting = false;
    if (sim.n1 > 0.15 || sim.n2 > 0.25) {
      sim.phase = "SPOOL DOWN";
      const tau = Math.max(4.0, prof.stopSec / 3.9);
      const decay = Math.exp(-simDt / tau);
      sim.n1 *= decay;
      sim.n2 *= Math.exp(-simDt / (tau * 0.86));
      sim.egt = 26 + (sim.egt - 26) * Math.exp(-simDt / (tau * 1.4));
    } else {
      sim.n1 = 0.0;
      sim.n2 = 0.0;
      sim.egt = Math.max(26, sim.egt - simDt * 8.0);
      sim.phase = "OFF";
      sim.elapsed = 0.0;
    }
  }
  return sim.n1;
}

function stepAircraftSystems(dt) {
  const af = state.airframeMap.get(state.selectedAirframe);
  const prof = getAircraftFcomProfile(state.selectedAirframe);
  const simDt = dt * state.timeScale;

  // 1. Fact-Researched FCOM Hydraulic Landing Gear Cycle (`prof.gearExtSec` / `prof.gearRetSec`)
  if (!state.gear.frozenOverride) {
    const gearTarget = state.gear.targetDown ? 1.0 : 0.0;
    if (Math.abs(state.gear.pos - gearTarget) > 0.0005) {
      const cycleSec = state.gear.targetDown ? prof.gearExtSec : prof.gearRetSec;
      const rate = state.reducedMotion ? 20.0 : (1.0 / cycleSec);
      if (state.gear.pos < gearTarget) {
        state.gear.pos = Math.min(1.0, state.gear.pos + simDt * rate);
      } else {
        state.gear.pos = Math.max(0.0, state.gear.pos - simDt * rate);
      }
      applyLandingGearKinematics(state.gear.pos);
    }
  }

  // 2. Fact-Researched FCOM Left & Right Engine Multi-Spool Start, Thrust & Coast-Down
  state.engines.n1Left = stepSingleEngineFcom(state.engSim.left, state.engines.leftMaster, simDt, prof);
  state.engines.n1Right = stepSingleEngineFcom(state.engSim.right, state.engines.rightMaster, simDt, prof);

  // Spin 3D Sculpted Turbofan / 6-Blade Scimitar Turboprop Rotor Disks proportional to live N1%!
  if (!state.reducedMotion) {
    const wScale = prof.family === "TURBOPROP" ? 19.0 : 23.0;
    const wLeft = (state.engines.n1Left / prof.cruiseN1) * wScale;
    const wRight = (state.engines.n1Right / prof.cruiseN1) * wScale;
    for (const rNode of leftRotors) rNode.rotation.z += dt * wLeft;
    for (const rNode of rightRotors) rNode.rotation.z += dt * wRight;
  }

  // 3. Fact-Researched Tailcone APU FCOM Start (`prof.apuStartSec`) & Cooldown (`prof.apuStopSec`)
  if (state.apu.master) {
    if (state.reducedMotion) {
      state.apu.rpm = 100.0;
      state.apuSim.phase = "AVAIL";
      state.apuSim.elapsed = prof.apuStartSec;
    } else if (state.apuSim.phase !== "AVAIL") {
      state.apuSim.elapsed += simDt;
      const u = Math.min(1.0, state.apuSim.elapsed / prof.apuStartSec);
      if (u < 0.16) {
        state.apuSim.phase = "FLAP OPEN";
        state.apu.rpm = (u / 0.16) * 3.5;
      } else if (u < 0.34) {
        state.apuSim.phase = "IGNITION";
        state.apu.rpm = 3.5 + ((u - 0.16) / 0.18) * 24.5;
      } else if (u < 0.94) {
        state.apuSim.phase = "ACCEL";
        state.apu.rpm = 28.0 + ((u - 0.34) / 0.60) * 68.0;
      } else if (u < 1.0) {
        state.apuSim.phase = "SELF-TEST";
        state.apu.rpm = 96.0 + ((u - 0.94) / 0.06) * 4.0;
      } else {
        state.apuSim.phase = "AVAIL";
        state.apu.rpm = 100.0;
      }
    }
  } else {
    state.apuSim.elapsed = 0.0;
    if (state.apu.rpm > 0.25) {
      state.apuSim.phase = "COOLDOWN";
      const apuRate = state.reducedMotion ? 1000.0 : (100.0 / prof.apuStopSec);
      state.apu.rpm = Math.max(0.0, state.apu.rpm - simDt * apuRate);
    } else {
      state.apu.rpm = 0.0;
      state.apuSim.phase = "OFF";
    }
  }

  // 4. High-Lift Flaps/Slats Hydraulic Ballscrew Actuator & Fast Electro-Hydraulic Spoilers
  const hl = state.highLift;
  const slewTo = (cur, tgt, rate) =>
    Math.abs(cur - tgt) <= 0.002
      ? tgt
      : (cur < tgt ? Math.min(tgt, cur + simDt * rate) : Math.max(tgt, cur - simDt * rate));

  const degRate = (af?.highLift?.transitDegPerSec || 2.3);
  const fowlerRate = degRate / Math.max(12.0, hl.maxFlapDeg * 0.72);
  const spRate = 34.0; // Spoilers deploy rapidly (~1.2–1.5s full stroke)

  const prevSlat = hl.slatDeg;
  const prevFlap = hl.flapDeg;
  const prevSpF = hl.spFltDeg;
  const prevSpG = hl.spGndDeg;

  hl.slatDeg = slewTo(hl.slatDeg, hl.targetSlatDeg, degRate * 1.15);
  hl.flapDeg = slewTo(hl.flapDeg, hl.targetFlapDeg, degRate);
  hl.fowlerFrac = slewTo(hl.fowlerFrac, hl.targetFowler, fowlerRate);
  hl.spFltDeg = slewTo(hl.spFltDeg, hl.targetSpFlt, spRate);
  hl.spGndDeg = slewTo(hl.spGndDeg, hl.targetSpGnd, spRate * 1.1);

  const hlMoved =
    Math.abs(hl.slatDeg - prevSlat) > 0.001 ||
    Math.abs(hl.flapDeg - prevFlap) > 0.001 ||
    Math.abs(hl.spFltDeg - prevSpF) > 0.001 ||
    Math.abs(hl.spGndDeg - prevSpG) > 0.001;
  if (hlMoved) {
    applyHighLiftKinematics();
    updateHighLiftReadoutDOM();
  }

  // 5. Feed Real-Time Telemetry into 28-Stem Open-Source Hybrid Aviation Acoustic Engine
  const wxMetrics = metarStage ? metarStage.getDerivedAtmosphereMetrics() : { windKt: 10, rainIntensity: 0 };
  const gearStateCode = state.gear.pos <= 0.008 ? "UP" : (state.gear.pos >= 0.992 ? "DOWN" : "TRANSIT");
  const flapMoving = Math.abs(hl.slatDeg - hl.targetSlatDeg) > 0.08 || Math.abs(hl.flapDeg - hl.targetFlapDeg) > 0.08;
  aviationAudio.updateFrame(dt, {
    airframeCode: state.selectedAirframe,
    engLeft: state.engSim.left,
    engRight: state.engSim.right,
    apu: { rpm: state.apu.rpm, phase: state.apuSim.phase },
    gearState: gearStateCode,
    gearPos: state.gear.pos,
    highLiftMoving: flapMoving,
    flapNorm: hl.maxFlapDeg > 0 ? hl.flapDeg / hl.maxFlapDeg : 0,
    spoilerNorm: Math.max(hl.spFltDeg, hl.spGndDeg) / 52.0,
    windKt: wxMetrics.windKt,
    rainIntensity: wxMetrics.rainIntensity,
  });

  syncCockpitDOM(false);
}

function renderFrame() {
  const dt = Math.min(0.05, clock.getDelta());
  const t = clock.elapsedTime;

  stepAircraftSystems(dt);

  if (!state.reducedMotion) {
    // Gentle stratospheric cruise float + subtle METAR gust buffet when wind > 24kt
    const gustKt = metarStage?.parsed?.gustKt || 0;
    const gustAmp = gustKt > 24 ? 0.008 * Math.min(1, (gustKt - 20) / 28) : 0.0;
    aircraftGroup.position.y = Math.sin(t * 0.9) * 0.020 + Math.sin(t * 3.7) * gustAmp;
  }

  if (metarStage) {
    metarStage.updateFrame(dt, t, camera, state.reducedMotion);
  }

  updateExteriorLightsFrame(t);

  if (cameraAnim) {
    cameraAnim.elapsed += dt;
    const raw = Math.min(1, cameraAnim.elapsed / cameraAnim.duration);
    // Quintic ease-out deceleration (zero overshoot)
    const ease = 1 - Math.pow(1 - raw, 4);
    camera.position.lerpVectors(cameraAnim.startPos, cameraAnim.endPos, ease);
    controls.target.lerpVectors(cameraAnim.startTarget, cameraAnim.endTarget, ease);
    if (raw >= 1) cameraAnim = null;
  }

  controls.update();
  renderer.render(scene, camera);
}

// ---------------------------------------------------------------------------
// UI Rendering: HUD, Inspector, Left Rail, Fleet Strip & 585-Card Tiled Gallery
// ---------------------------------------------------------------------------
function updateHUDAndInspector(variant) {
  const af = state.airframeMap.get(variant.airframe);
  const al = state.airlineMap.get(variant.airline);

  const kindBadge = document.getElementById("hudKindBadge");
  kindBadge.textContent = variant.badge;
  kindBadge.className = `hud-badge ${variant.kind === "special" || variant.kind === "retro" ? "special" : "accent"}`;

  document.getElementById("hudRegBadge").textContent = variant.registration;
  document.getElementById("hudTitle").textContent = variant.nameZh;
  document.getElementById("hudSubtitle").textContent =
    `${af.enginesLabel} · 翼展 ${af.wingspanM}m · 巡航 M ${af.cruiseMach.toFixed(2)}`;
  document.getElementById("hudMeshStats").textContent =
    `${af.triangles.toLocaleString()} TRIS · SCULPTED UV · ${af.code}`;

  // Inspector Right Column — Official Airline Logo & Curated Vector Wordmark
  const logoImg = document.getElementById("inspectorLogoImg");
  const logoBox = document.getElementById("inspectorLogoBox");
  const wmStrip = document.getElementById("inspWordmarkStrip");
  const wmImg = document.getElementById("inspWordmarkImg");

  if (al && al.logoPath) {
    logoImg.hidden = false;
    logoImg.src = al.logoPath;
    logoImg.alt = `${al.nameZh} Logo`;
    logoBox.style.background = "#FFFFFF";
    if (al.wordmarkPath && al.wordmarkPath !== al.logoPath) {
      wmImg.src = al.wordmarkPath;
      wmImg.alt = `${al.nameEn} Wordmark`;
      wmStrip.hidden = false;
    } else {
      wmStrip.hidden = true;
    }
  } else {
    logoImg.hidden = true;
    logoBox.style.background = "var(--bg-wash)";
    wmStrip.hidden = true;
  }

  document.getElementById("inspAirlineCode").textContent = al
    ? `${al.iata} · ${al.icao} · ${al.alliance}`
    : "SCULPTED MESH · DECOUPLED UV";
  document.getElementById("inspAirlineName").textContent = al ? `${al.nameZh} (${al.nameEn})` : "开源精雕去标工程白模";
  document.getElementById("inspHub").textContent = al ? `主运营基地 ${al.hub} · 收录 ${al.fleet.length} 款主流机型` : "几何与 UV 贴图完全解耦 · 支持自研白模无缝替换";
  document.getElementById("inspStory").textContent = variant.desc;

  document.getElementById("mLength").textContent = `${af.lengthM.toFixed(1)} m`;
  document.getElementById("mSpan").textContent = `${af.wingspanM.toFixed(1)} m`;
  document.getElementById("mMach").textContent = `M ${af.cruiseMach.toFixed(2)}`;
  document.getElementById("mRange").textContent = `${af.rangeKm.toLocaleString()} km`;
  document.getElementById("specEngines").textContent = af.enginesLabel;
  document.getElementById("specTopology").textContent = `${af.vertices.toLocaleString()} 顶点 · ${af.triangles.toLocaleString()} 面`;
  const texOriginEl = document.getElementById("specTexOrigin");
  if (texOriginEl) {
    texOriginEl.textContent = variant.textureOrigin === "upstream-artist-uv"
      ? "开源原厂手绘真机 UV"
      : (variant.textureOrigin === "upstream-default-white" ? "开源原厂白模 Paintkit" : "原厂白模四角透视精合");
  }
  const meshOriginEl = document.getElementById("specMeshOrigin");
  if (meshOriginEl) {
    meshOriginEl.textContent = af.meshOrigin ? af.meshOrigin.replace("FlightGear fgdata/AI/Aircraft/", "FGData/") : "Sculpted Mesh";
  }
}

function renderRailList() {
  const listEl = document.getElementById("railList");
  const regionBar = document.getElementById("railRegionBar");
  const q = document.getElementById("railSearchInput").value.trim().toLowerCase();
  listEl.innerHTML = "";

  if (regionBar) regionBar.hidden = state.pivotMode !== "airline";

  if (state.pivotMode === "airline") {
    const items = [
      ...state.catalog.airlines,
      {
        iata: "WHITE", icao: "CAD", nameZh: "开源精雕去标白模", nameEn: "Sculpted White-Model",
        region: "工程白模", primary: "#215B44", logoPath: null,
        fleet: state.catalog.airframes.map((a) => a.code), flagship: state.selectedAirframe,
      },
    ].filter((al) => {
      if (state.railRegion !== "ALL" && al.iata !== "WHITE" && al.region !== state.railRegion) return false;
      if (state.railRegion !== "ALL" && al.iata === "WHITE") return false;
      if (!q) return true;
      return (
        al.iata.toLowerCase().includes(q) ||
        al.icao.toLowerCase().includes(q) ||
        al.nameZh.toLowerCase().includes(q) ||
        al.nameEn.toLowerCase().includes(q) ||
        (al.region && al.region.toLowerCase().includes(q))
      );
    });

    items.forEach((al) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `rail-item ${state.selectedAirline === al.iata ? "is-active" : ""}`;
      const spCount = state.catalog.variants.filter((v) => v.airline === al.iata && v.kind !== "standard" && v.kind !== "whitemodel").length;
      const countText = spCount > 0 ? `${al.fleet.length}+${spCount}★` : `${al.fleet.length}`;

      const badgeHtml = al.logoPath
        ? `<span class="rail-logo-badge"><img src="${al.logoPath}" alt="" loading="lazy"></span>`
        : `<span class="rail-swatch" style="background:${al.primary};color:#fff">CAD</span>`;

      btn.innerHTML = `
        ${badgeHtml}
        <span class="rail-meta">
          <div class="rail-name-row">
            <span class="rail-name">${al.nameZh}</span>
            ${al.iata !== "WHITE" ? `<span class="rail-iata-pill">${al.iata}</span>` : ""}
          </div>
          <div class="rail-sub">${al.nameEn}</div>
        </span>
        <span class="rail-count">${countText}</span>
      `;
      btn.addEventListener("click", () => selectAirlineDirect(al.iata));
      listEl.appendChild(btn);
    });
  } else {
    const items = state.catalog.airframes.filter((af) =>
      !q ||
      af.code.toLowerCase().includes(q) ||
      af.name.toLowerCase().includes(q) ||
      af.manufacturer.toLowerCase().includes(q)
    );

    items.forEach((af) => {
      const vCount = state.catalog.variants.filter((v) => v.airframe === af.code).length;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `rail-item ${state.selectedAirframe === af.code ? "is-active" : ""}`;
      btn.innerHTML = `
        <span class="rail-swatch" style="background:var(--bg-wash);color:var(--ink-primary)">${af.code}</span>
        <span class="rail-meta">
          <div class="rail-name">${af.name}</div>
          <div class="rail-sub">${af.manufacturer} · 翼展 ${af.wingspanM}m</div>
        </span>
        <span class="rail-count">${vCount} 款</span>
      `;
      btn.addEventListener("click", () => selectAirframeDirect(af.code));
      listEl.appendChild(btn);
    });
  }
}

function selectAirlineDirect(iata) {
  if (iata === "WHITE") {
    const target = state.variantMap.get(`${state.selectedAirframe}_WHITE`) || state.variantMap.get("A359_WHITE");
    displayVariantIn3D(target);
    return;
  }
  const al = state.airlineMap.get(iata);
  if (!al) return;
  const keepCode = al.fleet.includes(state.selectedAirframe) ? state.selectedAirframe : al.flagship;
  const target = state.variantMap.get(`${keepCode}_${iata}`) ||
                 state.catalog.variants.find((v) => v.airline === iata);
  if (target) displayVariantIn3D(target);
}

function selectAirframeDirect(code) {
  const sameAirline = state.variantMap.get(`${code}_${state.selectedAirline}`);
  const target = sameAirline ||
                 state.catalog.variants.find((v) => v.airframe === code && v.kind === "standard") ||
                 state.variantMap.get(`${code}_WHITE`);
  if (target) displayVariantIn3D(target);
}

function renderFleetStrip() {
  const row = document.getElementById("variantChipRow");
  const heading = document.getElementById("stripHeading");
  const sub = document.getElementById("stripSubheading");
  row.innerHTML = "";

  let matches;
  if (state.pivotMode === "airline") {
    const al = state.airlineMap.get(state.selectedAirline);
    matches = state.catalog.variants.filter((v) => v.airline === state.selectedAirline);
    heading.textContent = al
      ? `${al.nameZh} · 2026 现役主流机型与特殊彩绘 (${matches.length} 款)`
      : `原厂商用工程白模全系 (${matches.length} 款)`;
    sub.textContent = "已严格对齐该航司真实机队构成，点击机型或 ★ 特殊彩绘立即切换";
  } else {
    const af = state.airframeMap.get(state.selectedAirframe);
    matches = state.catalog.variants.filter((v) => v.airframe === state.selectedAirframe);
    heading.textContent = `${af.name} · 全球运营航司与彩绘 (${matches.length} 款)`;
    sub.textContent = "点击任意航司或原厂白模立即原位换装检视";
  }

  matches.forEach((v) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = `variant-chip ${state.currentVariant?.id === v.id ? "is-active" : ""}`;
    const isSp = v.kind === "special" || v.kind === "retro";
    const labelText = state.pivotMode === "airline"
      ? v.airframeName.replace(/^(Airbus |Boeing |COMAC |Embraer |Bombardier |ATR )/, "")
      : v.airlineNameZh;
    const alObj = state.airlineMap.get(v.airline);
    const chipLogoHtml = (state.pivotMode === "airframe" && alObj?.logoPath)
      ? `<img src="${alObj.logoPath}" alt="" class="chip-logo" loading="lazy">`
      : "";

    chip.innerHTML = `
      ${chipLogoHtml}
      <span class="chip-code">${state.pivotMode === "airline" ? v.airframe : v.airline}</span>
      <span class="chip-label">${labelText}</span>
      ${isSp ? `<span class="chip-star">★ ${v.badge}</span>` : (v.isNew2025 ? `<span class="chip-star">${v.badge}</span>` : "")}
    `;
    chip.addEventListener("click", () => displayVariantIn3D(v));
    row.appendChild(chip);
  });
}

// ---------------------------------------------------------------------------
// WORKSPACE 2: Tiled Matrix Gallery ("平铺入口") with Real 3D Sculpted Previews
// ---------------------------------------------------------------------------
let tileObserver = null;
let thumbRenderer = null;
let thumbScene = null;
let thumbCamera = null;
let thumbHolder = null;
let thumbQueue = Promise.resolve();
const thumbCache = new Map();

function ensureThumb3DRenderer() {
  if (thumbRenderer) return;
  const offCanvas = document.createElement("canvas");
  offCanvas.width = 640;
  offCanvas.height = 220;
  thumbRenderer = new THREE.WebGLRenderer({
    canvas: offCanvas,
    alpha: true,
    antialias: true,
    preserveDrawingBuffer: true,
  });
  thumbRenderer.setSize(640, 220, false);
  thumbRenderer.toneMapping = THREE.ACESFilmicToneMapping;
  thumbRenderer.toneMappingExposure = 1.08;

  thumbScene = new THREE.Scene();
  const tPmrem = new THREE.PMREMGenerator(thumbRenderer);
  const skyTex = makeSkyEquirectTexture("day");
  thumbScene.environment = tPmrem.fromEquirectangular(skyTex).texture;
  tPmrem.dispose();

  thumbCamera = new THREE.PerspectiveCamera(27, 640 / 220, 0.15, 100);

  const key = new THREE.DirectionalLight(0xFFFDF8, 2.85);
  key.position.set(6.5, 5.2, 4.8);
  thumbScene.add(key);

  const rim = new THREE.DirectionalLight(0xBCE4F2, 1.35);
  rim.position.set(-5.4, 2.8, -4.6);
  thumbScene.add(rim);

  const fill = new THREE.AmbientLight(0xA4C0C4, 1.25);
  thumbScene.add(fill);

  thumbHolder = new THREE.Group();
  thumbHolder.rotation.set(-0.025, 0, -0.02);
  thumbScene.add(thumbHolder);
}

function enqueueSculpted3DThumbnail(targetCanvas, variant) {
  if (thumbCache.has(variant.id)) {
    const ctx = targetCanvas.getContext("2d");
    ctx.clearRect(0, 0, targetCanvas.width, targetCanvas.height);
    ctx.drawImage(thumbCache.get(variant.id), 0, 0);
    return;
  }

  thumbQueue = thumbQueue
    .then(async () => {
      if (thumbCache.has(variant.id)) {
        const ctx = targetCanvas.getContext("2d");
        ctx.clearRect(0, 0, targetCanvas.width, targetCanvas.height);
        ctx.drawImage(thumbCache.get(variant.id), 0, 0);
        return;
      }

      ensureThumb3DRenderer();
      const code = variant.airframe;
      const [glbTemplate, texImg] = await Promise.all([
        loadAirframeGLB(code),
        loadImage(variant.texturePath || `assets/textures/liveries/${variant.id}.png`),
      ]);

      const tex = new THREE.Texture(texImg);
      tex.flipY = false;
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.needsUpdate = true;

      const mat = new THREE.MeshPhysicalMaterial({
        map: tex,
        roughness: variant.kind === "whitemodel" ? 0.32 : 0.19,
        metalness: 0.08,
        clearcoat: variant.kind === "whitemodel" ? 0.25 : 0.86,
        clearcoatRoughness: 0.08,
      });

      thumbHolder.clear();
      const clone = glbTemplate.clone(true);
      clone.traverse((n) => {
        const nm = n.name || "";
        if (
          nm &&
          (nm.includes("Gear") ||
            nm.includes("Flap") ||
            nm.includes("Slat") ||
            nm.includes("Spoiler") ||
            nm === "AirframeTitleDecals" ||
            nm === "HighLiftCoves")
        ) {
          n.visible = false; // Retracted clean cruise profile in gallery thumbnails
        }
        if (
          n.isMesh &&
          !n.material?.name?.startsWith("RotorPBR_") &&
          !n.material?.name?.startsWith("AirframePBR_") &&
          !n.material?.name?.startsWith("GearPBR_")
        ) {
          n.material = mat;
        }
      });
      thumbHolder.add(clone);

      const isNarrow = ["A320", "A321", "A319", "A223", "B738", "B739", "B752", "C919", "E190", "CRJ9", "AT72"].includes(code);
      const dScale = isNarrow ? 0.94 : 0.98;
      thumbCamera.position.set(7.45 * dScale, 1.24 * dScale, 3.35 * dScale);
      thumbCamera.lookAt(0, 0.14, -0.04);

      thumbRenderer.render(thumbScene, thumbCamera);

      const snap = document.createElement("canvas");
      snap.width = 640;
      snap.height = 220;
      const sctx = snap.getContext("2d");
      const sh = sctx.createRadialGradient(320, 198, 12, 320, 198, 230);
      sh.addColorStop(0, "rgba(18, 40, 34, 0.14)");
      sh.addColorStop(1, "rgba(18, 40, 34, 0.0)");
      sctx.fillStyle = sh;
      sctx.fillRect(40, 174, 560, 42);
      sctx.drawImage(thumbRenderer.domElement, 0, 0);

      mat.dispose();
      tex.dispose();
      thumbHolder.clear();

      if (thumbCache.size >= 220) {
        const oldest = thumbCache.keys().next().value;
        thumbCache.delete(oldest);
      }
      thumbCache.set(variant.id, snap);

      const ctx = targetCanvas.getContext("2d");
      ctx.clearRect(0, 0, targetCanvas.width, targetCanvas.height);
      ctx.drawImage(snap, 0, 0);
    })
    .catch(() => {});
}

function renderTiledGallery() {
  const grid = document.getElementById("tiledGrid");
  const q = document.getElementById("tileSearchInput").value.trim().toLowerCase();
  const region = document.getElementById("regionFilter").value;
  const mfr = document.getElementById("mfrFilter").value;
  const afFilter = document.getElementById("airframeFilter").value;

  const onlySpecial = state.viewMode === "special";

  const filtered = state.catalog.variants.filter((v) => {
    if (onlySpecial && v.kind !== "special" && v.kind !== "retro") return false;
    if (region !== "ALL" && v.region !== region) return false;
    if (mfr !== "ALL" && v.manufacturer !== mfr) return false;
    if (afFilter !== "ALL" && v.airframe !== afFilter) return false;
    if (q) {
      const hay = `${v.id} ${v.nameZh} ${v.nameEn} ${v.airline} ${v.airframe} ${v.registration} ${v.badge} ${v.desc}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  document.getElementById("tiledSummaryText").textContent =
    `正在平铺展示 ${filtered.length} / ${state.catalog.variants.length} 款商用机型与航司涂装`;

  if (tileObserver) tileObserver.disconnect();
  grid.innerHTML = "";

  tileObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const c = entry.target;
        if (c.dataset.rendered === "1") return;
        c.dataset.rendered = "1";
        const v = state.variantMap.get(c.dataset.vid);
        enqueueSculpted3DThumbnail(c, v);
        tileObserver.unobserve(c);
      });
    },
    { rootMargin: "260px 0px" }
  );

  const frag = document.createDocumentFragment();
  filtered.forEach((v) => {
    const isSp = v.kind === "special" || v.kind === "retro";
    const card = document.createElement("article");
    card.className = "livery-card";

    const alObj = state.airlineMap.get(v.airline);
    const miniLogo = alObj?.logoPath
      ? `<img src="${alObj.logoPath}" alt="" class="card-mini-logo" loading="lazy">`
      : "";

    card.innerHTML = `
      <canvas class="card-profile-canvas" width="640" height="220" data-vid="${v.id}" title="点击进入 3D 交互检视"></canvas>
      <header>
        <div class="card-title-group">
          <h3>${v.nameZh}</h3>
          <div class="card-airline-row">
            ${miniLogo}
            <p>${v.airframe} · ${v.airline} · ${v.registration}</p>
          </div>
        </div>
        <span class="card-tag ${isSp ? "is-special" : ""}">${isSp ? `★ ${v.badge}` : v.badge}</span>
      </header>
      <p class="card-desc">${v.desc}</p>
      <footer>
        <button type="button" class="card-btn" data-uv="${v.id}">真机 UV 贴图</button>
        <button type="button" class="card-btn primary" data-open3d="${v.id}">进入 3D 机库 →</button>
      </footer>
    `;

    const canvasEl = card.querySelector("canvas");
    canvasEl.addEventListener("click", () => openVariantFromTile(v));
    card.querySelector("[data-open3d]").addEventListener("click", () => openVariantFromTile(v));
    card.querySelector("[data-uv]").addEventListener("click", () => openUvInspectorModal(v));

    tileObserver.observe(canvasEl);
    frag.appendChild(card);
  });

  grid.appendChild(frag);
}

function openVariantFromTile(variant) {
  switchMainView("studio");
  displayVariantIn3D(variant);
}

// ---------------------------------------------------------------------------
// Bidirectional Workspace, Cockpit Drawer & Native <dialog> Choreography
// ---------------------------------------------------------------------------
let cockpitDrawerTimer = null;
let metarDrawerTimer = null;

function toggleMetarConsoleDrawer(forceOpen = null) {
  const targetOpen = forceOpen !== null ? forceOpen : !state.metarOpen;
  if (state.metarOpen === targetOpen) return;
  state.metarOpen = targetOpen;

  const drawer = document.getElementById("metarWeatherDrawer");
  const toggleBtn = document.getElementById("metarDrawerToggleBtn");
  if (!drawer) return;

  toggleBtn?.classList.toggle("is-active", targetOpen);
  toggleBtn?.setAttribute("aria-expanded", String(targetOpen));

  if (metarDrawerTimer) {
    clearTimeout(metarDrawerTimer);
    metarDrawerTimer = null;
  }

  if (targetOpen) {
    drawer.hidden = false;
    drawer.dataset.state = "closing";
    requestAnimationFrame(() => {
      drawer.dataset.state = "open";
    });
  } else {
    drawer.dataset.state = "closing";
    metarDrawerTimer = setTimeout(() => {
      if (!state.metarOpen) drawer.hidden = true;
    }, state.reducedMotion ? 0 : 155);
  }
}

function toggleCockpitOverheadDrawer(forceOpen = null) {
  const targetOpen = forceOpen !== null ? forceOpen : !state.cockpitOpen;
  if (state.cockpitOpen === targetOpen) return;
  state.cockpitOpen = targetOpen;

  const panel = document.getElementById("cockpitOverheadPanel");
  const toggleBtn = document.getElementById("cockpitDrawerToggleBtn");
  const camWrap = document.getElementById("camHudWrap");
  const statsWrap = document.getElementById("statsHudWrap");

  toggleBtn?.classList.toggle("is-active", targetOpen);
  toggleBtn?.setAttribute("aria-expanded", String(targetOpen));
  camWrap?.classList.toggle("is-lowered", !targetOpen);
  statsWrap?.classList.toggle("is-lowered", !targetOpen);

  if (cockpitDrawerTimer) {
    clearTimeout(cockpitDrawerTimer);
    cockpitDrawerTimer = null;
  }

  if (targetOpen) {
    panel.hidden = false;
    panel.dataset.state = "closing";
    requestAnimationFrame(() => {
      panel.dataset.state = "open";
    });
  } else {
    panel.dataset.state = "closing";
    cockpitDrawerTimer = setTimeout(() => {
      if (!state.cockpitOpen) panel.hidden = true;
    }, state.reducedMotion ? 0 : 150);
  }
}

function switchMainView(targetView) {
  if (state.viewMode === targetView) return;
  const prevView = state.viewMode;
  state.viewMode = targetView;

  const nav = document.getElementById("mainModeNav");
  nav.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("is-active", b.dataset.view === targetView);
  });
  syncSegmentedPill(nav, document.getElementById("mainModePill"));

  const studioEl = document.getElementById("studioWorkspace");
  const tiledEl = document.getElementById("tiledWorkspace");

  const wantStudio = targetView === "studio";
  const wantTiled = targetView === "tiled" || targetView === "special";

  if (!wantStudio && prevView === "studio") {
    studioEl.dataset.state = "closing";
    setTimeout(() => {
      studioEl.hidden = true;
      tiledEl.hidden = false;
      tiledEl.dataset.state = "closing";
      renderTiledGallery();
      requestAnimationFrame(() => {
        tiledEl.dataset.state = "open";
      });
    }, state.reducedMotion ? 0 : 145);
  } else if (wantStudio && prevView !== "studio") {
    tiledEl.dataset.state = "closing";
    setTimeout(() => {
      tiledEl.hidden = true;
      studioEl.hidden = false;
      studioEl.dataset.state = "closing";
      resizeRenderer();
      requestAnimationFrame(() => {
        studioEl.dataset.state = "open";
      });
    }, state.reducedMotion ? 0 : 145);
  } else if (wantTiled) {
    renderTiledGallery();
  }
}

let modalSnapshotVariant = null;
let supportsDisplayTransition;

function canTransitionDisplay() {
  if (supportsDisplayTransition !== undefined) return supportsDisplayTransition;
  if (!window.CSS?.supports?.("transition-behavior", "allow-discrete") || !document.body) {
    return false;
  }
  const probe = document.createElement("div");
  probe.style.cssText = "transition: display 1s allow-discrete !important; display: block;";
  document.body.appendChild(probe);
  getComputedStyle(probe).display;
  probe.style.display = "none";
  supportsDisplayTransition = getComputedStyle(probe).display === "block";
  probe.remove();
  return supportsDisplayTransition;
}

function supportsTopLayerExit() {
  return window.CSS?.supports?.("overlay", "auto") && canTransitionDisplay();
}

function formatUvRange(box) {
  if (!box) return "原厂全机身单张展开";
  return `U ${box.uMin.toFixed(3)}–${box.uMax.toFixed(3)} · V ${box.vMin.toFixed(3)}–${box.vMax.toFixed(3)}`;
}

async function openUvInspectorModal(variant) {
  modalSnapshotVariant = variant || state.currentVariant;
  if (!modalSnapshotVariant) return;

  const af = state.airframeMap.get(modalSnapshotVariant.airframe);
  const dialog = document.getElementById("uvInspectorDialog");
  const img = await loadImage(modalSnapshotVariant.texturePath);
  const resLabel = `${img.naturalWidth || 1024}×${img.naturalHeight || 1024}`;

  document.getElementById("uvDialogBadge").textContent =
    `${modalSnapshotVariant.id} · ${resLabel} SCULPTED UV PAINTKIT`;
  document.getElementById("uvDialogTitle").textContent =
    `${modalSnapshotVariant.nameZh} — 真机 UV 展开贴图`;

  const texLabel = modalSnapshotVariant.textureOrigin === "upstream-artist-uv"
    ? `开源原厂手绘真机 UV (${resLabel})`
    : (modalSnapshotVariant.textureOrigin === "upstream-default-white"
        ? `开源原厂去标纯净白模 Paintkit (${resLabel})`
        : `原厂精雕白模 + 四角单应透视满铺精合 (${resLabel})`);

  const listEl = document.getElementById("uvIslandList");
  if (listEl && af) {
    listEl.innerHTML = "";
    const rows = [
      ["三维精雕网格基底 (Mesh Origin)", `${af.meshOrigin} · ${af.vertices.toLocaleString()} 顶点 / ${af.triangles.toLocaleString()} 三角面`],
      ["UV 涂装贴图来源 (Texture Origin)", texLabel],
      ["Port Fuselage (左机身 UV 映射岛)", formatUvRange(af.portFuselageUV)],
      ["Starboard Fuselage (右机身 UV 映射岛)", formatUvRange(af.starboardFuselageUV)],
      ["Vertical Tail (左右垂尾满铺透视岛)", `左 ${formatUvRange(af.portTailUV)} ｜ 右 ${formatUvRange(af.starboardTailUV)}`],
    ];
    rows.forEach(([title, val]) => {
      const li = document.createElement("li");
      const st = document.createElement("strong");
      st.textContent = title;
      const sp = document.createElement("span");
      sp.textContent = val;
      li.append(st, sp);
      listEl.appendChild(li);
    });
  }

  const preview = document.getElementById("uvSheetPreviewCanvas");
  const pctx = preview.getContext("2d");
  pctx.clearRect(0, 0, 1024, 1024);
  pctx.drawImage(img, 0, 0, 1024, 1024);

  dialog.removeAttribute("data-closing");
  if (!dialog.open) dialog.showModal();
}

async function closeUvInspectorModal() {
  const dialog = document.getElementById("uvInspectorDialog");
  if (!dialog.open || dialog.hasAttribute("data-closing")) return;
  if (state.reducedMotion) {
    dialog.close();
    return;
  }
  if (!supportsTopLayerExit()) {
    dialog.setAttribute("data-closing", "");
    const animations = dialog.getAnimations({ subtree: true });
    if (animations.length > 0) {
      await Promise.race([
        Promise.allSettled(animations.map((a) => a.finished)),
        new Promise((r) => setTimeout(r, 240)),
      ]);
    }
    if (!dialog.hasAttribute("data-closing")) return;
    dialog.removeAttribute("data-closing");
  }
  dialog.close();
}

function initUvModalHandlers() {
  const dialog = document.getElementById("uvInspectorDialog");
  document.getElementById("closeUvDialogBtn").addEventListener("click", closeUvInspectorModal);

  dialog.addEventListener("cancel", (e) => {
    if (!supportsTopLayerExit() && !state.reducedMotion) {
      e.preventDefault();
      closeUvInspectorModal();
    }
  });

  // Modern Web Guidance Mandatory Fallback for browsers without <dialog closedby="any"> (e.g. Safari)
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    dialog.addEventListener("click", (event) => {
      if (event.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      const isDialogContent =
        rect.top <= event.clientY &&
        event.clientY <= rect.top + rect.height &&
        rect.left <= event.clientX &&
        event.clientX <= rect.left + rect.width;
      if (isDialogContent) return;
      closeUvInspectorModal();
    });
  }
}

// ---------------------------------------------------------------------------
// Flight Deck Overhead & Pedestal Event Wiring
// ---------------------------------------------------------------------------
function syncLightSwitchDOM() {
  document.querySelectorAll("#cockpitOverheadPanel .ckpt-toggle[data-lt]").forEach((btn) => {
    const key = btn.dataset.lt;
    const isOn = Boolean(state.lights[key]);
    btn.classList.toggle("is-on", isOn);
    btn.setAttribute("aria-pressed", String(isOn));
  });
}

function syncAudioButtonsDOM(enabled) {
  const topBtn = document.getElementById("audioMasterToggleBtn");
  const topLbl = document.getElementById("audioBtnLabel");
  const ckptBtn = document.getElementById("ckptAudioArmBtn");
  topBtn?.classList.toggle("is-active", enabled);
  topBtn?.setAttribute("aria-pressed", String(enabled));
  if (topLbl) topLbl.textContent = enabled ? "音效 ON" : "音效 OFF";
  if (ckptBtn) {
    ckptBtn.classList.toggle("is-active", enabled);
    ckptBtn.textContent = enabled ? "真机音效 ON" : "开启真机音效";
  }
}

async function toggleMasterAviationAudio(forceState = null) {
  const target = forceState !== null ? forceState : !aviationAudio.enabled;
  const active = await aviationAudio.setEnabled(target);
  syncAudioButtonsDOM(active);
  if (active) {
    const prof = getAircraftFcomProfile(state.selectedAirframe);
    showToast(`已开启真机声学模拟 · ${prof.engineModel}`);
  }
}

function initMetarConsoleControls() {
  const grid = document.getElementById("metarPresetGrid");
  if (grid) {
    grid.innerHTML = "";
    METAR_PRESETS.forEach((p) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `metar-preset-chip ${p.id === state.metarPresetId ? "is-active" : ""}`;
      btn.dataset.preset = p.id;
      btn.innerHTML = `<strong>${p.label}</strong><span>${p.airportZh}</span>`;
      btn.addEventListener("click", () => {
        aviationAudio.playCockpitClick(1.12);
        applyMetarPresetById(p.id);
      });
      grid.appendChild(btn);
    });
  }

  document.getElementById("metarDrawerToggleBtn")?.addEventListener("click", () => {
    toggleMetarConsoleDrawer();
  });
  document.getElementById("closeMetarDrawerBtn")?.addEventListener("click", () => {
    toggleMetarConsoleDrawer(false);
  });

  // Escape & outside-click smooth bidirectional dismissal for METAR console popover
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.metarOpen) {
      toggleMetarConsoleDrawer(false);
    }
  });
  document.addEventListener("pointerdown", (e) => {
    if (!state.metarOpen) return;
    const drawer = document.getElementById("metarWeatherDrawer");
    const btn = document.getElementById("metarDrawerToggleBtn");
    if (drawer && !drawer.contains(e.target) && !btn?.contains(e.target)) {
      toggleMetarConsoleDrawer(false);
    }
  });

  document.getElementById("metarInputForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const raw = document.getElementById("metarRawInput")?.value?.trim();
    if (!raw) return;
    aviationAudio.playCockpitClick(1.0);
    applyMetarPresetById("custom", raw, metarStage?.solarElevDeg ?? 18);
    showToast(`已解析应用 METAR · ${metarStage?.parsed?.station || "ICAO"} (${metarStage?.parsed?.flightCategory || "VFR"})`);
  });

  const solIn = document.getElementById("solarElevSlider");
  const solOut = document.getElementById("solarElevVal");
  syncRangeSliderCSS(solIn);
  solIn?.addEventListener("input", () => {
    syncRangeSliderCSS(solIn);
    const val = parseFloat(solIn.value);
    if (solOut) solOut.textContent = `${val >= 0 ? "+" : ""}${val.toFixed(1)}°`;
    if (metarStage) {
      state.atmosphere = "metar";
      document.querySelectorAll("#atmoBar [data-atmo]").forEach((b) => b.classList.remove("is-active"));
      metarStage.applyMetarAndSolar(null, val, false);
      if (currentModelRoot && state.currentVariant) refreshCurrentModelMaterial();
    }
  });

  const cldIn = document.getElementById("cloudScaleSlider");
  const cldOut = document.getElementById("cloudScaleVal");
  syncRangeSliderCSS(cldIn);
  cldIn?.addEventListener("input", () => {
    syncRangeSliderCSS(cldIn);
    const val = parseFloat(cldIn.value);
    if (cldOut) cldOut.textContent = `${Math.round(val * 100)}%`;
    if (metarStage) {
      metarStage.cloudScaleOverride = val;
      metarStage.applyMetarAndSolar(null, metarStage.solarElevDeg, state.atmosphere === "clay");
    }
  });
}

function initCockpitControls() {
  // 1. 7 Independent EXT & INT LT Cylindrical Toggle Switches
  document.querySelectorAll("#cockpitOverheadPanel .ckpt-toggle[data-lt]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.lt;
      if (!(key in state.lights)) return;
      aviationAudio.playCockpitClick(state.lights[key] ? 0.92 : 1.08);
      state.lights[key] = !state.lights[key];
      btn.classList.toggle("is-on", state.lights[key]);
      btn.setAttribute("aria-pressed", String(state.lights[key]));
      updateExteriorLightsFrame(clock.elapsedTime);
    });
  });

  // 2. APU MASTER / START Korry Switch
  document.getElementById("apuMasterBtn")?.addEventListener("click", () => {
    aviationAudio.playCockpitClick(1.0);
    state.apu.master = !state.apu.master;
    syncCockpitDOM(true);
  });

  // 3. ENG 1 & ENG 2 MASTER Korry Switches
  document.getElementById("eng1MasterBtn")?.addEventListener("click", () => {
    aviationAudio.playCockpitClick(0.95);
    state.engines.leftMaster = !state.engines.leftMaster;
    syncCockpitDOM(true);
  });
  document.getElementById("eng2MasterBtn")?.addEventListener("click", () => {
    aviationAudio.playCockpitClick(0.95);
    state.engines.rightMaster = !state.engines.rightMaster;
    syncCockpitDOM(true);
  });

  // 4. Thrust Mode (GND IDLE <-> CRZ THRUST) & FCOM Time-Scale (1x Real Seconds <-> 4x Quick Preview)
  const thrBtn = document.getElementById("thrustModeBtn");
  thrBtn?.addEventListener("click", () => {
    aviationAudio.playCockpitClick(1.05);
    state.thrustMode = state.thrustMode === "cruise" ? "idle" : "cruise";
    const isCrz = state.thrustMode === "cruise";
    thrBtn.classList.toggle("is-active", isCrz);
    thrBtn.textContent = isCrz ? "CRZ 推力" : "IDLE 慢车";
    syncCockpitDOM(true);
  });

  const tsBtn = document.getElementById("timeScaleBtn");
  tsBtn?.addEventListener("click", () => {
    aviationAudio.playCockpitClick(1.12);
    state.timeScale = state.timeScale === 1 ? 4 : 1;
    const isFast = state.timeScale > 1;
    tsBtn.classList.toggle("is-active", isFast);
    tsBtn.textContent = isFast ? "4× 快速时序" : "1× 真实时序";
    showToast(isFast ? "已切换 4× 快速检视时序" : "已恢复 1:1 真实 FCOM 秒级物理时序");
  });

  // 5. LDG GEAR UP / DN Wheel Lever
  document.getElementById("gearLeverBtn")?.addEventListener("click", () => {
    aviationAudio.playCockpitClick(0.86);
    state.gear.frozenOverride = false;
    state.gear.targetDown = !state.gear.targetDown;
    syncCockpitDOM(true);
  });

  // 6. SPEEDBRAKE / SPOILERS Detent Rail (RET / 1/2 / FLT / GND)
  document.querySelectorAll("#spoilerDetentRail .detent-btn[data-sp]").forEach((btn) => {
    btn.addEventListener("click", () => {
      aviationAudio.playCockpitClick(1.04);
      setSpoilerDetentMode(btn.dataset.sp, false);
    });
  });

  // 7. Master Open-Source Aviation Audio Arm Buttons & Volume Slider
  document.getElementById("audioMasterToggleBtn")?.addEventListener("click", () => {
    toggleMasterAviationAudio();
  });
  document.getElementById("ckptAudioArmBtn")?.addEventListener("click", () => {
    toggleMasterAviationAudio();
  });
  const volIn = document.getElementById("cockpitVolSlider");
  const volOut = document.getElementById("cockpitVolReadout");
  syncRangeSliderCSS(volIn);
  volIn?.addEventListener("input", () => {
    syncRangeSliderCSS(volIn);
    const pct = parseInt(volIn.value, 10) || 0;
    if (volOut) volOut.textContent = `${pct}%`;
    aviationAudio.setVolume(pct / 100.0);
  });

  // 8. Overhead Panel Drawer Bidirectional Toggle
  const drawerBtn = document.getElementById("cockpitDrawerToggleBtn");
  drawerBtn?.setAttribute("aria-expanded", "true");
  drawerBtn?.addEventListener("click", () => toggleCockpitOverheadDrawer());
}

// ---------------------------------------------------------------------------
// Commercial Asset Exporters (2048px PNG, .GLB, .WMESH)
// ---------------------------------------------------------------------------
async function download2048LiveryPNG(variant) {
  const v = variant || state.currentVariant;
  if (!v) return;
  downloadStaticAsset(v.texturePath, `${v.id}.png`, "真机 UV 涂装贴图");
}

function downloadStaticAsset(url, filename, label) {
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  showToast(`已开始下载 ${label} (${filename})`);
}

// ---------------------------------------------------------------------------
// Bootstrap
// ---------------------------------------------------------------------------
async function boot() {
  initColorSchemeToggle();
  initUvModalHandlers();
  initCockpitControls();
  initMetarConsoleControls();

  const res = await fetch("./assets/catalog.json?v=9.2.0");
  const catalog = await res.json();
  state.catalog = catalog;

  catalog.airframes.forEach((a) => state.airframeMap.set(a.code, a));
  catalog.airlines.forEach((a) => state.airlineMap.set(a.iata, a));
  catalog.variants.forEach((v) => state.variantMap.set(v.id, v));

  document.getElementById("countAllBadge").textContent = catalog.stats.totalVariants;
  document.getElementById("countSpecialBadge").textContent = catalog.stats.specialVariants;
  const pivAlBtn = document.getElementById("pivotAirlineBtn");
  const pivAfBtn = document.getElementById("pivotAirframeBtn");
  if (pivAlBtn) pivAlBtn.textContent = `按航司直切 (${catalog.stats.airlines + 1})`;
  if (pivAfBtn) pivAfBtn.textContent = `按机型直切 (${catalog.stats.airframes})`;

  const afSel = document.getElementById("airframeFilter");
  catalog.airframes.forEach((af) => {
    const opt = document.createElement("option");
    opt.value = af.code;
    opt.textContent = `${af.code} · ${af.name}`;
    afSel.appendChild(opt);
  });

  document.querySelectorAll("#mainModeNav .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchMainView(btn.dataset.view));
  });
  document.getElementById("jumpToTiledBtn").addEventListener("click", () => switchMainView("tiled"));

  const pivotNav = document.getElementById("pivotModeNav");
  pivotNav.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.pivotMode = btn.dataset.pivot;
      pivotNav.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("is-active", b === btn));
      syncSegmentedPill(pivotNav, document.getElementById("pivotModePill"));
      renderRailList();
      renderFleetStrip();
    });
  });

  document.getElementById("railSearchInput").addEventListener("input", renderRailList);

  document.querySelectorAll("#railRegionBar .region-mini-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.railRegion = chip.dataset.rgn;
      document.querySelectorAll("#railRegionBar .region-mini-chip").forEach((c) => c.classList.toggle("is-active", c === chip));
      renderRailList();
    });
  });

  ["tileSearchInput", "regionFilter", "mfrFilter", "airframeFilter"].forEach((id) => {
    document.getElementById(id).addEventListener("input", renderTiledGallery);
    document.getElementById(id).addEventListener("change", renderTiledGallery);
  });

  document.querySelectorAll("#atmoBar [data-atmo]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#atmoBar [data-atmo]").forEach((b) => b.classList.toggle("is-active", b === btn));
      applyAtmosphere(btn.dataset.atmo);
    });
  });

  const wfBtn = document.getElementById("wireframeToggleBtn");
  wfBtn.addEventListener("click", () => {
    state.wireframe = !state.wireframe;
    wfBtn.classList.toggle("is-active", state.wireframe);
    wireframeGroup.visible = state.wireframe;
  });

  document.querySelectorAll("#camPresetBar [data-cam]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#camPresetBar [data-cam]").forEach((b) => b.classList.toggle("is-active", b === btn));
      glideCameraToPreset(btn.dataset.cam);
    });
  });

  document.getElementById("openUvDialogBtn").addEventListener("click", () => openUvInspectorModal(state.currentVariant));
  document.getElementById("exportPngBtn").addEventListener("click", () => download2048LiveryPNG(state.currentVariant));
  document.getElementById("dialogDownloadPngBtn").addEventListener("click", () => download2048LiveryPNG(modalSnapshotVariant));
  document.getElementById("downloadGlbBtn").addEventListener("click", () => {
    const af = state.airframeMap.get(state.selectedAirframe);
    downloadStaticAsset(af.glbPath, `${af.code}.glb`, "标准 glTF 2.0 多节点可动模型");
  });
  document.getElementById("downloadWmeshBtn")?.addEventListener("click", () => {
    const af = state.airframeMap.get(state.selectedAirframe);
    downloadStaticAsset(af.glbPath, `${af.code}.glb`, "标准 glTF 2.0 多节点可动模型");
  });

  initThreeStage();
  new ResizeObserver(() => resizeRenderer()).observe(document.querySelector(".viewport-card"));

  requestAnimationFrame(() => {
    syncSegmentedPill(document.getElementById("mainModeNav"), document.getElementById("mainModePill"));
    syncSegmentedPill(document.getElementById("pivotModeNav"), document.getElementById("pivotModePill"));
  });
  window.addEventListener("resize", () => {
    syncSegmentedPill(document.getElementById("mainModeNav"), document.getElementById("mainModePill"));
    syncSegmentedPill(document.getElementById("pivotModeNav"), document.getElementById("pivotModePill"));
  });

  // URL Deep-Linking & Deterministic Systems State Overrides
  const params = new URLSearchParams(window.location.search);
  if (params.get("theme") === "dark" || params.get("theme") === "light") {
    document.querySelector('meta[name="color-scheme"]').content = params.get("theme");
  }
  const initialVariantId = params.get("variant") || "A359_CX";
  const initialVariant = state.variantMap.get(initialVariantId) || catalog.variants[0];

  if (params.get("atmo") && ATMOSPHERES[params.get("atmo")]) {
    const atmo = params.get("atmo");
    document.querySelectorAll("#atmoBar [data-atmo]").forEach((b) => b.classList.toggle("is-active", b.dataset.atmo === atmo));
    applyAtmosphere(atmo);
  }
  if (params.get("wireframe") === "1") {
    state.wireframe = true;
    wfBtn.classList.add("is-active");
    wireframeGroup.visible = true;
  }
  if (params.get("landing") === "0" || params.get("landing") === "off") state.lights.landing = false;
  if (params.get("strobe") === "off") state.lights.strobe = false;
  if (params.get("beacon") === "off") state.lights.beacon = false;
  if (params.get("nav") === "off") state.lights.navLogo = false;
  if (params.get("wing") === "on" || params.get("wing") === "1") state.lights.wing = true;
  if (params.get("nose") === "on" || params.get("nose") === "1") state.lights.nose = true;
  if (params.get("cabin") === "off" || params.get("cabin") === "0") state.lights.cabin = false;

  if (params.get("gearPos") !== null) {
    const gp = Math.max(0.0, Math.min(1.0, parseFloat(params.get("gearPos")) || 0.0));
    state.gear.pos = gp;
    state.gear.targetDown = gp >= 0.5;
    state.gear.frozenOverride = true;
  } else if (params.get("gear") === "down" || params.get("gear") === "1") {
    state.gear.targetDown = true;
    state.gear.pos = 1.0;
  }
  if (params.get("apu") === "on" || params.get("apu") === "1") {
    state.apu.master = true;
    state.apu.rpm = 100.0;
    state.apuSim.phase = "AVAIL";
  }
  if (params.get("thrust") === "idle") {
    state.thrustMode = "idle";
    const thrBtn = document.getElementById("thrustModeBtn");
    if (thrBtn) {
      thrBtn.classList.remove("is-active");
      thrBtn.textContent = "IDLE 慢车";
    }
  }
  if (params.get("eng1") === "off" || params.get("eng1") === "0") {
    state.engines.leftMaster = false;
    state.engines.n1Left = 0.0;
    state.engSim.left = { n1: 0, n2: 0, egt: 26, elapsed: 0, phase: "OFF", combusting: false };
  }
  if (params.get("eng2") === "off" || params.get("eng2") === "0") {
    state.engines.rightMaster = false;
    state.engines.n1Right = 0.0;
    state.engSim.right = { n1: 0, n2: 0, egt: 26, elapsed: 0, phase: "OFF", combusting: false };
  }
  if (params.get("cockpit") === "0" || params.get("cockpit") === "closed") {
    toggleCockpitOverheadDrawer(false);
  }
  if (params.get("metar")) {
    const mArg = params.get("metar");
    const byId = METAR_PRESETS.find((p) => p.id === mArg);
    const solOverride = params.get("solar") !== null ? parseFloat(params.get("solar")) : null;
    if (byId) {
      applyMetarPresetById(byId.id, null, solOverride);
    } else {
      applyMetarPresetById("custom", mArg, solOverride ?? 18);
    }
  } else if (params.get("solar") !== null && metarStage) {
    metarStage.applyMetarAndSolar(null, parseFloat(params.get("solar")), state.atmosphere === "clay");
    syncMetarConsoleDOM(metarStage.parsed);
  }
  if (params.get("metarPanel") === "1" || params.get("metarPanel") === "open") {
    toggleMetarConsoleDrawer(true);
  }

  syncLightSwitchDOM();
  syncCockpitDOM(true);

  if (params.get("flashPhase") !== null) {
    state.flashPhaseOverride = parseFloat(params.get("flashPhase"));
  }
  if (params.get("rgn")) {
    state.railRegion = params.get("rgn");
    document.querySelectorAll("#railRegionBar .region-mini-chip").forEach((c) =>
      c.classList.toggle("is-active", c.dataset.rgn === state.railRegion)
    );
  }

  await displayVariantIn3D(initialVariant);

  if (params.get("flaps") !== null) {
    const fArg = params.get("flaps").toUpperCase();
    const af = state.airframeMap.get(state.selectedAirframe);
    const dets = af?.highLift?.detents || [];
    let fIdx = dets.findIndex((d) => d.label.toUpperCase() === fArg || d.label.replace("°", "") === fArg);
    if (fIdx < 0 && (fArg === "FULL" || fArg === "MAX")) fIdx = dets.length - 1;
    if (fIdx < 0 && /^\d+$/.test(fArg)) fIdx = Math.min(dets.length - 1, parseInt(fArg, 10));
    if (fIdx >= 0) selectFlapDetentIndex(fIdx, true);
  }
  if (params.get("spoilers")) {
    setSpoilerDetentMode(params.get("spoilers").toLowerCase(), true);
  }

  if (params.get("cam")) {
    const cam = params.get("cam");
    document.querySelectorAll("#camPresetBar [data-cam]").forEach((b) => b.classList.toggle("is-active", b.dataset.cam === cam));
    camera.position.copy(camera.position);
    // Snap immediately when deep-linked via ?cam= so screenshots are deterministic
    const prevRm = state.reducedMotion;
    state.reducedMotion = true;
    glideCameraToPreset(cam);
    state.reducedMotion = prevRm;
  }
  if (params.get("camPos")) {
    const cp = params.get("camPos").split(",").map(Number);
    if (cp.length === 3 && cp.every(Number.isFinite)) camera.position.set(cp[0], cp[1], cp[2]);
    if (params.get("camTarget")) {
      const ct = params.get("camTarget").split(",").map(Number);
      if (ct.length === 3 && ct.every(Number.isFinite)) controls.target.set(ct[0], ct[1], ct[2]);
    }
    controls.update();
  }
  if (params.get("view") === "tiled" || params.get("view") === "special") {
    switchMainView(params.get("view"));
  }
  if (params.get("uv") === "1") {
    await openUvInspectorModal(initialVariant);
  }
}

boot();
