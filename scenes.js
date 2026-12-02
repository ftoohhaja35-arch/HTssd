import { renderGlobeLayer } from "./globe.js";

const SCENE_KEY = "hts-scene";
const SCENES = ["globe", "cosmic", "aurora", "nebula", "clean"];

const PALETTES = {
  globe: {
    theme: "#02060c",
  },
  cosmic: {
    theme: "#070b14",
    link: "rgba(125, 211, 252, 0.34)",
    dust: "rgba(224, 242, 254, 0.82)",
    nodes: ["#67e8f9", "#a78bfa", "#5eead4"],
    waves: ["rgba(99, 102, 241, 0.18)", "rgba(56, 189, 248, 0.13)", "rgba(167, 139, 250, 0.15)"],
    mesh: 1,
    stars: 0.25,
    count: 68,
    linkDistance: 138,
  },
  aurora: {
    theme: "#061410",
    link: "rgba(52, 211, 153, 0.28)",
    dust: "rgba(209, 250, 229, 0.78)",
    nodes: ["#34d399", "#2dd4bf", "#c4b5fd"],
    waves: ["rgba(16, 185, 129, 0.26)", "rgba(45, 212, 191, 0.18)", "rgba(139, 92, 246, 0.2)"],
    mesh: 0.55,
    stars: 0.18,
    count: 52,
    linkDistance: 150,
  },
  nebula: {
    theme: "#070916",
    link: "rgba(228, 197, 106, 0.24)",
    dust: "rgba(254, 243, 199, 0.8)",
    nodes: ["#e4c56a", "#60a5fa", "#fbbf24"],
    waves: ["rgba(30, 64, 175, 0.22)", "rgba(212, 175, 90, 0.14)", "rgba(88, 28, 135, 0.18)"],
    mesh: 0.4,
    stars: 0.9,
    count: 90,
    linkDistance: 120,
  },
};

function readScene() {
  try {
    const stored = localStorage.getItem(SCENE_KEY);
    if (SCENES.includes(stored)) return stored;
  } catch {
    /* private mode */
  }
  return document.documentElement.dataset.scene && SCENES.includes(document.documentElement.dataset.scene)
    ? document.documentElement.dataset.scene
    : "globe";
}

function storeScene(scene) {
  try {
    localStorage.setItem(SCENE_KEY, scene);
  } catch {
    /* ignore quota / private mode */
  }
}

