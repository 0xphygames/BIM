'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { Box, FileUp } from 'lucide-react';
import type * as THREE_NS from 'three';
import type { IfcAPI as IfcApiType } from 'web-ifc';
import { LoadedModel } from '@/lib/ifc/loaded-model-store';

type ThreeModule = typeof THREE_NS;

// web-ifc 0.0.66 (mesma versão do package.json). Carregado em runtime: o bundle do Next
// não resolve o caminho do WASM dentro do pacote.
const WEB_IFC_BASE = 'https://unpkg.com/web-ifc@0.0.66/';
const WEB_IFC_CDN = `${WEB_IFC_BASE}web-ifc-api.js`;

interface ClassCount {
  name: string;
  count: number;
}

/** Resumo de um modelo carregado no visualizador. source: 'converter' (vindo do conversor) ou 'file'. */
export interface ViewerLoadInfo {
  name: string;
  meshes: number;
  counts: ClassCount[];
  source: 'converter' | 'file';
}

export interface PropertyValue {
  name: string;
  value: string;
}

export interface PropertySetInfo {
  name: string;
  props: PropertyValue[];
}

/** Dados BIM de um elemento IFC clicado: atributos principais e conjuntos de propriedades (Pset_*). */
export interface ElementDetail {
  expressId: number;
  ifcClass: string;
  globalId: string | null;
  name: string | null;
  objectType: string | null;
  tag: string | null;
  description: string | null;
  psets: PropertySetInfo[];
}

interface Engine {
  THREE: ThreeModule;
  renderer: THREE_NS.WebGLRenderer;
  camera: THREE_NS.PerspectiveCamera;
  controls: { update: () => void; target: THREE_NS.Vector3; dispose: () => void };
  scene: THREE_NS.Scene;
  modelGroup: THREE_NS.Group;
  grid: THREE_NS.GridHelper;
  ifcApi: IfcApiType;
  ready: Promise<void>;
  resizeObserver: ResizeObserver;
  animationId: number;
  /** Caixa de realce do elemento selecionado (fica na cena, fora do modelo). */
  highlightBox: THREE_NS.Object3D | null;
}

/**
 * Visualizador IFC dentro do layout do sistema. A leitura do IFC é feita só no navegador
 * (web-ifc, WASM servido de /wasm). Mostra o modelo do conversor (initialModel) ou um arquivo escolhido.
 */
