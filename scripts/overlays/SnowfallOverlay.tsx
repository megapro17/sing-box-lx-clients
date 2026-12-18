import { useEffect, useRef } from "react";

interface Snowflake {
  x: number;
  y: number;
  z: number;
  size: number;
  vy: number;
  vx: number;
  swayAmp: number;
  swayFreq: number;
  phase: number;
  alpha: number;
  wobble: number;
  sparkle: number;
  sparklePhase: number;
  near: boolean;
  rot: number;
  rotSpeed: number;
  branches: number;
  shape: number;
  stretch: number;
  stubby: boolean;
}

export function SnowfallOverlay() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (canvas === null) {
      return;
    }
    const ctx = canvas.getContext("2d");
    if (ctx === null) {
      return;
    }

    let width = 0;
    let height = 0;
    let dpr = 1;
    let flakes: Snowflake[] = [];
    let time = 0;
    let last = 0;
    let raf = 0;
    let seed = (Date.now() ^ Math.floor(Math.random() * 0xffffffff)) >>> 0;

    const rand = () => {
      seed = (seed * 1664525 + 1013904223) % 4294967296;
      return seed / 4294967296;
    };

    const baseWind = -65 + Math.floor(Math.random() * 131);
    const count = 60 + Math.floor(Math.random() * 91); // 60..150 crystals

    const createFlake = (fromTop: boolean): Snowflake => {
      const depth = Math.pow(rand(), 1.45);
      const near = depth > 0.62;
      return {
        x: rand() * (width + 140) - 70,
        y: fromTop ? -14 - rand() * 55 : rand() * height,
        z: 0.25 + depth * 0.75,
        size: 1.3 + depth * depth * 5.2 + rand() * 1.1,
        vy: 16 + (1.05 - depth) * 52 + rand() * 16,
        vx: (rand() - 0.5) * 9,
        swayAmp: 7 + depth * 30,
        swayFreq: 0.4 + rand() * 0.75,
        phase: rand() * Math.PI * 2,
        alpha: 0.3 + depth * 0.66,
        wobble: 0.6 + rand() * 1.4,
        sparkle: near ? 0.12 + rand() * 0.55 : 0.04 + rand() * 0.16,
        sparklePhase: rand() * Math.PI * 2,
        near,
        rot: rand() * Math.PI * 2,
        rotSpeed: (rand() - 0.5) * (near ? 0.75 : 1.15),
        branches: depth < 0.3 ? 1 : depth > 0.78 ? 3 : 2,
        shape: Math.floor(rand() * 3),
        stretch: 0.86 + rand() * 0.28,
        stubby: rand() < 0.3,
      };
    };

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (flakes.length === 0) {
        flakes = Array.from({ length: count }, () => createFlake(false));
      } else {
        for (const f of flakes) {
          if (f.x > width + 80) f.x = rand() * width;
          if (f.y > height + 20) f.y = rand() * height;
        }
      }
    };

    const windAt = (t: number) => {
      const base = (baseWind / 100) * 58;
      const gust =
        Math.sin(t * 0.33) * 16 + Math.sin(t * 0.81 + 1.7) * 9 + Math.sin(t * 1.9 + 0.4) * 4;
      return base + gust;
    };

    const drawFlake = (f: Snowflake, wind: number, dt: number, isLight: boolean) => {
      const swaySpeed =
        Math.cos(time * f.swayFreq * f.wobble + f.phase) * f.swayAmp * f.swayFreq * f.wobble;
      const vx = f.vx + wind * (0.35 + f.z * 0.65) + swaySpeed * 0.35;
      const vy = f.vy + Math.sin(time * 1.3 + f.phase) * 3;

      f.x += vx * dt;
      f.y += vy * dt;
      f.rot += f.rotSpeed * dt * (0.75 + f.z * 0.5);

      if (f.x < -90) f.x = width + 80;
      if (f.x > width + 90) f.x = -80;
      if (f.y > height + 20) {
        Object.assign(f, createFlake(true));
      }

      let alpha = f.alpha * (isLight ? 0.92 : 1);
      if (f.sparkle > 0) {
        alpha *= 0.82 + 0.18 * Math.sin(time * 2.6 + f.sparklePhase);
      }

      const r = f.size;
      const rgb = isLight ? "252,254,255" : "238,246,255";
      const lineAlpha = Math.min(1, alpha + (isLight ? 0.26 : 0.04));

      ctx.save();
      ctx.translate(f.x, f.y);
      ctx.rotate(f.rot);

      if (f.near) {
        const glowRadius = r * 2.7;
        const glow = ctx.createRadialGradient(0, 0, 0, 0, 0, glowRadius);
        if (isLight) {
          glow.addColorStop(0, `rgba(86,122,168,${alpha * 0.22})`);
          glow.addColorStop(0.5, `rgba(86,122,168,${alpha * 0.09})`);
          glow.addColorStop(1, "rgba(86,122,168,0)");
        } else {
          glow.addColorStop(0, `rgba(${rgb},${alpha * 0.34})`);
          glow.addColorStop(0.45, `rgba(${rgb},${alpha * 0.12})`);
          glow.addColorStop(1, `rgba(${rgb},0)`);
        }
        ctx.fillStyle = glow;
        ctx.beginPath();
        ctx.arc(0, 0, glowRadius, 0, Math.PI * 2);
        ctx.fill();
      }

      if (isLight) {
        ctx.shadowColor = `rgba(44,74,116,${Math.min(0.78, lineAlpha * 0.72)})`;
        ctx.shadowBlur = r > 2.4 ? 5.5 : 3.2;
        ctx.shadowOffsetX = 0;
        ctx.shadowOffsetY = r > 2.4 ? 1.1 : 0.6;
      }

      ctx.strokeStyle = `rgba(${rgb},${lineAlpha})`;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      if (r < 2.0 || (f.branches === 1 && r < 3.1)) {
        ctx.lineWidth = Math.max(0.55, r * 0.2);
        for (let i = 0; i < 6; i++) {
          const ang = (i * Math.PI) / 3;
          const len = r * (i % 2 === 0 ? 1 : 0.72);
          ctx.beginPath();
          ctx.moveTo(0, 0);
          ctx.lineTo(Math.cos(ang) * len, Math.sin(ang) * len * f.stretch);
          ctx.stroke();
        }
      } else {
        // Six-arm crystals: classic dendrite, pointed star, or hexagonal plate.
        ctx.lineWidth = Math.max(0.7, Math.min(1.65, r * 0.13));
        const mainLen = r * 1.05;
        const branchLen =
          r * (f.stubby ? 0.22 : f.shape === 1 ? 0.27 : f.shape === 2 ? 0.3 : 0.36);
        const branchPositions =
          f.shape === 1
            ? [0.74]
            : f.shape === 2
              ? [0.6]
              : f.branches >= 3
                ? [0.42, 0.68, 0.88]
                : f.branches === 2
                  ? [0.48, 0.76]
                  : [0.62];

        if (f.shape === 2) {
          ctx.beginPath();
          for (let i = 0; i < 6; i++) {
            const ang = (i * Math.PI) / 3;
            const hx = Math.cos(ang) * r * 0.36;
            const hy = Math.sin(ang) * r * 0.36 * f.stretch;
            if (i === 0) ctx.moveTo(hx, hy);
            else ctx.lineTo(hx, hy);
          }
          ctx.closePath();
          ctx.stroke();
        }

        for (let i = 0; i < 6; i++) {
          const ang = (i * Math.PI) / 3;
          const cos = Math.cos(ang);
          const sin = Math.sin(ang);
          const tipX = cos * mainLen;
          const tipY = sin * mainLen * f.stretch;

          ctx.beginPath();
          ctx.moveTo(0, 0);
          ctx.lineTo(tipX, tipY);
          ctx.stroke();

          for (const pos of branchPositions) {
            const baseX = cos * mainLen * pos;
            const baseY = sin * mainLen * pos * f.stretch;
            const len = branchLen * (1.08 - pos * 0.55);
            for (const side of [-1, 1]) {
              const bAng = ang + side * (Math.PI / 3);
              ctx.beginPath();
              ctx.moveTo(baseX, baseY);
              ctx.lineTo(baseX + Math.cos(bAng) * len, baseY + Math.sin(bAng) * len * f.stretch);
              ctx.stroke();
            }
          }

          if (f.near && r > 3.8) {
            const tip = r * 0.16;
            for (const side of [-1, 1]) {
              const bAng = ang + side * (Math.PI / 3);
              ctx.beginPath();
              ctx.moveTo(tipX, tipY);
              ctx.lineTo(tipX + Math.cos(bAng) * tip, tipY + Math.sin(bAng) * tip * f.stretch);
              ctx.stroke();
            }
          }
        }

        ctx.fillStyle = `rgba(${rgb},${Math.min(1, lineAlpha * 0.9)})`;
        ctx.beginPath();
        ctx.arc(0, 0, Math.max(0.65, r * 0.11), 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.restore();
    };

    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      const rawDt = last === 0 ? 0.016 : Math.min((now - last) / 1000, 0.05);
      last = now;
      time += rawDt;

      ctx.clearRect(0, 0, width, height);
      const wind = windAt(time);
      const isLight = document.documentElement.dataset.theme === "light";

      for (const f of flakes) {
        if (f.near) continue;
        drawFlake(f, wind, rawDt, isLight);
      }
      for (const f of flakes) {
        if (!f.near) continue;
        drawFlake(f, wind, rawDt, isLight);
      }
    };

    resize();
    window.addEventListener("resize", resize);
    raf = requestAnimationFrame(frame);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      style={{
        position: "fixed",
        inset: 0,
        width: "100%",
        height: "100%",
        pointerEvents: "none",
        zIndex: 2147483000,
      }}
    />
  );
}
