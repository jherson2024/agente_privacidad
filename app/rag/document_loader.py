
import json
from pathlib import Path
from typing import Dict, List

from pypdf import PdfReader
from pdf2image import convert_from_path
import pytesseract


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS_DIR = PROJECT_ROOT / "knowledge" / "documents"
PROCESSED_DIR = PROJECT_ROOT / "knowledge" / "processed"
OCR_CACHE = PROCESSED_DIR / "ocr_pages.json"

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\msys64\mingw64\bin\tesseract.exe"
)


class DocumentLoader:
    """Carga PDF y TXT, conserva las fuentes y guarda el OCR en disco."""

    def __init__(self, documents_dir: Path = DOCUMENTS_DIR):
        self.documents_dir = Path(documents_dir)

    def load_documents(self) -> List[Dict]:
        """Reutiliza la caché si existe; si no, procesa los documentos."""
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

        # Reutilizar el OCR guardado si ya existe.
        if OCR_CACHE.exists():
            try:
                datos = json.loads(OCR_CACHE.read_text(encoding="utf-8"))
                if isinstance(datos, list) and datos:
                    print(
                        f"[OCR] Reutilizando {len(datos)} fragmentos "
                        f"guardados en {OCR_CACHE.name}"
                    )
                    return datos
            except (OSError, json.JSONDecodeError):
                print("[OCR] La caché no es válida; se regenerará.")

        documentos = []

        if not self.documents_dir.exists():
            self.documents_dir.mkdir(parents=True, exist_ok=True)
            return documentos

        for ruta in sorted(self.documents_dir.rglob("*")):
            if not ruta.is_file():
                continue

            try:
                if ruta.suffix.lower() == ".txt":
                    documentos.extend(self._load_txt(ruta))
                    self._save_cache(documentos)

                elif ruta.suffix.lower() == ".pdf":
                    self._load_pdf(ruta, documentos)

            except Exception as error:
                print(
                    f"[DOCUMENT LOADER] Error en {ruta.name}: {error}"
                )

        self._save_cache(documentos)
        print(f"[DOCUMENT LOADER] Total de fragmentos: {len(documentos)}")
        return documentos

    def _load_txt(self, ruta: Path) -> List[Dict]:
        """Carga un TXT y registra su procedencia."""
        contenido = ruta.read_text(
            encoding="utf-8-sig",
            errors="replace"
        ).strip()

        if not contenido:
            return []

        return [{
            "text": contenido,
            "source": str(ruta.relative_to(PROJECT_ROOT)),
            "page": None
        }]

    def _load_pdf(
        self,
        ruta: Path,
        documentos: List[Dict]
    ) -> None:
        """Extrae texto del PDF o aplica OCR y guarda cada página."""
        lector = PdfReader(str(ruta))
        fuente = str(ruta.relative_to(PROJECT_ROOT))

        # Si ya hay páginas guardadas para este PDF, no repetir OCR.
        guardados = self._read_cache()
        paginas_guardadas = {
            item.get("page")
            for item in guardados
            if item.get("source") == fuente
        }

        if len(paginas_guardadas) >= len(lector.pages):
            documentos.extend(
                item for item in guardados
                if item.get("source") == fuente
            )
            print(f"[OCR] Reutilizando páginas guardadas de {ruta.name}")
            return

        # Intentar extraer texto directamente.
        paginas = [
            (numero, (pagina.extract_text() or "").strip())
            for numero, pagina in enumerate(lector.pages, start=1)
        ]

        if any(texto for _, texto in paginas):
            nuevas_paginas = paginas
        else:
            print(f"[OCR] PDF escaneado: {ruta.name}")
            nuevas_paginas = []

            # Recuperar páginas ya procesadas si se interrumpió el OCR.
            texto_por_pagina = {
                item.get("page"): item.get("text", "")
                for item in guardados
                if item.get("source") == fuente
            }

            for numero, imagen in enumerate(
                convert_from_path(str(ruta), dpi=200),
                start=1
            ):
                if numero in paginas_guardadas:
                    texto = texto_por_pagina.get(numero, "")
                else:
                    texto = pytesseract.image_to_string(
                        imagen,
                        lang="eng"
                    ).strip()

                nuevas_paginas.append((numero, texto))

                # Guardar progreso tras cada página.
                if texto and numero not in paginas_guardadas:
                    item = {
                        "text": texto,
                        "source": fuente,
                        "page": numero
                    }
                    documentos.append(item)
                    self._save_cache(guardados + documentos)

                print(
                    f"[OCR] Página {numero}/{len(lector.pages)} "
                    f"({len(texto)} caracteres)"
                )

        # Incorporar las páginas de este documento que falten.
        existentes = {
            (item.get("source"), item.get("page"))
            for item in documentos
        }

        for numero, texto in nuevas_paginas:
            clave = (fuente, numero)
            if texto and clave not in existentes:
                documentos.append({
                    "text": texto,
                    "source": fuente,
                    "page": numero
                })
                existentes.add(clave)
                self._save_cache(guardados + documentos)

    def _read_cache(self) -> List[Dict]:
        """Lee la caché de OCR, si existe."""
        if not OCR_CACHE.exists():
            return []

        try:
            datos = json.loads(OCR_CACHE.read_text(encoding="utf-8"))
            return datos if isinstance(datos, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _save_cache(self, documentos: List[Dict]) -> None:
        """Guarda los fragmentos mediante un archivo temporal."""
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

        temporal = OCR_CACHE.with_suffix(".tmp")
        temporal.write_text(
            json.dumps(documentos, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        temporal.replace(OCR_CACHE)


document_loader = DocumentLoader()
