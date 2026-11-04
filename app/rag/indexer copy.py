
import json
import time
import logging
import threading
import numpy as np
from pathlib import Path
from typing import Dict, List
from app.services.embedding_service import obtener_embedding_service

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "knowledge" / "processed"
CHUNKS_FILE = PROCESSED_DIR / "chunks.json"
INDEX_FILE = PROCESSED_DIR / "embedding_index.json"

class DocumentIndexer:
    """Indexa fragmentos y conserva sus fuentes."""
    def __init__(self):
        self.embedding_service = obtener_embedding_service()
        self.chunks: List[Dict] = []
        self._lock = threading.RLock()
        print("[INDEXER] Instancia creada; índice aún no cargado.", flush=True)
    def build_index(self, chunks: List[Dict]) -> Dict:
        inicio = time.perf_counter()
        print(f"[INDEXER] build_index() iniciado. Fragmentos recibidos: {len(chunks)}", flush=True)
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        self.chunks = []
        for chunk in chunks:
            if not isinstance(chunk, dict):
                continue
            texto = self.embedding_service.limpiar_texto(chunk.get("text") or chunk.get("texto") or "")
            if not texto:
                continue
            item = dict(chunk)
            item["text"] = texto
            item["source"] = str(item.get("source") or item.get("fuente") or "Fuente no especificada")
            self.chunks.append(item)
        if not self.chunks:
            raise ValueError("No hay fragmentos válidos para indexar.")
        print(f"[INDEXER] Fragmentos válidos: {len(self.chunks)}. Generando embeddings...", flush=True)
        t = time.perf_counter()
        matriz = self.embedding_service.fit_transform([c["text"] for c in self.chunks])
        print(f"[INDEXER] Embeddings generados en {time.perf_counter()-t:.3f}s", flush=True)
        CHUNKS_FILE.write_text(json.dumps(self.chunks, ensure_ascii=False, indent=2), encoding="utf-8")
        index_data = {"version": 1, "method": "sentence-transformers", "model": self.embedding_service.MODEL_NAME, "chunks": self.chunks, "embeddings": matriz.tolist()}
        INDEX_FILE.write_text(json.dumps(index_data, ensure_ascii=False), encoding="utf-8")
        print(f"[INDEXER] Índice guardado en {INDEX_FILE}. Total: {time.perf_counter()-inicio:.3f}s", flush=True)
        return {"total_fragmentos": len(self.chunks), "archivo_fragmentos": str(CHUNKS_FILE), "archivo_indice": str(INDEX_FILE)}
    def load_index(self) -> bool:
        inicio = time.perf_counter()
        print(f"[INDEXER] load_index() iniciado. Archivo: {INDEX_FILE}", flush=True)
        if not INDEX_FILE.exists():
            print("[INDEXER] No existe embedding_index.json.", flush=True)
            return False
        try:
            t = time.perf_counter()
            data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
            print(f"[INDEXER] JSON leído en {time.perf_counter()-t:.3f}s", flush=True)
            if data.get("method") != "sentence-transformers" or data.get("model") != self.embedding_service.MODEL_NAME:
                print("[INDEXER] Método o modelo incompatible.", flush=True)
                return False
            chunks = data.get("chunks", [])
            embeddings = np.asarray(data.get("embeddings", []), dtype=np.float32)
            if not chunks or embeddings.ndim != 2 or len(chunks) != len(embeddings):
                print("[INDEXER] Índice vacío o estructura inválida.", flush=True)
                return False
            self.chunks = chunks
            self.embedding_service._texts = [c["text"] for c in chunks]
            self.embedding_service._matrix = embeddings
            print(f"[INDEXER] Índice cargado: {len(chunks)} fragmentos, matriz {embeddings.shape}. Tiempo: {time.perf_counter()-inicio:.3f}s", flush=True)
            return True
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as error:
            print(f"[INDEXER] Error cargando índice: {error}", flush=True)
            return False
    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        inicio = time.perf_counter()
        print(f"[INDEXER] search() iniciado. top_k={top_k}; consulta={len(query)} caracteres", flush=True)
        with self._lock:
            if not self.chunks:
                print("[INDEXER] Fragmentos no cargados; intentando cargar índice...", flush=True)
                if not self.load_index():
                    print("[INDEXER] Búsqueda cancelada: índice no disponible.", flush=True)
                    return []
            t = time.perf_counter()
            results = self.embedding_service.similarity_search(query, top_k)
            print(f"[INDEXER] similarity_search(): {time.perf_counter()-t:.3f}s; resultados: {len(results)}", flush=True)
            output = []
            for result in results:
                indice = result["indice"]
                if indice >= len(self.chunks):
                    continue
                chunk = self.chunks[indice]
                output.append({"text": chunk.get("text", ""), "source": chunk.get("source", "Fuente no especificada"), "page": chunk.get("page"), "score": result["score"]})
            print(f"[INDEXER] search() total: {time.perf_counter()-inicio:.3f}s", flush=True)
            return output

document_indexer = None
_indexer_lock = threading.Lock()
def obtener_document_indexer():
    global document_indexer
    if document_indexer is None:
        with _indexer_lock:
            if document_indexer is None:
                document_indexer = DocumentIndexer()
    return document_indexer
