
console.log("Archivo lista_incidentes.js cargado");
document.addEventListener("DOMContentLoaded", () => {
    const API_URL = "/api/incidentes";
    const tbody = document.querySelector(".incident-table tbody");
    const contador = document.querySelector(".incident-table-footer span");
    const formulario = document.querySelector(".incident-filters-form");
    if (!tbody || !contador || !formulario) {
        console.error("No se encontraron los elementos HTML de incidentes");
        return;
    }
    let incidentes = [];
    function escaparHTML(valor) {
        return String(valor ?? "").replace(/[&<>"']/g, caracter => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        })[caracter]);
    }
    function formatearFecha(fecha, hora) {
        if (!fecha) return "Sin fecha";
        const [anio, mes, dia] = String(fecha).substring(0, 10).split("-");
        const fechaFormateada = `${dia}/${mes}/${anio}`;
        return hora ? `${fechaFormateada} ${String(hora).substring(0, 5)}` : fechaFormateada;
    }
    function etiquetaEstado(estado) {
        const estados = { A: "Registrado", P: "En evaluación", C: "Cerrado" };
        return estados[estado] || estado || "Sin estado";
    }
    function etiquetaSeveridad(severidad) {
        const niveles = { A: "Alta", M: "Media", B: "Baja", C: "Crítica" };
        return niveles[severidad] || severidad || "Sin gravedad";
    }
    /* ===== ACTUALIZAR INDICADORES ===== */
    function actualizarIndicadores() {
        const total = incidentes.length;
        const registrados = incidentes.filter(item => item.status === "A").length;
        const evaluacion = incidentes.filter(item => item.status === "P").length;
        const cerrados = incidentes.filter(item => item.status === "C").length;
        const elementoTotal = document.getElementById("total-incidentes");
        const elementoRegistrados = document.getElementById("total-registrados");
        const elementoEvaluacion = document.getElementById("total-evaluacion");
        const elementoCerrados = document.getElementById("total-cerrados");
        if (elementoTotal) elementoTotal.textContent = total;
        if (elementoRegistrados) elementoRegistrados.textContent = registrados;
        if (elementoEvaluacion) elementoEvaluacion.textContent = evaluacion;
        if (elementoCerrados) elementoCerrados.textContent = cerrados;
        console.log("Indicadores actualizados:", {
            total,
            registrados,
            evaluacion,
            cerrados
        });
    }
    /* ===== ACCIONES DE CADA INCIDENTE ===== */
function generarAcciones(incidente) {
    const id = encodeURIComponent(incidente.id);
    return `
        <td class="incident-table-actions">
            <a class="action-btn" href="/incidentes/historial/${id}" title="Ver historial">
                <i class="fa-solid fa-eye"></i>
            </a>
            <a class="action-btn" href="/incidentes/editar/${id}" title="Editar incidente">
                <i class="fa-solid fa-pen"></i>
            </a>
            <button type="button" class="action-btn" title="Más opciones">
                <i class="fa-solid fa-ellipsis-vertical"></i>
            </button>
        </td>
    `;
}
    function mostrarIncidentes(datos) {
        if (!datos.length) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="incident-table-empty">
                        <i class="fa-regular fa-folder-open"></i> No se encontraron incidentes.
                    </td>
                </tr>
            `;
            contador.textContent = "Mostrando 0 incidentes";
            return;
        }
        tbody.innerHTML = datos.map(incidente => `
            <tr>
                <td><a href="/incidentes/analisis/${encodeURIComponent(incidente.id)}">${escaparHTML(incidente.incident_code)}</a></td>
                <td>${escaparHTML(incidente.title)}</td>
                <td><i class="fa-solid fa-database"></i> ${escaparHTML(incidente.incident_type)}</td>
                <td><i class="fa-regular fa-calendar"></i> ${escaparHTML(formatearFecha(incidente.incident_date, incidente.incident_time))}</td>
                <td>
                    <span class="status-badge status-${escaparHTML(incidente.status)}">
                        ${escaparHTML(etiquetaEstado(incidente.status))}
                    </span>
                </td>
                <td>
                    <span class="severity-badge severity-${escaparHTML(incidente.severity)}">
                        ${escaparHTML(etiquetaSeveridad(incidente.severity))}
                    </span>
                </td>
                ${generarAcciones(incidente)}
            </tr>
        `).join("");
        contador.textContent = `Mostrando ${datos.length} incidentes`;
    }
    /* ===== FILTROS ===== */
    function aplicarFiltros() {
        const q = (formulario.querySelector('[name="q"]')?.value || "").toLowerCase().trim();
        const estado = formulario.querySelector('[name="estado"]')?.value || "";
        const tipo = formulario.querySelector('[name="tipo"]')?.value || "";
        const severidad = formulario.querySelector('[name="severidad"]')?.value || "";
        const fecha = formulario.querySelector('[name="fecha"]')?.value || "";
        const filtrados = incidentes.filter(incidente => {
            const texto = [
                incidente.incident_code,
                incidente.title,
                incidente.description
            ].join(" ").toLowerCase();
            return (!q || texto.includes(q)) &&
                (!estado || incidente.status === estado) &&
                (!tipo || incidente.incident_type === tipo) &&
                (!severidad || incidente.severity === severidad) &&
                (!fecha || String(incidente.created_at || "").substring(0, 10) === fecha);
        });
        mostrarIncidentes(filtrados);
    }
    /* ===== CARGAR INCIDENTES ===== */
    async function cargarIncidentes() {
        try {
            console.log("Consultando API:", API_URL);
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="incident-table-empty">
                        <i class="fa-solid fa-spinner fa-spin"></i> Cargando incidentes...
                    </td>
                </tr>
            `;
            const respuesta = await fetch(API_URL);
            if (!respuesta.ok) throw new Error(`Error HTTP: ${respuesta.status}`);
            const resultado = await respuesta.json();
            incidentes = resultado.incidentes || [];
            console.log("Incidentes recibidos:", incidentes.length);
            actualizarIndicadores();
            const selectorTipo = formulario.querySelector('[name="tipo"]');
            if (selectorTipo) {
                const tipoSeleccionado = selectorTipo.value;
                const tipos = [...new Set(incidentes.map(item => item.incident_type).filter(Boolean))];
                selectorTipo.innerHTML = '<option value="">Todos</option>';
                tipos.forEach(tipo => {
                    const opcion = document.createElement("option");
                    opcion.value = tipo;
                    opcion.textContent = tipo;
                    selectorTipo.appendChild(opcion);
                });
                selectorTipo.value = tipoSeleccionado;
            }
            aplicarFiltros();
        } catch (error) {
            console.error("Error al cargar incidentes:", error);
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="incident-table-empty">
                        No se pudieron cargar los incidentes. Revisa la consola.
                    </td>
                </tr>
            `;
            contador.textContent = "Error al cargar incidentes";
        }
    }
    /* ===== EVENTOS ===== */
    formulario.addEventListener("submit", evento => {
        evento.preventDefault();
        aplicarFiltros();
    });
    formulario.addEventListener("reset", () => {
        setTimeout(aplicarFiltros, 0);
    });
    /* Abrir y cerrar el menú de tres puntitos */
    tbody.addEventListener("click", evento => {
        const boton = evento.target.closest(".action-menu-toggle");
        if (boton) {
            const menu = boton.closest(".incident-actions-menu");
            const estabaAbierto = boton.getAttribute("aria-expanded") === "true";
            tbody.querySelectorAll(".action-menu-toggle").forEach(otroBoton => {
                otroBoton.setAttribute("aria-expanded", "false");
                otroBoton.closest(".incident-actions-menu")?.classList.remove("is-open");
            });
            if (!estabaAbierto) {
                boton.setAttribute("aria-expanded", "true");
                menu.classList.add("is-open");
            }
            return;
        }
        if (!evento.target.closest(".incident-actions-menu")) {
            tbody.querySelectorAll(".action-menu-toggle").forEach(otroBoton => {
                otroBoton.setAttribute("aria-expanded", "false");
                otroBoton.closest(".incident-actions-menu")?.classList.remove("is-open");
            });
        }
    });
    document.addEventListener("click", evento => {
        if (!evento.target.closest(".incident-actions-menu")) {
            tbody.querySelectorAll(".action-menu-toggle").forEach(boton => {
                boton.setAttribute("aria-expanded", "false");
                boton.closest(".incident-actions-menu")?.classList.remove("is-open");
            });
        }
    });
    cargarIncidentes();
});
