
import time
from typing import Dict, List
from app.rag import indexer as indexer_module

class DocumentRetriever:
    """Recupera fragmentos relevantes del índice de conocimiento."""
    def __init__(self, indexer=None):
        self._indexer = indexer
        print("[RETRIEVER] Instancia creada.", flush=True)
    @property
    def indexer(self):
        if self._indexer is None:
            from app.rag.indexer import obtener_document_indexer
            self._indexer = obtener_document_indexer()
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
            fuente = resultado.get("source", "Fuente no especificada")
            pagina = resultado.get("page")
            texto = resultado.get("text", "")
            referencia = f"Fuente: {fuente}" + (f" | Página: {pagina}" if pagina is not None else "")
            bloques.append(f"[Fragmento {numero}]\n{referencia}\nContenido: {texto}")
        contexto = "\n\n".join(bloques)
        print(f"[RETRIEVER] Contexto preparado en {time.perf_counter()-inicio:.3f}s", flush=True)
        return contexto

document_retriever = DocumentRetriever()
