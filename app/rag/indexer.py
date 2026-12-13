
import re
import time
import logging
import threading
from pathlib import Path
from typing import Dict, List
from app.rag.tfidf import PATRON_PALABRAS, VectorizadorTfidf, mejores, similitud_coseno
logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRAGMENTS_DIR = PROJECT_ROOT / "fragmentos"
class DocumentIndexer:
    """Indexador TF-IDF de fragmentos documentales TXT."""
    def __init__(self):
        self.chunks: List[Dict] = []
        self.vectorizer = VectorizadorTfidf(ngramas=(1, 2), patron=PATRON_PALABRAS)
        self.matrix = None
        self._lock = threading.RLock()
        print("[INDEXER] Indexador TF-IDF creado.", flush=True)
    def cargar_fragmentos(self) -> List[Dict]:
        inicio = time.perf_counter()
        fragmentos = []
        archivos = sorted(FRAGMENTS_DIR.glob("*.txt"))
        if not archivos:
            raise FileNotFoundError(f"No se encontraron archivos TXT en {FRAGMENTS_DIR}")
        patron = re.compile(r"<<< INICIO DEL FRAGMENTO >>>(.*?)<<< FIN DEL FRAGMENTO >>>", re.DOTALL)
        for archivo in archivos:
            contenido = archivo.read_text(encoding="utf-8")
            bloques = patron.findall(contenido)
            for bloque in bloques:
                metadatos = {}
                texto = []
                contenido_iniciado = False
                for linea in bloque.strip().splitlines():
                    coincidencia = re.match(r"^([A-ZÁÉÍÓÚÜÑ_]+):\s*(.*)$", linea.strip())
                    if coincidencia and not contenido_iniciado:
                        metadatos[coincidencia.group(1)] = coincidencia.group(2).strip()
                    elif linea.strip():
                        contenido_iniciado = True
                        texto.append(linea.strip())
                cuerpo = " ".join(texto).strip()
                if not cuerpo:
                    continue
                item = {
                    "id": metadatos.get("ID", ""),
                    "source": metadatos.get("DOCUMENTO", archivo.name),
                    "section": metadatos.get("SECCION", ""),
                    "title": metadatos.get("TITULO", ""),
                    "type": metadatos.get("TIPO", ""),
                    "text": cuerpo
                }
                item["_search_text"] = " ".join([item["id"], item["source"], item["section"], item["title"], item["type"], cuerpo])
                fragmentos.append(item)
            print(f"[INDEXER] {archivo.name}: {len(bloques)} bloques encontrados.", flush=True)
        if not fragmentos:
            raise ValueError("No se encontraron fragmentos válidos.")
        print(f"[INDEXER] Total: {len(fragmentos)} fragmentos en {time.perf_counter()-inicio:.3f}s", flush=True)
        return fragmentos
    def load_index(self) -> bool:
        inicio = time.perf_counter()
        with self._lock:
            try:
                self.chunks = self.cargar_fragmentos()
                textos = [c["_search_text"] for c in self.chunks]
                self.matrix = self.vectorizer.ajustar_transformar(textos)
                print(f"[INDEXER] Índice creado en memoria: {len(self.chunks)} fragmentos. Tiempo: {time.perf_counter()-inicio:.3f}s", flush=True)
                return True
            except Exception:
                logger.exception("[INDEXER] Error cargando fragmentos.")
                self.chunks = []
                self.matrix = None
                return False
    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        inicio = time.perf_counter()
        with self._lock:
            if self.matrix is None or not self.chunks:
                if not self.load_index():
                    return []
            query = str(query or "").strip()
            if not query or top_k <= 0:
                return []
            vector = self.vectorizer.transformar([query])[0]
            scores = [similitud_coseno(vector, documento) for documento in self.matrix]
            indices = mejores(scores, top_k)
            resultados = []
            for i in indices:
                chunk = self.chunks[int(i)]
                resultados.append({
                    "id": chunk["id"],
                    "source": chunk["source"],
                    "section": chunk["section"],
                    "title": chunk["title"],
                    "type": chunk["type"],
                    "text": chunk["text"],
                    "score": float(scores[i]),
                    "indice": int(i)
                })
            print(f"[INDEXER] Búsqueda completada: {len(resultados)} resultados en {time.perf_counter()-inicio:.3f}s", flush=True)
            return resultados
document_indexer = None
_indexer_lock = threading.Lock()
def obtener_document_indexer():
    global document_indexer
    if document_indexer is None:
        with _indexer_lock:
            if document_indexer is None:
                document_indexer = DocumentIndexer()
    return document_indexer
