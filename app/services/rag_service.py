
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
        """Busca fragmentos relacionados con el incidente."""
        if not isinstance(descripcion, str) or not descripcion.strip():
            return []
        consulta = "incidente de privacidad brecha de datos personales protección de datos controles medidas procedimiento " + descripcion.strip()
        return self.retriever.retrieve(query=consulta, top_k=top_k, min_score=0.0)
    def construir_contexto(self, descripcion: str, top_k: int = 5) -> str:
        """Prepara los fragmentos recuperados para el análisis."""
        resultados = self.buscar_conocimiento(descripcion, top_k)
        if not resultados:
            return "No se encontraron fuentes documentales relevantes. No inventes normas, controles, referencias ni citas."
        bloques = []
        for numero, resultado in enumerate(resultados, start=1):
            referencia = f"ID: {resultado.get('id', '')}\nDocumento: {resultado.get('source', 'Fuente no especificada')}\nSección: {resultado.get('section', '')}\nTítulo: {resultado.get('title', '')}\nTipo: {resultado.get('type', '')}"
            bloques.append(f"[Fragmento {numero}]\n{referencia}\nContenido: {resultado.get('text', '')}")
        return "\n\n".join(bloques)
    def consultar(self, descripcion: str, top_k: int = 5) -> Dict:
        """Devuelve los resultados y el contexto documental."""
        fuentes = self.buscar_conocimiento(descripcion, top_k)
        bloques = []
        for numero, fuente in enumerate(fuentes, start=1):
            referencia = f"ID: {fuente.get('id', '')}\nDocumento: {fuente.get('source', '')}\nSección: {fuente.get('section', '')}\nTítulo: {fuente.get('title', '')}\nTipo: {fuente.get('type', '')}"
            bloques.append(f"[Fragmento {numero}]\n{referencia}\nContenido: {fuente.get('text', '')}")
        return {"consulta": descripcion, "total_fuentes": len(fuentes), "fuentes": fuentes, "contexto": "\n\n".join(bloques)}
rag_service = RAGService()
