import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  RotateCcw,
  Play,
  Pause,
  ZoomIn,
  ZoomOut,
  Box,
  GitCommitHorizontal,
  Tag,
  Download,
  Layers,
} from 'lucide-react';
import { CrystalStructure3D, AtomSite } from '../types/crystalgpt';
import { getCifDownloadUrl } from '../services/crystalgptApi';

type RenderStyle = 'ball-stick' | 'space-fill' | 'wireframe';

interface CrystalViewer3DProps {
  structure: CrystalStructure3D | null;
  materialId?: string;
  formula?: string;
  darkMode?: boolean;
  onSupercellChange?: (sc: [number, number, number]) => void;
  isLoading?: boolean;
}

export const CrystalViewer3D: React.FC<CrystalViewer3DProps> = ({
  structure,
  materialId,
  formula,
  darkMode = true,
  onSupercellChange,
  isLoading = false,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [selectedAtom, setSelectedAtom] = useState<AtomSite | null>(null);
  const [highlightElement, setHighlightElement] = useState<string | null>(null);
  const [isRotating, setIsRotating] = useState(true);
  const [showUnitCell, setShowUnitCell] = useState(true);
  const [showBonds, setShowBonds] = useState(true);
  const [showLabels, setShowLabels] = useState(false);
  const [renderStyle, setRenderStyle] = useState<RenderStyle>('ball-stick');
  const [labelPositions, setLabelPositions] = useState<Array<{ x: number; y: number; text: string; key: number }>>([]);

  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const rootGroupRef = useRef<THREE.Group | null>(null);
  const unitCellRef = useRef<THREE.Group | null>(null);
  const bondsRef = useRef<THREE.Group | null>(null);
  const atomsRef = useRef<{ mesh: THREE.Mesh; atom: AtomSite }[]>([]);
  const isDraggingRef = useRef(false);
  const dragModeRef = useRef<'rotate' | 'pan'>('rotate');
  const prevMouseRef = useRef({ x: 0, y: 0 });
  const isRotatingRef = useRef(isRotating);
  isRotatingRef.current = isRotating;

  const showLabelsRef = useRef(showLabels);
  showLabelsRef.current = showLabels;

  // Initialize Three.js WebGL scene
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const width = el.clientWidth || 500;
    const height = el.clientHeight || 380;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(darkMode ? 0x070b14 : 0xf8fafc);
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(44, width / height, 0.1, 1000);
    camera.position.set(0, 0, 26);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    el.innerHTML = '';
    el.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    scene.add(new THREE.AmbientLight(0xffffff, 0.85));
    const l1 = new THREE.DirectionalLight(0xffffff, 0.8);
    l1.position.set(18, 28, 24);
    scene.add(l1);
    const l2 = new THREE.DirectionalLight(0x7dd3fc, 0.45);
    l2.position.set(-18, -14, -18);
    scene.add(l2);

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);
    rootGroupRef.current = rootGroup;

    const unitCellGroup = new THREE.Group();
    rootGroup.add(unitCellGroup);
    unitCellRef.current = unitCellGroup;

    const bondsGroup = new THREE.Group();
    rootGroup.add(bondsGroup);
    bondsRef.current = bondsGroup;

    let frameId = 0;
    let tick = 0;
    const animate = () => {
      frameId = requestAnimationFrame(animate);
      if (isRotatingRef.current && !isDraggingRef.current && rootGroupRef.current) {
        rootGroupRef.current.rotation.y += 0.0045;
      }
      renderer.render(scene, camera);
      tick++;
      if (showLabelsRef.current && tick % 3 === 0 && atomsRef.current.length > 0 && atomsRef.current.length <= 80) {
        const w = el.clientWidth;
        const h = el.clientHeight;
        const proj: Array<{ x: number; y: number; text: string; key: number }> = [];
        const vec = new THREE.Vector3();
        for (const item of atomsRef.current) {
          item.mesh.getWorldPosition(vec);
          vec.project(camera);
          if (vec.z < 1) {
            proj.push({
              x: (vec.x * 0.5 + 0.5) * w,
              y: (-vec.y * 0.5 + 0.5) * h,
              text: item.atom.label || item.atom.element,
              key: item.atom.index,
            });
          }
        }
        setLabelPositions(proj);
      } else if (!showLabelsRef.current) {
        setLabelPositions((prev) => (prev.length ? [] : prev));
      }
    };
    animate();

    const handleResize = () => {
      if (!el || !rendererRef.current || !cameraRef.current) return;
      const w = el.clientWidth;
      const h = el.clientHeight;
      if (w > 0 && h > 0) {
        cameraRef.current.aspect = w / h;
        cameraRef.current.updateProjectionMatrix();
        rendererRef.current.setSize(w, h);
      }
    };
    const ro = new ResizeObserver(handleResize);
    ro.observe(el);

    return () => {
      cancelAnimationFrame(frameId);
      ro.disconnect();
      renderer.dispose();
    };
  }, []);

  // Update background on theme toggle
  useEffect(() => {
    if (sceneRef.current) {
      sceneRef.current.background = new THREE.Color(darkMode ? 0x070b14 : 0xf8fafc);
    }
  }, [darkMode]);

  // Populate atoms, bonds, unit cell when structure or style/highlight changes
  useEffect(() => {
    const root = rootGroupRef.current;
    const unitGrp = unitCellRef.current;
    const bondsGrp = bondsRef.current;
    if (!root || !unitGrp || !bondsGrp) return;

    // Clear old meshes
    atomsRef.current.forEach(({ mesh }) => root.remove(mesh));
    atomsRef.current = [];
    unitGrp.clear();
    bondsGrp.clear();
    setSelectedAtom(null);

    if (!structure || !structure.sites || structure.sites.length === 0) return;

    const radiusMultiplier = renderStyle === 'space-fill' ? 2.1 : renderStyle === 'wireframe' ? 0.55 : 1.0;

    // 1. Atoms
    const sphereGeo = new THREE.SphereGeometry(1, 24, 24);
    for (const atom of structure.sites) {
      const dimmed = highlightElement && atom.element !== highlightElement;
      const mat = new THREE.MeshStandardMaterial({
        color: atom.color,
        roughness: 0.25,
        metalness: 0.2,
        transparent: Boolean(dimmed),
        opacity: dimmed ? 0.22 : 1.0,
        wireframe: renderStyle === 'wireframe',
      });
      const mesh = new THREE.Mesh(sphereGeo, mat);
      const r = Math.max(0.18, atom.radius * radiusMultiplier);
      mesh.scale.set(r, r, r);
      mesh.position.set(atom.coords[0], atom.coords[1], atom.coords[2]);
      root.add(mesh);
      atomsRef.current.push({ mesh, atom });
    }

    // 2. Bonds
    const siteMap = new Map<number, AtomSite>();
    structure.sites.forEach((s) => siteMap.set(s.index, s));
    const cylGeo = new THREE.CylinderGeometry(0.08, 0.08, 1, 10);
    const bondMat = new THREE.MeshStandardMaterial({
      color: darkMode ? 0x94a3b8 : 0x64748b,
      roughness: 0.45,
      transparent: true,
      opacity: renderStyle === 'space-fill' ? 0.15 : 0.75,
    });
    const up = new THREE.Vector3(0, 1, 0);

    for (const b of structure.bonds) {
      const s1 = siteMap.get(b.site1_idx);
      const s2 = siteMap.get(b.site2_idx);
      if (!s1 || !s2) continue;
      const p1 = new THREE.Vector3(...s1.coords);
      const p2 = new THREE.Vector3(...s2.coords);
      const dir = new THREE.Vector3().subVectors(p2, p1);
      const len = dir.length();
      if (len < 0.05) continue;
      const mesh = new THREE.Mesh(cylGeo, bondMat);
      mesh.position.copy(p1).add(p2).multiplyScalar(0.5);
      mesh.scale.set(1, len, 1);
      mesh.quaternion.setFromUnitVectors(up, dir.normalize());
      bondsGrp.add(mesh);
    }

    // 3. Unit Cell Edges
    const lineMat = new THREE.LineBasicMaterial({ color: darkMode ? 0x38bdf8 : 0x0284c7, transparent: true, opacity: 0.75 });
    for (const edge of structure.unit_cell_box || []) {
      const pts = [new THREE.Vector3(...edge[0]), new THREE.Vector3(...edge[1])];
      const geom = new THREE.BufferGeometry().setFromPoints(pts);
      unitGrp.add(new THREE.Line(geom, lineMat));
    }

    // Auto-fit camera distance based on bounding box
    const box = new THREE.Box3().setFromObject(root);
    const size = box.getSize(new THREE.Vector3()).length();
    if (cameraRef.current && size > 0) {
      cameraRef.current.position.set(0, 0, Math.max(14, size * 1.45));
      root.position.set(0, 0, 0);
    }
  }, [structure, renderStyle, highlightElement, darkMode]);

  useEffect(() => {
    if (unitCellRef.current) unitCellRef.current.visible = showUnitCell;
  }, [showUnitCell]);

  useEffect(() => {
    if (bondsRef.current) bondsRef.current.visible = showBonds;
  }, [showBonds]);

  const handleMouseDown = (e: React.MouseEvent) => {
    isDraggingRef.current = true;
    dragModeRef.current = e.shiftKey || e.button === 2 ? 'pan' : 'rotate';
    prevMouseRef.current = { x: e.clientX, y: e.clientY };

    // Raycast atom selection on left click
    if (e.button === 0 && containerRef.current && cameraRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      const mouse = new THREE.Vector2(
        ((e.clientX - rect.left) / rect.width) * 2 - 1,
        -((e.clientY - rect.top) / rect.height) * 2 + 1
      );
      const raycaster = new THREE.Raycaster();
      raycaster.setFromCamera(mouse, cameraRef.current);
      const hits = raycaster.intersectObjects(atomsRef.current.map((a) => a.mesh));
      if (hits.length > 0) {
        const hitObj = hits[0].object;
        const found = atomsRef.current.find((a) => a.mesh === hitObj);
        if (found) setSelectedAtom(found.atom);
      }
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDraggingRef.current || !rootGroupRef.current) return;
    const dx = e.clientX - prevMouseRef.current.x;
    const dy = e.clientY - prevMouseRef.current.y;
    prevMouseRef.current = { x: e.clientX, y: e.clientY };
    if (dragModeRef.current === 'pan') {
      rootGroupRef.current.position.x += dx * 0.03;
      rootGroupRef.current.position.y -= dy * 0.03;
    } else {
      rootGroupRef.current.rotation.y += dx * 0.01;
      rootGroupRef.current.rotation.x += dy * 0.01;
    }
  };

  const handleWheel = (e: React.WheelEvent) => {
    if (!cameraRef.current) return;
    cameraRef.current.position.z = Math.max(5, Math.min(80, cameraRef.current.position.z + e.deltaY * 0.02));
  };

  const resetView = () => {
    if (rootGroupRef.current) {
      rootGroupRef.current.rotation.set(0, 0, 0);
      rootGroupRef.current.position.set(0, 0, 0);
    }
    if (cameraRef.current) cameraRef.current.position.set(0, 0, 24);
  };

  const scLabel = structure?.supercell ? `${structure.supercell.join('×')}` : '1×1×1';

  return (
    <div className="flex flex-col gap-3">
      {/* Controls Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-100 dark:bg-slate-900/70 p-2 rounded-xl border border-slate-200 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            onClick={() => setIsRotating((v) => !v)}
            className={`px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1 transition ${isRotating ? 'bg-sky-500/20 text-sky-600 dark:text-sky-300 border border-sky-500/30' : 'hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300'
              }`}
            title="Toggle Auto-Rotation"
          >
            {isRotating ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            <span>Spin</span>
          </button>

          <button
            onClick={() => setShowBonds((v) => !v)}
            className={`px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1 transition ${showBonds ? 'bg-sky-500/20 text-sky-600 dark:text-sky-300 border border-sky-500/30' : 'hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300'
              }`}
          >
            <GitCommitHorizontal className="w-3.5 h-3.5" />
            <span>Bonds</span>
          </button>

          <button
            onClick={() => setShowUnitCell((v) => !v)}
            className={`px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1 transition ${showUnitCell ? 'bg-sky-500/20 text-sky-600 dark:text-sky-300 border border-sky-500/30' : 'hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300'
              }`}
          >
            <Box className="w-3.5 h-3.5" />
            <span>Cell</span>
          </button>

          <button
            onClick={() => setShowLabels((v) => !v)}
            className={`px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1 transition ${showLabels ? 'bg-sky-500/20 text-sky-600 dark:text-sky-300 border border-sky-500/30' : 'hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300'
              }`}
          >
            <Tag className="w-3.5 h-3.5" />
            <span>Labels</span>
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <select
            value={renderStyle}
            onChange={(e) => setRenderStyle(e.target.value as RenderStyle)}
            className="text-xs bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-lg px-2 py-1 text-slate-700 dark:text-slate-200"
          >
            <option value="ball-stick">Ball & Stick</option>
            <option value="space-fill">Space-Filling</option>
            <option value="wireframe">Wireframe</option>
          </select>

          {onSupercellChange && (
            <div className="flex items-center gap-1 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-lg px-2 py-1 text-xs">
              <Layers className="w-3 h-3 text-slate-400" />
              <select
                value={scLabel}
                onChange={(e) => {
                  const val = e.target.value;
                  if (val === '1×1×1') onSupercellChange([1, 1, 1]);
                  else if (val === '2×1×1') onSupercellChange([2, 1, 1]);
                  else if (val === '2×2×2') onSupercellChange([2, 2, 2]);
                }}
                className="bg-transparent text-slate-700 dark:text-slate-200 outline-none"
              >
                <option value="1×1×1">1×1×1 Cell</option>
                <option value="2×1×1">2×1×1 Supercell</option>
                <option value="2×2×2">2×2×2 Supercell</option>
              </select>
            </div>
          )}

          <button onClick={() => cameraRef.current && (cameraRef.current.position.z = Math.max(5, cameraRef.current.position.z - 3))} className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800" title="Zoom In">
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button onClick={() => cameraRef.current && (cameraRef.current.position.z = Math.min(80, cameraRef.current.position.z + 3))} className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800" title="Zoom Out">
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button onClick={resetView} className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800" title="Reset Camera">
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
          {materialId && !materialId.startsWith('ml-') && !materialId.startsWith('custom') && (
            <a
              href={getCifDownloadUrl(materialId)}
              download
              className="px-2 py-1.5 bg-sky-600 hover:bg-sky-500 text-white rounded-lg text-xs font-medium flex items-center gap-1"
              title="Download CIF"
            >
              <Download className="w-3 h-3" />
              <span>CIF</span>
            </a>
          )}
        </div>
      </div>

      {/* 3D Canvas */}
      <div className="relative rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 h-[360px] bg-slate-50 dark:bg-[#070b14]">
        <div
          ref={containerRef}
          className="w-full h-full cursor-grab active:cursor-grabbing"
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={() => (isDraggingRef.current = false)}
          onMouseLeave={() => (isDraggingRef.current = false)}
          onWheel={handleWheel}
          onContextMenu={(e) => e.preventDefault()}
        />

        {/* Projected Atom Labels */}
        {showLabels && labelPositions.map((lp) => (
          <div
            key={lp.key}
            style={{ left: lp.x, top: lp.y }}
            className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 px-1 py-0.5 rounded bg-slate-900/75 text-white text-[10px] font-mono border border-sky-400/40"
          >
            {lp.text}
          </div>
        ))}

        {isLoading && (
          <div className="absolute inset-0 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center text-xs text-sky-300 font-medium">
            Processing validated crystallographic coordinates...
          </div>
        )}

        {!structure && !isLoading && (
          <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center text-slate-400">
            <Box className="w-10 h-10 mb-2 opacity-40" />
            <p className="text-sm font-medium text-slate-600 dark:text-slate-300">No Validated 3D Crystal CIF Loaded</p>
            <p className="text-xs max-w-xs mt-1">
              CrystalGPT never invents fake 3D coordinates. Search a crystal material or upload a CIF file to inspect atomic structure.
            </p>
          </div>
        )}

        {/* Hint overlay */}
        {structure && (
          <div className="absolute bottom-2 left-2 px-2 py-1 rounded-md bg-slate-900/70 text-[10px] text-slate-300 pointer-events-none">
            Drag: Rotate • Shift+Drag: Pan • Scroll: Zoom • Click Atom: Inspect
          </div>
        )}
      </div>

      {/* Element Highlighter Pills */}
      {structure && structure.elements.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="text-slate-500 dark:text-slate-400 font-medium">Elements:</span>
          <button
            onClick={() => setHighlightElement(null)}
            className={`px-2 py-0.5 rounded-full border text-[11px] ${highlightElement === null ? 'bg-sky-500 text-white border-sky-500' : 'border-slate-300 dark:border-slate-700 text-slate-600 dark:text-slate-300'
              }`}
          >
            All ({structure.sites.length} sites)
          </button>
          {structure.elements.map((el) => {
            const sampleSite = structure.sites.find((s) => s.element === el);
            return (
              <button
                key={el}
                onClick={() => setHighlightElement((prev) => (prev === el ? null : el))}
                className={`px-2.5 py-0.5 rounded-full border text-[11px] font-mono flex items-center gap-1.5 transition ${highlightElement === el
                    ? 'bg-sky-500/20 border-sky-400 text-sky-700 dark:text-sky-200 font-bold'
                    : 'border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300'
                  }`}
              >
                <span className="w-2.5 h-2.5 rounded-full border border-black/20" style={{ backgroundColor: sampleSite?.color || '#64748b' }} />
                {el}
              </button>
            );
          })}
        </div>
      )}

      {/* Selected Atom Coordination & Geometry Inspector */}
      {selectedAtom && (
        <div className="p-3 rounded-xl bg-sky-500/10 border border-sky-500/30 text-xs space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="font-bold text-sky-700 dark:text-sky-300">
              Selected Site: {selectedAtom.label} ({selectedAtom.element})
              {selectedAtom.wyckoff_symbol ? ` • Wyckoff ${selectedAtom.wyckoff_symbol}` : ''}
            </span>
            <button onClick={() => setSelectedAtom(null)} className="text-slate-400 hover:text-slate-200">Dismiss</button>
          </div>
          <div className="grid grid-cols-2 gap-2 font-mono text-[11px] text-slate-700 dark:text-slate-300">
            <div>Cartesian (Å): [{selectedAtom.coords.join(', ')}]</div>
            <div>Fractional: [{(selectedAtom.fractional_coords || []).join(', ')}]</div>
            <div>Coordination: {selectedAtom.coordination_number ?? 'N/A'} ({selectedAtom.coordination_geometry || '—'})</div>
            <div>Neighbors: {(selectedAtom.neighbors || []).slice(0, 4).map((n) => `${n.element} (${n.distance_angstrom} Å)`).join(', ') || '—'}</div>
          </div>
        </div>
      )}
    </div>
  );
};
