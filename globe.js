/** Original holographic globe and flat activity map. Continents are simplified polygons, not a copied image. */

const POLYGONS = [
  [[-168, 66], [-158, 71], [-140, 70], [-128, 71], [-105, 74], [-88, 74], [-82, 70], [-70, 68], [-62, 66], [-64, 60], [-56, 53], [-64, 48], [-70, 45], [-70, 42], [-74, 40], [-76, 35], [-81, 31], [-81, 25], [-84, 29], [-89, 30], [-94, 29], [-97, 26], [-97, 19], [-101, 16], [-105, 17], [-108, 24], [-112, 28], [-115, 32], [-124, 40], [-124, 48], [-130, 54], [-136, 57], [-148, 60], [-161, 66], [-166, 64]],
  [[-68, 76], [-62, 82], [-48, 83], [-28, 81], [-20, 76], [-22, 70], [-40, 62], [-50, 66], [-62, 66], [-68, 70]],
  [[-80, 9], [-77, 8], [-71, 12], [-62, 10], [-60, 6], [-51, 4], [-48, 0], [-36, -5], [-35, -10], [-39, -16], [-40, -22], [-48, -28], [-53, -34], [-62, -40], [-68, -46], [-74, -52], [-75, -48], [-73, -40], [-72, -18], [-76, -12], [-81, -5], [-79, 1], [-78, 8]],
  [[-10, 36], [-9, 43], [-8, 52], [-6, 58], [-2, 59], [5, 62], [10, 64], [16, 69], [24, 71], [30, 70], [32, 64], [30, 60], [28, 42], [22, 40], [16, 38], [10, 37], [3, 43], [-2, 48], [-5, 50], [-5, 42], [-9, 37]],
  [[-8, 55], [-6, 58], [-3, 59], [1, 53], [1, 51], [-5, 50], [-5, 52]],
  [[-24, 63], [-23, 66.5], [-14, 66], [-13, 64], [-16, 63], [-22, 63]],
  [[-17, 21], [-16, 15], [-12, 8], [-8, 5], [6, 4], [9, 4], [10, 1], [13, -6], [12, -17], [14, -22], [17, -33], [18, -35], [20, -35], [26, -34], [32, -29], [35, -22], [35, -16], [40, -15], [42, -10], [51, 12], [43, 11], [40, 14], [39, 15], [33, 28], [32, 31], [25, 32], [12, 33], [10, 37], [3, 36], [-5, 35], [-9, 32], [-10, 28], [-16, 26]],
  [[43, -12], [50, -16], [47, -25], [44, -25], [43, -18]],
  [[34, 31], [36, 22], [40, 16], [43, 12], [48, 12], [53, 16], [56, 24], [52, 26], [48, 29], [42, 30], [36, 30]],
  [[26, 41], [32, 36], [36, 36], [44, 40], [50, 40], [54, 38], [58, 36], [62, 37], [68, 32], [72, 26], [74, 28], [78, 30], [86, 28], [90, 26], [92, 28], [100, 28], [108, 30], [118, 32], [122, 36], [128, 42], [132, 48], [138, 54], [142, 58], [160, 66], [170, 66], [178, 68], [140, 72], [100, 76], [70, 74], [60, 70], [50, 68], [40, 66], [32, 60], [30, 50], [28, 44]],
  [[68, 24], [70, 23], [72, 18], [73, 16], [77, 8], [80, 10], [82, 16], [87, 21], [92, 22], [88, 27], [80, 32], [77, 32], [72, 30], [70, 27]],
  [[92, 22], [98, 16], [102, 10], [106, 8], [109, 14], [108, 2], [104, -1], [103, 2], [100, 8], [98, 14], [96, 18]],
  [[108, 14], [114, 18], [118, 22], [122, 24], [122, 18], [120, 10], [116, 6], [110, 8], [108, 12]],
  [[130, 31], [132, 34], [136, 35], [140, 35], [142, 41], [145, 43], [141, 45], [140, 41], [138, 36], [134, 34], [131, 32]],
  [[95, 6], [102, 4], [108, 2], [114, -1], [118, -3], [122, -2], [128, -4], [136, -6], [140, -8], [128, -9], [118, -8], [110, -7], [104, -4], [98, 0], [95, 2]],
  [[113, -22], [124, -16], [132, -12], [142, -12], [146, -16], [153, -26], [150, -38], [146, -39], [138, -36], [128, -33], [116, -35], [114, -30], [113, -26]],
  [[166, -47], [172, -41], [175, -37], [178, -37], [174, -42], [168, -47]],
];

