"use client";

import { useEffect, useRef, useState } from "react";

import { BrandMark } from "@/components/brand";
import { cn } from "cn";

/**
 * An original, procedurally built 3D car (no downloaded model, so nothing to license and ~0 KB of assets).
 * three.js loads lazily after first paint. It turns slowly, can be dragged or steered with the arrow keys,
 * pauses when off-screen or when the tab is hidden, and stays still under prefers-reduced-motion.
 */
export function HeroCar({ className }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    let disposed = false;
    let cleanup = () => {};

    (async () => {
      try {
        const THREE = await import("three");
        const { RoomEnvironment } = await import("three/examples/jsm/environments/RoomEnvironment.js");
        if (disposed) return;

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.05;
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        const canvas = renderer.domElement;
        canvas.className = "absolute inset-0 size-full touch-pan-y outline-none";
        el.appendChild(canvas);

        const scene = new THREE.Scene();
        const pmrem = new THREE.PMREMGenerator(renderer);
        const envTexture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
        scene.environment = envTexture;
        scene.environmentIntensity = 0.55;

        const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 60);
        camera.position.set(0, 2.9, 9.4);
        camera.lookAt(0, 0.62, 0);

        // Lights: soft key, cobalt rim, warm kicker.
        scene.add(new THREE.HemisphereLight(0xffffff, 0x8899bb, 0.5));
        const key = new THREE.DirectionalLight(0xffffff, 2.2);
        key.position.set(4, 7, 5);
        scene.add(key);
        const rim = new THREE.DirectionalLight(0x6f8dff, 2.4);
        rim.position.set(-6, 3, -4);
        scene.add(rim);
        const warm = new THREE.DirectionalLight(0xffc766, 1.1);
        warm.position.set(5, 1.5, -5);
        scene.add(warm);

        const paint = new THREE.MeshPhysicalMaterial({ color: 0x1a3fc6, metalness: 0.55, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.06 });
        const glass = new THREE.MeshPhysicalMaterial({ color: 0x0b1020, metalness: 0.9, roughness: 0.08, clearcoat: 1, clearcoatRoughness: 0.02 });
        const dark = new THREE.MeshStandardMaterial({ color: 0x0a0c12, roughness: 0.7, metalness: 0.2 });
        const tire = new THREE.MeshStandardMaterial({ color: 0x14161b, roughness: 0.85 });
        const chrome = new THREE.MeshStandardMaterial({ color: 0xd9dde6, metalness: 1, roughness: 0.18 });
        const brass = new THREE.MeshStandardMaterial({ color: 0xe9b949, metalness: 0.9, roughness: 0.3 });
        const lamp = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff2cc, emissiveIntensity: 2.4, roughness: 0.2 });
        const tail = new THREE.MeshStandardMaterial({ color: 0x330000, emissive: 0xff2222, emissiveIntensity: 2.2, roughness: 0.3 });

        const car = new THREE.Group();

        // Lower body: side profile extruded across the width with rounded bevels.
        const body = new THREE.Shape();
        body.moveTo(-1.95, 0.45);
        body.lineTo(1.95, 0.45);
        body.quadraticCurveTo(2.07, 0.45, 2.07, 0.58);
        body.lineTo(2.05, 0.72);
        body.quadraticCurveTo(2.0, 0.84, 1.75, 0.88);
        body.lineTo(0.85, 0.93);
        body.lineTo(-1.5, 0.93);
        body.quadraticCurveTo(-1.95, 0.93, -2.03, 0.8);
        body.lineTo(-2.07, 0.58);
        body.quadraticCurveTo(-2.07, 0.45, -1.95, 0.45);
        const bodyGeo = new THREE.ExtrudeGeometry(body, { depth: 1.3, bevelEnabled: true, bevelThickness: 0.13, bevelSize: 0.12, bevelSegments: 10, curveSegments: 28 });
        bodyGeo.translate(0, 0, -0.65);
        car.add(new THREE.Mesh(bodyGeo, paint));

        // Greenhouse (dark glass) with a body-colour roof cap.
        const cabin = new THREE.Shape();
        cabin.moveTo(0.95, 0.95);
        cabin.lineTo(0.28, 1.36);
        cabin.quadraticCurveTo(0.18, 1.43, 0.02, 1.43);
        cabin.lineTo(-0.9, 1.43);
        cabin.quadraticCurveTo(-1.2, 1.43, -1.36, 1.3);
        cabin.lineTo(-1.78, 0.97);
        cabin.lineTo(0.95, 0.95);
        const cabinGeo = new THREE.ExtrudeGeometry(cabin, { depth: 0.9, bevelEnabled: true, bevelThickness: 0.07, bevelSize: 0.06, bevelSegments: 6, curveSegments: 24 });
        cabinGeo.translate(0, 0, -0.45);
        car.add(new THREE.Mesh(cabinGeo, glass));

        const roof = new THREE.Shape();
        roof.moveTo(0.3, 1.36);
        roof.quadraticCurveTo(0.2, 1.425, 0.02, 1.425);
        roof.lineTo(-0.9, 1.425);
        roof.quadraticCurveTo(-1.18, 1.425, -1.3, 1.34);
        roof.lineTo(-1.2, 1.27);
        roof.lineTo(0.12, 1.27);
        roof.lineTo(0.3, 1.36);
        const roofGeo = new THREE.ExtrudeGeometry(roof, { depth: 0.92, bevelEnabled: true, bevelThickness: 0.07, bevelSize: 0.05, bevelSegments: 6, curveSegments: 24 });
        roofGeo.translate(0, 0.045, -0.46);
        car.add(new THREE.Mesh(roofGeo, paint));

        // Pillars: thin body-colour bars on both sides so the glass reads as windows.
        const pillar = (x1: number, y1: number, x2: number, y2: number, z: number) => {
          const len = Math.hypot(x2 - x1, y2 - y1);
          const m = new THREE.Mesh(new THREE.BoxGeometry(0.075, len, 0.07), paint);
          m.position.set((x1 + x2) / 2, (y1 + y2) / 2, z);
          m.rotation.z = Math.atan2(-(x2 - x1), y2 - y1);
          return m;
        };
        for (const z of [-0.54, 0.54]) {
          car.add(pillar(0.9, 0.99, 0.32, 1.35, z)); // A
          car.add(pillar(-0.3, 0.99, -0.3, 1.34, z)); // B
          car.add(pillar(-1.72, 1.0, -1.32, 1.31, z)); // C
        }

        // Wheels with dark arches, chrome rims and brass hubs.
        const arch = new THREE.CylinderGeometry(0.46, 0.46, 0.02, 40);
        arch.rotateX(Math.PI / 2);
        const tireGeo = new THREE.CylinderGeometry(0.37, 0.37, 0.24, 44).rotateX(Math.PI / 2);
        const rimGeo = new THREE.CylinderGeometry(0.26, 0.26, 0.26, 36).rotateX(Math.PI / 2);
        const spokeGeo = new THREE.BoxGeometry(0.045, 0.46, 0.04);
        const hubGeo = new THREE.CylinderGeometry(0.06, 0.06, 0.28, 18).rotateX(Math.PI / 2);
        for (const x of [-1.32, 1.35]) {
          for (const z of [-0.8, 0.8]) {
            const a = new THREE.Mesh(arch, dark);
            a.position.set(x, 0.42, z * 0.98);
            car.add(a);
            const w = new THREE.Group();
            w.add(new THREE.Mesh(tireGeo, tire));
            w.add(new THREE.Mesh(rimGeo, chrome));
            for (let i = 0; i < 5; i++) {
              const s = new THREE.Mesh(spokeGeo, dark);
              s.position.z = 0.14 * Math.sign(z);
              s.rotation.z = (i * Math.PI * 2) / 5;
              w.add(s);
            }
            const hub = new THREE.Mesh(hubGeo, brass);
            w.add(hub);
            w.position.set(x, 0.37, z * 0.93);
            car.add(w);
          }
        }

        // Lamps, grille, brass accent line and mirrors.
        for (const z of [-0.5, 0.5]) {
          const head = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.09, 0.3), lamp);
          head.position.set(2.17, 0.8, z);
          head.rotation.z = -0.1;
          car.add(head);
          const back = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.11, 0.38), tail);
          back.position.set(-2.19, 0.82, z * 0.95);
          car.add(back);
        }
        const grille = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.13, 0.6), dark);
        grille.position.set(2.2, 0.66, 0);
        car.add(grille);
        const stripe = new THREE.Mesh(new THREE.BoxGeometry(3.1, 0.022, 0.01), brass);
        const stripeGeo = stripe.geometry;
        for (const z of [-0.79, 0.79]) {
          const m = new THREE.Mesh(stripeGeo, brass);
          m.position.set(0.05, 0.8, z);
          car.add(m);
        }
        for (const z of [-0.66, 0.66]) {
          const mirror = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.1, 0.14), paint);
          mirror.position.set(0.78, 1.04, z);
          car.add(mirror);
        }
        const plate = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.14, 0.42), chrome);
        plate.position.set(-2.2, 0.55, 0);
        car.add(plate);
        scene.add(car);

        // Soft contact shadow and a turntable ring.
        const shadowCanvas = document.createElement("canvas");
        shadowCanvas.width = shadowCanvas.height = 128;
        const g = shadowCanvas.getContext("2d")!;
        const grad = g.createRadialGradient(64, 64, 8, 64, 64, 62);
        grad.addColorStop(0, "rgba(0,0,0,0.62)");
        grad.addColorStop(1, "rgba(0,0,0,0)");
        g.fillStyle = grad;
        g.fillRect(0, 0, 128, 128);
        const shadow = new THREE.Mesh(new THREE.PlaneGeometry(6.8, 3.9), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(shadowCanvas), transparent: true, depthWrite: false }));
        shadow.rotation.x = -Math.PI / 2;
        shadow.position.y = 0.005;
        scene.add(shadow);
        const ring = new THREE.Mesh(new THREE.RingGeometry(2.85, 2.9, 96), new THREE.MeshBasicMaterial({ color: 0x6f8dff, transparent: true, opacity: 0.45, side: THREE.DoubleSide }));
        ring.rotation.x = -Math.PI / 2;
        ring.position.y = 0.004;
        scene.add(ring);
        const ring2 = new THREE.Mesh(new THREE.RingGeometry(3.15, 3.17, 96), new THREE.MeshBasicMaterial({ color: 0xe9b949, transparent: true, opacity: 0.35, side: THREE.DoubleSide }));
        ring2.rotation.x = -Math.PI / 2;
        ring2.position.y = 0.003;
        scene.add(ring2);

        // Motion and interaction.
        const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
        let yaw = -0.62; // pleasant 3/4 view to start
        let velocity = 0;
        let dragging = false;
        let lastX = 0;
        let visible = true;
        let raf = 0;
        let last = performance.now();

        const resize = () => {
          const w = el.clientWidth || 1;
          const h = el.clientHeight || 1;
          renderer.setSize(w, h, false);
          camera.aspect = w / h;
          camera.position.z = w / h < 1 ? 11 : 9.4; // a little further back in portrait
          camera.updateProjectionMatrix();
        };
        const draw = () => {
          car.rotation.y = yaw;
          car.position.y = 0;
          renderer.render(scene, camera);
        };
        const tick = (now: number) => {
          raf = 0;
          const dt = Math.min((now - last) / 1000, 0.05);
          last = now;
          if (!dragging) {
            yaw += velocity * dt;
            velocity *= Math.pow(0.04, dt);
            if (!reduce.matches && Math.abs(velocity) < 0.3) yaw += 0.28 * dt;
          }
          draw();
          if (visible && !document.hidden && (!reduce.matches || dragging || Math.abs(velocity) > 0.01)) raf = requestAnimationFrame(tick);
        };
        const kick = () => {
          last = performance.now();
          if (!raf) raf = requestAnimationFrame(tick);
        };

        const onDown = (e: PointerEvent) => { dragging = true; lastX = e.clientX; velocity = 0; canvas.setPointerCapture(e.pointerId); kick(); };
        const onMove = (e: PointerEvent) => {
          if (!dragging) return;
          const dx = e.clientX - lastX;
          lastX = e.clientX;
          yaw += dx * 0.011;
          velocity = dx * 0.011 * 60;
        };
        const onUp = () => { dragging = false; kick(); };
        const onKey = (e: KeyboardEvent) => {
          if (e.key === "ArrowLeft") { velocity = -1.6; kick(); e.preventDefault(); }
          if (e.key === "ArrowRight") { velocity = 1.6; kick(); e.preventDefault(); }
        };
        canvas.addEventListener("pointerdown", onDown);
        canvas.addEventListener("pointermove", onMove);
        canvas.addEventListener("pointerup", onUp);
        canvas.addEventListener("pointercancel", onUp);
        canvas.addEventListener("keydown", onKey);

        const ro = new ResizeObserver(() => { resize(); kick(); });
        ro.observe(el);
        const io = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) kick(); });
        io.observe(el);
        const onVisibility = () => kick();
        document.addEventListener("visibilitychange", onVisibility);
        reduce.addEventListener("change", kick);

        resize();
        kick();
        setReady(true);

        cleanup = () => {
          cancelAnimationFrame(raf);
          ro.disconnect();
          io.disconnect();
          document.removeEventListener("visibilitychange", onVisibility);
          reduce.removeEventListener("change", kick);
          canvas.removeEventListener("pointerdown", onDown);
          canvas.removeEventListener("pointermove", onMove);
          canvas.removeEventListener("pointerup", onUp);
          canvas.removeEventListener("pointercancel", onUp);
          canvas.removeEventListener("keydown", onKey);
          scene.traverse((obj) => {
            const mesh = obj as import("three").Mesh;
            mesh.geometry?.dispose?.();
          });
          envTexture.dispose();
          pmrem.dispose();
          renderer.dispose();
          canvas.remove();
        };
        canvas.tabIndex = 0;
        canvas.setAttribute("role", "img");
        canvas.setAttribute("aria-label", "Interactive 3D model of a car. Drag, or use the left and right arrow keys, to turn it.");
      } catch {
        if (!disposed) setFailed(true); // no WebGL: show the static fallback instead
      }
    })();

    return () => {
      disposed = true;
      cleanup();
    };
  }, []);

  return (
    <div ref={host} className={cn("relative cursor-grab touch-pan-y select-none active:cursor-grabbing", className)} data-ready={ready}>
      {(failed || !ready) && (
        <div className="absolute inset-0 grid place-items-center" aria-hidden>
          <div className={cn("size-24 opacity-60 transition-opacity", ready && "opacity-0")}>
            <BrandMark className="size-full" />
          </div>
        </div>
      )}
    </div>
  );
}
