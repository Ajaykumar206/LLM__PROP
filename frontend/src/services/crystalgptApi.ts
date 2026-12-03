import {
  ConversationSummary,
  ChatMessage,
  MaterialDetail,
  CrystalStructure3D,
  XRDResult,
  ComparisonResult,
} from '../types/crystalgpt';

const BASE_URL = (import.meta as any).env?.VITE_API_URL || '';

function apiUrl(path: string): string {
  return `${BASE_URL}${path}`;
}

export async function checkHealth(): Promise<any> {
  const res = await fetch(apiUrl('/api/health'));
  if (!res.ok) throw new Error('Backend health check failed');
  return res.json();
}

export async function listConversations(): Promise<ConversationSummary[]> {
  const res = await fetch(apiUrl('/api/chat/conversations'));
  if (!res.ok) throw new Error('Failed to load conversations');
  return res.json();
}

export async function createConversation(title = 'New Material Session'): Promise<ConversationSummary> {
  const res = await fetch(apiUrl('/api/chat/conversations'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error('Failed to create conversation');
  return res.json();
}

export async function getConversation(id: string): Promise<ConversationSummary & { messages: ChatMessage[] }> {
  const res = await fetch(apiUrl(`/api/chat/conversations/${encodeURIComponent(id)}`));
  if (!res.ok) throw new Error('Failed to load conversation');
  return res.json();
}

export async function deleteConversation(id: string): Promise<void> {
  await fetch(apiUrl(`/api/chat/conversations/${encodeURIComponent(id)}`), { method: 'DELETE' });
}

export interface StreamHandlers {
  onConversation?: (convId: string, title: string) => void;
  onScientificPayload?: (payload: any, followUps: string[]) => void;
  onChunk?: (text: string) => void;
  onDone?: (meta: { model_used?: string; tokens_used?: number | null; follow_ups?: string[] }) => void;
  onError?: (err: string) => void;
}

export async function streamChatMessage(
  params: {
    message: string;
    conversationId?: string | null;
    preferPro?: boolean;
    images?: File[];
    dataFile?: File | null;
    signal?: AbortSignal;
  },
  handlers: StreamHandlers
): Promise<void> {
  const form = new FormData();
  form.append('message', params.message);
  if (params.conversationId) form.append('conversation_id', params.conversationId);
  form.append('prefer_pro', String(Boolean(params.preferPro)));
  if (params.images) {
    params.images.forEach((f) => form.append('images', f));
  }
  if (params.dataFile) {
    form.append('data_file', params.dataFile);
  }

  const res = await fetch(apiUrl('/api/chat/stream'), {
    method: 'POST',
    body: form,
    signal: params.signal,
  });

  if (!res.ok || !res.body) {
    const errText = await res.text().catch(() => 'Stream request failed');
    throw new Error(errText);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (!line.startsWith('data:')) continue;
      const raw = line.slice(5).trim();
      if (!raw) continue;
      try {
        const evt = JSON.parse(raw);
        if (evt.type === 'conversation') {
          handlers.onConversation?.(evt.conversation_id, evt.title);
        } else if (evt.type === 'scientific_payload') {
          handlers.onScientificPayload?.(evt.payload, evt.follow_ups || []);
        } else if (evt.type === 'chunk') {
          handlers.onChunk?.(evt.text || '');
        } else if (evt.type === 'done') {
          handlers.onDone?.(evt);
        } else if (evt.type === 'error') {
          handlers.onError?.(evt.detail || 'Streaming error');
        }
      } catch {
        // Ignore partial chunk JSON
      }
    }
  }
}

export async function searchMaterials(q: string): Promise<any> {
  const res = await fetch(apiUrl(`/api/materials/search?q=${encodeURIComponent(q)}`));
  if (!res.ok) throw new Error('Search failed');
  return res.json();
}

export async function getMaterialDetail(materialId: string, supercell: [number, number, number] = [1, 1, 1]): Promise<MaterialDetail> {
  const [sx, sy, sz] = supercell;
  const res = await fetch(apiUrl(`/api/materials/${encodeURIComponent(materialId)}?sx=${sx}&sy=${sy}&sz=${sz}`));
  if (!res.ok) throw new Error('Failed to load material details');
  return res.json();
}

export async function getMaterialStructure(materialId: string, supercell: [number, number, number] = [1, 1, 1]): Promise<CrystalStructure3D> {
  const [sx, sy, sz] = supercell;
  const res = await fetch(apiUrl(`/api/materials/${encodeURIComponent(materialId)}/structure?sx=${sx}&sy=${sy}&sz=${sz}`));
  if (!res.ok) throw new Error('Failed to load crystal structure');
  return res.json();
}

export async function compareMaterials(queries: string[]): Promise<ComparisonResult> {
  const res = await fetch(apiUrl('/api/materials/compare'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ queries }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Comparison failed');
  }
  return res.json();
}

export async function analyzeXrdFile(file: File, wavelength = 1.5406, candidateFormulas = ''): Promise<XRDResult> {
  const form = new FormData();
  form.append('file', file);
  form.append('wavelength_angstrom', String(wavelength));
  if (candidateFormulas.trim()) form.append('candidate_formulas', candidateFormulas.trim());
  const res = await fetch(apiUrl('/api/xrd/analyze'), { method: 'POST', body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'XRD analysis failed');
  }
  return res.json();
}

export async function uploadCifStructure(file: File, supercell: [number, number, number] = [1, 1, 1]): Promise<CrystalStructure3D> {
  const form = new FormData();
  form.append('file', file);
  form.append('sx', String(supercell[0]));
  form.append('sy', String(supercell[1]));
  form.append('sz', String(supercell[2]));
  const res = await fetch(apiUrl('/api/crystal/upload-cif'), { method: 'POST', body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'CIF parsing failed');
  }
  return res.json();
}

export async function getMLMetrics(): Promise<any> {
  const res = await fetch(apiUrl('/api/predictions/metrics'));
  if (!res.ok) throw new Error('Failed to load ML diagnostics');
  return res.json();
}

export async function exportScientificReport(materialIdOrFormula: string, format: 'md' | 'pdf' | 'json', aiNarrative?: string): Promise<void> {
  const res = await fetch(apiUrl('/api/reports/export'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      material_id_or_formula: materialIdOrFormula,
      format,
      ai_narrative: aiNarrative || null,
    }),
  });
  if (!res.ok) throw new Error('Failed to export report');
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `CrystalGPT_${materialIdOrFormula.replace(/[^A-Za-z0-9_-]/g, '')}.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function getCifDownloadUrl(materialId: string): string {
  return apiUrl(`/api/materials/${encodeURIComponent(materialId)}/cif`);
}

export async function getShowcaseMaterials(q = '', category = 'all', limit = 18): Promise<{ count: number; items: any[] }> {
  const res = await fetch(
    apiUrl(`/api/materials/showcase?q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}&limit=${limit}`)
  );
  if (!res.ok) throw new Error('Failed to load showcase materials');
  return res.json();
}

export async function predictDirectProperties(formula: string, crystalSystem?: string): Promise<any> {
  const res = await fetch(apiUrl('/api/predictions'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ formula, crystal_system: crystalSystem || null }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Prediction failed');
  }
  return res.json();
}

export async function analyzeImagesUpload(files: File[], question = 'Identify the material, crystal structure motifs, and properties.'): Promise<any> {
  const form = new FormData();
  form.append('question', question);
  files.forEach((f) => form.append('images', f));
  const res = await fetch(apiUrl('/api/vision/analyze'), { method: 'POST', body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Image analysis failed');
  }
  return res.json();
}

export async function getGalleryImages(q = '', category = 'all'): Promise<{ count: number; items: any[] }> {
  const res = await fetch(
    apiUrl(`/api/vision/gallery?q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}`)
  );
  if (!res.ok) throw new Error('Failed to load image gallery');
  return res.json();
}

export async function deleteGalleryImage(assetId: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/vision/assets/${encodeURIComponent(assetId)}`), {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete stored image');
}