const MASK_W = 180;
const MASK_H = 90;
const MASK = new Uint8Array(MASK_W * MASK_H);

function inside(polygon, lon, lat) {
  let hit = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i, i += 1) {
    const xi = polygon[i][0];
    const yi = polygon[i][1];
    const xj = polygon[j][0];
    const yj = polygon[j][1];
    const crosses = (yi > lat) !== (yj > lat);
    if (crosses && lon < ((xj - xi) * (lat - yi)) / ((yj - yi) || 1e-9) + xi) hit = !hit;
  }
  return hit;
}

function fillMask() {
  for (let row = 0; row < MASK_H; row += 1) {
    const lat = 90 - ((row + 0.5) * 180) / MASK_H;
    for (let col = 0; col < MASK_W; col += 1) {
      const lon = -180 + ((col + 0.5) * 360) / MASK_W;
      if (lat < -68) {
        MASK[row * MASK_W + col] = 1;
        continue;
      }
      if (POLYGONS.some((polygon) => inside(polygon, lon, lat))) MASK[row * MASK_W + col] = 1;
    }
  }
}

fillMask();

export function landAt(lat, lon) {
  const wrapped = ((lon + 180) % 360 + 360) % 360;
  const col = Math.max(0, Math.min(MASK_W - 1, Math.floor((wrapped / 360) * MASK_W)));
  const row = Math.max(0, Math.min(MASK_H - 1, Math.floor(((90 - lat) / 180) * MASK_H)));
  return MASK[row * MASK_W + col] === 1;
}

export function project(lat, lon, rotation) {
  const latR = (lat * Math.PI) / 180;
  const lonR = (lon * Math.PI) / 180 + rotation;
  return {
    x: Math.cos(latR) * Math.sin(lonR),
    y: Math.sin(latR),
    z: Math.cos(latR) * Math.cos(lonR),
  };
}

export function symbolicPoint(id) {
  let hash = 2166136261;
  const text = String(id);
  for (let index = 0; index < text.length; index += 1) {
    hash = Math.imul(hash ^ text.charCodeAt(index), 16777619);
  }
  for (let attempt = 0; attempt < 28; attempt += 1) {
    const lon = ((hash >>> 0) % 360) - 180;
    const lat = (((hash >>> 8) + attempt * 29) % 140) - 60;
    if (landAt(lat, lon)) return { lat, lon };
    hash = Math.imul(hash, 1664525) + 1013904223 + attempt;
  }
  return { lat: 8, lon: 18 };
}

function strokeSphereGrid(ctx, cx, cy, radius, rotation) {
  ctx.strokeStyle = "rgba(140, 244, 255, 0.34)";
  ctx.lineWidth = 1;
  for (let lon = -180; lon < 180; lon += 30) {
    ctx.beginPath();
    let open = false;
    for (let lat = -80; lat <= 80; lat += 3) {
      const point = project(lat, lon, rotation);
      if (point.z <= 0.08) {
        open = false;
        continue;
      }
      const x = cx + point.x * radius;
      const y = cy - point.y * radius;
      if (!open) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
      open = true;
    }
    ctx.stroke();
  }
  for (let lat = -60; lat <= 60; lat += 30) {
    ctx.beginPath();
    let open = false;
    for (let lon = -180; lon <= 180; lon += 3) {
      const point = project(lat, lon, rotation);
      if (point.z <= 0.08) {
        open = false;
        continue;
      }
      const x = cx + point.x * radius;
      const y = cy - point.y * radius;
      if (!open) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
      open = true;
    }
    ctx.stroke();
  }
}

