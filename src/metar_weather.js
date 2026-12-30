import * as THREE from "three";

/**
 * LiveryAtlas v8.0 ICAO METAR Meteorological Decoder & 3D Volumetric Weather Engine
 * =============================================================================
 * - Parses any standard ICAO/FAA METAR string (wind, gusts, visibility m/SM, CAVOK,
 *   present weather RA/SN/TS/FG/BR/HZ, multi-layer okta cloud decks FEW/SCT/BKN/OVC/VV + CB/TCU,
 *   temperature/dewpoint, QNH/Altimeter, and VFR/MVFR/IFR/LIFR flight category).
 * - Drives physically coupled Three.js solar lighting, sky dome + PMREM reflections,
 *   exponential Mie/Rayleigh visibility fog, 3-strata 3D cloud decks drifting with real
 *   METAR wind vector, GPU wind-slanted rain & 3D snow particles, CB lightning flashes,
 *   wet-airframe PBR clearcoat response, and Tyndall light-beam scatter.
 */

export const METAR_PRESETS = [
  {
    id: "cavok_day",
    label: "晴空巡航 CAVOK",
    airportZh: "香港赤鱲角 VHHH",
    solarElevDeg: 42,
    metar: "VHHH 300600Z 08012KT CAVOK 25/16 Q1018 NOSIG",
  },
  {
    id: "golden_sct",
    label: "霞光积云 SCT",
    airportZh: "东京羽田 RJTT",
    solarElevDeg: 5.5,
    metar: "RJTT 300830Z 21010KT 9999 FEW020 SCT050 20/13 Q1016",
  },
  {
    id: "overcast_egll",
    label: "双层阴云 OVC",
    airportZh: "伦敦希思罗 EGLL",
    solarElevDeg: 24,
    metar: "EGLL 301120Z 25016KT 6000 BKN015 OVC030 12/09 Q1009",
  },
  {
    id: "storm_cb",
    label: "强雷暴积雨云 +TSRA",
    airportZh: "上海浦东 ZSPD",
    solarElevDeg: 18,
    metar: "ZSPD 300930Z 13026G40KT 2000 +TSRA SCT012CB BKN024 OVC065 26/25 Q1001",
  },
  {
    id: "cat3_fog",
    label: "盲降浓雾 CAT-III",
    airportZh: "成都双流 ZUUU",
    solarElevDeg: 16,
    metar: "ZUUU 300030Z 02004KT 0350 FG VV003 09/09 Q1021",
  },
  {
    id: "blizzard_kjfk",
    label: "暴风雪 +SN LIFR",
    airportZh: "纽约肯尼迪 KJFK",
    solarElevDeg: 15,
    metar: "KJFK 301851Z 32022G34KT 1/2SM +SN FZFG OVC007 M04/M06 A2968",
  },
  {
    id: "typhoon_gust",
    label: "台风阵雨 48KT",
    airportZh: "台北桃园 RCTP",
    solarElevDeg: 20,
    metar: "RCTP 300700Z 05032G48KT 3000 +SHRA BKN010 OVC022 24/23 Q0994",
  },
  {
    id: "night_clear",
    label: "星夜微云 NIGHT",
    airportZh: "新加坡樟宜 WSSS",
    solarElevDeg: -11,
    metar: "WSSS 301500Z 03007KT 9999 FEW022 SCT130 27/23 Q1011",
  },
];

const OKTA_WEIGHT = { FEW: 0.22, SCT: 0.46, BKN: 0.76, OVC: 1.00, VV: 1.00 };

