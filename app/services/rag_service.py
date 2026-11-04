
from typing import Dict, List
from app.rag.retriever import DocumentRetriever

class RAGService:
    """Servicio de recuperación de conocimiento para incidentes de privacidad."""
    def __init__(self, retriever=None):
        self._retriever = retriever
    @property
    def retriever(self):
        if self._retriever is None:
            self._retriever = DocumentRetriever()
        return self._retriever
    def buscar_conocimiento(self, descripcion: str, top_k: int = 5) -> List[Dict]:
        """Busca documentos relacionados con el incidente."""
        if not isinstance(descripcion, str) or not descripcion.strip():
            return []
        consulta = (
            "incidente de privacidad brecha de datos personales "
            "protección de datos controles medidas procedimiento "
            + descripcion.strip()
        )
        return self.retriever.retrieve(query=consulta, top_k=top_k, min_score=0.0)
    def construir_contexto(self, descripcion: str, top_k: int = 5) -> str:
        """Prepara los fragmentos recuperados para el análisis."""
        resultados = self.buscar_conocimiento(descripcion, top_k)
        if not resultados:
            return (
                "No se encontraron fuentes documentales relevantes. "
                "No inventes normas, controles, referencias ni citas."
            )
        bloques = []
        for numero, resultado in enumerate(resultados, start=1):
            fuente = resultado.get("source", "Fuente no especificada")
            pagina = resultado.get("page")
            contenido = resultado.get("text", "")
            puntuacion = resultado.get("score", 0.0)
            referencia = f"Fuente: {fuente}"
            if pagina is not None:
                referencia += f" | Página: {pagina}"
            bloques.append(
                f"[Fuente recuperada {numero}]\n"
                f"{referencia}\n"
                f"Relevancia textual: {puntuacion:.3f}\n"
                f"Contenido:\n{contenido}"
            )
        return "\n\n".join(bloques)
    def consultar(self, descripcion: str, top_k: int = 5) -> Dict:
        """Devuelve los resultados y el contexto documental."""
        fuentes = self.buscar_conocimiento(descripcion, top_k)
        contexto = self.construir_contexto(descripcion, top_k)
        return {
            "consulta": descripcion,
            "total_fuentes": len(fuentes),
            "fuentes": fuentes,
            "contexto": contexto
        }

rag_service = RAGService()
