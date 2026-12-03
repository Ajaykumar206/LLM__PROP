import React, { useEffect, useRef } from 'react';
import * as THREE from 'three';

interface AtomicCrystalSphereProps {
  compact?: boolean;
  className?: string;
}

export const AtomicCrystalSphere: React.FC<AtomicCrystalSphereProps> = ({
  compact = false,
  className = '',
}) => {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const isMobile = window.innerWidth < 768;
    const width = el.clientWidth || 500;
    const height = el.clientHeight || 420;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 200);
    camera.position.set(0, 0, compact ? 15 : 17);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, isMobile ? 1.5 : 2));
    el.innerHTML = '';
    el.appendChild(renderer.domElement);

    const masterGroup = new THREE.Group();
    scene.add(masterGroup);

    // 1. Core glowing golden atomic particle cloud (Fibonacci sphere)
    const coreCount = isMobile ? 320 : compact ? 420 : 750;
    const corePositions = new Float32Array(coreCount * 3);
    const phi = Math.PI * (3 - Math.sqrt(5));
    const coreRadius = compact ? 2.1 : 2.55;

    for (let i = 0; i < coreCount; i++) {
      const y = 1 - (i / (coreCount - 1)) * 2;
      const r = Math.sqrt(Math.max(0, 1 - y * y));
      const theta = phi * i;
      const jitter = 0.88 + (i % 7) * 0.035;
      corePositions[i * 3] = Math.cos(theta) * r * coreRadius * jitter;
      corePositions[i * 3 + 1] = y * coreRadius * jitter;
      corePositions[i * 3 + 2] = Math.sin(theta) * r * coreRadius * jitter;
    }

    const coreGeo = new THREE.BufferGeometry();
    coreGeo.setAttribute('position', new THREE.BufferAttribute(corePositions, 3));
    const coreMat = new THREE.PointsMaterial({
      color: 0xf3a340,
      size: compact ? 0.09 : 0.11,
      transparent: true,
      opacity: 0.92,
      blending: THREE.AdditiveBlending,
    });
    const corePoints = new THREE.Points(coreGeo, coreMat);
    masterGroup.add(corePoints);

    // 2. Inner crystalline lattice wireframe + glowing golden nodes
    const latticeGeo = new THREE.IcosahedronGeometry(coreRadius * 0.84, 1);
    const wireGeo = new THREE.WireframeGeometry(latticeGeo);
    const wireMat = new THREE.LineBasicMaterial({
      color: 0xd5a54a,
      transparent: true,
      opacity: 0.35,
    });
    const latticeWire = new THREE.LineSegments(wireGeo, wireMat);
    masterGroup.add(latticeWire);

    const posAttr = latticeGeo.attributes.position;
    const nodeGeo = new THREE.SphereGeometry(0.085, 12, 12);
    const nodeMat = new THREE.MeshBasicMaterial({ color: 0xf5d08a });
    const seen = new Set<string>();
    for (let i = 0; i < posAttr.count; i++) {
      const vx = posAttr.getX(i);
      const vy = posAttr.getY(i);
      const vz = posAttr.getZ(i);
      const key = `${vx.toFixed(2)},${vy.toFixed(2)},${vz.toFixed(2)}`;
      if (!seen.has(key)) {
        seen.add(key);
        const m = new THREE.Mesh(nodeGeo, nodeMat);
        m.position.set(vx, vy, vz);
        latticeWire.add(m);
      }
    }

    // 3. Intersecting tilted golden orbital rings (Reference Image 1)
    const rings: THREE.Mesh[] = [];
    const ringConfigs = [
      { r: coreRadius * 1.65, tube: 0.025, tiltX: 1.15, tiltY: 0.45, color: 0xf3a340, opacity: 0.72 },
      { r: coreRadius * 1.65, tube: 0.022, tiltX: -1.1, tiltY: -0.5, color: 0xd5a54a, opacity: 0.65 },
      { r: coreRadius * 2.08, tube: 0.015, tiltX: 0.25, tiltY: 0.1, color: 0xa87b32, opacity: 0.42 },
      { r: coreRadius * 2.25, tube: 0.012, tiltX: 0.15, tiltY: -0.2, color: 0xd5a54a, opacity: 0.28 },
    ];

    ringConfigs.forEach((cfg) => {
      const geo = new THREE.TorusGeometry(cfg.r, cfg.tube, 12, 120);
      const mat = new THREE.MeshBasicMaterial({
        color: cfg.color,
        transparent: true,
        opacity: cfg.opacity,
      });
      const ring = new THREE.Mesh(geo, mat);
      ring.rotation.set(cfg.tiltX, cfg.tiltY, 0);
      masterGroup.add(ring);
      rings.push(ring);
    });

    // 4. Orbiting golden electron/atom nodes
    const orbitNodes: Array<{ mesh: THREE.Mesh; radius: number; speed: number; phase: number; tilt: number }> = [];
    const orbSphere = new THREE.SphereGeometry(0.11, 14, 14);
    const orbMat = new THREE.MeshBasicMaterial({ color: 0xf6f2ea });
    for (let i = 0; i < 6; i++) {
      const m = new THREE.Mesh(orbSphere, orbMat);
      masterGroup.add(m);
      orbitNodes.push({
        mesh: m,
        radius: coreRadius * (1.65 + (i % 2) * 0.43),
        speed: 0.55 + i * 0.14,
        phase: (i * Math.PI) / 3,
        tilt: i % 2 === 0 ? 1.15 : -1.1,
      });
    }

    // 5. Ambient floating golden dust particles
    const dustCount = isMobile ? 90 : 220;
    const dustPos = new Float32Array(dustCount * 3);
    for (let i = 0; i < dustCount; i++) {
      dustPos[i * 3] = (Math.random() - 0.5) * 20;
      dustPos[i * 3 + 1] = (Math.random() - 0.5) * 14;
      dustPos[i * 3 + 2] = (Math.random() - 0.5) * 10 - 2;
    }
    const dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
    const dustMat = new THREE.PointsMaterial({
      color: 0xd5a54a,
      size: 0.055,
      transparent: true,
      opacity: 0.45,
      blending: THREE.AdditiveBlending,
    });
    const dust = new THREE.Points(dustGeo, dustMat);
    scene.add(dust);

    let mouseX = 0;
    let mouseY = 0;
    const onPointerMove = (e: PointerEvent) => {
      mouseX = (e.clientX / window.innerWidth - 0.5) * 0.45;
      mouseY = (e.clientY / window.innerHeight - 0.5) * 0.35;
    };
    window.addEventListener('pointermove', onPointerMove);

    let frameId = 0;
    const clock = new THREE.Clock();
    const animate = () => {
      frameId = requestAnimationFrame(animate);
      const t = clock.getElapsedTime();

      corePoints.rotation.y = t * 0.18;
      corePoints.rotation.x = Math.sin(t * 0.22) * 0.12;
      latticeWire.rotation.y = -t * 0.12;
      latticeWire.rotation.z = t * 0.08;

      if (rings[0]) rings[0].rotation.z = t * 0.25;
      if (rings[1]) rings[1].rotation.z = -t * 0.22;
      if (rings[2]) rings[2].rotation.z = t * 0.08;
      if (rings[3]) rings[3].rotation.y = Math.sin(t * 0.2) * 0.25;

      orbitNodes.forEach((n) => {
        const a = t * n.speed + n.phase;
        const x = Math.cos(a) * n.radius;
        const y = Math.sin(a) * n.radius * Math.cos(n.tilt);
        const z = Math.sin(a) * n.radius * Math.sin(n.tilt);
        n.mesh.position.set(x, y, z);
      });

      dust.rotation.y = t * 0.02;
      masterGroup.rotation.y += (mouseX - masterGroup.rotation.y) * 0.04;
      masterGroup.rotation.x += (mouseY - masterGroup.rotation.x) * 0.04;

      renderer.render(scene, camera);
    };
    animate();

    const ro = new ResizeObserver(() => {
      if (!el) return;
      const w = el.clientWidth;
      const h = el.clientHeight;
      if (w > 0 && h > 0) {
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h);
      }
    });
    ro.observe(el);

    return () => {
      cancelAnimationFrame(frameId);
      window.removeEventListener('pointermove', onPointerMove);
      ro.disconnect();
      renderer.dispose();
    };
  }, [compact]);

  return <div ref={containerRef} className={`w-full h-full ${className}`} />;
};
