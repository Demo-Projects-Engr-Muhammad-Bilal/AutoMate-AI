"use client";

import { useEffect, useRef, useState } from "react";
import type * as THREE from "three";

import { cn } from "@/lib/utils";

const MODEL_URL = "/models/automate-hero-car.glb";
const POSTER_URL = "/models/automate-hero-car-poster.webp";

type Phase = "idle" | "loading" | "ready" | "failed";

/**
 * Hero product visual: a real PBR car model rendered with three.js.
 * - The model and three.js load after first paint; until then (and if WebGL is unavailable) a pre-rendered poster of the same view is shown.
 * - Rendering is on demand: frames are drawn only while the car is being turned, so an idle page costs nothing.
 * - There is no automatic spinning. The car settles into its three-quarter view once, then waits for the visitor (drag, or the arrow keys).
 * - Reduced motion skips the settle and the inertia.
 */
export function HeroCar({ className }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const [phase, setPhase] = useState<Phase>("idle");

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    let disposed = false;
    let cleanup = () => {};

    // Wait until the browser is idle so the model never competes with the first paint.
    const start = () => {
      if (disposed) return;
      setPhase("loading");
      void boot(el, () => disposed, (p) => !disposed && setPhase(p)).then((c) => {
        if (disposed) c();
        else cleanup = c;
      });
    };
    const w = window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number; cancelIdleCallback?: (id: number) => void };
    const hasIdle = typeof w.requestIdleCallback === "function";
    const idle = hasIdle ? w.requestIdleCallback!(start, { timeout: 1500 }) : window.setTimeout(start, 300);

    return () => {
      disposed = true;
      if (hasIdle && w.cancelIdleCallback) w.cancelIdleCallback(idle);
      else window.clearTimeout(idle);
      cleanup();
    };
  }, []);

  return (
    <div ref={host} className={cn("relative select-none", className)}>
      {/* Poster: the same view, pre-rendered. It is the loading state and the no-WebGL fallback. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={POSTER_URL}
        alt={phase === "ready" ? "" : "A graphite performance sedan shown from the front three-quarter"}
        aria-hidden={phase === "ready"}
        decoding="async"
        className={cn("absolute inset-0 size-full object-contain transition-opacity duration-500", phase === "ready" ? "opacity-0" : "opacity-100")}
      />
      <p role="status" className="sr-only">
        {phase === "loading" ? "Loading the 3D car" : phase === "failed" ? "The 3D view is not available on this device" : ""}
      </p>
    </div>
  );
}

async function boot(host: HTMLDivElement, isDisposed: () => boolean, report: (p: Phase) => void): Promise<() => void> {
  const canvas = document.createElement("canvas");
  const gl = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
  if (!gl) {
    report("failed");
    return () => {};
  }
  const [THREE, { GLTFLoader }, { RoomEnvironment }] = await Promise.all([
    import("three"),
    import("three/examples/jsm/loaders/GLTFLoader.js"),
    import("three/examples/jsm/environments/RoomEnvironment.js"),
  ]);
  if (isDisposed()) return () => {};

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromScene(new RoomEnvironment(), 0.04);
  scene.environment = env.texture;
  scene.environmentIntensity = 1.5;

  const camera = new THREE.PerspectiveCamera(24, 1, 0.1, 100);
  const pivot = new THREE.Group();
  scene.add(pivot);

  let model: THREE.Object3D | null = null;
  try {
    const gltf = await new GLTFLoader().loadAsync(MODEL_URL);
    if (isDisposed()) throw new Error("disposed");
    model = gltf.scene;
  } catch {
    renderer.dispose();
    env.dispose();
    pmrem.dispose();
    if (!isDisposed()) report("failed");
    return () => {};
  }

  // Centre the car on the turntable and sit it on y = 0.
  const box = new THREE.Box3().setFromObject(model);
  const size = box.getSize(new THREE.Vector3());
  const centre = box.getCenter(new THREE.Vector3());
  // Glass: dark tinted, no transmission pass (cheaper to render, and it reads better against a light page).
  model.traverse((o: THREE.Object3D) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    for (const mat of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      const m = mat as THREE.MeshPhysicalMaterial;
      if (m.iridescence) m.iridescence = 0; // the sample's colour-shift paint reads as a gimmick here
      if (/^Paint/.test(m.name)) {
        m.color.multiplyScalar(0.85); // a touch deeper graphite
        m.roughness = Math.min(m.roughness, 0.22);
      }
      if (m.name === "Glass") {
        m.transmission = 0;
        m.transparent = true;
        m.opacity = 0.42;
        m.color.set(0x0b1016);
        m.roughness = 0.04;
        m.depthWrite = false;
      }
    }
  });
  model.position.set(-centre.x, -box.min.y, -centre.z);
  pivot.add(model);
  const length = Math.max(size.x, size.z);

  // A faint contact shadow: one soft ellipse, no shadow maps.
  const sc = document.createElement("canvas");
  sc.width = sc.height = 128;
  const sx = sc.getContext("2d")!;
  const grad = sx.createRadialGradient(64, 64, 4, 64, 64, 62);
  grad.addColorStop(0, "rgba(0,0,0,0.3)");
  grad.addColorStop(1, "rgba(0,0,0,0)");
  sx.fillStyle = grad;
  sx.fillRect(0, 0, 128, 128);
  const shadowTex = new THREE.CanvasTexture(sc);
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(length * 1.05, length * 0.5), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }));
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = 0.002;
  scene.add(shadow);

  // Framing: a wide, low three-quarter view.
  const fit = () => {
    const w = host.clientWidth || 1;
    const h = host.clientHeight || 1;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const vFov = (camera.fov * Math.PI) / 180;
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * camera.aspect);
    const dist = Math.max((length * 0.45) / Math.tan(hFov / 2), (size.y * 1.4) / Math.tan(vFov / 2));
    camera.position.set(0, size.y * 0.55 + dist * 0.12, dist);
    camera.lookAt(0, size.y * 0.38, 0);
    camera.updateProjectionMatrix();
  };

  const HOME = -0.62; // radians: front three-quarter
  const SETTLE_MS = 1400;
  const startYaw = reduce ? HOME : HOME - 0.9; // arrives from a little further round
  let yaw = startYaw;
  let velocity = 0; // radians per millisecond, only while coasting after a drag
  let dragging = false;
  let lastX = 0;
  let lastMove = 0;
  let raf = 0;
  let visible = true;
  let settling = !reduce;
  let settleStart = 0;
  let prev = 0;

  // Time-based, so the motion lasts the same on a slow device, and it always comes to rest.
  const draw = (now: number) => {
    raf = 0;
    if (!visible || document.hidden) {
      prev = 0;
      return;
    }
    const dt = prev ? Math.min(now - prev, 50) : 16;
    prev = now;
    let moving = dragging;
    if (settling && !dragging) {
      if (!settleStart) settleStart = now;
      const t = Math.min(1, (now - settleStart) / SETTLE_MS);
      yaw = startYaw + (HOME - startYaw) * (1 - Math.pow(1 - t, 3));
      if (t >= 1) settling = false;
      else moving = true;
    } else if (!dragging && Math.abs(velocity) > 0.00002) {
      yaw += velocity * dt;
      velocity *= Math.exp(-dt / 240);
      moving = true;
    } else if (!dragging) {
      velocity = 0;
    }
    pivot.rotation.y = yaw;
    renderer.render(scene, camera);
    if (moving) schedule();
    else prev = 0;
  };
  const schedule = () => {
    if (!raf) raf = requestAnimationFrame(draw);
  };

  host.appendChild(canvas);
  canvas.className = "absolute inset-0 size-full touch-pan-y outline-none cursor-grab active:cursor-grabbing";
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "Interactive 3D view of a graphite performance sedan. Drag or use the left and right arrow keys to turn it.");

  const onDown = (e: PointerEvent) => {
    dragging = true;
    settling = false;
    lastX = e.clientX;
    lastMove = performance.now();
    velocity = 0;
    canvas.setPointerCapture(e.pointerId);
    schedule();
  };
  const onMove = (e: PointerEvent) => {
    if (!dragging) return;
    const dx = e.clientX - lastX;
    lastX = e.clientX;
    const now = performance.now();
    yaw += dx * 0.008;
    velocity = reduce ? 0 : Math.max(-0.02, Math.min(0.02, (dx * 0.008) / Math.max(8, now - lastMove)));
    lastMove = now;
    schedule();
  };
  const onUp = () => {
    dragging = false;
    schedule();
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    settling = false;
    yaw += (e.key === "ArrowLeft" ? -1 : 1) * 0.12;
    schedule();
  };
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointercancel", onUp);
  canvas.addEventListener("keydown", onKey);

  const ro = new ResizeObserver(() => {
    fit();
    schedule();
  });
  ro.observe(host);
  const io = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible) schedule();
  });
  io.observe(host);
  const onVis = () => {
    if (!document.hidden) schedule();
  };
  document.addEventListener("visibilitychange", onVis);

  fit();
  schedule();
  // Show the canvas only after the first frame is on screen, so the poster hands over without a flash.
  requestAnimationFrame(() => requestAnimationFrame(() => !isDisposed() && report("ready")));

  return () => {
    cancelAnimationFrame(raf);
    ro.disconnect();
    io.disconnect();
    document.removeEventListener("visibilitychange", onVis);
    canvas.remove();
    model?.traverse((o: THREE.Object3D) => {
      const m = o as THREE.Mesh;
      if (m.isMesh) {
        m.geometry.dispose();
        const mats = Array.isArray(m.material) ? m.material : [m.material];
        for (const mat of mats) {
          for (const v of Object.values(mat)) if (v && (v as THREE.Texture).isTexture) (v as THREE.Texture).dispose();
          mat.dispose();
        }
      }
    });
    shadow.geometry.dispose();
    shadowTex.dispose();
    env.dispose();
    pmrem.dispose();
    renderer.dispose();
  };
}
