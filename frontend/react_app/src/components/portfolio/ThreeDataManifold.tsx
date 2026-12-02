"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { Pause, Play, RotateCcw } from "lucide-react";
import { useSfx } from "@/lib/sfx";

type ManifoldMode = "kmeans" | "softmax" | "montecarlo";

const MODE_INFO: Record<ManifoldMode, { title: string; badge: string; caption: string }> = {
  kmeans: {
    title: "Segmentación K-Means (100M+ TPV/día)",
    badge: "4 Clusters",
    caption: "Proyección 3D de centroides de ticket, recurrencia y riesgo transaccional."
  },
  softmax: {
    title: "Espacio Latente Softmax v4.1 + Elo",
    badge: "3 Clases 1X2",
    caption: "Superficie de probabilidad calibrada por temperatura para partidos internacionales."
  },
  montecarlo: {
    title: "Trayectorias Monte Carlo (48 Selecciones)",
    badge: "10k+ Corridas",
    caption: "Distribución estocástica de cruces desde fase de grupos hasta la final."
  }
};

export function ThreeDataManifold() {
  const { playManifoldMode, playManifoldDrag, playClick } = useSfx();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const modeRef = useRef<ManifoldMode>("kmeans");
  const pausedRef = useRef(false);
  const pointerRef = useRef({ x: 0, y: 0, dragging: false, rotX: 0.25, rotY: 0.4 });
  const dragSfxRef = useRef(playManifoldDrag);
  dragSfxRef.current = playManifoldDrag;

  const [mode, setMode] = useState<ManifoldMode>("kmeans");
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    modeRef.current = mode;
  }, [mode]);

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const width = container.clientWidth || 560;
    const height = container.clientHeight || 420;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(44, width / height, 0.1, 100);
    camera.position.set(0, 0.35, 6.2);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.setClearColor(0x000000, 0);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    // Subtle studio grid ring
    const ringGeo = new THREE.RingGeometry(2.35, 2.38, 64);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xcbd5e1,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.75
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = Math.PI / 2;
    ring.position.y = -1.45;
    rootGroup.add(ring);

    const count = 160;
    const positions = new Float32Array(count * 3);
    const targetPositions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);

    const palette = [
      new THREE.Color("#2563eb"), // cobalt
      new THREE.Color("#0ea5e9"), // sky
      new THREE.Color("#10b981"), // emerald
      new THREE.Color("#f59e0b")  // amber
    ];

    const centroids = [
      new THREE.Vector3(-1.3, 0.7, 0.4),
      new THREE.Vector3(1.25, 0.85, -0.5),
      new THREE.Vector3(-0.9, -0.75, -0.7),
      new THREE.Vector3(1.1, -0.65, 0.8)
    ];

    // Deterministic pseudo-random generator for stable visual geometry
    let seed = 42;
    const rand = () => {
      seed = (seed * 1664525 + 1013904223) % 4294967296;
      return seed / 4294967296;
    };

    const kmeansCoords = new Float32Array(count * 3);
    const softmaxCoords = new Float32Array(count * 3);
    const monteCoords = new Float32Array(count * 3);

    for (let i = 0; i < count; i += 1) {
      const cluster = i % 4;
      const c = centroids[cluster];
      kmeansCoords[i * 3] = c.x + (rand() - 0.5) * 1.15;
      kmeansCoords[i * 3 + 1] = c.y + (rand() - 0.5) * 1.05;
      kmeansCoords[i * 3 + 2] = c.z + (rand() - 0.5) * 1.15;

      // Softmax probability wave surface
      const gx = ((i % 16) / 15 - 0.5) * 3.8;
      const gz = (Math.floor(i / 16) / 9 - 0.5) * 3.2;
      const gy = Math.sin(gx * 1.15) * Math.cos(gz * 1.15) * 0.85;
      softmaxCoords[i * 3] = gx;
      softmaxCoords[i * 3 + 1] = gy;
      softmaxCoords[i * 3 + 2] = gz;

      // Monte Carlo helical paths
      const t = (i / count) * Math.PI * 6;
      const radius = 0.5 + (i % 5) * 0.35;
      monteCoords[i * 3] = Math.cos(t) * radius;
      monteCoords[i * 3 + 1] = ((i / count) - 0.5) * 2.8;
      monteCoords[i * 3 + 2] = Math.sin(t) * radius;

      positions[i * 3] = kmeansCoords[i * 3];
      positions[i * 3 + 1] = kmeansCoords[i * 3 + 1];
      positions[i * 3 + 2] = kmeansCoords[i * 3 + 2];
      targetPositions[i * 3] = kmeansCoords[i * 3];
      targetPositions[i * 3 + 1] = kmeansCoords[i * 3 + 1];
      targetPositions[i * 3 + 2] = kmeansCoords[i * 3 + 2];

      const col = palette[cluster];
      colors[i * 3] = col.r;
      colors[i * 3 + 1] = col.g;
      colors[i * 3 + 2] = col.b;
    }

    const pointsGeo = new THREE.BufferGeometry();
    pointsGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    pointsGeo.setAttribute("color", new THREE.BufferAttribute(colors, 3));

    const pointsMat = new THREE.PointsMaterial({
      size: 0.125,
      vertexColors: true,
      transparent: true,
      opacity: 0.92
    });
    const pointCloud = new THREE.Points(pointsGeo, pointsMat);
    rootGroup.add(pointCloud);

    // Connecting edges between nearby nodes
    const edgeVertices: number[] = [];
    for (let i = 0; i < count; i += 1) {
      const next = (i + 4) % count;
      edgeVertices.push(
        positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2],
        positions[next * 3], positions[next * 3 + 1], positions[next * 3 + 2]
      );
    }
    const lineGeo = new THREE.BufferGeometry();
    lineGeo.setAttribute("position", new THREE.Float32BufferAttribute(edgeVertices, 3));
    const lineMat = new THREE.LineBasicMaterial({
      color: 0x3b82f6,
      transparent: true,
      opacity: 0.22
    });
    const edgeLines = new THREE.LineSegments(lineGeo, lineMat);
    rootGroup.add(edgeLines);

    // Centroid spheres
    const centroidSpheres: THREE.Mesh[] = [];
    const sphereGeo = new THREE.SphereGeometry(0.11, 20, 20);
    centroids.forEach((c, idx) => {
      const mat = new THREE.MeshBasicMaterial({ color: palette[idx], transparent: true, opacity: 0.9 });
      const mesh = new THREE.Mesh(sphereGeo, mat);
      mesh.position.copy(c);
      rootGroup.add(mesh);
      centroidSpheres.push(mesh);
    });

    const handleResize = () => {
      if (!container) return;
      const w = container.clientWidth || 560;
      const h = container.clientHeight || 420;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };

    const observer = new ResizeObserver(handleResize);
    observer.observe(container);

    const onPointerDown = (e: PointerEvent) => {
      pointerRef.current.dragging = true;
      pointerRef.current.x = e.clientX;
      pointerRef.current.y = e.clientY;
    };

    const onPointerMove = (e: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      const nx = ((e.clientX - rect.left) / rect.width - 0.5) * 0.4;
      const ny = ((e.clientY - rect.top) / rect.height - 0.5) * 0.4;
      if (pointerRef.current.dragging) {
        const dx = e.clientX - pointerRef.current.x;
        const dy = e.clientY - pointerRef.current.y;
        pointerRef.current.rotY += dx * 0.008;
        pointerRef.current.rotX = Math.max(-1.1, Math.min(1.1, pointerRef.current.rotX + dy * 0.008));
        pointerRef.current.x = e.clientX;
        pointerRef.current.y = e.clientY;
        if (Math.hypot(dx, dy) > 2) {
          dragSfxRef.current();
        }
      } else {
        pointerRef.current.rotX += (0.25 + ny - pointerRef.current.rotX) * 0.04;
      }
      void nx;
    };

    const onPointerUp = () => {
      pointerRef.current.dragging = false;
    };

    const dom = renderer.domElement;
    dom.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);

    let rafId = 0;
    const animate = () => {
      rafId = window.requestAnimationFrame(animate);
      const activeMode = modeRef.current;
      const source = activeMode === "kmeans" ? kmeansCoords : activeMode === "softmax" ? softmaxCoords : monteCoords;

      const posAttr = pointsGeo.getAttribute("position") as THREE.BufferAttribute;
      const lineAttr = lineGeo.getAttribute("position") as THREE.BufferAttribute;

      for (let i = 0; i < count * 3; i += 1) {
        positions[i] += (source[i] - positions[i]) * 0.06;
      }
      posAttr.needsUpdate = true;

      for (let i = 0; i < count; i += 1) {
        const next = (i + 4) % count;
        lineAttr.setXYZ(i * 2, positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]);
        lineAttr.setXYZ(i * 2 + 1, positions[next * 3], positions[next * 3 + 1], positions[next * 3 + 2]);
      }
      lineAttr.needsUpdate = true;

      centroidSpheres.forEach((mesh) => {
        mesh.visible = activeMode === "kmeans";
      });

      if (!pausedRef.current && !pointerRef.current.dragging) {
        pointerRef.current.rotY += 0.0038;
      }

      rootGroup.rotation.y = pointerRef.current.rotY;
      rootGroup.rotation.x = pointerRef.current.rotX;

      renderer.render(scene, camera);
    };

    animate();

    return () => {
      window.cancelAnimationFrame(rafId);
      observer.disconnect();
      dom.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerup", onPointerUp);
      ringGeo.dispose();
      ringMat.dispose();
      pointsGeo.dispose();
      pointsMat.dispose();
      lineGeo.dispose();
      lineMat.dispose();
      sphereGeo.dispose();
      centroidSpheres.forEach((m) => (m.material as THREE.Material).dispose());
      renderer.dispose();
    };
  }, []);

  const info = MODE_INFO[mode];

  return (
    <div className="relative overflow-hidden rounded-3xl border border-slate-200 bg-white p-5 shadow-[0_24px_60px_rgba(15,23,42,0.08)]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-blue-600">Three.js WebGL Manifold</p>
          <h3 className="mt-0.5 text-base font-black text-slate-900">{info.title}</h3>
        </div>
        <span className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-[11px] font-bold text-blue-700">
          {info.badge}
        </span>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["kmeans", "Clusters K-Means"],
              ["softmax", "Softmax v4.1"],
              ["montecarlo", "Monte Carlo"]
            ] as const
          ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => {
                  playManifoldMode(key);
                  setMode(key);
                }}
                className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                  mode === key
                    ? "bg-blue-600 text-white shadow-sm"
                    : "border border-slate-200 bg-slate-50 text-slate-600 hover:border-blue-300 hover:text-slate-900"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => {
                playClick();
                setPaused((prev) => !prev);
              }}
              className="inline-flex h-8 w-8 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 transition hover:border-blue-300"
              aria-label={paused ? "Reanudar rotación 3D" : "Pausar rotación 3D"}
              title={paused ? "Reanudar" : "Pausar"}
            >
              {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => {
                playClick();
                pointerRef.current.rotX = 0.25;
                pointerRef.current.rotY = 0.4;
              }}
              className="inline-flex h-8 w-8 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 transition hover:border-blue-300"
              aria-label="Restablecer cámara 3D"
              title="Restablecer vista"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div
          ref={containerRef}
          className="mt-3 h-[330px] w-full cursor-grab rounded-2xl border border-slate-100 bg-[radial-gradient(circle_at_50%_40%,#f8fafc_0%,#ffffff_75%)] active:cursor-grabbing sm:h-[360px]"
          aria-label="Visualización 3D interactiva de modelos de ciencia de datos"
        />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
          <span>{info.caption}</span>
          <span className="font-semibold text-blue-600">Arrastra para rotar 3D</span>
        </div>
    </div>
  );
}
