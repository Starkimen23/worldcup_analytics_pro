"use client";

import { useEffect, useRef } from "react";

type Particle = {
  baseX: number;
  baseY: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  angle: number;
  phase: number;
  speed: number;
  color: string;
  alpha: number;
  ringSlot: number;
};

const PALETTE = ["#2563eb", "#0ea5e9", "#3b82f6", "#6366f1", "#10b981"];

export function AntigravityCursorField() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const pointer = {
      x: width * 0.52,
      y: height * 0.42,
      targetX: width * 0.52,
      targetY: height * 0.42,
      active: false,
      lastMoveAt: 0
    };

    const ripples: { x: number; y: number; radius: number; alpha: number }[] = [];
    let particles: Particle[] = [];

    function buildParticles() {
      const area = width * height;
      const count = Math.max(95, Math.min(220, Math.round(area / 7800)));
      particles = Array.from({ length: count }, (_, idx) => {
        const bx = ((idx * 137.508) % width + Math.random() * 80) % width;
        const by = (Math.random() * height);
        return {
          baseX: bx,
          baseY: by,
          x: bx,
          y: by,
          vx: 0,
          vy: 0,
          size: 2.2 + Math.random() * 2.6,
          angle: Math.random() * Math.PI * 2,
          phase: Math.random() * Math.PI * 2,
          speed: 0.4 + Math.random() * 0.85,
          color: PALETTE[idx % PALETTE.length],
          alpha: 0.16 + Math.random() * 0.24,
          ringSlot: (idx / count) * Math.PI * 2
        };
      });
    }

    function resize() {
      if (!canvas || !ctx) return;
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      buildParticles();
    }

    resize();

    const onPointerMove = (e: PointerEvent) => {
      pointer.targetX = e.clientX;
      pointer.targetY = e.clientY;
      pointer.active = true;
      pointer.lastMoveAt = performance.now();
    };

    const onPointerLeave = () => {
      pointer.active = false;
    };

    const onPointerDown = (e: PointerEvent) => {
      pointer.targetX = e.clientX;
      pointer.targetY = e.clientY;
      pointer.active = true;
      pointer.lastMoveAt = performance.now();
      ripples.push({ x: e.clientX, y: e.clientY, radius: 22, alpha: 0.32 });
    };

    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("pointerdown", onPointerDown, { passive: true });
    document.addEventListener("mouseleave", onPointerLeave);

    let rafId = 0;

    const render = (now: number) => {
      rafId = window.requestAnimationFrame(render);
      const t = now * 0.001;

      // Gentle ambient drift when pointer hasn't moved recently
      if (!pointer.active && now - pointer.lastMoveAt > 2500) {
        pointer.targetX = width * 0.5 + Math.cos(t * 0.42) * (width * 0.18);
        pointer.targetY = height * 0.42 + Math.sin(t * 0.56) * (height * 0.14);
      }

      pointer.x += (pointer.targetX - pointer.x) * 0.14;
      pointer.y += (pointer.targetY - pointer.y) * 0.14;

      ctx.clearRect(0, 0, width, height);

      // Soft luminous antigravity halo glow following the cursor
      const glowRadius = 230;
      const glow = ctx.createRadialGradient(pointer.x, pointer.y, 8, pointer.x, pointer.y, glowRadius);
      glow.addColorStop(0, "rgba(37, 99, 235, 0.09)");
      glow.addColorStop(0.45, "rgba(14, 165, 233, 0.045)");
      glow.addColorStop(1, "rgba(255, 255, 255, 0)");
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.arc(pointer.x, pointer.y, glowRadius, 0, Math.PI * 2);
      ctx.fill();

      // Click shockwave ripples
      for (let i = ripples.length - 1; i >= 0; i -= 1) {
        const ripple = ripples[i];
        ripple.radius += 7.5;
        ripple.alpha *= 0.94;
        if (ripple.alpha < 0.015) {
          ripples.splice(i, 1);
          continue;
        }
        ctx.strokeStyle = `rgba(37, 99, 235, ${ripple.alpha.toFixed(3)})`;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.arc(ripple.x, ripple.y, ripple.radius, 0, Math.PI * 2);
        ctx.stroke();
      }

      const influenceRadius = 270;
      const haloBaseRadius = 112;

      for (let i = 0; i < particles.length; i += 1) {
        const p = particles[i];

        // Weightless background anchor drift
        const anchorX = p.baseX + Math.sin(t * p.speed + p.phase) * 18;
        const anchorY = p.baseY + Math.cos(t * (p.speed * 0.85) + p.phase) * 18;

        const dx = p.x - pointer.x;
        const dy = p.y - pointer.y;
        const dist = Math.hypot(dx, dy) || 0.001;

        let targetX = anchorX;
        let targetY = anchorY;
        let proximity = 0;

        if (dist < influenceRadius) {
          proximity = 1 - dist / influenceRadius;
          const breathing = haloBaseRadius + Math.sin(t * 2.2 + p.phase) * 18;
          const orbitAngle = Math.atan2(dy, dx) + 0.018 * (0.4 + proximity);

          // Blend between smooth halo ring around cursor and gentle repulsion
          const ringX = pointer.x + Math.cos(orbitAngle) * breathing;
          const ringY = pointer.y + Math.sin(orbitAngle) * breathing;
          const blend = Math.pow(proximity, 1.15) * 0.82;

          targetX = anchorX * (1 - blend) + ringX * blend;
          targetY = anchorY * (1 - blend) + ringY * blend;

          // Apply click ripple impulse
          for (let r = 0; r < ripples.length; r += 1) {
            const rp = ripples[r];
            const rDist = Math.hypot(p.x - rp.x, p.y - rp.y) || 1;
            if (Math.abs(rDist - rp.radius) < 42) {
              p.vx += ((p.x - rp.x) / rDist) * 1.4;
              p.vy += ((p.y - rp.y) / rDist) * 1.4;
            }
          }
        }

        p.vx = (p.vx + (targetX - p.x) * 0.055) * 0.84;
        p.vy = (p.vy + (targetY - p.y) * 0.055) * 0.84;
        p.x += p.vx;
        p.y += p.vy;

        // Orient capsule along motion / tangent to cursor halo
        const targetAngle =
          proximity > 0.08
            ? Math.atan2(pointer.y - p.y, pointer.x - p.x) + Math.PI / 2
            : p.phase + t * 0.35;
        p.angle += (targetAngle - p.angle) * 0.14;

        const scale = 1 + proximity * 0.95;
        const length = p.size * (2.1 + proximity * 2.4);
        const thickness = p.size * 0.72 * scale;
        const alpha = Math.min(0.88, p.alpha + proximity * 0.56);

        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.angle);
        ctx.globalAlpha = alpha;
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.roundRect(-length / 2, -thickness / 2, length, thickness, thickness / 2);
        ctx.fill();
        ctx.restore();
      }
    };

    rafId = window.requestAnimationFrame(render);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("mouseleave", onPointerLeave);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 h-full w-full"
    />
  );
}