export function drawHoloGlobe(ctx, cx, cy, radius, rotation) {
  const atmosphere = ctx.createRadialGradient(cx - radius * 0.2, cy - radius * 0.25, radius * 0.2, cx, cy, radius * 1.35);
  atmosphere.addColorStop(0, "rgba(120, 250, 255, 0.18)");
  atmosphere.addColorStop(0.55, "rgba(0, 210, 225, 0.28)");
  atmosphere.addColorStop(1, "rgba(0, 180, 200, 0)");
  ctx.fillStyle = atmosphere;
  ctx.beginPath();
  ctx.arc(cx, cy, radius * 1.32, 0, Math.PI * 2);
  ctx.fill();

  const body = ctx.createRadialGradient(cx - radius * 0.35, cy - radius * 0.35, radius * 0.15, cx, cy, radius);
  body.addColorStop(0, "rgba(18, 90, 110, 0.55)");
  body.addColorStop(0.7, "rgba(0, 28, 42, 0.72)");
  body.addColorStop(1, "rgba(0, 8, 16, 0.88)");
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, Math.PI * 2);
  ctx.fillStyle = body;
  ctx.fill();
  strokeSphereGrid(ctx, cx, cy, radius, rotation);

  const step = radius < 160 ? 6 : 4;
  for (let lat = -78; lat <= 78; lat += step) {
    for (let lon = -180; lon < 180; lon += step) {
      const land = landAt(lat, lon);
      if (!land) continue;
      const point = project(lat, lon, rotation);
      if (point.z <= 0.06) continue;
      const x = cx + point.x * radius;
      const y = cy - point.y * radius;
      ctx.globalAlpha = 0.45 + point.z * 0.55;
      ctx.fillStyle = "#d8fdff";
      const dot = 1.7 + point.z * 1.5;
      ctx.fillRect(x - dot / 2, y - dot / 2, dot, dot);
    }
  }
  ctx.globalAlpha = 1;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, Math.PI * 2);
  ctx.strokeStyle = "rgba(190, 252, 255, 0.9)";
  ctx.lineWidth = 2;
  ctx.stroke();
}

function drawLock(ctx, x, y, size) {
  ctx.save();
  ctx.translate(x, y);
  ctx.strokeStyle = "rgba(210, 255, 255, 0.95)";
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  ctx.arc(0, -size * 0.12, size * 0.28, Math.PI, 0);
  ctx.stroke();
  ctx.strokeRect(-size * 0.34, -size * 0.08, size * 0.68, size * 0.52);
  ctx.restore();
}

export function renderGlobeLayer(ctx, width, height, time, particles, rtl) {
  ctx.clearRect(0, 0, width, height);
  particles.forEach((particle) => {
    if (!particle.bokeh) return;
    const glow = ctx.createRadialGradient(particle.x, particle.y, 0, particle.x, particle.y, particle.r);
    glow.addColorStop(0, "rgba(120, 240, 250, 0.28)");
    glow.addColorStop(1, "rgba(120, 240, 250, 0)");
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(particle.x, particle.y, particle.r, 0, Math.PI * 2);
    ctx.fill();
  });

  const radius = Math.max(120, Math.min(width, height) * (width < 760 ? 0.34 : 0.42));
  const cx = rtl ? Math.max(radius * 0.72, width * 0.2) : Math.min(width - radius * 0.72, width * 0.8);
  const cy = Math.min(height * 0.46, radius * 0.95);
  drawHoloGlobe(ctx, cx, cy, radius, time * 0.00012);

  const nodes = particles.filter((particle) => particle.node && !particle.bokeh);
  const reach = 132;
  for (let i = 0; i < nodes.length; i += 1) {
    const a = nodes[i];
    let links = 0;
    for (let j = i + 1; j < nodes.length; j += 1) {
      if (links > 3) break;
      const b = nodes[j];
      const dx = a.x - b.x;
      const dy = a.y - b.y;
      const distance = Math.hypot(dx, dy);
      if (distance > reach) continue;
      ctx.strokeStyle = "rgba(170, 246, 255, 0.55)";
      ctx.globalAlpha = 1 - distance / reach;
      ctx.lineWidth = 0.8;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
      links += 1;
    }
  }
  ctx.globalAlpha = 1;
  nodes.forEach((particle) => {
    if (particle.lock) drawLock(ctx, particle.x, particle.y, 11);
    else {
      ctx.fillStyle = "rgba(190, 252, 255, 0.9)";
      ctx.beginPath();
      ctx.arc(particle.x, particle.y, particle.r, 0, Math.PI * 2);
      ctx.fill();
    }
  });

  const vignette = ctx.createLinearGradient(rtl ? width : 0, 0, rtl ? 0 : width, 0);
  vignette.addColorStop(0, "rgba(2, 6, 12, 0.55)");
  vignette.addColorStop(0.34, "rgba(2, 6, 12, 0.12)");
  vignette.addColorStop(1, "rgba(2, 6, 12, 0)");
  ctx.fillStyle = vignette;
  ctx.fillRect(0, 0, width, height);
}

