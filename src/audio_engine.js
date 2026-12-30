/**
 * LiveryAtlas v8.0 Open-Source Aviation Hybrid Acoustic & FCOM Systems Physics Engine
 * ===============================================================================
 * Combines 28 real recorded open-source FlightGear `fgdata/Sounds/` WAV stems (`GPL-2.0+`)
 * with real-time 60fps Web Audio DSP (multi-spool N1/N2/N3 pitch tracking, stereo spatial
 * panning for Left/Right wing engines, supersonic fan-tip buzz-saw harmonics, APU centrifugal
 * turbine sweep, hydraulic gear door/pump/slipstream/3-Green downlock clunk, ballscrew
 * flap/slat actuator whine, speedbrake buffet rumble, and METAR wind/rain/CB thunder).
 */

const AUDIO_STEM_FILES = {
  starterStart:    "assets/audio/starter_start.wav",
  starterLoop:     "assets/audio/starter_loop.wav",
  starterStop:     "assets/audio/starter_stop.wav",
  turbineStart:    "assets/audio/turbine_start.wav",
  turbineLoop:     "assets/audio/turbine_loop.wav",
  turbineShutdown: "assets/audio/turbine_shutdown.wav",
  whine:           "assets/audio/whine.wav",
  exhaustStart:    "assets/audio/exhaust_start.wav",
  exhaustLoop:     "assets/audio/exhaust_loop.wav",
  exhaustShutdown: "assets/audio/exhaust_shutdown.wav",
  jet:             "assets/audio/jet.wav",
  fan:             "assets/audio/fan.wav",
  buzzSaw:         "assets/audio/turbojet_fan.wav",
  turboprop:       "assets/audio/turboprop1.wav",
  prop:            "assets/audio/prop.wav",
  bladeVortex:     "assets/audio/blade_vortex.wav",
  gearTransit:     "assets/audio/gear.wav",
  gearLock:        "assets/audio/gear-lck.wav",
  doorClose:       "assets/audio/door_close.wav",
  flaps:           "assets/audio/flaps.wav",
  rumble:          "assets/audio/rumble.wav",
  avionics400:     "assets/audio/avionics-400Hz.wav",
  click:           "assets/audio/click.wav",
  beep:            "assets/audio/beep.wav",
  rain:            "assets/audio/rain-windshield.wav",
  wind:            "assets/audio/wind.wav",
  thunder1:        "assets/audio/thunder1.wav",
  thunder2:        "assets/audio/thunder2.wav",
};

/**
 * Fact-Researched FCOM Engine, APU & Landing Gear Timing Specifications across all 25 Aircraft
 */
