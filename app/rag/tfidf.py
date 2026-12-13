"""TF-IDF y similitud coseno en Python puro (sin numpy ni scikit-learn).

Reproduce lo que usaba el agente con TfidfVectorizer + cosine_similarity:
minúsculas, eliminación de acentos (strip_accents="unicode"), unigramas y bigramas,
TF sublineal (1 + ln tf), IDF suavizado (ln((1 + n) / (1 + df)) + 1) y normalización L2.
Basta para los volúmenes del agente (decenas de fragmentos e incidentes) y mantiene
la imagen Docker liviana.
"""
import math
import re
import unicodedata
from collections import Counter

# Patrones equivalentes a los de scikit-learn.
PATRON_PALABRAS = r"(?u)\b\w+\b"        # incluye palabras de una letra (indexer RAG)
PATRON_SKLEARN = r"(?u)\b\w\w+\b"       # patrón por defecto de TfidfVectorizer


def quitar_acentos(texto):
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


class VectorizadorTfidf:
    def __init__(self, ngramas=(1, 2), patron=PATRON_SKLEARN):
        self.ngramas = ngramas
        self._patron = re.compile(patron)
        self.idf = {}

    def _terminos(self, texto):
        tokens = self._patron.findall(quitar_acentos(str(texto).lower()))
        minimo, maximo = self.ngramas
        terminos = []
        for n in range(minimo, maximo + 1):
            if n == 1:
                terminos.extend(tokens)
            else:
                terminos.extend(" ".join(tokens[i:i + n]) for i in range(len(tokens) - n + 1))
        return terminos

    def _vector(self, texto):
        conteo = Counter(t for t in self._terminos(texto) if t in self.idf)
        vector = {t: (1.0 + math.log(c)) * self.idf[t] for t, c in conteo.items()}
        norma = math.sqrt(sum(v * v for v in vector.values()))
        return {t: v / norma for t, v in vector.items()} if norma else {}

    def ajustar_transformar(self, textos):
        textos = list(textos)
        frecuencia_documental = Counter()
        for texto in textos:
            frecuencia_documental.update(set(self._terminos(texto)))
        if not frecuencia_documental:
            raise ValueError("Vocabulario vacío: los textos no contienen términos.")
        n = len(textos)
        self.idf = {t: math.log((1 + n) / (1 + df)) + 1.0 for t, df in frecuencia_documental.items()}
        return [self._vector(t) for t in textos]

    def transformar(self, textos):
        return [self._vector(t) for t in textos]


def similitud_coseno(a, b):
    """Producto punto de dos vectores ya normalizados (dict término -> peso)."""
    if len(a) > len(b):
        a, b = b, a
    return sum(peso * b.get(termino, 0.0) for termino, peso in a.items())


def mejores(puntajes, top_k):
    """Índices de los top_k puntajes de mayor a menor (empates por orden original)."""
    return sorted(range(len(puntajes)), key=lambda i: (-puntajes[i], i))[:top_k]