const PULSE = { critical: "#fb7185", high: "#fbbf24", medium: "#67e8f9", low: "#94a3b8" };

const mapCache = new Map();

function flatLand(width, height) {
  const key = `${Math.round(width)}x${Math.round(height)}`;
  const cached = mapCache.get(key);
  if (cached) return cached;
  const offscreen = document.createElement("canvas");
  offscreen.width = Math.max(1, Math.round(width));
  offscreen.height = Math.max(1, Math.round(height));
  const pen = offscreen.getContext("2d");
  pen.fillStyle = "#7ef6ff";
  const step = width < 420 ? 5 : 3.5;
  for (let lat = -78; lat <= 78; lat += step) {
    for (let lon = -180; lon < 180; lon += step) {
      if (!landAt(lat, lon)) continue;
      pen.fillRect(((lon + 180) / 360) * width, ((90 - lat) / 180) * height, 1.7, 1.7);
    }
  }
  mapCache.set(key, offscreen);
  return offscreen;
}

export function drawFlatMap(ctx, width, height, markers, time) {
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "rgba(2, 12, 22, 0.45)";
  ctx.fillRect(0, 0, width, height);
  if (typeof document !== "undefined") ctx.drawImage(flatLand(width, height), 0, 0, width, height);
  markers.forEach((marker, index) => {
    const x = ((marker.lon + 180) / 360) * width;
    const y = ((90 - marker.lat) / 180) * height;
    const color = PULSE[marker.band] || PULSE.medium;
    const pulse = 4 + ((time / 700 + index) % 1) * 10;
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.globalAlpha = 1 - ((pulse - 4) / 10);
    ctx.lineWidth = 1;
    ctx.arc(x, y, pulse, 0, Math.PI * 2);
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(x, y, 2.2, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.globalAlpha = 1;
}

export function mountOpsMap(canvas) {
  if (!canvas) return { setMarkers() {}, redraw() {} };
  const context = canvas.getContext("2d", { alpha: true });
  if (!context) return { setMarkers() {}, redraw() {} };
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let markers = [];
  let raf = 0;

  function paint(time) {
    const width = canvas.clientWidth || 320;
    const height = canvas.clientHeight || 220;
    const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
    const nextW = Math.max(1, Math.floor(width * ratio));
    const nextH = Math.max(1, Math.floor(height * ratio));
    if (canvas.width !== nextW || canvas.height !== nextH) {
      canvas.width = nextW;
      canvas.height = nextH;
    }
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    drawFlatMap(context, width, height, markers, motion.matches ? 0 : time || 0);
  }

  function frame(time) {
    raf = requestAnimationFrame(frame);
    if (document.hidden) return;
    paint(time);
  }

  function start() {
    cancelAnimationFrame(raf);
    if (motion.matches) paint(0);
    else raf = requestAnimationFrame(frame);
  }

  window.addEventListener("resize", () => paint(0));
  if (typeof motion.addEventListener === "function") motion.addEventListener("change", start);
  start();
  return {
    setMarkers(items) {
      markers = (items || []).map((item) => ({ ...symbolicPoint(item.id), band: item.band }));
    },
    redraw() {
      paint(0);
    },
  };
}
