from PIL import Image
import os
# Nombre de las imágenes en orden
imagenes = [f"{i}.png" for i in range(1, 7)]
# Convertir imágenes a RGB
paginas = []
for archivo in imagenes:
    ruta = os.path.join(os.path.dirname(__file__), archivo)
    img = Image.open(ruta).convert("RGB")
    paginas.append(img)
# Crear PDF
salida = os.path.join(os.path.dirname(__file__), "Procedimiento_para_medidas_correctivas.pdf")
paginas[0].save(
    salida,
    save_all=True,
    append_images=paginas[1:]
)
print(f"PDF creado correctamente: {salida}")