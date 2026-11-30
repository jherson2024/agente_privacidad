from PIL import Image
import os

# Ruta de la imagen
directorio = os.path.dirname(__file__)
ruta = os.path.join(directorio, "1.png")

# Convertir imagen a RGB
imagen = Image.open(ruta).convert("RGB")

# Crear PDF
salida = os.path.join(directorio, "plantilla_medida_correctiva.pdf")

imagen.save(salida, "PDF")

print(f"PDF creado correctamente: {salida}")