export function parseMetarString(rawInput) {
  const raw = String(rawInput || "").trim().toUpperCase().replace(/\s+/g, " ");
  const tokens = raw.split(" ").filter(Boolean);

  const parsed = {
    raw,
    station: "VHHH",
    obsTime: "300600Z",
    windDirDeg: 80,
    windKt: 10,
    gustKt: 0,
    isVariableWind: false,
    visMeters: 10000,
    cavok: false,
    clouds: [], // { cover: 'FEW'|'SCT'|'BKN'|'OVC'|'VV', baseFt: number, type: ''|'CB'|'TCU', oktas: number }
    wxCodes: [],
    rainIntensity: 0.0, // 0..1
    snowIntensity: 0.0, // 0..1
    fogDensity: 0.0,    // 0..1
    hasThunder: false,
    hasCB: false,
    tempC: 22,
    dewC: 14,
    qnhHpa: 1013,
    altimeterText: "Q1013",
    maxCloudCover: 0.0,
    ceilingFt: 99999,
    flightCategory: "VFR",
    summaryZh: "晴朗适航",
  };

  let idx = 0;
  if (tokens[idx] === "METAR" || tokens[idx] === "SPECI") idx++;
  if (tokens[idx] && /^[A-Z0-9]{4}$/.test(tokens[idx])) {
    parsed.station = tokens[idx++];
  }
  if (tokens[idx] && /^\d{6}Z$/.test(tokens[idx])) {
    parsed.obsTime = tokens[idx++];
  }
  if (tokens[idx] === "AUTO" || tokens[idx] === "COR") idx++;

  // Handle split mixed fraction visibility like "1 1/2SM"
  for (let i = idx; i < tokens.length; i++) {
    const tk = tokens[i];

    // 1. Wind: 13024G38KT | VRB04KT | 08006MPS
    const mWind = tk.match(/^(\d{3}|VRB)(\d{2,3})(?:G(\d{2,3}))?(KT|MPS|KMH)$/);
    if (mWind) {
      parsed.isVariableWind = mWind[1] === "VRB";
      parsed.windDirDeg = parsed.isVariableWind ? 180 : parseInt(mWind[1], 10);
      const unitMult = mWind[4] === "MPS" ? 1.94384 : (mWind[4] === "KMH" ? 0.539957 : 1.0);
      parsed.windKt = Math.round(parseInt(mWind[2], 10) * unitMult);
      parsed.gustKt = mWind[3] ? Math.round(parseInt(mWind[3], 10) * unitMult) : 0;
      continue;
    }

    // 2. CAVOK / SKC / CLR / NSC
    if (tk === "CAVOK") {
      parsed.cavok = true;
      parsed.visMeters = 10000;
      continue;
    }
    if (tk === "SKC" || tk === "CLR" || tk === "NSC" || tk === "NCD") {
      continue;
    }

    // 3. Visibility: 4-digit meters OR statute miles (10SM, 1/2SM, 1 1/2SM)
    if (/^\d{4}$/.test(tk)) {
      const vm = parseInt(tk, 10);
      parsed.visMeters = vm >= 9999 ? 10000 : Math.max(100, vm);
      continue;
    }
    if (/^\d+$/.test(tk) && tokens[i + 1] && /^\d+\/\d+SM$/.test(tokens[i + 1])) {
      const whole = parseInt(tk, 10);
      const [num, den] = tokens[i + 1].replace("SM", "").split("/").map(Number);
      parsed.visMeters = Math.round((whole + num / Math.max(1, den)) * 1609.34);
      i++;
      continue;
    }
    const mSm = tk.match(/^(?:M)?(\d+(?:\/\d+)?)SM$/);
    if (mSm) {
      const s = mSm[1];
      const miles = s.includes("/")
        ? s.split("/").reduce((a, b) => Number(a) / Math.max(1, Number(b)))
        : Number(s);
      parsed.visMeters = Math.min(10000, Math.max(120, Math.round(miles * 1609.34)));
      continue;
    }

    // 4. Cloud Groups: FEW020, SCT012CB, BKN025TCU, OVC007, VV003
    const mCld = tk.match(/^(FEW|SCT|BKN|OVC|VV)(\d{3}|\/\/\/)(CB|TCU)?$/);
    if (mCld) {
      const cover = mCld[1];
      const baseFt = mCld[2] === "///" ? 1500 : parseInt(mCld[2], 10) * 100;
      const ctype = mCld[3] || "";
      const w = OKTA_WEIGHT[cover] || 0.25;
      parsed.clouds.push({ cover, baseFt, type: ctype, weight: w });
      if (ctype === "CB") parsed.hasCB = true;
      continue;
    }

    // 5. Temp / Dewpoint: 26/25, M04/M06
    const mTd = tk.match(/^(M?\d{2})\/(M?\d{2})$/);
    if (mTd) {
      parsed.tempC = (mTd[1].startsWith("M") ? -1 : 1) * parseInt(mTd[1].replace("M", ""), 10);
      parsed.dewC = (mTd[2].startsWith("M") ? -1 : 1) * parseInt(mTd[2].replace("M", ""), 10);
      continue;
    }

    // 6. Altimeter / QNH: Q1018, A2992
    const mQ = tk.match(/^Q(\d{4})$/);
    if (mQ) {
      parsed.qnhHpa = parseInt(mQ[1], 10);
      parsed.altimeterText = tk;
      continue;
    }
    const mA = tk.match(/^A(\d{4})$/);
    if (mA) {
      const inHg = parseInt(mA[1], 10) / 100.0;
      parsed.qnhHpa = Math.round(inHg * 33.8639);
      parsed.altimeterText = `${tk} (${parsed.qnhHpa}hPa)`;
      continue;
    }

    // 7. Present Weather Phenomena: +TSRA, -RA, RA, +SN, FG, FZFG, BR, HZ, SHRA, DZ
    if (/^(\+|-|VC)?(TS|SH|FZ|BL|DR|MI|BC|PR)?(RA|SN|DZ|SG|IC|PL|GR|GS|FG|BR|HZ|FU|SA|DU|SQ)+$/.test(tk)) {
      parsed.wxCodes.push(tk);
      const isHeavy = tk.startsWith("+");
      const isLight = tk.startsWith("-");
      const mag = isHeavy ? 1.0 : (isLight ? 0.34 : 0.66);
      if (tk.includes("TS")) {
        parsed.hasThunder = true;
        parsed.hasCB = true;
      }
      if (tk.includes("RA") || tk.includes("DZ") || tk.includes("GR")) {
        parsed.rainIntensity = Math.max(parsed.rainIntensity, tk.includes("DZ") ? mag * 0.45 : mag);
      }
      if (tk.includes("SN") || tk.includes("SG") || tk.includes("PL")) {
        parsed.snowIntensity = Math.max(parsed.snowIntensity, mag);
      }
      if (tk.includes("FG")) {
        parsed.fogDensity = Math.max(parsed.fogDensity, 0.88);
      } else if (tk.includes("BR") || tk.includes("HZ")) {
        parsed.fogDensity = Math.max(parsed.fogDensity, 0.42);
      }
    }
  }

  parsed.clouds.sort((a, b) => a.baseFt - b.baseFt);
  for (const c of parsed.clouds) {
    parsed.maxCloudCover = Math.max(parsed.maxCloudCover, c.weight);
    if ((c.cover === "BKN" || c.cover === "OVC" || c.cover === "VV") && c.baseFt < parsed.ceilingFt) {
      parsed.ceilingFt = c.baseFt;
    }
  }

  if (parsed.visMeters < 5000) {
    const visFog = Math.pow(1.0 - Math.min(5000, parsed.visMeters) / 5000.0, 1.25);
    parsed.fogDensity = Math.max(parsed.fogDensity, visFog);
  }

  // Compute ICAO/FAA Flight Category: LIFR | IFR | MVFR | VFR
  const visSm = parsed.visMeters / 1609.34;
  const ceil = parsed.ceilingFt;
  if (ceil < 500 || visSm < 1.0) {
    parsed.flightCategory = "LIFR";
  } else if (ceil < 1000 || visSm < 3.0) {
    parsed.flightCategory = "IFR";
  } else if (ceil <= 3000 || visSm <= 5.0) {
    parsed.flightCategory = "MVFR";
  } else {
    parsed.flightCategory = "VFR";
  }

  // Concise Chinese Meteorological Summary
  const wxParts = [];
  if (parsed.cavok) wxParts.push("CAVOK 碧空万里");
  else if (parsed.hasThunder) wxParts.push(parsed.rainIntensity > 0.8 ? "强雷暴大雨 (+TSRA)" : "雷雨积雨云 (TS)");
  else if (parsed.snowIntensity > 0.05) wxParts.push(parsed.snowIntensity > 0.8 ? "强降雪暴雪 (+SN)" : "降雪 (SN)");
  else if (parsed.rainIntensity > 0.05) wxParts.push(parsed.rainIntensity > 0.8 ? "强阵雨/暴雨 (+RA)" : "降雨 (RA)");
  else if (parsed.visMeters <= 1000) wxParts.push("低能见度浓雾 (FG)");
  else if (parsed.maxCloudCover >= 0.95) wxParts.push("满天阴云 (OVC)");
  else if (parsed.maxCloudCover >= 0.70) wxParts.push("多云裂云 (BKN)");
  else if (parsed.maxCloudCover >= 0.40) wxParts.push("疏云散云 (SCT)");
  else wxParts.push("少云晴朗 (FEW)");

  const windStr = parsed.gustKt > 0
    ? `风 ${String(parsed.windDirDeg).padStart(3, "0")}°/${parsed.windKt}G${parsed.gustKt}kt`
    : `风 ${parsed.isVariableWind ? "VRB" : String(parsed.windDirDeg).padStart(3, "0") + "°"}/${parsed.windKt}kt`;
  const visStr = parsed.visMeters >= 9999 ? "能见度 ≥10km" : `能见度 ${parsed.visMeters}m`;
  parsed.summaryZh = `${wxParts.join(" · ")} ｜ ${windStr} ｜ ${visStr}`;

  return parsed;
}

