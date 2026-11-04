import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
from app.rag.indexer import DocumentIndexer
CACHE_FILE = PROJECT_ROOT / "knowledge" / "processed" / "ocr_pages.json"


def main():
    if not CACHE_FILE.exists():
        print("[RAG] No existe ocr_pages.json. Primero procesa los documentos.")
        return

    try:
        documentos = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"[RAG] No se pudo leer la caché: {error}")
        return

    if not isinstance(documentos, list) or not documentos:
        print("[RAG] La caché no contiene fragmentos.")
        return

    print(f"[RAG] Fragmentos recuperados de la caché: {len(documentos)}")

    indexer = DocumentIndexer()
    resultado = indexer.build_index(documentos)

    print("[RAG] Índice creado correctamente.")
    print(f"Fragmentos indexados: {resultado['total_fragmentos']}")
    print(f"Datos guardados: {resultado['archivo_fragmentos']}")
    print(f"Índice guardado: {resultado['archivo_indice']}")


if __name__ == "__main__":
    main()
