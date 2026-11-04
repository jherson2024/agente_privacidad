import re
import logging
from threading import Lock
from typing import List
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
# Fragmentos permitidos: 50–51, 25–26, 51–52, 43–45
logger = logging.getLogger(__name__)
class EmbeddingService:
    """Genera embeddings semánticos y busca textos similares."""
    MODEL_NAME = "intfloat/multilingual-e5-small"
    def __init__(self):
        logger.info("Cargando modelo de embeddings: %s", self.MODEL_NAME)
        self.model = SentenceTransformer(self.MODEL_NAME, local_files_only=True)
        self._matrix = None
        self._texts = []
        logger.info("Modelo de embeddings cargado.")
    @staticmethod
    def limpiar_texto(texto: str) -> str:
        if not isinstance(texto, str): return ""
        texto = texto.replace("\x00", " ")
        texto = re.sub(r"\s+", " ", texto)
        return texto.strip()
    def fit_transform(self, textos: List[str]):
        indices_permitidos = [50, 51, 25, 26, 43, 44, 45]
        textos_filtrados = [textos[i - 1] for i in indices_permitidos if 1 <= i <= len(textos)]
        textos_limpios = [self.limpiar_texto(t) for t in textos_filtrados]
        if not textos_limpios or not any(textos_limpios): raise ValueError("No hay textos con contenido para indexar.")
        self._matrix = self.model.encode(["passage: " + t for t in textos_limpios], normalize_embeddings=True, show_progress_bar=False)
        self._texts = textos_limpios
        return self._matrix
    def transform(self, textos: List[str]):
        return self.model.encode(["query: " + self.limpiar_texto(t) for t in textos], normalize_embeddings=True, show_progress_bar=False)
    def similarity_search(self, consulta: str, top_k: int = 5) -> List[dict]:
        if self._matrix is None or not self._texts: return []
        consulta = self.limpiar_texto(consulta)
        if not consulta or top_k <= 0: return []
        vector_consulta = self.transform([consulta])
        puntuaciones = cosine_similarity(vector_consulta, self._matrix).flatten()
        indices = np.argsort(puntuaciones)[::-1][:top_k]
        return [{"indice": int(i), "texto": self._texts[i], "score": float(puntuaciones[i])} for i in indices]
_embedding_service = None
_embedding_lock = Lock()
def obtener_embedding_service():
    global _embedding_service
    if _embedding_service is None:
        with _embedding_lock:
            if _embedding_service is None: _embedding_service = EmbeddingService()
    return _embedding_service