// ---------------------------------------------------------------------------
// 3D Volumetric Cloud Decks, GPU Rain/Snow, CB Lightning & Sky/Fog Controller
// ---------------------------------------------------------------------------
function lerpHex(hexA, hexB, t) {
  const cA = new THREE.Color(hexA);
  const cB = new THREE.Color(hexB);
  return cA.lerp(cB, Math.max(0, Math.min(1, t)));
}

function makeVolumetricCloudTexture(variant = "cumulus") {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 256;
  const ctx = c.getContext("2d");

  const lobes = variant === "stratus"
    ? [
        [256, 142, 230, 0.48], [135, 148, 170, 0.42], [380, 148, 175, 0.42],
        [210, 132, 145, 0.52], [310, 135, 145, 0.50],
      ]
    : variant === "cb"
      ? [
          [256, 168, 185, 0.82], [160, 172, 145, 0.72], [352, 172, 145, 0.72],
          [220, 108, 128, 0.86], [298, 112, 122, 0.84], [256, 68, 104, 0.78],
        ]
      : [
          [256, 152, 152, 0.66], [156, 162, 116, 0.54], [356, 160, 120, 0.56],
          [216, 112, 98, 0.78], [300, 116, 94, 0.76], [98, 176, 82, 0.40], [414, 175, 84, 0.40],
        ];

  lobes.forEach(([x, y, r, a]) => {
    const g = ctx.createRadialGradient(x, y - r * 0.16, 4, x, y, r);
    if (variant === "cb") {
      g.addColorStop(0.0, `rgba(210, 220, 230, ${a})`);
      g.addColorStop(0.45, `rgba(118, 132, 148, ${a * 0.82})`);
      g.addColorStop(0.78, `rgba(62, 72, 86, ${a * 0.45})`);
      g.addColorStop(1.0, "rgba(44, 52, 64, 0)");
    } else {
      g.addColorStop(0.0, `rgba(255, 255, 255, ${a})`);
      g.addColorStop(0.54, `rgba(232, 241, 243, ${a * 0.56})`);
      g.addColorStop(1.0, "rgba(215, 228, 232, 0)");
    }
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 512, 256);
  });

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeSnowflakeSpriteTexture() {
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 64;
  const ctx = c.getContext("2d");
  const g = ctx.createRadialGradient(32, 32, 1, 32, 32, 30);
  g.addColorStop(0.0, "rgba(255, 255, 255, 0.96)");
  g.addColorStop(0.45, "rgba(235, 246, 255, 0.62)");
  g.addColorStop(1.0, "rgba(220, 238, 255, 0.0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class MetarWeatherStage {
  constructor(scene, pmremGenerator, lights, onThunderCallback) {
    this.scene = scene;
    this.pmremGenerator = pmremGenerator;
    this.lights = lights; // { sunLight, rimLight, bounceLight, ambientLight }
    this.onThunder = onThunderCallback;

    this.parsed = parseMetarString(METAR_PRESETS[0].metar);
    this.solarElevDeg = 42;
    this.cloudScaleOverride = 1.0;
    this.precipScaleOverride = 1.0;
    this.isClayMode = false;

    this.root = new THREE.Group();
    this.root.name = "MetarVolumetricWeatherStage";
    this.scene.add(this.root);

    this.texCumulus = makeVolumetricCloudTexture("cumulus");
    this.texStratus = makeVolumetricCloudTexture("stratus");
    this.texCb      = makeVolumetricCloudTexture("cb");

    this.cloudDecks = new THREE.Group();
    this.root.add(this.cloudDecks);
    this.cloudItems = [];

    // CB Lightning Flash PointLight & State
    this.lightningLight = new THREE.DirectionalLight(0xD8ECFF, 0.0);
    this.lightningLight.position.set(-8, 14, -10);
    this.scene.add(this.lightningLight);
    this.nextLightningTimer = 4.5;
    this.lightningPulse = 0.0;

    // GPU Wind-Slanted Rain System (3,000 streaks)
    this.rainCount = 3000;
    this.rainSeeds = new Float32Array(this.rainCount * 4);
    const rainPos = new Float32Array(this.rainCount * 6);
    for (let i = 0; i < this.rainCount; i++) {
      this.rainSeeds[i * 4 + 0] = (Math.random() - 0.5) * 26.0;
      this.rainSeeds[i * 4 + 1] = (Math.random() - 0.5) * 16.0;
      this.rainSeeds[i * 4 + 2] = (Math.random() - 0.5) * 26.0;
      this.rainSeeds[i * 4 + 3] = 0.75 + Math.random() * 0.55;
    }
    const rainGeo = new THREE.BufferGeometry();
    rainGeo.setAttribute("position", new THREE.BufferAttribute(rainPos, 3));
    this.rainMat = new THREE.LineBasicMaterial({
      color: 0xD4E6F4,
      transparent: true,
      opacity: 0.0,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.rainLines = new THREE.LineSegments(rainGeo, this.rainMat);
    this.rainLines.visible = false;
    this.rainLines.frustumCulled = false;
    this.root.add(this.rainLines);

    // GPU 3D Swirling Snow System (2,200 flakes)
    this.snowCount = 2200;
    const snowPos = new Float32Array(this.snowCount * 3);
    this.snowPhase = new Float32Array(this.snowCount);
    for (let i = 0; i < this.snowCount; i++) {
      snowPos[i * 3 + 0] = (Math.random() - 0.5) * 24.0;
      snowPos[i * 3 + 1] = (Math.random() - 0.5) * 15.0;
      snowPos[i * 3 + 2] = (Math.random() - 0.5) * 24.0;
      this.snowPhase[i] = Math.random() * Math.PI * 2;
    }
    const snowGeo = new THREE.BufferGeometry();
    snowGeo.setAttribute("position", new THREE.BufferAttribute(snowPos, 3));
    this.snowMat = new THREE.PointsMaterial({
      map: makeSnowflakeSpriteTexture(),
      size: 0.11,
      transparent: true,
      opacity: 0.0,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.snowPoints = new THREE.Points(snowGeo, this.snowMat);
    this.snowPoints.visible = false;
    this.snowPoints.frustumCulled = false;
    this.root.add(this.snowPoints);

    this.currentSkyTex = null;
    this.currentEnvRT = null;
    this.wetFactor = 0.0;
    this.tyndallBeamBoost = 1.0;
  }

  applyMetarAndSolar(metarStr, solarElevDeg = this.solarElevDeg, isClay = false) {
    this.isClayMode = Boolean(isClay);
    if (typeof solarElevDeg === "number" && Number.isFinite(solarElevDeg)) {
      this.solarElevDeg = solarElevDeg;
    }
    if (metarStr) {
      this.parsed = parseMetarString(metarStr);
    }

    this._rebuildCloudStrata();
    this._rebuildAtmosphericLightingAndSky();
    return this.parsed;
  }

  _rebuildCloudStrata() {
    while (this.cloudDecks.children.length > 0) {
      const ch = this.cloudDecks.children[0];
      ch.material?.dispose?.();
      this.cloudDecks.remove(ch);
    }
    this.cloudItems = [];
    if (this.isClayMode) {
      this.cloudDecks.visible = false;
      return;
    }

    const p = this.parsed;
    const layers = p.clouds.length > 0
      ? p.clouds
      : (p.cavok ? [{ cover: "FEW", baseFt: 18000, type: "", weight: 0.10 }] : []);

    // Deterministic seeded PRNG so each METAR station creates a repeatable, balanced 3D cloudscape
    let seed = 1337;
    for (let i = 0; i < p.raw.length; i++) seed = (seed * 31 + p.raw.charCodeAt(i)) >>> 0;
    const rnd = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296.0;
    };

    layers.forEach((layer, lIdx) => {
      const effW = Math.min(1.0, layer.weight * this.cloudScaleOverride);
      if (effW < 0.04) return;
      const isCB = layer.type === "CB" || p.hasCB;
      const isStratus = layer.cover === "OVC" || layer.cover === "VV" || layer.baseFt <= 1600;
      const count = Math.round(10 + effW * (isStratus ? 34 : 26));

      // Map METAR cloud altitude (`baseFt` 300ft .. 25,000ft) into 3D vertical strata relative to aircraft!
      // Protected clear viewing sphere (`dist >= 24m` at aircraft level; low undercast decks sit below `y < -3.2m`)
      // guarantees no cloud billboard ever blocks the camera-to-aircraft line of sight!
      const altNorm = Math.min(1.0, layer.baseFt / 16000.0);
      const yCenter = -4.6 + altNorm * 8.4 + lIdx * 1.25;
      const tex = isCB ? this.texCb : (isStratus ? this.texStratus : this.texCumulus);

      for (let k = 0; k < count; k++) {
        const ang = rnd() * Math.PI * 2.0;
        let y = yCenter + (rnd() - 0.5) * (isStratus ? 1.5 : 3.2);
        const isMidBand = y > -2.8 && y < 3.0;
        const minRing = isMidBand ? 26.0 : 18.0;
        const dist = minRing + rnd() * 44.0;
        const x = Math.cos(ang) * dist;
        const z = Math.sin(ang) * dist - 3.5;

        const w = (isStratus ? 24.0 : 16.0) + rnd() * 20.0;
        const h = w * (isCB ? 0.66 : (isStratus ? 0.30 : 0.44));
        const mat = new THREE.MeshBasicMaterial({
          map: tex,
          transparent: true,
          opacity: Math.min(0.92, (0.30 + 0.54 * effW) * (isCB ? 0.94 : 0.86)),
          depthWrite: false,
        });
        const plane = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
        plane.position.set(x, y, z);
        this.cloudDecks.add(plane);
        this.cloudItems.push({
          mesh: plane,
          baseOp: mat.opacity,
          isCB,
          speedMult: 0.75 + 0.5 * rnd() + altNorm * 0.35,
          spanRadius: 70.0,
        });
      }
    });

    this.cloudDecks.visible = this.cloudItems.length > 0;
  }

  _rebuildAtmosphericLightingAndSky() {
    if (this.isClayMode) {
      this._applyClayEnvironment();
      return;
    }

    const p = this.parsed;
    const elev = this.solarElevDeg; // -15..+65 deg
    const overcast = Math.min(1.0, p.maxCloudCover * this.cloudScaleOverride);
    const storm = p.hasThunder || p.hasCB ? 1.0 : Math.min(1.0, p.rainIntensity * 0.8);
    const fogAmt = p.fogDensity;

    // Solar day/golden/night blend factors
    const dayT = THREE.MathUtils.smoothstep(elev, -3.0, 18.0);
    const goldenT = Math.max(0.0, 1.0 - Math.abs(elev - 4.5) / 11.5);
    const nightT = 1.0 - THREE.MathUtils.smoothstep(elev, -9.0, 1.5);

    // Sky palette blending: Clear Day <-> Golden Hour <-> Night <-> Overcast / Storm Slate
    let cZenith  = lerpHex("#050B0D", "#0E3342", dayT);
    let cMid     = lerpHex("#0B1B1D", "#2B6673", dayT);
    let cHorizon = lerpHex("#163132", "#B8DCDA", dayT);
    let cGround  = lerpHex("#081212", "#597977", dayT);

    if (goldenT > 0.01) {
      cZenith.lerp(new THREE.Color("#102428"), goldenT * 0.75);
      cMid.lerp(new THREE.Color("#335150"), goldenT * 0.82);
      cHorizon.lerp(new THREE.Color("#E8AA6B"), goldenT * 0.92);
      cGround.lerp(new THREE.Color("#394640"), goldenT * 0.80);
    }

    // Overcast / Fog / Storm desaturation & darkening
    const slateMix = Math.min(0.92, overcast * 0.68 + fogAmt * 0.45 + storm * 0.35) * (0.25 + 0.75 * dayT);
    if (slateMix > 0.01) {
      const ovZ = storm > 0.4 ? "#1B2630" : (p.snowIntensity > 0.2 ? "#5A6B76" : "#3E4F57");
      const ovM = storm > 0.4 ? "#2B3946" : (p.snowIntensity > 0.2 ? "#84949E" : "#64767E");
      const ovH = storm > 0.4 ? "#485866" : (p.snowIntensity > 0.2 ? "#C7D2D8" : "#9BAAB0");
      const ovG = storm > 0.4 ? "#202A32" : (p.snowIntensity > 0.2 ? "#7B8890" : "#4E5C62");
      cZenith.lerp(new THREE.Color(ovZ), slateMix);
      cMid.lerp(new THREE.Color(ovM), slateMix);
      cHorizon.lerp(new THREE.Color(ovH), slateMix);
      cGround.lerp(new THREE.Color(ovG), slateMix);
    }

    // Build Equirectangular Sky Dome & PMREM Environment Map
    const W = nightT > 0.5 ? 1536 : 1024;
    const H = W >> 1;
    const can = document.createElement("canvas");
    can.width = W;
    can.height = H;
    const ctx = can.getContext("2d");
    const cUpperMid = cZenith.clone().lerp(cMid, 0.65);
    const cSoftLow  = cMid.clone().lerp(cHorizon, 0.68);
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0.00, `#${cZenith.getHexString()}`);
    g.addColorStop(0.24, `#${cUpperMid.getHexString()}`);
    g.addColorStop(0.40, `#${cSoftLow.getHexString()}`);
    g.addColorStop(0.52, `#${cHorizon.getHexString()}`);
    g.addColorStop(0.68, `#${cGround.getHexString()}`);
    g.addColorStop(1.00, `#${cZenith.getHexString()}`);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    // Sun disk in sky dome when solar elevation > -2° and not thick overcast
    const sunVis = Math.max(0.0, (1.0 - overcast * 0.88 - fogAmt * 0.85) * THREE.MathUtils.smoothstep(elev, -2, 8));
    if (sunVis > 0.03) {
      const sx = W * 0.72;
      const sy = H * (0.53 - (Math.max(0, elev) / 90.0) * 0.38);
      const sr = H * (0.14 + goldenT * 0.16);
      const sg = ctx.createRadialGradient(sx, sy, 3, sx, sy, sr);
      sg.addColorStop(0.0, `rgba(255, 250, 232, ${0.95 * sunVis})`);
      sg.addColorStop(0.32, `rgba(250, 202, 136, ${0.42 * sunVis})`);
      sg.addColorStop(1.0, "rgba(250, 195, 125, 0)");
      ctx.fillStyle = sg;
      ctx.fillRect(0, 0, W, H);
    }

    // Subtle stars in night sky when clear/FEW
    if (nightT > 0.45 && overcast < 0.65) {
      const starAlpha = (nightT - 0.4) * (1.0 - overcast) * 0.75;
      ctx.fillStyle = `rgba(235, 246, 255, ${starAlpha})`;
      for (let s = 0; s < 140; s++) {
        const px = ((s * 977) % W);
        const py = ((s * 613) % Math.floor(H * 0.46));
        ctx.fillRect(px, py, s % 5 === 0 ? 2 : 1.3, s % 5 === 0 ? 2 : 1.3);
      }
    }

    const skyTex = new THREE.CanvasTexture(can);
    skyTex.mapping = THREE.EquirectangularReflectionMapping;
    skyTex.colorSpace = THREE.SRGBColorSpace;
    const envRT = this.pmremGenerator.fromEquirectangular(skyTex);

    if (this.currentSkyTex) this.currentSkyTex.dispose();
    if (this.currentEnvRT) this.currentEnvRT.dispose();
    this.currentSkyTex = skyTex;
    this.currentEnvRT = envRT;

    this.scene.background = skyTex;
    this.scene.environment = envRT.texture;

    // Position Sun DirectionalLight at true solar elevation!
    const radEl = THREE.MathUtils.degToRad(Math.max(4, Math.abs(elev)));
    const sunAz = THREE.MathUtils.degToRad(38);
    this.lights.sunLight.position.set(
      Math.cos(radEl) * Math.cos(sunAz) * 18.0,
      Math.sin(radEl) * 18.0 * (elev < -2 ? 0.45 : 1.0),
      Math.cos(radEl) * Math.sin(sunAz) * 18.0
    );

    const sunCol = lerpHex("#98C0D6", "#FFFDF8", dayT);
    if (goldenT > 0.01) sunCol.lerp(new THREE.Color("#FFD8A2"), goldenT * 0.9);
    if (overcast > 0.2) sunCol.lerp(new THREE.Color("#C9D6DE"), overcast * 0.65);

    const directAtten = 1.0 - overcast * 0.62 - fogAmt * 0.48 - storm * 0.22;
    this.lights.sunLight.color.copy(sunCol);
    this.lights.sunLight.intensity = (0.85 + 2.25 * dayT) * Math.max(0.22, directAtten);

    const rimCol = lerpHex("#64A2B8", "#BAE6F2", dayT);
    if (goldenT > 0.01) rimCol.lerp(new THREE.Color("#FFA464"), goldenT * 0.85);
    this.lights.rimLight.color.copy(rimCol);
    this.lights.rimLight.intensity = (1.0 + 0.55 * goldenT + 0.35 * dayT) * (1.0 - fogAmt * 0.35);

    // Overcast & Snow boost diffuse sky ambient bounce while attenuating harsh direct sun!
    const ambCol = cMid.clone().lerp(cHorizon, 0.55);
    this.lights.ambientLight.color.copy(ambCol);
    this.lights.ambientLight.intensity =
      (0.68 + 0.62 * dayT) * (1.0 + overcast * 0.36 + p.snowIntensity * 0.25);

    // Exponential Atmospheric Visibility Fog (`THREE.FogExp2` calibrated to METAR `visMeters`!)
    // At 350m CAT-III fog -> density ~0.044 (wraps wingtips & distant clouds in dense fog while keeping airframe crisp!)
    const fogDens = p.visMeters >= 9500
      ? 0.0009
      : Math.min(0.045, 0.0018 + 13.8 / Math.max(300, p.visMeters));
    this.scene.fog = new THREE.FogExp2(cHorizon.clone(), fogDens);

    // Cloud tint & wet-airframe PBR response
    const cldTint = lerpHex("#314A50", "#F7FBFB", dayT);
    if (goldenT > 0.01) cldTint.lerp(new THREE.Color("#FCE0C4"), goldenT * 0.88);
    if (storm > 0.3) cldTint.lerp(new THREE.Color("#6E7E8D"), 0.58);

    this.cloudItems.forEach((it) => {
      it.mesh.material.color.copy(it.isCB ? cldTint.clone().multiplyScalar(0.76) : cldTint);
    });

    this.wetFactor = Math.min(1.0, p.rainIntensity * this.precipScaleOverride);
    this.tyndallBeamBoost = 1.0 + fogAmt * 1.65 + this.wetFactor * 0.75 + p.snowIntensity * 0.85;
  }

  _applyClayEnvironment() {
    this.scene.fog = null;
    this.rainLines.visible = false;
    this.snowPoints.visible = false;
    this.wetFactor = 0.0;
    this.tyndallBeamBoost = 1.0;

    const can = document.createElement("canvas");
    can.width = 512;
    can.height = 256;
    const ctx = can.getContext("2d");
    const g = ctx.createLinearGradient(0, 0, 0, 256);
    g.addColorStop(0.0, "#1B2623");
    g.addColorStop(0.5, "#364A44");
    g.addColorStop(1.0, "#1A2421");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 512, 256);
    const skyTex = new THREE.CanvasTexture(can);
    skyTex.mapping = THREE.EquirectangularReflectionMapping;
    skyTex.colorSpace = THREE.SRGBColorSpace;
    const envRT = this.pmremGenerator.fromEquirectangular(skyTex);
    if (this.currentSkyTex) this.currentSkyTex.dispose();
    if (this.currentEnvRT) this.currentEnvRT.dispose();
    this.currentSkyTex = skyTex;
    this.currentEnvRT = envRT;
    this.scene.background = skyTex;
    this.scene.environment = envRT.texture;
    this.lights.sunLight.color.setHex(0xFFFFFF);
    this.lights.sunLight.intensity = 2.7;
    this.lights.rimLight.color.setHex(0xCBE5D8);
    this.lights.rimLight.intensity = 1.45;
    this.lights.ambientLight.color.setHex(0x9EB2AA);
    this.lights.ambientLight.intensity = 1.15;
  }

  getDerivedAtmosphereMetrics() {
    const nightT = 1.0 - THREE.MathUtils.smoothstep(this.solarElevDeg, -9.0, 2.0);
    const goldenT = Math.max(0.0, 1.0 - Math.abs(this.solarElevDeg - 4.5) / 12.0);
    const overcast = Math.min(1.0, this.parsed.maxCloudCover * this.cloudScaleOverride);
    // Cabin windows glow warmly at night, golden hour, and dark thunderstorm/overcast conditions!
    const cabinEmissiveInt = this.isClayMode
      ? 0.0
      : Math.min(1.45, 0.12 + nightT * 1.28 + goldenT * 0.34 + overcast * 0.22 + (this.parsed.hasThunder ? 0.24 : 0));
    return {
      isNightLike: this.solarElevDeg < -1.5,
      isGoldenLike: Math.abs(this.solarElevDeg - 4.5) < 10.0,
      cabinEmissiveInt,
      wetFactor: this.wetFactor,
      tyndallBeamBoost: this.tyndallBeamBoost,
      windKt: this.parsed.windKt + (this.parsed.gustKt > 0 ? (this.parsed.gustKt - this.parsed.windKt) * 0.5 : 0),
      rainIntensity: Math.min(1.0, this.parsed.rainIntensity * this.precipScaleOverride),
      snowIntensity: Math.min(1.0, this.parsed.snowIntensity * this.precipScaleOverride),
    };
  }

  updateFrame(dt, elapsedSec, camera, reducedMotion = false) {
    if (this.isClayMode) return;
    const p = this.parsed;

    // Wind velocity vector in 3D space from METAR `windDirDeg` & `windKt`
    const windRad = THREE.MathUtils.degToRad(p.windDirDeg || 80);
    const effKt = p.windKt + (p.gustKt > p.windKt ? (p.gustKt - p.windKt) * (0.5 + 0.5 * Math.sin(elapsedSec * 0.7)) : 0);
    const windSpeed = (0.35 + (effKt / 22.0) * 1.85) * (reducedMotion ? 0.0 : 1.0);
    const wx = -Math.sin(windRad) * windSpeed;
    const wz = -Math.cos(windRad) * windSpeed;

    // 1. Billboard & drift 3-strata 3D clouds with camera-proximity & viewing-corridor soft fade
    for (let i = 0; i < this.cloudItems.length; i++) {
      const it = this.cloudItems[i];
      const m = it.mesh;
      m.position.x += wx * it.speedMult * dt;
      m.position.z += wz * it.speedMult * dt;
      const R = it.spanRadius;
      if (m.position.x > R) m.position.x -= R * 2;
      else if (m.position.x < -R) m.position.x += R * 2;
      if (m.position.z > R) m.position.z -= R * 2;
      else if (m.position.z < -R) m.position.z += R * 2;

      const camDist = m.position.distanceTo(camera.position);
      const origXZ = Math.hypot(m.position.x, m.position.z);
      const camFade = THREE.MathUtils.smoothstep(camDist, 14.0, 23.0);
      const corridorFade = Math.abs(m.position.y) < 3.0
        ? THREE.MathUtils.smoothstep(origXZ, 18.0, 26.0)
        : THREE.MathUtils.smoothstep(origXZ, 10.0, 18.0);
      m.material.opacity = it.baseOp * camFade * corridorFade;
      m.quaternion.copy(camera.quaternion);
    }

    // 2. GPU Wind-Slanted Rain Streaks (`-RA / RA / +RA / +TSRA`)
    const rainInt = Math.min(1.0, p.rainIntensity * this.precipScaleOverride);
    this.rainLines.visible = rainInt > 0.02;
    if (this.rainLines.visible) {
      this.rainMat.opacity = (0.20 + 0.42 * rainInt) * (this.solarElevDeg < 0 ? 0.78 : 0.95);
      const posArr = this.rainLines.geometry.attributes.position.array;
      const fallSpeed = reducedMotion ? 0.0 : (17.0 + 11.0 * rainInt);
      const streakLen = 0.42 + 0.48 * rainInt;
      const slantX = wx * 0.12;
      const slantZ = wz * 0.12;
      const activeN = Math.floor(this.rainCount * (0.35 + 0.65 * rainInt));

      for (let i = 0; i < this.rainCount; i++) {
        const b = i * 6;
        if (i >= activeN) {
          posArr[b] = posArr[b + 3] = 0;
          posArr[b + 1] = posArr[b + 4] = 999;
          posArr[b + 2] = posArr[b + 5] = 0;
          continue;
        }
        const s = i * 4;
        let x = this.rainSeeds[s + 0];
        let y = this.rainSeeds[s + 1] - fallSpeed * this.rainSeeds[s + 3] * dt;
        let z = this.rainSeeds[s + 2];
        x += wx * 0.85 * dt;
        z += wz * 0.85 * dt;
        if (y < -8.0) {
          y += 16.0;
          x = (Math.random() - 0.5) * 26.0;
          z = (Math.random() - 0.5) * 26.0;
        }
        if (x > 13) x -= 26; else if (x < -13) x += 26;
        if (z > 13) z -= 26; else if (z < -13) z += 26;
        this.rainSeeds[s + 0] = x;
        this.rainSeeds[s + 1] = y;
        this.rainSeeds[s + 2] = z;

        posArr[b + 0] = x;
        posArr[b + 1] = y;
        posArr[b + 2] = z;
        posArr[b + 3] = x + slantX;
        posArr[b + 4] = y - streakLen;
        posArr[b + 5] = z + slantZ;
      }
      this.rainLines.geometry.attributes.position.needsUpdate = true;
    }

    // 3. GPU 3D Swirling Snowflakes (`-SN / SN / +SN`)
    const snowInt = Math.min(1.0, p.snowIntensity * this.precipScaleOverride);
    this.snowPoints.visible = snowInt > 0.02;
    if (this.snowPoints.visible) {
      this.snowMat.opacity = 0.45 + 0.48 * snowInt;
      this.snowMat.size = 0.08 + 0.06 * snowInt;
      const sArr = this.snowPoints.geometry.attributes.position.array;
      const fallS = reducedMotion ? 0.0 : (1.8 + 2.0 * snowInt);
      for (let i = 0; i < this.snowCount; i++) {
        const b = i * 3;
        const ph = this.snowPhase[i];
        let x = sArr[b + 0] + (wx * 0.55 + Math.sin(elapsedSec * 1.6 + ph) * 0.45) * dt;
        let y = sArr[b + 1] - fallS * dt;
        let z = sArr[b + 2] + (wz * 0.55 + Math.cos(elapsedSec * 1.4 + ph) * 0.45) * dt;
        if (y < -7.5) y += 15.0;
        if (x > 12) x -= 24; else if (x < -12) x += 24;
        if (z > 12) z -= 24; else if (z < -12) z += 24;
        sArr[b + 0] = x;
        sArr[b + 1] = y;
        sArr[b + 2] = z;
      }
      this.snowPoints.geometry.attributes.position.needsUpdate = true;
    }

    // 4. Cumulonimbus (`TS / CB`) Multi-Pulse Sheet Lightning & Distance-Delayed Rolling Thunder!
    if ((p.hasThunder || p.hasCB) && !reducedMotion) {
      this.nextLightningTimer -= dt;
      if (this.nextLightningTimer <= 0) {
        this.nextLightningTimer = 4.2 + Math.random() * 6.5;
        this.lightningPulse = 1.0;
        this.lightningLight.position.set((Math.random() - 0.5) * 24, 9 + Math.random() * 8, (Math.random() - 0.5) * 24);
        if (this.onThunder) {
          setTimeout(() => this.onThunder(0.7 + Math.random() * 0.3), 380 + Math.random() * 900);
        }
      }
      if (this.lightningPulse > 0.005) {
        this.lightningPulse = Math.max(0, this.lightningPulse - dt * 4.2);
        const flicker = this.lightningPulse > 0.55 ? 1.0 : (Math.sin(this.lightningPulse * 42.0) > 0 ? 0.85 : 0.15);
        this.lightningLight.intensity = this.lightningPulse * flicker * 5.2;
      } else {
        this.lightningLight.intensity = 0.0;
      }
    } else {
      this.lightningLight.intensity = 0.0;
    }
  }
}