export function IfcViewer({
  initialModel,
  onLoaded,
  onSelect,
}: {
  initialModel: LoadedModel | null;
  onLoaded?: (info: ViewerLoadInfo) => void;
  onSelect?: (detail: ElementDetail | null) => void;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const onSelectRef = useRef(onSelect);
  const detailsRef = useRef<Map<number, ElementDetail>>(new Map());
  const onLoadedRef = useRef(onLoaded);
  useEffect(() => {
    onLoadedRef.current = onLoaded;
    onSelectRef.current = onSelect;
  }, [onLoaded, onSelect]);
  const engineRef = useRef<Engine | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [status, setStatus] = useState<string>(
    'Escolha um arquivo IFC. O arquivo é lido apenas neste navegador; nada é enviado.'
  );
  const [busy, setBusy] = useState(false);
  const [counts, setCounts] = useState<ClassCount[]>([]);
  const [selected, setSelected] = useState<ElementDetail | null>(null);
  const [showWire, setShowWire] = useState(false);
  const [showEdges, setShowEdges] = useState(true);
  const [showPanel, setShowPanel] = useState(true);
  const [loadedName, setLoadedName] = useState<string | null>(null);

  const loadBytes = useCallback(async (name: string, data: Uint8Array, source: ViewerLoadInfo['source']) => {
    try {
      const e = await waitForEngine(engineRef);
      setBusy(true);
      setStatus(`Carregando ${name}...`);
      setSelected(null);
      await e.ready;
      clearModel(e);
      const { THREE, ifcApi, modelGroup } = e;
      const modelID = ifcApi.OpenModel(data, { COORDINATE_TO_ORIGIN: true });
      const box = new THREE.Box3();
      const edgeMat = new THREE.LineBasicMaterial({ color: 0x0b0b0b });
      const expressIds = new Set<number>();
      let meshes = 0;

      ifcApi.StreamAllMeshes(modelID, (mesh) => {
        expressIds.add(mesh.expressID);
        const placed = mesh.geometries;
        for (let i = 0; i < placed.size(); i++) {
          const pg = placed.get(i);
          const geom = ifcApi.GetGeometry(modelID, pg.geometryExpressID);
          const verts = ifcApi.GetVertexArray(geom.GetVertexData(), geom.GetVertexDataSize());
          const idx = ifcApi.GetIndexArray(geom.GetIndexData(), geom.GetIndexDataSize());
          if (verts.length === 0 || idx.length === 0) {
            geom.delete();
            continue;
          }
          const bg = new THREE.BufferGeometry();
          const pos = new Float32Array(verts.length / 2);
          const nrm = new Float32Array(verts.length / 2);
          for (let v = 0, o = 0; v < verts.length; v += 6, o += 3) {
            pos[o] = verts[v];
            pos[o + 1] = verts[v + 1];
            pos[o + 2] = verts[v + 2];
            nrm[o] = verts[v + 3];
            nrm[o + 1] = verts[v + 4];
            nrm[o + 2] = verts[v + 5];
          }
          bg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
          bg.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
          bg.setIndex(new THREE.BufferAttribute(new Uint32Array(idx), 1));
          bg.applyMatrix4(new THREE.Matrix4().fromArray(pg.flatTransformation));

          const c = pg.color;
          const mat = new THREE.MeshLambertMaterial({
            color: new THREE.Color(c.x, c.y, c.z),
            transparent: c.w < 1,
            opacity: c.w,
            side: THREE.DoubleSide,
          });
          const tm = new THREE.Mesh(bg, mat);
          tm.userData.expressID = mesh.expressID;
          modelGroup.add(tm);

          const edges = new THREE.LineSegments(new THREE.EdgesGeometry(bg, 25), edgeMat);
          tm.add(edges);

          bg.computeBoundingBox();
          if (bg.boundingBox) box.union(bg.boundingBox);
          meshes++;
          geom.delete();
        }
      });

      const classById = new Map<number, string>();
      const countMap = new Map<string, number>();
      for (const id of expressIds) {
        const line = ifcApi.GetLine(modelID, id);
        const cls = ifcApi.GetNameFromTypeCode(line.type);
        classById.set(id, cls);
        countMap.set(cls, (countMap.get(cls) ?? 0) + 1);
      }
      modelGroup.traverse((o) => {
        if (o.userData && o.userData.expressID !== undefined) {
          o.userData.ifcClass = classById.get(o.userData.expressID) ?? '?';
        }
      });

      if (!box.isEmpty()) fitCamera(e, box);
      detailsRef.current = buildDetails(ifcApi, modelID, expressIds, classById);
      ifcApi.CloseModel(modelID);

      setCounts(
        [...countMap.entries()]
          .sort((a, b) => b[1] - a[1])
          .map(([cls, count]) => ({ name: cls, count }))
      );
      setLoadedName(name);
      setStatus(
        `${name}: ${meshes} malhas, ${countMap.size} classes. Clique em um elemento para ver os dados.`
      );
      onLoadedRef.current?.({
        name,
        meshes,
        counts: [...countMap.entries()]
          .sort((a, b) => b[1] - a[1])
          .map(([cls, count]) => ({ name: cls, count })),
        source,
      });
    } catch (err) {
      setStatus(`Erro ao ler o IFC: ${err instanceof Error ? err.message : String(err)}`);
      console.error(err);
    } finally {
      setBusy(false);
    }
  }, []);

  // Cria a cena 3D uma vez e libera tudo ao desmontar.
  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    let cancelled = false;

    (async () => {
      const THREE = await import('three');
      const { OrbitControls } = await import('three/examples/jsm/controls/OrbitControls.js');
      // O módulo do web-ifc vem do CDN (mesma versão 0.0.66): o bundle do Next não resolve o caminho do WASM.
      const webIfc = (await import(
        /* webpackIgnore: true */ WEB_IFC_CDN
      )) as typeof import('web-ifc');
      const IfcAPI = webIfc.IfcAPI;
      if (cancelled) return;

      const renderer = new THREE.WebGLRenderer({ antialias: true });
      renderer.setPixelRatio(window.devicePixelRatio);
      renderer.domElement.style.display = 'block';
      host.appendChild(renderer.domElement);

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x1e2227);
      const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100000);
      camera.position.set(30, 30, 30);
      const controls = new OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;

      scene.add(new THREE.HemisphereLight(0xffffff, 0x445566, 1.0));
      const sun = new THREE.DirectionalLight(0xffffff, 0.8);
      sun.position.set(50, 80, 60);
      scene.add(sun);
      const grid = new THREE.GridHelper(200, 40, 0x555555, 0x333333);
      scene.add(grid);
      const modelGroup = new THREE.Group();
      scene.add(modelGroup);

      const ifcApi = new IfcAPI();
      ifcApi.SetWasmPath(WEB_IFC_BASE);
      const ready = ifcApi.Init();

      const resize = () => {
        const w = host.clientWidth || 1;
        const h = host.clientHeight || 1;
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h);
      };
      const resizeObserver = new ResizeObserver(resize);
      resizeObserver.observe(host);
      resize();

      const animate = (): number => {
        const id = requestAnimationFrame(animate);
        controls.update();
        renderer.render(scene, camera);
        return id;
      };
      const animationId = animate();

      engineRef.current = {
        THREE,
        renderer,
        camera,
        controls,
        scene,
        modelGroup,
        grid,
        ifcApi,
        ready,
        resizeObserver,
        animationId,
        highlightBox: null,
      };

      const onClick = (ev: MouseEvent) => {
        const rect = renderer.domElement.getBoundingClientRect();
        const pointer = new THREE.Vector2(
          ((ev.clientX - rect.left) / rect.width) * 2 - 1,
          -((ev.clientY - rect.top) / rect.height) * 2 + 1
        );
        const raycaster = new THREE.Raycaster();
        raycaster.setFromCamera(pointer, camera);
        const hits = raycaster.intersectObjects(modelGroup.children, false);
        if (hits.length === 0) {
          highlightElement(engineRef.current, null);
          setSelected(null);
          onSelectRef.current?.(null);
          return;
        }
        const obj = hits[0].object;
        const id = (obj.userData.expressID as number) ?? -1;
        const detail: ElementDetail = detailsRef.current.get(id) ?? {
          expressId: id,
          ifcClass: (obj.userData.ifcClass as string) ?? '?',
          globalId: null,
          name: null,
          objectType: null,
          tag: null,
          description: null,
          psets: [],
        };
        highlightElement(engineRef.current, id);
        setSelected(detail);
        onSelectRef.current?.(detail);
      };
      renderer.domElement.addEventListener('click', onClick);
    })();

    return () => {
      cancelled = true;
      const e = engineRef.current;
      if (e) {
        cancelAnimationFrame(e.animationId);
        e.resizeObserver.disconnect();
        e.controls.dispose();
        clearModel(e);
        e.renderer.dispose();
        e.renderer.domElement.remove();
      }
      engineRef.current = null;
    };
  }, []);

  // Modelo enviado pelo conversor (ou troca dele): carrega na cena.
  useEffect(() => {
    if (!initialModel) return;
    const { fileName, content } = initialModel;
    // Sincroniza com o motor 3D (sistema externo): a carga roda fora do corpo síncrono do efeito.
    void Promise.resolve().then(() =>
      loadBytes(fileName, new TextEncoder().encode(content), 'converter')
    );
  }, [initialModel, loadBytes]);

  // Controles de exibição aplicados ao modelo atual.
  useEffect(() => {
    const e = engineRef.current;
    if (!e) return;
    e.modelGroup.traverse((o) => {
      const mesh = o as THREE_NS.Mesh;
      if (mesh.isMesh && mesh.material && 'wireframe' in mesh.material) {
        (mesh.material as THREE_NS.MeshLambertMaterial).wireframe = showWire;
      }
      if ((o as THREE_NS.LineSegments).isLineSegments) o.visible = showEdges;
    });
  }, [showWire, showEdges, counts]);

  const onPickFile = async (file: File) => {
    const data = new Uint8Array(await file.arrayBuffer());
    await loadBytes(file.name, data, 'file');
  };

  return (
    <div className="flex flex-col h-full min-h-[520px]">
      <div className="flex flex-wrap items-center gap-4 border-b border-slate-200 px-4 py-3">
        <button
          type="button"
          disabled={busy}
          onClick={() => fileInputRef.current?.click()}
          className="inline-flex items-center gap-2 px-4 py-2 text-xs font-medium text-white bg-blue-700 rounded-md hover:bg-blue-800 transition-colors whitespace-nowrap cursor-pointer disabled:opacity-60"
        >
          <FileUp className="w-3.5 h-3.5" />
          Escolher arquivo IFC
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".ifc,.IFC"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void onPickFile(f);
            e.target.value = '';
          }}
        />
        <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
          <input type="checkbox" checked={showWire} onChange={(e) => setShowWire(e.target.checked)} />
          Arame
        </label>
        <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
          <input type="checkbox" checked={showEdges} onChange={(e) => setShowEdges(e.target.checked)} />
          Arestas
        </label>
        <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
          <input type="checkbox" checked={showPanel} onChange={(e) => setShowPanel(e.target.checked)} />
          Painel de classes
        </label>
        <span className="text-xs text-slate-600 min-w-0 truncate">{status}</span>
      </div>

      <div className="relative flex-1 bg-[#1e2227] overflow-hidden">
        <div ref={hostRef} className="absolute inset-0" />

        {showPanel && counts.length > 0 && (
          <div className="absolute top-3 right-3 w-60 rounded-md bg-slate-900/80 text-slate-100 p-4 text-xs shadow-lg">
            <div className="font-display text-sm font-semibold mb-2">Elementos por classe</div>
            <table className="w-full">
              <tbody>
                {counts.map((c) => (
                  <tr key={c.name} className="border-t border-slate-700">
                    <td className="py-1">{c.name}</td>
                    <td className="py-1 text-right tabular-nums">{c.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {selected && (
          <div className="absolute bottom-3 left-3 rounded-md bg-slate-900/80 text-slate-100 px-3 py-2 text-xs shadow-lg">
            <span className="font-medium">{selected.ifcClass}</span>
            {selected.name ? ` · ${selected.name}` : ''} · expressID {selected.expressId}
          </div>
        )}

        {!loadedName && !busy && (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-slate-400 gap-2">
            <Box className="w-8 h-8" />
            <span className="text-sm">Nenhum modelo na tela</span>
          </div>
        )}
      </div>
    </div>
  );
}

// ---- Propriedades BIM ----------------------------------------------------------------------
// Lê as linhas cruas (GetRawLineData): argumentos posicionais {type, value}; referências têm type 5.
// Índices IFC (IFC2X3 e IFC4): IfcRoot GlobalId=0, Name=2, Description=3; IfcObject ObjectType=4;
// IfcElement Tag=7 (IFC4 e IFC2X3). IfcRelDefinesByProperties: RelatedObjects=4, RelatingPropertyDefinition=5.
// IfcPropertySet: Name=2, HasProperties=4. IfcPropertySingleValue: Name=0, NominalValue=2.
const IFC_REF = 5;

function argValue(arg: unknown): unknown {
  if (arg && typeof arg === 'object' && 'value' in (arg as object)) return (arg as { value: unknown }).value;
  return arg;
}

function argText(arg: unknown): string | null {
  const v = argValue(arg);
  if (v === null || v === undefined) return null;
  if (typeof v === 'string') return v.trim() === '' ? null : v;
  if (typeof v === 'number' || typeof v === 'boolean') return String(v);
  return null;
}

function refId(arg: unknown): number | null {
  if (arg && typeof arg === 'object' && (arg as { type?: number }).type === IFC_REF) {
    return (arg as { value: number }).value;
  }
  return null;
}

function refList(arg: unknown): number[] {
  if (!Array.isArray(arg)) return [];
  return arg.map(refId).filter((x): x is number => x !== null);
}

function buildDetails(
  ifcApi: IfcApiType,
  modelID: number,
  expressIds: Set<number>,
  classById: Map<number, string>
): Map<number, ElementDetail> {
  const out = new Map<number, ElementDetail>();
  for (const id of expressIds) {
    const line = ifcApi.GetRawLineData(modelID, id);
    const args: unknown[] = line?.arguments ?? [];
    out.set(id, {
      expressId: id,
      ifcClass: classById.get(id) ?? '?',
      globalId: argText(args[0]),
      name: argText(args[2]),
      description: argText(args[3]),
      objectType: argText(args[4]),
      tag: argText(args[7]),
      psets: [],
    });
  }

  // GetLineIDsWithType não retorna relações neste build; varremos as linhas e filtramos pelo tipo.
  // Comparação por nome: GetTypeCodeFromName não bate com o código das linhas neste build.
  const allIds = ifcApi.GetAllLines(modelID);
  for (let r = 0; r < allIds.size(); r++) {
    const rel = ifcApi.GetRawLineData(modelID, allIds.get(r));
    if (!rel || ifcApi.GetNameFromTypeCode(rel.type) !== 'IfcRelDefinesByProperties') continue;
    const relArgs: unknown[] = rel.arguments ?? [];
    const targets = refList(relArgs[4]).filter((t) => out.has(t));
    const defId = refId(relArgs[5]);
    if (targets.length === 0 || defId === null) continue;
    const pset = ifcApi.GetRawLineData(modelID, defId);
    if (!pset || ifcApi.GetNameFromTypeCode(pset.type) !== 'IfcPropertySet') continue;
    const psetArgs: unknown[] = pset.arguments ?? [];
    const props: PropertyValue[] = [];
    for (const propId of refList(psetArgs[4])) {
      const p = ifcApi.GetRawLineData(modelID, propId);
      if (!p || ifcApi.GetNameFromTypeCode(p.type) !== 'IfcPropertySingleValue') continue;
      const pa: unknown[] = p.arguments ?? [];
      props.push({ name: argText(pa[0]) ?? '?', value: argText(pa[2]) ?? '—' });
    }
    const info: PropertySetInfo = { name: argText(psetArgs[2]) ?? 'Pset', props };
    for (const t of targets) out.get(t)?.psets.push(info);
  }
  return out;
}

/**
 * Realça o elemento: emissão amarela nas malhas dele e caixa envolvente. Outros elementos voltam ao normal.
 * id = null limpa o realce.
 */
function highlightElement(e: Engine | null, id: number | null) {
  if (!e) return;
  const { THREE, modelGroup } = e;
  if (e.highlightBox) {
    e.scene.remove(e.highlightBox);
    (e.highlightBox as THREE_NS.Box3Helper).geometry?.dispose();
    e.highlightBox = null;
  }
  const box = new THREE.Box3();
  let found = false;
  modelGroup.children.forEach((child) => {
    const mesh = child as THREE_NS.Mesh;
    const mat = mesh.material as THREE_NS.MeshLambertMaterial | undefined;
    const isTarget = id !== null && mesh.userData.expressID === id;
    if (mat && mat.emissive) {
      mat.emissive.setHex(isTarget ? 0xffb000 : 0x000000);
      mat.emissiveIntensity = isTarget ? 0.6 : 0;
    }
    if (isTarget) {
      box.expandByObject(mesh);
      found = true;
    }
  });
  if (found && !box.isEmpty()) {
    const helper = new THREE.Box3Helper(box, new THREE.Color(0xffb000));
    e.scene.add(helper);
    e.highlightBox = helper;
  }
}

function clearModel(e: Engine) {
  if (e.highlightBox) {
    e.scene.remove(e.highlightBox);
    e.highlightBox = null;
  }
  while (e.modelGroup.children.length) {
    const c = e.modelGroup.children.pop();
    c?.traverse((o) => {
      const mesh = o as THREE_NS.Mesh;
      mesh.geometry?.dispose();
      const mat = mesh.material as THREE_NS.Material | THREE_NS.Material[] | undefined;
      if (Array.isArray(mat)) mat.forEach((m) => m.dispose());
      else mat?.dispose();
    });
  }
}

function fitCamera(e: Engine, box: THREE_NS.Box3) {
  const { THREE, camera, controls, grid } = e;
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const maxDim = Math.max(size.x, size.y, size.z) || 1;
  controls.target.copy(center);
  camera.position.copy(center).add(new THREE.Vector3(maxDim, maxDim * 0.8, maxDim));
  camera.near = maxDim / 1000;
  camera.far = maxDim * 100;
  camera.updateProjectionMatrix();
  grid.scale.setScalar(Math.max(1, maxDim / 100));
  grid.position.y = box.min.y;
}

// O motor 3D é criado de forma assíncrona (imports dinâmicos); espera até ele existir.
async function waitForEngine(ref: { current: Engine | null }): Promise<Engine> {
  for (let i = 0; i < 400; i++) {
    if (ref.current) return ref.current;
    await new Promise((r) => setTimeout(r, 25));
  }
  throw new Error('O visualizador 3D não foi inicializado.');
}