export const AIRCRAFT_FCOM_PROFILES = {
  A359: { family: "RR_TRENT", engineModel: "Trent XWB-84 (3-Spool)", blades: 22, maxRpm: 2700, idleN1: 20.8, cruiseN1: 86.4, startSec: 54, stopSec: 62, starter: "pneumatic", apuModel: "Honeywell HGT1700", apuStartSec: 52, apuStopSec: 32, gearExtSec: 13.5, gearRetSec: 12.2 },
  A35K: { family: "RR_TRENT", engineModel: "Trent XWB-97 (3-Spool)", blades: 22, maxRpm: 2700, idleN1: 21.2, cruiseN1: 87.2, startSec: 56, stopSec: 64, starter: "pneumatic", apuModel: "Honeywell HGT1700", apuStartSec: 52, apuStopSec: 32, gearExtSec: 14.2, gearRetSec: 12.8 },
  A388: { family: "RR_TRENT", engineModel: "Trent 970 / GP7270",     blades: 24, maxRpm: 2900, idleN1: 20.5, cruiseN1: 85.8, startSec: 58, stopSec: 66, starter: "pneumatic", apuModel: "PW980A Twin-Shaft", apuStartSec: 56, apuStopSec: 34, gearExtSec: 16.5, gearRetSec: 15.2 },
  A339: { family: "RR_TRENT", engineModel: "Trent 7000-72 (3-Spool)", blades: 20, maxRpm: 2900, idleN1: 21.0, cruiseN1: 86.0, startSec: 52, stopSec: 58, starter: "pneumatic", apuModel: "Honeywell 331-350C", apuStartSec: 48, apuStopSec: 30, gearExtSec: 13.2, gearRetSec: 12.0 },
  A333: { family: "RR_TRENT", engineModel: "Trent 772B-60 (3-Spool)", blades: 26, maxRpm: 3600, idleN1: 22.0, cruiseN1: 86.5, startSec: 49, stopSec: 55, starter: "pneumatic", apuModel: "Honeywell 331-350", apuStartSec: 48, apuStopSec: 30, gearExtSec: 13.0, gearRetSec: 11.8 },
  A332: { family: "RR_TRENT", engineModel: "Trent 772B-60 (3-Spool)", blades: 26, maxRpm: 3600, idleN1: 22.0, cruiseN1: 86.5, startSec: 49, stopSec: 55, starter: "pneumatic", apuModel: "Honeywell 331-350", apuStartSec: 48, apuStopSec: 30, gearExtSec: 13.0, gearRetSec: 11.8 },
  A346: { family: "RR_TRENT", engineModel: "Trent 556-61 (3-Spool)",  blades: 26, maxRpm: 3700, idleN1: 21.8, cruiseN1: 86.8, startSec: 50, stopSec: 56, starter: "pneumatic", apuModel: "Honeywell 331-600", apuStartSec: 50, apuStopSec: 31, gearExtSec: 14.5, gearRetSec: 13.4 },

  B77W: { family: "GE_HEAVY", engineModel: "GE90-115B (3.25m Composite)", blades: 22, maxRpm: 2355, idleN1: 18.6, cruiseN1: 85.4, startSec: 66, stopSec: 72, starter: "pneumatic", apuModel: "Honeywell 331-500B", apuStartSec: 54, apuStopSec: 33, gearExtSec: 15.0, gearRetSec: 13.8 },
  B789: { family: "GE_HEAVY", engineModel: "GEnx-1B74 (Dual Electric Start)", blades: 18, maxRpm: 2560, idleN1: 19.4, cruiseN1: 85.9, startSec: 62, stopSec: 68, starter: "electric", apuModel: "APS5000 All-Electric", apuStartSec: 49, apuStopSec: 30, gearExtSec: 13.0, gearRetSec: 11.8 },
  B788: { family: "GE_HEAVY", engineModel: "GEnx-1B70 (Dual Electric Start)", blades: 18, maxRpm: 2560, idleN1: 19.4, cruiseN1: 85.9, startSec: 60, stopSec: 66, starter: "electric", apuModel: "APS5000 All-Electric", apuStartSec: 49, apuStopSec: 30, gearExtSec: 12.8, gearRetSec: 11.6 },
  B78X: { family: "GE_HEAVY", engineModel: "GEnx-1B76 (Dual Electric Start)", blades: 18, maxRpm: 2560, idleN1: 19.6, cruiseN1: 86.2, startSec: 63, stopSec: 68, starter: "electric", apuModel: "APS5000 All-Electric", apuStartSec: 49, apuStopSec: 30, gearExtSec: 13.2, gearRetSec: 12.0 },
  B748: { family: "GE_HEAVY", engineModel: "GEnx-2B67 (Composite Scimitar)",  blades: 18, maxRpm: 2820, idleN1: 19.8, cruiseN1: 86.0, startSec: 58, stopSec: 64, starter: "pneumatic", apuModel: "PW901C Superjumbo", apuStartSec: 55, apuStopSec: 34, gearExtSec: 15.8, gearRetSec: 14.6 },

  B744: { family: "CFM_CF6",  engineModel: "GE CF6-80C2B1F (30-Blade Snubber)", blades: 30, maxRpm: 3280, idleN1: 22.8, cruiseN1: 87.4, startSec: 46, stopSec: 54, starter: "pneumatic", apuModel: "PW901A Tailcone", apuStartSec: 54, apuStopSec: 33, gearExtSec: 15.5, gearRetSec: 14.4 },
  B763: { family: "CFM_CF6",  engineModel: "GE CF6-80C2B6F (30-Blade Snubber)", blades: 30, maxRpm: 3280, idleN1: 22.6, cruiseN1: 87.0, startSec: 45, stopSec: 52, starter: "pneumatic", apuModel: "Honeywell 331-250", apuStartSec: 47, apuStopSec: 29, gearExtSec: 13.0, gearRetSec: 11.8 },
  B752: { family: "RR_TRENT", engineModel: "RB211-535E4 (24-Blade Wide-Chord)", blades: 24, maxRpm: 3900, idleN1: 23.0, cruiseN1: 87.2, startSec: 44, stopSec: 50, starter: "pneumatic", apuModel: "Honeywell 331-200", apuStartSec: 46, apuStopSec: 28, gearExtSec: 12.2, gearRetSec: 11.2 },

  C919: { family: "LEAP_GTF", engineModel: "CFM LEAP-1C (FADEC Dry-Crank)", blades: 18, maxRpm: 3850, idleN1: 19.6, cruiseN1: 86.4, startSec: 60, stopSec: 54, starter: "bowed_dry_crank", apuModel: "Honeywell HGT750", apuStartSec: 46, apuStopSec: 28, gearExtSec: 10.8, gearRetSec: 9.8 },
  B739: { family: "LEAP_GTF", engineModel: "CFM LEAP-1B (FADEC Dry-Crank)", blades: 18, maxRpm: 4580, idleN1: 19.8, cruiseN1: 86.8, startSec: 58, stopSec: 52, starter: "bowed_dry_crank", apuModel: "Honeywell 131-9B", apuStartSec: 45, apuStopSec: 28, gearExtSec: 10.6, gearRetSec: 9.6 },
  A223: { family: "LEAP_GTF", engineModel: "PW1524G Geared Turbofan (3:1)", blades: 20, maxRpm: 3350, idleN1: 18.8, cruiseN1: 85.2, startSec: 62, stopSec: 55, starter: "bowed_dry_crank", apuModel: "Honeywell 131-9C", apuStartSec: 44, apuStopSec: 27, gearExtSec: 10.2, gearRetSec: 9.4 },

  A321: { family: "CFM_CF6",  engineModel: "CFM56-5B3 / LEAP-1A", blades: 24, maxRpm: 4950, idleN1: 21.4, cruiseN1: 86.6, startSec: 43, stopSec: 48, starter: "pneumatic", apuModel: "Honeywell 131-9A", apuStartSec: 45, apuStopSec: 28, gearExtSec: 10.8, gearRetSec: 9.8 },
  A320: { family: "CFM_CF6",  engineModel: "CFM56-5B4",           blades: 24, maxRpm: 5000, idleN1: 21.2, cruiseN1: 86.4, startSec: 41, stopSec: 46, starter: "pneumatic", apuModel: "Honeywell 131-9A", apuStartSec: 45, apuStopSec: 28, gearExtSec: 10.5, gearRetSec: 9.5 },
  A319: { family: "CFM_CF6",  engineModel: "CFM56-5B6",           blades: 24, maxRpm: 5000, idleN1: 21.0, cruiseN1: 86.2, startSec: 40, stopSec: 45, starter: "pneumatic", apuModel: "Honeywell 131-9A", apuStartSec: 44, apuStopSec: 27, gearExtSec: 10.4, gearRetSec: 9.4 },
  B738: { family: "CFM_CF6",  engineModel: "CFM56-7B26",          blades: 24, maxRpm: 5175, idleN1: 20.8, cruiseN1: 86.8, startSec: 40, stopSec: 46, starter: "pneumatic", apuModel: "Honeywell 131-9B", apuStartSec: 45, apuStopSec: 28, gearExtSec: 10.4, gearRetSec: 9.5 },

  E190: { family: "CFM_CF6",  engineModel: "GE CF34-10E",         blades: 28, maxRpm: 6100, idleN1: 23.4, cruiseN1: 87.2, startSec: 36, stopSec: 40, starter: "pneumatic", apuModel: "Hamilton APS2300", apuStartSec: 40, apuStopSec: 25, gearExtSec: 9.6, gearRetSec: 8.8 },
  CRJ9: { family: "CFM_CF6",  engineModel: "GE CF34-8C5",         blades: 28, maxRpm: 6320, idleN1: 24.0, cruiseN1: 87.5, startSec: 34, stopSec: 38, starter: "pneumatic", apuModel: "Honeywell RE220", apuStartSec: 38, apuStopSec: 24, gearExtSec: 9.2, gearRetSec: 8.5 },
  AT72: { family: "TURBOPROP", engineModel: "P&WC PW127M (6-Blade 568F)", blades: 6, maxRpm: 1200, idleN1: 28.0, cruiseN1: 86.0, startSec: 32, stopSec: 28, starter: "turboprop", apuModel: "Hotel Mode R-Eng Prop Brake", apuStartSec: 34, apuStopSec: 22, gearExtSec: 9.0, gearRetSec: 8.2 },
};