export function initScenes() {
  const canvas = document.getElementById("scene-canvas");
  const select = document.getElementById("scene-select");
  const theme = document.querySelector('meta[name="theme-color"]');
  if (!canvas || !select) return;
  const context = canvas.getContext("2d", { alpha: true });
  if (!context) return;
  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const pointer = { x: -9999, y: -9999, active: false };
  let scene = readScene();
  let particles = [];
  let width = 0;
  let height = 0;
  let raf = 0;
  let last = 0;

  function reduced() {
    return motionQuery.matches;
  }

  function resize() {
    width = window.innerWidth;
    height = window.innerHeight;
    const ratio = Math.min(window.devicePixelRatio || 1, width < 800 ? 1.25 : 1.6);
    canvas.width = Math.max(1, Math.floor(width * ratio));
    canvas.height = Math.max(1, Math.floor(height * ratio));
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
  }

  function seed() {
    const palette = PALETTES[scene];
    particles = [];
    if (scene === "globe") {
      const count = width < 720 ? 26 : 40;
      for (let index = 0; index < count; index += 1) {
        particles.push({
          x: Math.random() * width,
          y: Math.random() * height,
          vx: (Math.random() - 0.5) * 0.22,
          vy: (Math.random() - 0.5) * 0.22,
          r: 1.2 + Math.random() * 1.1,
          node: true,
          lock: Math.random() < 0.36,
          bokeh: false,
        });
      }
      const bokehCount = width < 720 ? 8 : 14;
      for (let index = 0; index < bokehCount; index += 1) {
        particles.push({
          x: Math.random() * width,
          y: Math.random() * height,
          vx: (Math.random() - 0.5) * 0.06,
          vy: (Math.random() - 0.5) * 0.06,
          r: 22 + Math.random() * 46,
          node: false,
          lock: false,
          bokeh: true,
        });
      }
      return;
    }
    if (!palette) return;
    const count = width < 720 ? Math.round(palette.count * 0.62) : palette.count;
    for (let index = 0; index < count; index += 1) {
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.26,
        vy: (Math.random() - 0.5) * 0.26,
        r: Math.random() < 0.18 ? 2.15 : 0.7 + Math.random() * 1.15,
        node: Math.random() < 0.2,
        color: palette.nodes[index % palette.nodes.length],
      });
    }
  }

  function apply(next) {
    scene = SCENES.includes(next) ? next : "cosmic";
    document.documentElement.dataset.scene = scene;
    select.value = scene;
    storeScene(scene);
    const palette = PALETTES[scene];
    if (theme) theme.setAttribute("content", palette ? palette.theme : "#0c1118");
    canvas.dataset.motion = scene === "clean" || reduced() ? "static" : "live";
    resize();
    seed();
    cancelAnimationFrame(raf);
    if (scene === "clean" || reduced()) {
      context.clearRect(0, 0, width, height);
      if (reduced() && scene !== "clean") draw(0, true);
      return;
    }
    last = 0;
    raf = requestAnimationFrame(frame);
  }

  function drawAurora(palette, time) {
    palette.waves.forEach((color, index) => {
      const base = height * (0.18 + index * 0.16);
      context.beginPath();
      const step = Math.max(24, Math.round(width / 28));
      for (let x = 0; x <= width; x += step) {
        const y = base
          + Math.sin(x * 0.006 + time * 0.00035 + index * 1.4) * (28 + index * 12)
          + Math.cos(x * 0.0025 - time * 0.00022) * 16;
        if (x === 0) context.moveTo(x, y);
        else context.lineTo(x, y);
      }
      context.strokeStyle = color;
      context.lineWidth = 46 - index * 8;
      context.stroke();
    });
  }

  function draw(time, frozen) {
    if (scene === "globe") {
      if (!frozen) moveParticles();
      renderGlobeLayer(context, width, height, frozen ? 1400 : time, particles, document.documentElement.dir === "rtl");
      return;
    }
    const palette = PALETTES[scene];
    if (!palette) return;
    context.clearRect(0, 0, width, height);
    context.globalCompositeOperation = "lighter";
    drawAurora(palette, frozen ? 1200 : time);
    context.globalCompositeOperation = "source-over";

    if (!frozen) moveParticles();

    const reach = palette.linkDistance;
    for (let i = 0; i < particles.length; i += 1) {
      const a = particles[i];
      let links = 0;
      for (let j = i + 1; j < particles.length; j += 1) {
        if (links > 3) break;
        const b = particles[j];
        if (!a.node && !b.node && palette.mesh < 0.7) continue;
        const dx = a.x - b.x;
        const dy = a.y - b.y;
        const distance = Math.hypot(dx, dy);
        if (distance > reach) continue;
        context.strokeStyle = palette.link;
        context.globalAlpha = (1 - distance / reach) * palette.mesh;
        context.lineWidth = a.node && b.node ? 1.15 : 0.6;
        context.beginPath();
        context.moveTo(a.x, a.y);
        context.lineTo(b.x, b.y);
        context.stroke();
        links += 1;
      }
    }
    context.globalAlpha = 1;
    particles.forEach((particle) => {
      context.beginPath();
      context.fillStyle = particle.node ? particle.color : palette.dust;
      context.globalAlpha = particle.node ? 0.95 : 0.45 + palette.stars * 0.4;
      context.arc(particle.x, particle.y, particle.node ? particle.r + 0.4 : particle.r, 0, Math.PI * 2);
      context.fill();
    });
    context.globalAlpha = 1;
  }

  function moveParticles() {
    particles.forEach((particle) => {
      if (!particle.bokeh && pointer.active) {
        const dx = pointer.x - particle.x;
        const dy = pointer.y - particle.y;
        const distance = Math.hypot(dx, dy);
        if (distance < 180 && distance > 0.1) {
          const pull = (1 - distance / 180) * 0.02;
          particle.vx += (dx / distance) * pull;
          particle.vy += (dy / distance) * pull;
        }
      }
      const speed = Math.hypot(particle.vx, particle.vy);
      const limit = particle.bokeh ? 0.12 : 0.72;
      if (speed > limit) {
        particle.vx = (particle.vx / speed) * limit;
        particle.vy = (particle.vy / speed) * limit;
      }
      particle.vx *= 0.992;
      particle.vy *= 0.992;
      particle.x += particle.vx;
      particle.y += particle.vy;
      if (particle.x < -40) particle.x = width + 20;
      if (particle.x > width + 40) particle.x = -20;
      if (particle.y < -40) particle.y = height + 20;
      if (particle.y > height + 40) particle.y = -20;
    });
  }

  function frame(time) {
    raf = requestAnimationFrame(frame);
    if (document.hidden) return;
    if (time - last < 32) return;
    last = time;
    draw(time, false);
  }

  select.addEventListener("change", () => apply(select.value));
  window.addEventListener("resize", () => {
    resize();
    if (particles.length < 8) seed();
    if (scene === "clean" || reduced()) draw(0, true);
  });
  window.addEventListener("pointermove", (event) => {
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    pointer.active = true;
  }, { passive: true });
  window.addEventListener("pointerdown", (event) => {
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    pointer.active = true;
  }, { passive: true });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && scene !== "clean" && !reduced()) {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(frame);
    }
  });
  if (typeof motionQuery.addEventListener === "function") {
    motionQuery.addEventListener("change", () => apply(scene));
  }
  apply(scene);
}
