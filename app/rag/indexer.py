import re
import json
import time
import logging
import threading
import numpy as np
from pathlib import Path
from typing import Dict, List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "knowledge" / "processed"
CHUNKS_FILE = PROCESSED_DIR / "chunks.json"
INDEX_FILE = PROCESSED_DIR / "tfidf_index.json"

class DocumentIndexer:
    """Busca fragmentos con TF-IDF sin modelos neuronales."""
    def __init__(self):
        self.chunks: List[Dict] = []
        self.vectorizer = TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w+\b")
        self.matrix = None
        self._lock = threading.RLock()
        print("[INDEXER] Indexador TF-IDF creado; índice aún no cargado.", flush=True)

    def build_index(self, chunks: List[Dict]) -> Dict:
        inicio = time.perf_counter()
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        self.chunks = []
        for chunk in chunks:
            if not isinstance(chunk, dict):
                continue
            texto = re.sub(r"\s+", " ", str(chunk.get("text") or chunk.get("texto") or "")).strip()
            if texto:
                item = dict(chunk)
                item["text"] = texto
                item["source"] = str(item.get("source") or item.get("fuente") or "Fuente no especificada")
                self.chunks.append(item)
        if not self.chunks:
            raise ValueError("No hay fragmentos válidos para indexar.")
        self.matrix = self.vectorizer.fit_transform([c["text"] for c in self.chunks])
        INDEX_FILE.write_text(json.dumps({"version": 1, "method": "tfidf", "chunks": self.chunks}, ensure_ascii=False), encoding="utf-8")
        print(f"[INDEXER] Índice TF-IDF creado: {len(self.chunks)} fragmentos en {time.perf_counter()-inicio:.3f}s", flush=True)
        return {"total_fragmentos": len(self.chunks), "archivo_indice": str(INDEX_FILE)}

    def load_index(self) -> bool:
        inicio = time.perf_counter()
        print(f"[INDEXER] Cargando índice TF-IDF: {INDEX_FILE}", flush=True)
        if not INDEX_FILE.exists():
            print("[INDEXER] No existe tfidf_index.json.", flush=True)
            return False
        try:
            data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
            if data.get("method") != "tfidf":
                print("[INDEXER] Método incompatible.", flush=True)
                return False
            self.chunks = [c for c in data.get("chunks", []) if isinstance(c, dict) and c.get("text")]
            if not self.chunks:
                print("[INDEXER] No hay fragmentos válidos.", flush=True)
                return False
            self.matrix = self.vectorizer.fit_transform([c["text"] for c in self.chunks])
            print(f"[INDEXER] Índice TF-IDF listo: {len(self.chunks)} fragmentos en {time.perf_counter()-inicio:.3f}s", flush=True)
            return True
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f"[INDEXER] Error cargando índice: {error}", flush=True)
            return False

    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        inicio = time.perf_counter()
        print(f"[INDEXER] search() TF-IDF iniciado. top_k={top_k}; consulta={len(query)} caracteres", flush=True)
        with self._lock:
            if self.matrix is None or not self.chunks:
                if not self.load_index():
                    return []
            query = re.sub(r"\s+", " ", str(query)).strip()
            if not query or top_k <= 0:
                return []
            vector = self.vectorizer.transform([query])
            scores = cosine_similarity(vector, self.matrix).flatten()
            indices = np.argsort(scores)[::-1][:top_k]
            output = []
            for i in indices:
                chunk = self.chunks[int(i)]
                if chunk.get("page") not in {25, 26, 43, 44, 45, 50, 51}:
                    continue
                texto = chunk.get("text", "")
                texto = texto[:800]
                output.append({
                    "text": texto,
                    "source": chunk.get("source", "Fuente no especificada"),
                    "page": chunk.get("page"),
                    "score": float(scores[i]),
                    "indice": int(i)
                })
            print(f"[INDEXER] Búsqueda completada en {time.perf_counter()-inicio:.3f}s; resultados: {len(output)}", flush=True)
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
