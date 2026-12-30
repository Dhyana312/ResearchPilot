/* ResearchPilot Upgraded Interactive Scientific Constellation (tsParticles + glowing canvas fallback) */
(function () {
  "use strict";

  const CONTAINER_ID = "rp-particles-bg";
  const TSPARTICLES_CDN =
    "https://cdn.jsdelivr.net/npm/tsparticles-slim@2.12.0/tsparticles.slim.bundle.min.js";

  // Requested ResearchPilot academic constellation palette
  const COLORS = ["#315BDB", "#8270E8", "#55C6E8", "#8CB8FF"];

  const PROFILES = {
    landing: {
      countDesktop: 88,
      countTablet: 54,
      countMobile: 30,
      opacityMin: 0.48,
      opacityMax: 0.85,
      linkOpacity: 0.36,
      linkDistance: 168,
      linkWidth: 1.2,
      speed: 0.72,
      sizeMin: 2.0,
      sizeMax: 4.2,
      glowBlur: 7,
      grabDistance: 175,
      grabLinkOpacity: 0.58,
      repulseDistance: 140,
    },
    auth: {
      countDesktop: 72,
      countTablet: 44,
      countMobile: 24,
      opacityMin: 0.42,
      opacityMax: 0.76,
      linkOpacity: 0.30,
      linkDistance: 160,
      linkWidth: 1.1,
      speed: 0.58,
      sizeMin: 2.0,
      sizeMax: 4.0,
      glowBlur: 6,
      grabDistance: 160,
      grabLinkOpacity: 0.50,
      repulseDistance: 125,
    },
    dashboard: {
      countDesktop: 44,
      countTablet: 28,
      countMobile: 16,
      opacityMin: 0.24,
      opacityMax: 0.50,
      linkOpacity: 0.16,
      linkDistance: 155,
      linkWidth: 0.95,
      speed: 0.38,
      sizeMin: 1.8,
      sizeMax: 3.3,
      glowBlur: 4,
      grabDistance: 150,
      grabLinkOpacity: 0.34,
      repulseDistance: 110,
    },
    subtle: {
      countDesktop: 28,
      countTablet: 18,
      countMobile: 10,
      opacityMin: 0.18,
      opacityMax: 0.38,
      linkOpacity: 0.12,
      linkDistance: 140,
      linkWidth: 0.85,
      speed: 0.28,
      sizeMin: 1.6,
      sizeMax: 2.8,
      glowBlur: 3,
      grabDistance: 120,
      grabLinkOpacity: 0.24,
      repulseDistance: 90,
    },
  };

  function getParticleCount(cfg) {
    const w = window.innerWidth || 1280;
    if (w < 680) return cfg.countMobile;
    if (w < 1100) return cfg.countTablet;
    return cfg.countDesktop;
  }

  function ensureContainer() {
    let el = document.getElementById(CONTAINER_ID);
    if (!el) {
      el = document.createElement("div");
      el.id = CONTAINER_ID;
      el.setAttribute("aria-hidden", "true");
      document.body.prepend(el);
    }
    el.style.position = "fixed";
    el.style.inset = "0";
    el.style.width = "100vw";
    el.style.height = "100vh";
    el.style.zIndex = "0";
    el.style.pointerEvents = "none";
    el.style.overflow = "hidden";
    return el;
  }

  function buildTsParticlesOptions(profileName) {
    const cfg = PROFILES[profileName] || PROFILES.subtle;
    return {
      fullScreen: { enable: false },
      detectRetina: true,
      fpsLimit: 60,
      pauseOnBlur: true,
      pauseOnOutsideViewport: true,
      background: { color: { value: "transparent" } },
      interactivity: {
        detectsOn: "window",
        events: {
          onHover: { enable: true, mode: "grab" },
          onClick: { enable: true, mode: "repulse" },
          resize: true,
        },
        modes: {
          grab: {
            distance: cfg.grabDistance,
            links: { opacity: cfg.grabLinkOpacity, color: "#8270E8" },
          },
          repulse: {
            distance: cfg.repulseDistance,
            duration: 0.42,
            speed: 0.75,
          },
        },
      },
      particles: {
        number: {
          value: getParticleCount(cfg),
          density: { enable: true, area: 880 },
        },
        color: { value: COLORS },
        shape: { type: "circle" },
        shadow: {
          enable: true,
          blur: cfg.glowBlur,
          color: "#55C6E8",
        },
        opacity: {
          value: { min: cfg.opacityMin, max: cfg.opacityMax },
          animation: {
            enable: true,
            speed: 0.45,
            minimumValue: cfg.opacityMin,
            sync: false,
          },
        },
        size: {
          value: { min: cfg.sizeMin, max: cfg.sizeMax },
          animation: { enable: false },
        },
        links: {
          enable: true,
          distance: cfg.linkDistance,
          color: "#5C7CE6",
          opacity: cfg.linkOpacity,
          width: cfg.linkWidth,
        },
        move: {
          enable: true,
          speed: cfg.speed,
          direction: "none",
          random: true,
          straight: false,
          outModes: { default: "out" },
          attract: { enable: false },
        },
      },
    };
  }

  function prefersReducedMotion() {
    try {
      return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch (_) {
      return false;
    }
  }

  function mountFallbackCanvas(container, profileName) {
    const cfg = PROFILES[profileName] || PROFILES.subtle;
    container.innerHTML = "";
    const canvas = document.createElement("canvas");
    canvas.style.width = "100%";
    canvas.style.height = "100%";
    canvas.style.display = "block";
    canvas.style.pointerEvents = "none";
    container.appendChild(canvas);

    const ctx = canvas.getContext("2d");
    if (!ctx) return null;

    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let width = window.innerWidth;
    let height = window.innerHeight;
    let mouse = { x: null, y: null };
    let rafId = null;
    let paused = false;

    function resize() {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();

    const count = getParticleCount(cfg);
    const nodes = Array.from({ length: count }, (_, i) => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * cfg.speed * 0.95,
      vy: (Math.random() - 0.5) * cfg.speed * 0.95,
      r: cfg.sizeMin + Math.random() * (cfg.sizeMax - cfg.sizeMin),
      color: COLORS[i % COLORS.length],
      alpha: cfg.opacityMin + Math.random() * (cfg.opacityMax - cfg.opacityMin),
    }));

    function drawFrame() {
      ctx.clearRect(0, 0, width, height);
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i];
        if (!paused && !prefersReducedMotion()) {
          a.x += a.vx;
          a.y += a.vy;
          if (a.x < -12) a.x = width + 12;
          if (a.x > width + 12) a.x = -12;
          if (a.y < -12) a.y = height + 12;
          if (a.y > height + 12) a.y = -12;
        }

        for (let j = i + 1; j < nodes.length; j++) {
          const b = nodes[j];
          const dist = Math.hypot(a.x - b.x, a.y - b.y);
          if (dist < cfg.linkDistance) {
            ctx.beginPath();
            ctx.strokeStyle = `rgba(49, 91, 219, ${cfg.linkOpacity * (1 - dist / cfg.linkDistance)})`;
            ctx.lineWidth = cfg.linkWidth;
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }

        if (mouse.x !== null && mouse.y !== null) {
          const md = Math.hypot(a.x - mouse.x, a.y - mouse.y);
          if (md < cfg.grabDistance) {
            ctx.beginPath();
            ctx.strokeStyle = `rgba(130, 112, 232, ${cfg.grabLinkOpacity * (1 - md / cfg.grabDistance)})`;
            ctx.lineWidth = cfg.linkWidth * 1.15;
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(mouse.x, mouse.y);
            ctx.stroke();
          }
        }

        ctx.save();
        ctx.beginPath();
        ctx.arc(a.x, a.y, a.r, 0, Math.PI * 2);
        ctx.fillStyle = a.color;
        ctx.globalAlpha = a.alpha;
        ctx.shadowColor = a.color;
        ctx.shadowBlur = cfg.glowBlur;
        ctx.fill();
        ctx.restore();
      }

      if (!prefersReducedMotion()) {
        rafId = window.requestAnimationFrame(drawFrame);
      }
    }

    const onMove = (e) => { mouse.x = e.clientX; mouse.y = e.clientY; };
    const onLeave = () => { mouse.x = null; mouse.y = null; };
    const onClick = (e) => {
      for (const n of nodes) {
        const dx = n.x - e.clientX;
        const dy = n.y - e.clientY;
        const d = Math.hypot(dx, dy) || 1;
        if (d < cfg.repulseDistance) {
          const force = (cfg.repulseDistance - d) / cfg.repulseDistance;
          n.x += (dx / d) * force * 28;
          n.y += (dy / d) * force * 28;
        }
      }
    };
    const onVisibility = () => { paused = document.hidden; };

    window.addEventListener("mousemove", onMove, { passive: true });
    window.addEventListener("mouseleave", onLeave, { passive: true });
    window.addEventListener("click", onClick, { passive: true });
    window.addEventListener("resize", resize, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);

    drawFrame();

    return {
      destroy: function () {
        if (rafId !== null) window.cancelAnimationFrame(rafId);
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseleave", onLeave);
        window.removeEventListener("click", onClick);
        window.removeEventListener("resize", resize);
        document.removeEventListener("visibilitychange", onVisibility);
        container.innerHTML = "";
      },
    };
  }

  function loadScriptOnce(src) {
    return new Promise((resolve, reject) => {
      if (window.tsParticles) {
        resolve(window.tsParticles);
        return;
      }
      const existing = document.querySelector(`script[src="${src}"]`);
      if (existing) {
        existing.addEventListener("load", () => resolve(window.tsParticles));
        existing.addEventListener("error", reject);
        return;
      }
      const script = document.createElement("script");
      script.src = src;
      script.async = true;
      script.crossOrigin = "anonymous";
      script.onload = () => resolve(window.tsParticles);
      script.onerror = reject;
      document.head.appendChild(script);
    });
  }

  function destroyPrevious() {
    const state = window.__rpParticles;
    if (!state) return;
    if (state.tsInstance && typeof state.tsInstance.destroy === "function") {
      try { state.tsInstance.destroy(); } catch (_) {}
    }
    if (state.fallback && typeof state.fallback.destroy === "function") {
      try { state.fallback.destroy(); } catch (_) {}
    }
    state.tsInstance = null;
    state.fallback = null;
  }

  window.rpMountParticles = async function (profileName) {
    const targetProfile = PROFILES[profileName] ? profileName : "subtle";
    const state = (window.__rpParticles = window.__rpParticles || {
      profile: null,
      tsInstance: null,
      fallback: null,
      loading: false,
      visibilityBound: false,
    });

    const container = ensureContainer();

    if (
      state.profile === targetProfile &&
      (state.tsInstance || state.fallback || state.loading) &&
      container.childElementCount > 0
    ) {
      return;
    }

    if (state.loading) return;
    state.loading = true;
    state.profile = targetProfile;
    destroyPrevious();

    if (prefersReducedMotion()) {
      state.fallback = mountFallbackCanvas(container, targetProfile);
      state.loading = false;
      return;
    }

    try {
      const tsP = await loadScriptOnce(TSPARTICLES_CDN);
      if (!tsP || typeof tsP.load !== "function") {
        throw new Error("tsParticles unavailable");
      }
      const instance = await tsP.load(CONTAINER_ID, buildTsParticlesOptions(targetProfile));
      state.tsInstance = instance;

      if (!state.visibilityBound) {
        state.visibilityBound = true;
        document.addEventListener("visibilitychange", function () {
          const cur = window.__rpParticles && window.__rpParticles.tsInstance;
          if (!cur) return;
          if (document.hidden && typeof cur.pause === "function") {
            cur.pause();
          } else if (!document.hidden && typeof cur.play === "function") {
            cur.play();
          }
        });
      }
    } catch (_) {
      state.fallback = mountFallbackCanvas(container, targetProfile);
    } finally {
      state.loading = false;
    }
  };
})();
