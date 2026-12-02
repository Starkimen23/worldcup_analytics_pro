"use client";

import { useEffect, useRef } from "react";

export function ArchitecturalGridField() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const pointer = {
      x: width * 0.54,
      y: height * 0.34,
      targetX: width * 0.54,
      targetY: height * 0.34,
      active: false
    };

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
    }

    resize();

    const onPointerMove = (e: PointerEvent) => {
      pointer.targetX = e.clientX;
      pointer.targetY = e.clientY;
      pointer.active = true;
    };

    const onPointerLeave = () => {
      pointer.active = false;
    };

    window.addEventListener("resize", resize);
    if (!prefersReducedMotion) {
      window.addEventListener("pointermove", onPointerMove, { passive: true });
      document.addEventListener("mouseleave", onPointerLeave);
    }

    let rafId = 0;
    const cellSize = 64;

    const drawFrame = () => {
      if (!prefersReducedMotion) {
        pointer.x += (pointer.targetX - pointer.x) * 0.1;
        pointer.y += (pointer.targetY - pointer.y) * 0.1;
      }

      ctx.clearRect(0, 0, width, height);

      // Subtle architectural blueprint illumination around pointer
      const spotlight = ctx.createRadialGradient(pointer.x, pointer.y, 12, pointer.x, pointer.y, 260);
      spotlight.addColorStop(0, "rgba(37, 99, 235, 0.055)");
      spotlight.addColorStop(0.55, "rgba(15, 23, 42, 0.02)");
      spotlight.addColorStop(1, "rgba(255, 255, 255, 0)");
      ctx.fillStyle = spotlight;
      ctx.fillRect(0, 0, width, height);

      // Fine crosshair registration marks at architectural grid intersections
      const cols = Math.ceil(width / cellSize) + 1;
      const rows = Math.ceil(height / cellSize) + 1;

      for (let gx = 0; gx < cols; gx += 1) {
        for (let gy = 0; gy < rows; gy += 1) {
          const x = gx * cellSize;
          const y = gy * cellSize;
          const dist = Math.hypot(x - pointer.x, y - pointer.y);
          const near = Math.max(0, 1 - dist / 220);

          if (near > 0.02 || (gx % 2 === 0 && gy % 2 === 0)) {
            const alpha = 0.09 + near * 0.28;
            const arm = 2.5 + near * 2.5;
            ctx.strokeStyle = near > 0.2 ? `rgba(37, 99, 235, ${alpha.toFixed(3)})` : `rgba(100, 116, 139, ${alpha.toFixed(3)})`;
            ctx.lineWidth = near > 0.2 ? 1.1 : 0.8;
            ctx.beginPath();
            ctx.moveTo(x - arm, y);
            ctx.lineTo(x + arm, y);
            ctx.moveTo(x, y - arm);
            ctx.lineTo(x, y + arm);
            ctx.stroke();
          }
        }
      }

      if (!prefersReducedMotion) {
        rafId = window.requestAnimationFrame(drawFrame);
      }
    };

    drawFrame();

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointerMove);
      document.removeEventListener("mouseleave", onPointerLeave);
    };
  }, []);

  return (
    <>
      <canvas
        ref={canvasRef}
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 z-0 h-full w-full"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 z-[1] opacity-[0.028] mix-blend-multiply"
        style={{
          backgroundImage:
            "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180' viewBox='0 0 180 180'%3E%3Cfilter id='grain'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='180' height='180' filter='url(%23grain)'/%3E%3C/svg%3E\")"
        }}
      />
    </>
  );
}
