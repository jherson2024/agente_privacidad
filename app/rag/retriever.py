
import time
from typing import Dict, List
from app.rag import indexer as indexer_module
class DocumentRetriever:
    """Recupera fragmentos relevantes del índice documental."""
    def __init__(self, indexer=None):
        self._indexer = indexer
        print("[RETRIEVER] Instancia creada.", flush=True)
    @property
    def indexer(self):
        if self._indexer is None:
            self._indexer = indexer_module.obtener_document_indexer()
        return self._indexer
    def retrieve(self, query: str, top_k: int = 5, min_score: float = 0.0) -> List[Dict]:
        inicio = time.perf_counter()
        print(f"[RETRIEVER] retrieve() iniciado. top_k={top_k}, min_score={min_score}", flush=True)
        if not isinstance(query, str) or not query.strip():
            print("[RETRIEVER] Consulta vacía.", flush=True)
            return []
        if not isinstance(top_k, int) or top_k <= 0:
            print("[RETRIEVER] top_k inválido.", flush=True)
            return []
        resultados = self.indexer.search(query, top_k=top_k)
        filtrados = [r for r in resultados if r.get("score", 0.0) >= min_score]
        print(f"[RETRIEVER] Resultados: {len(resultados)}; tras filtro: {len(filtrados)}; tiempo: {time.perf_counter()-inicio:.3f}s", flush=True)
        return filtrados
    def retrieve_context(self, query: str, top_k: int = 5, min_score: float = 0.0) -> str:
        inicio = time.perf_counter()
        resultados = self.retrieve(query, top_k, min_score)
        if not resultados:
            return "No se encontraron documentos relevantes en la base de conocimiento."
        bloques = []
        for numero, resultado in enumerate(resultados, start=1):
            referencia = f"ID: {resultado.get('id', '')}\nDocumento: {resultado.get('source', 'Fuente no especificada')}\nSección: {resultado.get('section', '')}\nTítulo: {resultado.get('title', '')}\nTipo: {resultado.get('type', '')}"
            bloques.append(f"[Fragmento {numero}]\n{referencia}\nContenido: {resultado.get('text', '')}")
        contexto = "\n\n".join(bloques)
        print(f"[RETRIEVER] Contexto preparado en {time.perf_counter()-inicio:.3f}s", flush=True)
        return contexto
    def retrieve_context(self, query: str, top_k: int = 5, min_score: float = 0.0) -> str:
        inicio = time.perf_counter()
        resultados = self.retrieve(query, top_k, min_score)
        if not resultados:
            return "No se encontraron documentos relevantes en la base de conocimiento."
        bloques = []
        for numero, resultado in enumerate(resultados, start=1):
            referencia = f"ID: {resultado.get('id', '')}\nDocumento: {resultado.get('source', 'Fuente no especificada')}\nSección: {resultado.get('section', '')}\nTítulo: {resultado.get('title', '')}\nTipo: {resultado.get('type', '')}"
            bloques.append(f"[Fragmento {numero}]\n{referencia}\nContenido: {resultado.get('text', '')}")
        contexto = "\n\n".join(bloques)
        print(f"[RETRIEVER] Contexto preparado en {time.perf_counter()-inicio:.3f}s", flush=True)
        return contexto
document_retriever = DocumentRetriever()
