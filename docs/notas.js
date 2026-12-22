/* Página de notas de pesca.
 *
 * Es una página aparte del tablero para que el enlace funcione como cualquier
 * link, también en celulares viejos o con el JavaScript del tablero en caché.
 * El lugar sale de ?lugar=...; si no viene, muestra Berisso.
 */

const $ = (sel) => document.querySelector(sel);

const LUGARES = {
  berisso: "Malecones de Berisso",
  gualeguaychu: "El Point de Carlos",
  hinojo: "Laguna Hinojo Grande",
  agustina: "Laguna Agustina",
};

const ES_GITHUB = /(^|\.)github\.io$/.test(location.hostname);

function esc(t) {
  return String(t == null ? "" : t).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function fecha(x) {
  if (x == null) return null;
  const d = x instanceof Date ? x : new Date(x);
  return isNaN(d.getTime()) ? null : d;
}

function pad(n) { return String(n).padStart(2, "0"); }

function hhmm(iso) {
  const d = fecha(iso);
  return d ? pad(d.getHours()) + ":" + pad(d.getMinutes()) : "—";
}

function diaCorto(iso) {
  const d = fecha(iso);
  return d ? d.getDate() + "/" + (d.getMonth() + 1) : "—";
}

function lugarDeUrl() {
  const pedido = new URLSearchParams(location.search).get("lugar");
  return LUGARES[pedido] ? pedido : "berisso";
}

async function pedirDatos(id) {
  if (!ES_GITHUB) {
    try {
      const r = await fetch(
        "api/datos?lugar=" + encodeURIComponent(id),
        { cache: "no-store" });
      if (r.ok) return await r.json();
    } catch (e) {
      // Sin servidor: probamos el archivo publicado por GitHub Pages.
    }
  }
  const r = await fetch(
    "datos/" + encodeURIComponent(id) + ".json?v=" + Date.now(),
    { cache: "no-store" });
  if (!r.ok) throw new Error("HTTP " + r.status);
  return await r.json();
}

function pintar(d, id) {
  const lugar = d.lugar || {};
  const nombre = lugar.nombre || LUGARES[id];
  const notas = (d.notas && d.notas.notas) || [];
  const actualizado = d.generado || (d.notas && d.notas.actualizado);

  document.title = "Notas de " + nombre;
  $("#titulo-notas").textContent = "Notas de " + nombre;
  $("#subtitulo-notas").textContent =
    lugar.detalle || "Últimas notas de la zona";
  $("#volver").href = "./?lugar=" + encodeURIComponent(id);
  $("#sello-notas").textContent =
    notas.length + (notas.length === 1 ? " nota" : " notas");
  $("#nota-origen").textContent = actualizado
    ? "Actualizadas " + diaCorto(actualizado) + " a las " +
      hhmm(actualizado) + "."
    : "";

  if (!notas.length) {
    $("#lista-notas").innerHTML =
      '<li><p class="nota">No hay notas disponibles para este punto.</p></li>';
    return;
  }

  $("#lista-notas").innerHTML = notas.map((n) => {
    const cuando = fecha(n.fecha) ? diaCorto(n.fecha) + " " + hhmm(n.fecha) : "";
    return '<li><a href="' + esc(n.url) + '" target="_blank" rel="noopener">' +
      '<div class="titulo-nota">' + esc(n.titulo) + "</div>" +
      '<div class="meta-nota">' + (cuando ? esc(cuando) + " · " : "") +
      '<span class="medio">' + esc(n.medio) + "</span></div></a></li>";
  }).join("");
}

function mostrarError(texto) {
  $("#sello-notas").textContent = "";
  $("#subtitulo-notas").textContent = "No se pudieron cargar las notas";
  $("#lista-notas").innerHTML =
    '<li><p class="nota">' + esc(texto) + "</p>" +
    '<p><button class="boton boton-suave" id="reintentar" type="button">' +
    "Reintentar</button></p></li>";
  const boton = $("#reintentar");
  if (boton) boton.addEventListener("click", iniciar);
}

let turno = 0;

async function iniciar() {
  const mio = ++turno;
  const id = lugarDeUrl();
  const lista = $("#lista-notas");

  $("#volver").href = "./?lugar=" + encodeURIComponent(id);
  $("#subtitulo-notas").textContent = "Cargando…";
  $("#sello-notas").textContent = "";
  $("#nota-origen").textContent = "";
  lista.setAttribute("aria-busy", "true");
  lista.innerHTML = '<li><p class="nota">Cargando las notas…</p></li>';

  try {
    const datos = await pedirDatos(id);
    if (mio !== turno) return;
    pintar(datos, id);
  } catch (e) {
    if (mio !== turno) return;
    mostrarError("No se pudieron cargar las notas. Revisá la conexión y " +
                 "volvé a intentar.");
  } finally {
    if (mio === turno) lista.setAttribute("aria-busy", "false");
  }
}

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js", { scope: "./" }).catch(() => {});
  });
}

iniciar();