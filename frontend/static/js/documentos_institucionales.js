"use strict";
document.addEventListener("DOMContentLoaded", () => {
    const input = document.getElementById("completed-template");
    const message = document.getElementById("upload-message");
    if (!input || !message) return;
    input.addEventListener("change", async () => {
        const archivo = input.files[0];
        if (!archivo) return;
        message.classList.remove("is-error");
        if (!archivo.name.toLowerCase().endsWith(".pdf") || (archivo.type && archivo.type !== "application/pdf")) {
            message.textContent = "Selecciona un archivo PDF válido.";
            message.classList.add("is-error");
            input.value = "";
            return;
        }
        if (archivo.size === 0 || archivo.size > 20 * 1024 * 1024) {
            message.textContent = "El archivo está vacío o supera el límite de 20 MB.";
            message.classList.add("is-error");
            input.value = "";
            return;
        }
        const datos = new FormData();
        datos.append("archivo", archivo);
        message.textContent = "Subiendo plantilla completada...";
        input.disabled = true;
        try {
            const respuesta = await fetch("/documentos/institucionales/plantilla/subir", {method:"POST",body:datos});
            const resultado = await respuesta.json();
            if (!respuesta.ok || !resultado.success) throw new Error(resultado.error || "No se pudo subir la plantilla.");
            message.textContent = "La plantilla completada se ha cargado correctamente.";
        } catch (error) {
            message.textContent = error.message || "Ocurrió un error al subir el documento.";
            message.classList.add("is-error");
        } finally {
            input.disabled = false;
            input.value = "";
        }
    });
});