export function getAircraftFcomProfile(code) {
  return AIRCRAFT_FCOM_PROFILES[code] || AIRCRAFT_FCOM_PROFILES.A359;
}

class LiveryAtlasAudioEngine {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.enabled = false;     // User sound toggle (armed/unmuted)
    this.unlocked = false;    // Web Audio context resumed
    this.volume = 0.76;
    this.buffers = new Map();
    this.loadingPromise = null;
    this.loops = {};
    this.engSynth = { left: null, right: null };
    this.lastPhase = { left: "RUN", right: "RUN", apu: "OFF", gear: "UP" };
    this.igniterAccum = { left: 0, right: 0, apu: 0 };
    this.analyser = null;
    this.meterData = new Uint8Array(16);
  }

  async ensureInitialized() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return false;
      this.ctx = new AC();
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.value = this.enabled ? this.volume : 0.0;

      // Soft cockpit mastering limiter so layered thunder + twin GE90s never clip
      const comp = this.ctx.createDynamicsCompressor();
      comp.threshold.value = -10;
      comp.knee.value = 12;
      comp.ratio.value = 4;
      comp.attack.value = 0.005;
      comp.release.value = 0.15;

      this.analyser = this.ctx.createAnalyser();
      this.analyser.fftSize = 32;

      this.masterGain.connect(comp);
      comp.connect(this.analyser);
      this.analyser.connect(this.ctx.destination);
    }

    if (this.ctx.state === "suspended") {
      try {
        await this.ctx.resume();
      } catch (_) {}
    }
    this.unlocked = this.ctx.state === "running";

    if (!this.loadingPromise) {
      this.loadingPromise = this._loadAllOpenSourceStems().then(() => {
        this._buildPersistentLoopGraph();
      });
    }
    await this.loadingPromise;
    return this.unlocked;
  }

  async _loadAllOpenSourceStems() {
    const entries = Object.entries(AUDIO_STEM_FILES);
    await Promise.all(
      entries.map(async ([key, url]) => {
        try {
          const res = await fetch(url);
          if (!res.ok) return;
          const ab = await res.arrayBuffer();
          const buf = await this.ctx.decodeAudioData(ab);
          this.buffers.set(key, buf);
        } catch (_) {}
      })
    );
  }

  _makeLoopChannel(stemKey, panValue = 0.0, filterType = "lowpass", initFreq = 8000) {
    const buf = this.buffers.get(stemKey);
    if (!buf || !this.ctx) return null;
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.loop = true;

    const filter = this.ctx.createBiquadFilter();
    filter.type = filterType;
    filter.frequency.value = initFreq;

    const pan = this.ctx.createStereoPanner();
    pan.pan.value = panValue;

    const gain = this.ctx.createGain();
    gain.gain.value = 0.0;

    src.connect(filter);
    filter.connect(pan);
    pan.connect(gain);
    gain.connect(this.masterGain);
    // Slight random offset so L & R engines don't phase-cancel!
    src.start(0, Math.random() * Math.max(0.05, buf.duration * 0.7));
    return { src, filter, pan, gain };
  }

  _makeBuzzSawSynth(panValue) {
    if (!this.ctx) return null;
    // Supersonic fan-tip shockwave buzz-saw harmonic generator + electric VFSG starter tone
    const oscSaw = this.ctx.createOscillator();
    oscSaw.type = "sawtooth";
    oscSaw.frequency.value = 45;

    const oscElec = this.ctx.createOscillator();
    oscElec.type = "sine";
    oscElec.frequency.value = 380;

    const bp = this.ctx.createBiquadFilter();
    bp.type = "bandpass";
    bp.frequency.value = 420;
    bp.Q.value = 2.4;

    const sawGain = this.ctx.createGain();
    sawGain.gain.value = 0.0;

    const elecGain = this.ctx.createGain();
    elecGain.gain.value = 0.0;

    const pan = this.ctx.createStereoPanner();
    pan.pan.value = panValue;

    oscSaw.connect(bp);
    bp.connect(sawGain);
    sawGain.connect(pan);

    oscElec.connect(elecGain);
    elecGain.connect(pan);

    pan.connect(this.masterGain);
    oscSaw.start();
    oscElec.start();
    return { oscSaw, oscElec, bp, sawGain, elecGain };
  }

  _buildPersistentLoopGraph() {
    if (!this.ctx || this.loops.ready) return;
    this.loops = {
      ready: true,
      left: {
        starter:   this._makeLoopChannel("starterLoop", -0.48, "bandpass", 1100),
        core:      this._makeLoopChannel("turbineLoop", -0.48, "lowpass", 5200),
        whine:     this._makeLoopChannel("whine",       -0.48, "bandpass", 2400),
        fan:       this._makeLoopChannel("fan",         -0.48, "lowpass", 4600),
        buzz:      this._makeLoopChannel("buzzSaw",     -0.48, "bandpass", 1350),
        exhaust:   this._makeLoopChannel("exhaustLoop", -0.48, "lowpass", 2200),
        turboprop: this._makeLoopChannel("turboprop",   -0.48, "lowpass", 2800),
        prop:      this._makeLoopChannel("prop",        -0.48, "lowpass", 1900),
      },
      right: {
        starter:   this._makeLoopChannel("starterLoop",  0.48, "bandpass", 1120),
        core:      this._makeLoopChannel("turbineLoop",  0.48, "lowpass", 5200),
        whine:     this._makeLoopChannel("whine",        0.48, "bandpass", 2420),
        fan:       this._makeLoopChannel("fan",          0.48, "lowpass", 4600),
        buzz:      this._makeLoopChannel("buzzSaw",      0.48, "bandpass", 1370),
        exhaust:   this._makeLoopChannel("exhaustLoop",  0.48, "lowpass", 2200),
        turboprop: this._makeLoopChannel("turboprop",    0.48, "lowpass", 2800),
        prop:      this._makeLoopChannel("prop",         0.48, "lowpass", 1900),
      },
      apu: {
        turbine:   this._makeLoopChannel("turbineLoop",  0.0,  "bandpass", 2100),
        whine:     this._makeLoopChannel("whine",        0.0,  "highpass", 1200),
        exhaust:   this._makeLoopChannel("exhaustLoop",  0.0,  "lowpass", 1100),
      },
      systems: {
        avionics:  this._makeLoopChannel("avionics400",  0.0,  "bandpass", 400),
        gear:      this._makeLoopChannel("gearTransit",  0.0,  "lowpass", 2600),
        flaps:     this._makeLoopChannel("flaps",        0.0,  "lowpass", 3100),
        rumble:    this._makeLoopChannel("rumble",       0.0,  "lowpass", 420),
      },
      weather: {
        wind:      this._makeLoopChannel("wind",         0.0,  "bandpass", 650),
        rain:      this._makeLoopChannel("rain",         0.0,  "lowpass", 5400),
      },
    };
    this.engSynth.left = this._makeBuzzSawSynth(-0.48);
    this.engSynth.right = this._makeBuzzSawSynth(0.48);
  }

  async setEnabled(on) {
    this.enabled = Boolean(on);
    if (this.enabled) {
      await this.ensureInitialized();
    }
    if (this.ctx && this.masterGain) {
      this.masterGain.gain.setTargetAtTime(
        this.enabled ? this.volume : 0.0,
        this.ctx.currentTime,
        0.05
      );
    }
    return this.enabled;
  }

  setVolume(vol01) {
    this.volume = Math.max(0.0, Math.min(1.0, vol01));
    if (this.ctx && this.masterGain && this.enabled) {
      this.masterGain.gain.setTargetAtTime(this.volume, this.ctx.currentTime, 0.04);
    }
  }

  playOneShot(stemKey, gainVal = 0.5, playbackRate = 1.0, panVal = 0.0) {
    if (!this.enabled || !this.unlocked || !this.ctx) return;
    const buf = this.buffers.get(stemKey);
    if (!buf) return;
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.playbackRate.value = Math.max(0.25, Math.min(3.0, playbackRate));

    const pan = this.ctx.createStereoPanner();
    pan.pan.value = panVal;

    const g = this.ctx.createGain();
    g.gain.value = gainVal;

    src.connect(pan);
    pan.connect(g);
    g.connect(this.masterGain);
    src.start();
  }

  playCockpitClick(pitch = 1.0) {
    this.playOneShot("click", 0.36, pitch, 0.0);
  }

  playThunderBoom(intensity = 0.85) {
    const key = Math.random() < 0.5 ? "thunder1" : "thunder2";
    this.playOneShot(key, 0.65 * intensity, 0.86 + Math.random() * 0.24, (Math.random() - 0.5) * 0.6);
  }

  getLiveOutputLevel() {
    if (!this.enabled || !this.unlocked || !this.analyser) return 0.0;
    this.analyser.getByteFrequencyData(this.meterData);
    let sum = 0;
    for (let i = 0; i < this.meterData.length; i++) sum += this.meterData[i];
    return Math.min(1.0, sum / (this.meterData.length * 145.0));
  }

  /**
   * Updates all continuous 60fps aviation audio busses from physical aircraft telemetry
   */
  updateFrame(dt, telemetry) {
    if (!this.enabled || !this.unlocked || !this.ctx || !this.loops.ready) return;
    const now = this.ctx.currentTime;
    const tau = 0.065;
    const prof = getAircraftFcomProfile(telemetry.airframeCode);
    const isProp = prof.family === "TURBOPROP";
    const isHeavyGE = prof.family === "GE_HEAVY";
    const isTrent = prof.family === "RR_TRENT";

    const setCh = (ch, gain, rate = 1.0, freq = null) => {
      if (!ch) return;
      ch.gain.gain.setTargetAtTime(Math.max(0, gain), now, tau);
      ch.src.playbackRate.setTargetAtTime(Math.max(0.22, Math.min(2.8, rate)), now, tau);
      if (freq !== null) {
        ch.filter.frequency.setTargetAtTime(Math.max(60, Math.min(11000, freq)), now, tau);
      }
    };

    // 1. Left & Right Propulsion Busses (Independent Start, Igniters, Light-Off, Starter Cutout, Run, Shutdown!)
    [
      ["left", telemetry.engLeft, -0.48],
      ["right", telemetry.engRight, 0.48],
    ].forEach(([sideKey, eng, pan]) => {
      const bus = this.loops[sideKey];
      const syn = this.engSynth[sideKey];
      const n1Norm = Math.max(0, eng.n1 / 100.0);
      const n2Norm = Math.max(0, eng.n2 / 100.0);

      // Discrete phase transition one-shot triggers
      const prevP = this.lastPhase[sideKey];
      if (eng.phase !== prevP) {
        if (eng.phase === "SAV OPEN" || eng.phase === "DRY CRANK" || eng.phase === "VFSG START") {
          if (prof.starter !== "electric") {
            this.playOneShot("starterStart", 0.44, isHeavyGE ? 0.82 : 1.0, pan);
          }
        } else if (eng.phase === "LIGHT-OFF") {
          this.playOneShot("exhaustStart", isHeavyGE ? 0.62 : 0.48, isHeavyGE ? 0.78 : (isProp ? 1.18 : 0.96), pan);
          this.playOneShot("turbineStart", 0.34, isProp ? 1.15 : 0.92, pan);
        } else if (eng.phase === "STARTER CUT") {
          if (prof.starter !== "electric") {
            this.playOneShot("starterStop", 0.40, 1.0, pan);
          }
          this.playOneShot("click", 0.28, 0.85, pan);
        } else if (eng.phase === "SPOOL DOWN") {
          this.playOneShot("exhaustShutdown", 0.46, isHeavyGE ? 0.82 : 1.0, pan);
          this.playOneShot("turbineShutdown", 0.38, isProp ? 1.12 : 0.92, pan);
        }
        this.lastPhase[sideKey] = eng.phase;
      }

      // High-voltage Dual Igniter Spark Exciter Clicks during IGNITION phase
      if (eng.phase === "IGNITION") {
        this.igniterAccum[sideKey] += dt;
        if (this.igniterAccum[sideKey] >= 0.14) {
          this.igniterAccum[sideKey] = 0;
          this.playOneShot("click", 0.20, 1.85 + Math.random() * 0.15, pan);
        }
      }

      // Starter air / electric VFSG motoring loop
      const starterActive = ["SAV OPEN", "DRY CRANK", "MOTORING", "IGNITION", "LIGHT-OFF", "VFSG START"].includes(eng.phase);
      if (prof.starter === "electric") {
        setCh(bus.starter, 0.0, 1.0);
        if (syn) {
          syn.elecGain.gain.setTargetAtTime(starterActive ? 0.075 * Math.min(1, n2Norm * 2.4) : 0.0, now, tau);
          syn.oscElec.frequency.setTargetAtTime(240 + n2Norm * 1450, now, tau);
        }
      } else {
        setCh(bus.starter, starterActive ? 0.26 * Math.min(1, 0.3 + n2Norm * 1.8) : 0.0, 0.72 + n2Norm * 0.75, 700 + n2Norm * 1400);
        if (syn) syn.elecGain.gain.setTargetAtTime(0.0, now, tau);
      }

      if (isProp) {
        // ATR 72-600 PW127M 6-Blade Turboprop Acoustics
        setCh(bus.fan, 0.0, 1.0);
        setCh(bus.buzz, 0.0, 1.0);
        setCh(bus.core, 0.18 * Math.pow(n2Norm, 1.1), 0.70 + n2Norm * 0.85, 1800 + n2Norm * 3400);
        setCh(bus.whine, 0.08 * n2Norm, 0.85 + n2Norm * 0.90, 2200);
        setCh(bus.turboprop, 0.42 * Math.pow(n1Norm, 0.85), 0.58 + n1Norm * 0.68, 900 + n1Norm * 2400);
        setCh(bus.prop, 0.32 * Math.pow(n1Norm, 1.1), 0.55 + n1Norm * 0.72, 650 + n1Norm * 1800);
        setCh(bus.exhaust, 0.14 * n2Norm, 0.78 + n2Norm * 0.45, 1200);
        if (syn) syn.sawGain.gain.setTargetAtTime(0.0, now, tau);
      } else {
        // High-Bypass Commercial Turbofan Acoustics (Trent / GE90 / GEnx / LEAP / CFM56 / CF6)
        setCh(bus.turboprop, 0.0, 1.0);
        setCh(bus.prop, 0.0, 1.0);

        const pitchScale = isHeavyGE ? 0.78 : (isTrent ? 0.86 : 1.04);
        const coreGain = 0.22 * Math.pow(n2Norm, 1.15);
        const whineGain = (eng.n2 > 8 ? 0.13 : 0.0) * Math.sin(Math.min(1, n2Norm * 1.15) * Math.PI * 0.82);
        const fanGain = 0.34 * Math.pow(n1Norm, 1.25);
        const exhaustGain = (eng.combusting ? 0.30 : 0.05) * Math.pow(n1Norm, 1.35);
        const buzzFactor = Math.max(0, (eng.n1 - 54.0) / 38.0);

        setCh(bus.core, coreGain, (0.52 + n2Norm * 0.92) * pitchScale, 1200 + n2Norm * 4600);
        setCh(bus.whine, whineGain, (0.62 + n2Norm * 1.05) * pitchScale, 1500 + n2Norm * 2400);
        setCh(bus.fan, fanGain, (0.48 + n1Norm * 0.96) * pitchScale, 900 + n1Norm * 4400);
        setCh(bus.exhaust, exhaustGain, (0.58 + n1Norm * 0.62) * pitchScale, 600 + n1Norm * 2200);
        setCh(bus.buzz, 0.26 * Math.pow(buzzFactor, 1.4), (0.76 + n1Norm * 0.56) * pitchScale, 980 + n1Norm * 1200);

        // True shaft-frequency supersonic fan-tip buzz-saw harmonic (`RPS = maxRpm/60 * n1Norm`)
        if (syn) {
          const shaftHz = Math.max(18, (prof.maxRpm / 60.0) * Math.max(0.15, n1Norm));
          syn.oscSaw.frequency.setTargetAtTime(shaftHz, now, tau);
          syn.bp.frequency.setTargetAtTime(shaftHz * Math.min(14, prof.blades * 0.52), now, tau);
          syn.sawGain.gain.setTargetAtTime(0.038 * Math.pow(buzzFactor, 1.6), now, tau);
        }
      }
    });

    // 2. Tailcone APU Centrifugal Gas-Turbine Bus
    const apu = telemetry.apu;
    const apuNorm = Math.max(0, apu.rpm / 100.0);
    if (apu.phase !== this.lastPhase.apu) {
      if (apu.phase === "FLAP OPEN") {
        this.playOneShot("flaps", 0.22, 1.35, 0.0);
      } else if (apu.phase === "IGNITION") {
        this.playOneShot("exhaustStart", 0.28, 1.35, 0.0);
        this.playOneShot("turbineStart", 0.30, 1.25, 0.0);
      } else if (apu.phase === "AVAIL") {
        this.playOneShot("click", 0.26, 1.15, 0.0);
        this.playOneShot("beep", 0.20, 1.0, 0.0);
      } else if (apu.phase === "COOLDOWN") {
        this.playOneShot("turbineShutdown", 0.28, 1.22, 0.0);
      }
      this.lastPhase.apu = apu.phase;
    }
    setCh(this.loops.apu.turbine, 0.19 * Math.pow(apuNorm, 1.1), 0.55 + apuNorm * 1.18, 1100 + apuNorm * 3800);
    setCh(this.loops.apu.whine, 0.11 * Math.pow(apuNorm, 1.3), 0.75 + apuNorm * 1.25, 1600 + apuNorm * 2200);
    setCh(this.loops.apu.exhaust, 0.10 * Math.pow(apuNorm, 1.2), 0.85 + apuNorm * 0.45, 950);

    // Subtle 400Hz AC avionics hum whenever any generator (Engine or APU AVAIL) is online
    const anyGen = telemetry.engLeft.n2 > 50 || telemetry.engRight.n2 > 50 || apu.rpm > 94;
    setCh(this.loops.systems.avionics, anyGen ? 0.024 : 0.0, 1.0, 400);

    // 3. Hydraulic Landing Gear Transit, Open-Bay Slipstream & 3-Green Mechanical Downlock/Uplock Clunk!
    const gState = telemetry.gearState; // "UP" | "TRANSIT" | "DOWN"
    if (gState !== this.lastPhase.gear) {
      if (gState === "TRANSIT") {
        // Uplock / Downlock hook release clunk!
        this.playOneShot("gearLock", 0.48, 1.06, 0.0);
      } else if (gState === "DOWN") {
        // Heavy 3-Green mechanical downlock thud + main bay door close!
        this.playOneShot("gearLock", 0.64, 0.88, 0.0);
        this.playOneShot("doorClose", 0.42, 0.94, 0.0);
      } else if (gState === "UP") {
        // Uplock latch & wheel-bay clamshell seal thud!
        this.playOneShot("gearLock", 0.52, 1.02, 0.0);
        this.playOneShot("doorClose", 0.46, 1.05, 0.0);
      }
      this.lastPhase.gear = gState;
    }
    const gearMoving = gState === "TRANSIT" ? 1.0 : 0.0;
    setCh(this.loops.systems.gear, 0.34 * gearMoving, 0.92 + 0.16 * telemetry.gearPos, 2400);

    // 4. High-Lift Flap/Slat Ballscrew Hydraulic Motor & Spoiler/Gear Aerodynamic Slipstream Buffet
    const flapMoving = telemetry.highLiftMoving ? 1.0 : 0.0;
    setCh(this.loops.systems.flaps, 0.25 * flapMoving, 0.96 + 0.14 * telemetry.flapNorm, 2900);

    const aeroDrag =
      0.32 * telemetry.gearPos +
      0.48 * telemetry.spoilerNorm +
      0.24 * Math.pow(telemetry.flapNorm, 1.4);
    setCh(this.loops.systems.rumble, Math.min(0.42, 0.28 * aeroDrag), 0.78 + 0.30 * telemetry.spoilerNorm, 280 + 260 * aeroDrag);

    // 5. METAR Weather Wind & Precipitation Acoustics
    const windNorm = Math.min(1.0, (telemetry.windKt || 8) / 48.0);
    const rainNorm = telemetry.rainIntensity || 0.0;
    setCh(this.loops.weather.wind, 0.05 + 0.28 * Math.pow(windNorm, 1.25), 0.75 + 0.55 * windNorm, 420 + 780 * windNorm);
    setCh(this.loops.weather.rain, 0.36 * Math.pow(rainNorm, 0.9), 0.96 + 0.12 * windNorm, 4800);
  }
}

export const aviationAudio = new LiveryAtlasAudioEngine();
