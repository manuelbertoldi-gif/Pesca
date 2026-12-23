/* Tablero de pesca — cuatro puntos.
 *
 * Sin dependencias ni build: se sirve tal cual. El lugar sale de la URL
 * (?lugar=...) y cada pestaña es un link normal, así que la app también
 * funciona sin JavaScript para llegar al lugar correcto.
 */

const $ = (sel) => document.querySelector(sel);

const LUGARES = {
  berisso: { nombre: "Berisso" },
  gualeguaychu: { nombre: "Gualeguaychú" },
  hinojo: { nombre: "Hinojo Grande" },
  agustina: { nombre: "Agustina" },
};
const ORDEN = ["berisso", "gualeguaychu", "hinojo", "agustina"];
const DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
const RUMBOS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"];

// Se muestra en el pie y se compara con la versión publicada del service
// worker. Si cambia el número, también hay que cambiar el ?v= del HTML.
const VERSION_APP = 12;
const FECHA_APP = "23/12/2026";

// En GitHub Pages no existe /api/datos: pedir el JSON publicado directo
// evita que el service worker responda con una copia vieja de la API.
const ES_GITHUB = /(^|\.)github\.io$/.test(location.hostname);

const estado = {
  lugar: ORDEN[0],
  datos: null,
  especie: null,
  horaSel: null,
  cargando: false,
  token: 0,
};

// Pesos efectivos que está usando el modelo en este momento (incluyen la
// especie). El simulador arranca de acá y solo guarda lo que se cambia.
let pesosEfectivos = {};

// Pique de todas las especies de un lugar, publicado para GitHub Pages.
let variantesEspecies = null;
let variantesLugar = null;

// Cuándo se cargaron los datos por última vez, para refrescar al volver.
let ultimaCargaDatos = 0;

/* --------------------------------------------------------------- ayudas */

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

function diaLargo(iso) {
  const d = fecha(iso);
  return d ? DIAS[d.getDay()] + " " + d.getDate() + "/" + (d.getMonth() + 1)
    : "—";
}

function num(x, dec = 0) {
  if (x == null || isNaN(x)) return "—";
  return Number(x).toFixed(dec);
}

function miles(x) {
  if (x == null || isNaN(x)) return "—";
  return Math.round(x).toLocaleString("es-AR");
}

function rumbo(grados) {
  if (grados == null || isNaN(grados)) return "—";
  return RUMBOS[Math.round((Number(grados) % 360) / 22.5) % 16];
}

function sentidoTexto(s) {
  return s === "creciente" ? "subiendo" : s === "vaciante" ? "bajando"
    : s === "pleamar" ? "pleamar" : s === "bajamar" ? "bajamar" : "—";
}

function colorPuntaje(p) {
  return p >= 75 ? "#2fd39b" : p >= 62 ? "#8dd35a" : p >= 48 ? "#e8c552"
    : p >= 34 ? "#e8914a" : "#e2635f";
}

function ficha(etiqueta, valor, detalle, extra = "") {
  return '<div class="ficha"><div class="etiqueta">' + esc(etiqueta) +
    '</div><div class="valor">' + valor + (extra ? " " + extra : "") +
    '</div><div class="detalle">' + esc(detalle || "") + "</div></div>";
}

/* ---------------------------------------------------- lugar y navegación */

function lugarDeUrl() {
  const pedido = new URLSearchParams(location.search).get("lugar");
  return LUGARES[pedido] ? pedido : ORDEN[0];
}

function marcarPestana(id) {
  document.querySelectorAll("#lugares a").forEach((a) => {
    const activo = a.dataset.lugar === id;
    a.classList.toggle("activo", activo);
    if (activo) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
}

/* La portada muestra solo Ahora y Próximos días. Las demás secciones se
   encienden desde la pestaña de arriba, una por vez. */
const VISTAS = {
  "#ahora": ["ahora", "dias"],
  "#dias": ["dias"],
  "#clima": ["clima"],
  "#pique": ["pique"],
  "#guia": ["guia"],
  "#agua": ["agua"],
  "#luna": ["luna"],
  "#pesos-seccion": ["pesos-seccion", "fuentes"],
};

function mostrarVista(hash, desplazar = false) {
  const clave = VISTAS[hash] ? hash : "#ahora";
  const visibles = VISTAS[clave];
  document.querySelectorAll("main > section.tarjeta").forEach((seccion) => {
    seccion.classList.toggle("oculto", !visibles.includes(seccion.id));
  });
  document.querySelectorAll(".indice a[href^='#']").forEach((a) => {
    const activo = a.getAttribute("href") === clave;
    a.classList.toggle("activo", activo);
    if (activo) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (desplazar) window.scrollTo({ top: 0, behavior: "smooth" });
}

function claveEspecie(id) { return "pesca.especie." + id; }

function leerEspecie(id) {
  const propio = localStorage.getItem(claveEspecie(id));
  if (propio) return propio;
  // Compatibilidad: la versión anterior guardaba una sola especie.
  if (id === ORDEN[0]) {
    const viejo = localStorage.getItem("especie");
    if (viejo) return viejo;
  }
  return null;
}

function limpiarTablero() {
  $("#ahora-puntaje").textContent = "--";
  $("#ahora-etiqueta").textContent = "—";
  $("#ahora-consejo").textContent = "Cargando…";
  $("#ahora-motivos").innerHTML = "";
  $("#ahora-mejor").innerHTML = "";
  $("#ahora-fichas").innerHTML = "";
  $("#personal-puntaje").textContent = "--";
  $("#personal-etiqueta").textContent = "Sin cálculo";
  $("#personal-consejo").textContent =
    "Entrá a Cálculo y tocá «Calcular».";
  $("#personal-detalle").textContent = "";
  $("#ahora-personal").classList.add("vacio");
  ["#dias-cards", "#tabla-dias", "#fichas-clima", "#tabla-horas", "#tira",
   "#ventanas", "#detalle-hora", "#agua-fichas", "#agua-grafico",
   "#agua-leyenda", "#agua-tabla", "#luna-dibujo", "#luna-datos",
   "#luna-proximas", "#solunar", "#tabla-luna", "#enlaces",
   "#pesos", "#guia-lista", "#sello-guia", "#sello-agua", "#sello-dias",
   "#sello-especie",
   "#sello-modelos", "#diagnostico"].forEach((sel) => {
    const el = $(sel);
    if (el) el.innerHTML = "";
  });
  $("#detalle-hora").classList.add("oculto");
  $("#nav-agua").textContent = "Agua";
  $("#agua-titulo").textContent = "El agua";
  $("#agua-subtitulo").textContent = "Día por día";
  $("#agua-nota").textContent = "";
  $("#pie-fuentes").textContent = "";
}

function cambiarLugar(id, empujar = true) {
  if (!LUGARES[id] || id === estado.lugar) return;
  estado.lugar = id;
  estado.especie = leerEspecie(id);
  actualizarEnlaceNotas();
  estado.horaSel = null;
  estado.datos = null;
  variantesEspecies = null;
  variantesLugar = null;
  estado.token += 1; // descarta la respuesta que esté en camino
  if (empujar) {
    history.pushState({ lugar: id }, "",
      "?lugar=" + encodeURIComponent(id) + (location.hash || ""));
  }
  marcarPestana(id);
  limpiarTablero();
  document.title = LUGARES[id].nombre + " · pesca";
  $("#titulo-lugar").textContent = LUGARES[id].nombre;
  $("#subtitulo-lugar").textContent = "";
  $("#cinta").textContent = "Cargando " + LUGARES[id].nombre + "…";
  cargar(false);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function cambiarEspecie() {
  const sel = $("#especie");
  const nueva = sel.value;
  const previa = estado.datos ? estado.datos.pique.especie : null;
  if (nueva === previa) return;

  estado.especie = nueva;
  localStorage.setItem(claveEspecie(estado.lugar), nueva);
  estado.horaSel = null;

  if (estado.datos && estado.datos._estatico) {
    sel.disabled = true;
    try {
      const variantes = await pedirVariantes(estado.lugar);
      const nuevo = variantes[nueva];
      if (!nuevo) {
        throw new Error("esa especie no está en los datos publicados");
      }
      estado.datos.pique = nuevo;
      estado.especie = nueva;
      guardarUltimo(estado.lugar, estado.datos);
      render();
    } catch (e) {
      estado.especie = previa || estado.datos.pique.especie;
      sel.value = estado.especie;
      avisar("No pude cambiar de especie: " + e.message);
    } finally {
      sel.disabled = false;
    }
    return;
  }

  cargar(false);
}

/* --------------------------------------------------------------- datos */

async function pedirDatos(params, lugar) {
  if (!ES_GITHUB) {
    const qs = new URLSearchParams(params);
    qs.set("lugar", lugar);
    try {
      const r = await fetch("api/datos?" + qs.toString(),
                            { cache: "no-store" });
      if (r.ok) return { datos: await r.json(), origen: "red" };
      if (r.status !== 404) throw new Error("HTTP " + r.status);
    } catch (e) {
      // Sin servidor: probamos el archivo publicado por GitHub Pages.
    }
  }
  // El ?v= cambia en cada pedido: saltea la caché de 10 minutos de GitHub
  // Pages y la del service worker, que si no devolvía datos viejos.
  const r = await fetch(
    "datos/" + encodeURIComponent(lugar) + ".json?v=" + Date.now(),
    { cache: "no-store" });
  if (!r.ok) throw new Error("HTTP " + r.status);
  return { datos: await r.json(), origen: "github" };
}

function guardarUltimo(lugar, datos) {
  try {
    localStorage.setItem("pesca.ultimo", JSON.stringify({
      lugar, cuando: Date.now(), datos,
    }));
  } catch (e) {
    // Sin espacio: no es grave, el service worker igual guarda el archivo.
  }
}

function leerUltimo(lugar) {
  try {
    const crudo = localStorage.getItem("pesca.ultimo");
    if (!crudo) return null;
    const guardado = JSON.parse(crudo);
    return guardado.lugar === lugar ? guardado.datos : null;
  } catch (e) {
    return null;
  }
}

async function pedirVariantes(lugar) {
  if (variantesLugar === lugar && variantesEspecies) {
    return variantesEspecies;
  }
  const r = await fetch(
    "datos/" + encodeURIComponent(lugar) + "-especies.json?v=" +
    Date.now(),
    { cache: "no-store" });
  if (!r.ok) throw new Error("HTTP " + r.status);
  const datos = await r.json();
  const especies = datos.especies || {};
  if (!Object.keys(especies).length) {
    throw new Error("el archivo de especies está vacío");
  }
  variantesLugar = lugar;
  variantesEspecies = especies;
  return especies;
}

async function prepararEspecieEstatica(datos) {
  if (!datos._estatico) return;
  const guardada = estado.especie || leerEspecie(estado.lugar);
  const especies = datos.pique.especies || {};
  if (!guardada || guardada === datos.pique.especie ||
      !especies[guardada]) {
    return;
  }
  try {
    const variantes = await pedirVariantes(estado.lugar);
    if (variantes[guardada]) datos.pique = variantes[guardada];
  } catch (e) {
    // Si el archivo de variantes no está, seguimos con la especie publicada.
  }
}

function aplicarDatos(datos, origen) {
  datos._origen = origen;
  estado.datos = datos;
  // El servidor puede haber caído en la especie por defecto del lugar.
  estado.especie = datos.pique.especie;
  if (datos._estatico) {
    localStorage.setItem(claveEspecie(estado.lugar), estado.especie);
  }
  guardarUltimo(estado.lugar, datos);
  render();
}

async function cargar(forzar) {
  const lugar = estado.lugar;
  const token = ++estado.token;
  estado.cargando = true;
  const boton = $("#refrescar");
  boton.disabled = true;
  boton.textContent = "Actualizando…";

  const params = {};
  if (forzar) {
    params.forzar = "1";
    variantesEspecies = null;
    variantesLugar = null;
  }
  if (estado.especie) params.especie = estado.especie;

  try {
    const { datos, origen } = await pedirDatos(params, lugar);
    if (token !== estado.token) return;
    await prepararEspecieEstatica(datos);
    if (token !== estado.token) return;
    aplicarDatos(datos, origen);
    if (forzar) {
      avisar("Datos actualizados · " + hhmm(datos.generado));
    }
  } catch (e) {
    if (token !== estado.token) return;
    const guardado = leerUltimo(lugar);
    if (guardado) {
      await prepararEspecieEstatica(guardado);
      if (token !== estado.token) return;
      aplicarDatos(guardado, "cache");
      avisar("Sin conexión: muestro los últimos datos guardados");
    } else {
      $("#cinta").innerHTML =
        '<span class="punto-alerta">No pude cargar los datos de ' +
        esc(LUGARES[lugar].nombre) + ": " + esc(e.message) + "</span>";
    }
  } finally {
    if (token === estado.token) {
      estado.cargando = false;
      boton.disabled = false;
      boton.textContent = "Actualizar";
      ultimaCargaDatos = Date.now();
    }
  }
}

/* --------------------------------------------------------------- render */

function render() {
  const d = estado.datos;
  if (!d) return;
  renderCabecera(d);
  renderCinta(d);
  renderAhora(d);
  renderPersonal(d);
  renderClima(d);
  renderPique(d);
  renderGuia(d);
  renderDias(d);
  renderAgua(d);
  renderLuna(d);
  renderEnlaces(d);
  renderPesos(d);
  renderEspecies(d);
  renderDiagnostico(d);
}

function renderCabecera(d) {
  const l = d.lugar || {};
  if (l.nombre) {
    $("#titulo-lugar").textContent = l.nombre;
    document.title = l.nombre + " · pique, clima y agua";
  }
  $("#subtitulo-lugar").textContent = l.detalle || "";

  // Si el nombre cambió en pesca/lugares.py, la pestaña se actualiza sola.
  const pestana = document.querySelector(
    '#lugares a[data-lugar="' + estado.lugar + '"] .lugar-nombre');
  if (pestana && l.menu) pestana.textContent = l.menu;

  const meta = document.querySelector('meta[name="description"]');
  if (meta && l.descripcion) meta.setAttribute("content", l.descripcion);
  const apple = document.querySelector(
    'meta[name="apple-mobile-web-app-title"]');
  if (apple && l.corto) apple.setAttribute("content", l.corto);

  const a = d.agua || {};
  $("#nav-agua").textContent = a.nav || "Agua";
  $("#agua-titulo").textContent = a.titulo || "El agua";
  $("#agua-subtitulo").textContent =
    a.tipo === "marea" ? "Pleamares y bajamares" : "Día por día";

  const iframe = $("#windy");
  if (iframe && l.windy && iframe.dataset.src !== l.windy) {
    iframe.dataset.src = l.windy;
    iframe.removeAttribute("src");
    const detalles = document.querySelector(".plegable");
    if (detalles && detalles.open) iframe.src = l.windy;
  }
  marcarPestana(estado.lugar);
}

function renderCinta(d) {
  const partes = [];
  partes.push("Actualizado " + hhmm(d.generado));
  const acuerdo = d.clima.acuerdo;
  if (acuerdo && acuerdo.dif_kmh != null) {
    const color = acuerdo.nivel === "alta" ? "var(--verde)"
      : acuerdo.nivel === "media" ? "var(--amarillo)" : "var(--naranja)";
    partes.push('<span style="color:' + color + '">Modelos: ' +
      esc(acuerdo.texto) + " (±" + num(acuerdo.dif_kmh, 1) + " km/h)</span>");
  }
  if (d._origen === "cache") {
    partes.push('<span class="punto-alerta">sin conexión · datos guardados</span>');
  } else if (d._origen === "github" || d._estatico) {
    partes.push('<span class="punto-alerta">datos publicados</span>');
  } else {
    partes.push("datos frescos");
  }
  if (d.errores && d.errores.length) {
    partes.push('<span class="punto-alerta">⚠ ' +
      esc(d.errores.join(" · ")) + "</span>");
  }
  $("#cinta").innerHTML = partes.join("<span>·</span>");
}

function renderAhora(d) {
  const p = d.pique.ahora;
  if (!p) return;
  $("#ahora-puntaje").textContent = p.puntaje;
  $("#ahora-etiqueta").textContent = p.etiqueta;
  $("#ahora-consejo").textContent = p.consejo;

  const circulo = $("#aro-valor");
  const vueltas = 327;
  circulo.style.stroke = colorPuntaje(p.puntaje);
  circulo.style.strokeDashoffset = vueltas - (vueltas * p.puntaje / 100);

  const buenos = p.factores.filter((f) => f.aporte > 0.3).slice(0, 2);
  const malos = p.factores.filter((f) => f.aporte < -0.3).slice(0, 2);
  const items = [];
  buenos.forEach((f) => items.push('<li class="bien">' + esc(f.texto) + "</li>"));
  malos.forEach((f) => items.push('<li class="mal">' + esc(f.texto) + "</li>"));
  $("#ahora-motivos").innerHTML = items.join("");

  const mejor = (d.pique.ventanas || [])[0];
  if (mejor) {
    $("#ahora-mejor").innerHTML =
      '<span class="rotulo">Mejor momento de la semana</span>' +
      "<strong>" + esc(diaLargo(mejor.inicio)) + " " + esc(hhmm(mejor.inicio)) +
      "–" + esc(hhmm(mejor.fin)) + "</strong>" +
      '<span class="valor-mini" style="color:' + colorPuntaje(mejor.puntaje) +
      '">' + mejor.puntaje + "/100 · " + esc(mejor.etiqueta) + "</span>";
  }

  const c = d.clima.actual || {};
  const a = d.agua.estado || {};
  const l = d.luna.actual;

  const fichas = [];
  fichas.push(ficha("Viento", num(c.viento) + " km/h",
    rumbo(c.dir) + " · ráfagas " + num(c.rafaga), flecha(c.dir)));

  if (d.agua.tipo === "marea") {
    fichas.push(ficha("Marea",
      a.altura != null ? num(a.altura, 2) + " m" : "—",
      sentidoTexto(a.sentido) + " · corriente " +
      (a.correntada_texto || "—")));
  } else if (d.agua.tipo === "rio") {
    fichas.push(ficha("Río",
      a.caudal != null ? miles(a.caudal) + " m³/s" : "—",
      (a.nivel_texto || "—") + " · " + (a.indice_texto || "sin dato")));
  } else {
    fichas.push(ficha("Nivel",
      a.nivel != null ? (a.nivel > 0 ? "+" : "") + num(a.nivel) + "%" : "—",
      (a.nivel_texto || "—") + " · batido " + num(a.batido) + "%"));
  }

  const info = d.pique.especie_info || {};
  if (info.temporada_estado) {
    fichas.push(ficha("Temporada", info.temporada_estado,
      info.temporada_texto || ""));
  }
  fichas.push(ficha("Luna", l.nombre, num(l.iluminacion * 100) + "% iluminada"));
  if (c.temp != null) {
    fichas.push(ficha("Aire", num(c.temp) + " °C", c.cielo || ""));
  }
  if (c.agua != null) {
    const detalle = d.clima.agua_estimada
      ? "estimada (" + (c.ola != null ? "sin ola" : "inercia térmica") + ")"
      : "medida · oleaje " + (c.ola != null ? num(c.ola, 2) + " m" : "—");
    fichas.push(ficha("Agua", num(c.agua, 1) + " °C", detalle));
  }
  $("#ahora-fichas").innerHTML = fichas.join("");
}

function flecha(grados) {
  if (grados == null) return "";
  // La flecha apunta hacia donde va el viento.
  return '<span class="flecha" style="transform:rotate(' +
    (grados + 180) + 'deg)">↑</span>';
}

function renderClima(d) {
  const c = d.clima.actual || {};
  const fichas = [];
  fichas.push(ficha("Viento", num(c.viento) + " km/h",
    rumbo(c.dir) + " · ráfagas " + num(c.rafaga), flecha(c.dir)));
  if (c.temp != null) {
    fichas.push(ficha("Aire", num(c.temp) + " °C", c.cielo || ""));
  }
  if (c.agua != null) {
    fichas.push(ficha("Agua", num(c.agua, 1) + " °C",
      d.clima.agua_estimada ? "estimada por inercia térmica" : "medida"));
  }
  if (c.presion != null) {
    fichas.push(ficha("Presión", num(c.presion) + " hPa",
      tendenciaTexto(c.tendencia)));
  }
  if (c.lluvia != null) {
    fichas.push(ficha("Lluvia", num(c.lluvia, 1) + " mm",
      c.prob_lluvia != null ? c.prob_lluvia + "% de probabilidad" : ""));
  }
  if (d.clima.elevacion_m != null) {
    fichas.push(ficha("Altura", num(d.clima.elevacion_m) + " m",
      "sobre el nivel del mar"));
  }
  $("#fichas-clima").innerHTML = fichas.join("");

  const filas = ["<thead><tr><th>Hora</th><th>Cielo</th><th>Viento</th>" +
    "<th>Ráfagas</th><th>Lluvia</th><th>Temp.</th><th>Presión</th></tr></thead>"];
  let cuerpo = "<tbody>";
  (d.clima.horas || []).slice(0, 24).forEach((h) => {
    cuerpo += '<tr><td class="fuerte">' + esc(hhmm(h.t)) + "</td>" +
      '<td class="debil">' + esc(h.cielo) + "</td>" +
      "<td>" + num(h.viento) + " km/h " + esc(rumbo(h.dir)) + "</td>" +
      '<td class="debil">' + num(h.rafaga) + "</td>" +
      '<td class="' + (h.lluvia > 0.5 ? "" : "debil") + '">' +
        num(h.lluvia, 1) + " mm</td>" +
      "<td>" + num(h.temp) + "°</td>" +
      '<td class="debil">' + num(h.presion) + "</td></tr>";
  });
  cuerpo += "</tbody>";
  $("#tabla-horas").innerHTML = filas.join("") + cuerpo;

  const ac = d.clima.acuerdo || {};
  $("#sello-modelos").textContent =
    (d.clima.modelos || []).join(" · ") || "modelos";
  $("#nota-modelos").textContent = (ac.texto || "") +
    " Se comparan " + (d.clima.modelos || []).join(" y ") +
    " durante las próximas 48 horas.";
}

function tendenciaTexto(t) {
  if (t == null) return "sin tendencia";
  if (t > 1) return "subiendo rápido (" + num(t, 1) + " hPa/3h)";
  if (t > 0.2) return "subiendo despacio";
  if (t > -0.5) return "estable";
  if (t > -1.5) return "bajando (" + num(t, 1) + " hPa/3h)";
  return "cayendo fuerte";
}

function renderGuia(d) {
  const caja = $("#guia-lista");
  const p = d.pique || {};
  const guia = p.guia || [];
  const actual = p.especie;
  $("#sello-guia").textContent = guia.length
    ? guia.length + (guia.length === 1 ? " especie" : " especies")
    : "";
  caja.innerHTML = guia.map((g) => {
    const datos = [
      ["Temporada", g.temporada_texto],
      ["Agua", g.agua_texto],
      ["Actividad", g.actividad_texto],
      ["Turbidez", g.turbidez_texto],
      ["Viento", g.viento_texto],
    ];
    if (g.desove_texto) datos.push(["Desove", g.desove_texto]);
    const filas = datos.map(([k, v]) =>
      "<div><dt>" + k + "</dt><dd>" + esc(v) + "</dd></div>").join("");
    return '<article class="guia-ficha' +
      (g.clave === actual ? " activa" : "") + '">' +
      '<div class="guia-cabeza"><h4>' + esc(g.nombre) + "</h4>" +
      (g.clave === actual ? '<span class="guia-ahora">Elegida</span>' : "") +
      "</div><p>" + esc(g.nota) + "</p>" +
      '<dl class="guia-datos">' + filas + "</dl></article>";
  }).join("");
}

function renderPique(d) {
  const serie = d.pique.serie || [];
  const detalle = d.pique.detalle || {};
  $("#sello-especie").textContent =
    "especie: " + (d.pique.especies[d.pique.especie] || d.pique.especie);

  const max = 48;
  const trozos = [];
  const limite = Date.now() - 30 * 60 * 1000;
  const desdeAhora = serie.filter((h) => {
    const f = fecha(h.t);
    return f && f.getTime() >= limite;
  });
  desdeAhora.slice(0, max).forEach((h) => {
    const col = colorPuntaje(h.p);
    const alto = Math.max(6, Math.round(h.p * 0.64));
    const hora = hhmm(h.t);
    trozos.push('<button class="hora" data-t="' + esc(h.t) + '" title="' +
      hora + " · " + h.p + '/100">' +
      '<span class="columna"><span style="height:' + alto +
      "px;background:" + col + '"></span></span>' +
      '<span class="h">' + (hora.endsWith(":00") ? hora.slice(0, 2) : "") +
      "</span></button>");
  });
  $("#tira").innerHTML = trozos.join("");

  document.querySelectorAll("#tira .hora").forEach((b) => {
    b.addEventListener("click", () => mostrarDetalle(b.dataset.t));
  });

  const ventanas = d.pique.ventanas || [];
  if (!ventanas.length) {
    $("#ventanas").innerHTML =
      '<p class="nota">No hay tramos que superen 64 puntos esta semana.</p>';
  } else {
    $("#ventanas").innerHTML = ventanas.map((v) => {
      const motivo = (v.motivo || []).map((m) => "<li>" + esc(m) + "</li>")
        .join("");
      return '<div class="ventana"><div class="cuando">' +
        esc(diaCorto(v.inicio)) + " " + esc(hhmm(v.inicio)) + " → " +
        (v.fin.slice(0, 10) === v.inicio.slice(0, 10) ? "" :
          esc(diaCorto(v.fin)) + " ") + esc(hhmm(v.fin)) + "</div>" +
        '<div class="puntaje">' + v.puntaje + "/100 · " + esc(v.etiqueta) +
        " · " + v.horas + " h</div>" +
        (motivo ? "<ul>" + motivo + "</ul>" : "") + "</div>";
    }).join("");
  }

  if (!estado.horaSel) {
    const ahora = d.pique.ahora;
    if (ahora) mostrarDetalle(ahora.t, true);
  } else {
    mostrarDetalle(estado.horaSel, true);
  }
}

function mostrarDetalle(iso, silencioso) {
  const d = estado.datos;
  if (!d) return;
  const det = (d.pique.detalle || {})[iso];
  estado.horaSel = iso;
  document.querySelectorAll("#tira .hora").forEach((b) => {
    b.classList.toggle("activa", b.dataset.t === iso);
  });
  const caja = $("#detalle-hora");
  if (!det) {
    caja.classList.add("oculto");
    if (!silencioso) return;
    return;
  }
  const filas = det.factores.map((f) => {
    const clase = f.aporte > 0.2 ? "pos" : f.aporte < -0.2 ? "neg" : "neu";
    const signo = f.aporte > 0 ? "+" : "";
    return '<div class="factor"><span class="nombre">' + esc(f.nombre) +
      '</span><span class="aporte ' + clase + '">' + signo +
      num(f.aporte, 1) + "</span>" +
      '<span class="texto">' + esc(f.texto) + "</span></div>";
  }).join("");
  const fila = (d.pique.serie || []).find((x) => x.t === iso);
  const marca = fila ? fila.p : null;
  const titulo = esc(diaLargo(iso)) + " " + esc(hhmm(iso)) +
    (marca != null ? ' · <span style="color:' + colorPuntaje(marca) + '">' +
      marca + "/100 · " + esc(det.etiqueta) + "</span>" : "");
  caja.innerHTML = "<h5>" + titulo + "</h5>" + filas;
  caja.classList.remove("oculto");
}

const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun",
                      "jul", "ago", "sep", "oct", "nov", "dic"];

function nombreDia(fechaISO, indice) {
  if (indice === 0) return "Hoy";
  if (indice === 1) return "Mañana";
  return diaCorto(fechaISO + "T12:00");
}

function rangoVentana(v) {
  if (!v) return "—";
  const cruza = v.fin.slice(0, 10) !== v.inicio.slice(0, 10);
  return hhmm(v.inicio) + "–" + hhmm(v.fin) + (cruza ? " (+1)" : "");
}

function partesDia(iso, indice) {
  const d = fecha(iso + "T12:00");
  if (!d) return { nombre: "—", fecha: "" };
  return {
    nombre: indice === 0 ? "Hoy" : indice === 1 ? "Mañana" : DIAS[d.getDay()],
    fecha: d.getDate() + " " + MESES_CORTOS[d.getMonth()],
  };
}

function renderDias(d) {
  const dias = d.pique.dias || [];
  const lunaPorFecha = {};
  (d.luna.dias || []).forEach((l) => { lunaPorFecha[l.fecha] = l; });

  const mejorDia = dias.reduce(
    (a, x) => (!a || x.maximo > a.maximo ? x : a), null);

  $("#dias-cards").innerHTML = dias.map((x, i) => {
    const col = colorPuntaje(x.maximo);
    const esMejor = mejorDia && x.fecha === mejorDia.fecha;
    const ventana = rangoVentana(x.ventana);
    const pd = partesDia(x.fecha, i);
    return '<div class="dia-card' + (esMejor ? " mejor" : "") +
      '" style="--c:' + col + '">' +
      (esMejor ? '<span class="badge">mejor día</span>' : "") +
      '<div class="dia-nombre">' + esc(pd.nombre) + "</div>" +
      '<div class="dia-fecha">' + esc(pd.fecha) + "</div>" +
      '<div class="dia-score" style="color:' + col + '">' + x.maximo + "</div>" +
      '<div class="dia-label">' + esc(x.etiqueta) + "</div>" +
      '<div class="dia-ventana">' + esc(ventana) + "</div>" +
      '<div class="dia-meta">' + num(x.viento_max) + " km/h · " +
      num(x.lluvia_total, 1) + " mm</div>" +
      "</div>";
  }).join("");

  $("#sello-dias").textContent = mejorDia
    ? "mejor: " + diaCorto(mejorDia.fecha + "T12:00") + " (" +
      mejorDia.maximo + ")"
    : "";

  const filas = ["<thead><tr><th>Día</th><th>Pique</th><th>Mejor ventana</th>" +
    "<th>Viento</th><th>Lluvia</th><th>Temp.</th><th>Luna</th></tr></thead>"];
  let cuerpo = "<tbody>";
  dias.forEach((x, i) => {
    const l = lunaPorFecha[x.fecha];
    const col = colorPuntaje(x.maximo);
    cuerpo += "<tr>" +
      '<td class="fuerte">' + esc(nombreDia(x.fecha, i)) + "</td>" +
      '<td><div class="barra-pique"><div class="pista"><div class="relleno" ' +
        'style="width:' + x.maximo + "%;background:" + col + '"></div></div>' +
        '<span class="numero">' + x.maximo + "</span></div></td>" +
      '<td class="fuerte">' + esc(rangoVentana(x.ventana)) + "</td>" +
      "<td>" + num(x.viento_max) + " km/h</td>" +
      '<td class="' + (x.lluvia_total > 1 ? "" : "debil") + '">' +
        num(x.lluvia_total, 1) + " mm</td>" +
      "<td>" + num(x.tmin) + "° / " + num(x.tmax) + "°</td>" +
      "<td>" + (l ? esc(l.fase.nombre.replace("Luna ", "")) : "—") + "</td>" +
      "</tr>";
  });
  cuerpo += "</tbody>";
  $("#tabla-dias").innerHTML = filas.join("") + cuerpo;
}

/* ------------------------------------------------------------------ agua */

function renderAgua(d) {
  const a = d.agua || {};
  const est = a.estado || {};
  const vacio = !(a.curva || []).length;

  if (sinDatosAgua(a, vacio)) return;

  if (a.tipo === "marea") {
    const fichas = [];
    fichas.push(ficha("Altura",
      est.altura != null ? num(est.altura, 2) + " m" : "—",
      sentidoTexto(est.sentido)));
    fichas.push(ficha("Correntada",
      est.correntada != null ? num(est.correntada) + "%" : "—",
      est.correntada_texto || ""));
    if (est.proxima) {
      const min = Math.round((fecha(est.proxima.t) - new Date()) / 60000);
      fichas.push(ficha(
        est.proxima.tipo === "pleamar" ? "Próxima pleamar" : "Próxima bajamar",
        hhmm(est.proxima.t) + " (" + num(est.proxima.altura, 2) + " m)",
        "en " + min + " min"));
    }
    $("#agua-fichas").innerHTML = fichas.join("");
    dibujarMarea(a.curva || [], a.dias || {});
    tablaMarea(a.dias || {});
  } else if (a.tipo === "rio") {
    const fichas = [];
    fichas.push(ficha("Caudal",
      est.caudal != null ? miles(est.caudal) + " m³/s" : "—",
      est.nivel_texto || ""));
    fichas.push(ficha("Corriente",
      est.indice != null ? num(est.indice) + "%" : "—",
      est.indice_texto || ""));
    fichas.push(ficha("Tendencia", est.tendencia_texto || "—",
      est.tendencia != null
        ? (est.tendencia > 0 ? "+" : "") + num(est.tendencia * 100, 0) +
          "% en 3 días"
        : ""));
    if (est.pico) {
      fichas.push(ficha("Pico previsto", miles(est.pico.caudal) + " m³/s",
        diaCorto(est.pico.t) + " " + hhmm(est.pico.t)));
    }
    $("#agua-fichas").innerHTML = fichas.join("");
    dibujarRio(a.curva || [], a.base);
    tablaRio(a.dias || {});
  } else {
    const fichas = [];
    fichas.push(ficha("Nivel",
      est.nivel != null ? (est.nivel > 0 ? "+" : "") + num(est.nivel) + "%"
        : "—",
      (est.nivel_texto || "—") + " · " + (est.tendencia_texto || "")));
    fichas.push(ficha("Batido",
      est.batido != null ? num(est.batido) + "%" : "—",
      est.batido_texto || ""));
    fichas.push(ficha("Viento",
      est.viento != null ? num(est.viento) + " km/h" : "—",
      rumbo(est.dir), flecha(est.dir)));
    if (est.pico) {
      fichas.push(ficha("Pico de batido", num(est.pico.batido) + "%",
        diaCorto(est.pico.t) + " " + hhmm(est.pico.t)));
    }
    $("#agua-fichas").innerHTML = fichas.join("");
    dibujarNivel(a.curva || []);
    tablaNivel(a.dias || {});
  }

  $("#sello-agua").textContent = a.fuente || "";
  $("#agua-leyenda").innerHTML = (a.leyenda || []).map((l) =>
    '<span><i class="punto ' + esc(l.clase) + '"></i>' +
    esc(l.texto) + "</span>").join("");
  $("#agua-nota").textContent = a.nota || "";
}

function sinDatosAgua(a, vacio) {
  if (!vacio && !a.error) return false;
  const mensaje = a.error || "No hay datos del agua para este punto.";
  $("#agua-fichas").innerHTML = '<div class="sin-datos"><strong>' +
    "No pude traer los datos del agua.</strong><span>" + esc(mensaje) +
    "</span><span>Tocá «Actualizar» en un rato. El resto del tablero no se " +
    "ve afectado.</span></div>";
  $("#agua-grafico").innerHTML = "";
  $("#agua-leyenda").innerHTML = "";
  $("#agua-tabla").innerHTML = "";
  $("#agua-nota").textContent = "";
  $("#sello-agua").textContent = a.fuente || "";
  return true;
}

function tablaMarea(dias) {
  const filas = ["<thead><tr><th>Día</th><th>Pleamares</th><th>Bajamares</th>" +
    "<th>Amplitud</th></tr></thead>"];
  let cuerpo = "<tbody>";
  Object.keys(dias).sort().forEach((k) => {
    const dia = dias[k];
    const ple = dia.eventos.filter((e) => e.tipo === "pleamar")
      .map((e) => hhmm(e.t) + " (" + num(e.altura, 2) + ")").join(" · ");
    const baj = dia.eventos.filter((e) => e.tipo === "bajamar")
      .map((e) => hhmm(e.t) + " (" + num(e.altura, 2) + ")").join(" · ");
    cuerpo += '<tr><td class="fuerte">' + esc(diaCorto(k + "T12:00")) +
      "</td><td>" + esc(ple || "—") + "</td><td>" + esc(baj || "—") +
      '</td><td class="debil">' + num(dia.amplitud, 2) + " m</td></tr>";
  });
  cuerpo += "</tbody>";
  $("#agua-tabla").innerHTML = filas.join("") + cuerpo;
}

function tablaRio(dias) {
  const filas = ["<thead><tr><th>Día</th><th>Caudal medio</th>" +
    "<th>Mín–máx</th><th>Nivel</th></tr></thead>"];
  let cuerpo = "<tbody>";
  Object.keys(dias).sort().forEach((k) => {
    const dia = dias[k];
    let rango = "—";
    if (dia.min != null && dia.max != null) {
      // Los días pasados vienen con mínimo y máximo iguales.
      rango = (dia.min === dia.max) ? miles(dia.min)
        : miles(dia.min) + "–" + miles(dia.max);
    }
    cuerpo += '<tr><td class="fuerte">' + esc(diaCorto(k + "T12:00")) +
      '</td><td class="fuerte">' + miles(dia.caudal) + " m³/s</td>" +
      '<td class="debil">' + rango + "</td>" +
      "<td>" + esc(dia.nivel_texto || "—") + "</td></tr>";
  });
  cuerpo += "</tbody>";
  $("#agua-tabla").innerHTML = filas.join("") + cuerpo;
}

function tablaNivel(dias) {
  const filas = ["<thead><tr><th>Día</th><th>Nivel medio</th>" +
    "<th>Batido máx.</th><th>Viento máx.</th><th>Dirección</th></tr></thead>"];
  let cuerpo = "<tbody>";
  Object.keys(dias).sort().forEach((k) => {
    const dia = dias[k];
    cuerpo += '<tr><td class="fuerte">' + esc(diaCorto(k + "T12:00")) +
      '</td><td class="fuerte">' +
      (dia.nivel > 0 ? "+" : "") + num(dia.nivel) + "%</td>" +
      '<td class="debil">' + num(dia.batido) + "%</td>" +
      "<td>" + num(dia.viento_max) + " km/h</td>" +
      '<td class="debil">' + esc(rumbo(dia.dir)) + "</td></tr>";
  });
  cuerpo += "</tbody>";
  $("#agua-tabla").innerHTML = filas.join("") + cuerpo;
}

/* --------------------------------------------------------------- gráficos */

function dibujarMarea(curva, dias) {
  const caja = $("#agua-grafico");
  if (!curva || curva.length < 4) {
    caja.innerHTML = '<p class="nota">Sin datos de marea.</p>';
    return;
  }
  const W = 900, H = 260, ML = 38, MR = 12, MT = 16, MB = 46;
  const ancho = W - ML - MR, alto = H - MT - MB;

  const alturas = curva.map((p) => p.altura);
  let min = Math.min(...alturas), max = Math.max(...alturas);
  const margen = Math.max(0.08, (max - min) * 0.15);
  min -= margen; max += margen;

  const t0 = fecha(curva[0].t).getTime();
  const t1 = fecha(curva[curva.length - 1].t).getTime();
  const x = (tm) => ML + ((tm - t0) / (t1 - t0)) * ancho;
  const y = (h) => MT + alto - ((h - min) / (max - min)) * alto;
  const yCorr = (v) => MT + alto - (v / 100) * (alto * 0.32);

  let d = "";
  curva.forEach((p, i) => {
    d += (i ? "L" : "M") + x(fecha(p.t).getTime()).toFixed(1) + " " +
         y(p.altura).toFixed(1) + " ";
  });
  const area = d + "L" + x(t1).toFixed(1) + " " + (MT + alto) +
    " L" + x(t0).toFixed(1) + " " + (MT + alto) + " Z";

  let corr = "";
  curva.forEach((p, i) => {
    corr += (i ? "L" : "M") + x(fecha(p.t).getTime()).toFixed(1) + " " +
      yCorr(p.correntada).toFixed(1) + " ";
  });

  // Marcas de pleamar/bajamar
  const marcas = [];
  Object.keys(dias).forEach((k) => {
    (dias[k].eventos || []).forEach((e) => {
      const tm = fecha(e.t).getTime();
      if (tm < t0 || tm > t1) return;
      marcas.push('<circle class="marca ' +
        (e.tipo === "pleamar" ? "pleamar" : "") +
        '" cx="' + x(tm).toFixed(1) + '" cy="' + y(e.altura).toFixed(1) +
        '" r="3.5"></circle>');
    });
  });

  let ejes = "";
  for (let i = 0; i <= 4; i++) {
    const val = min + ((max - min) * i) / 4;
    const yy = y(val);
    ejes += '<line class="eje" x1="' + ML + '" y1="' + yy.toFixed(1) +
      '" x2="' + (W - MR) + '" y2="' + yy.toFixed(1) + '"></line>' +
      '<text class="texto-eje" x="' + (ML - 6) + '" y="' + (yy + 3).toFixed(1) +
      '" text-anchor="end">' + num(val, 2) + "</text>";
  }
  for (let h = 0; h <= 48; h += 3) {
    const tm = t0 + h * 3600 * 1000;
    if (tm > t1) break;
    const et = new Date(tm);
    ejes += '<text class="texto-eje" x="' + x(tm).toFixed(1) + '" y="' +
      (H - MB + 18) + '" text-anchor="middle">' + hhmm(et.toISOString()) +
      "</text>";
    if (et.getHours() === 0) {
      ejes += '<text class="texto-eje" x="' + x(tm).toFixed(1) + '" y="' +
        (H - MB + 32) + '" text-anchor="middle" fill="#8fa8bb">' +
        diaCorto(et.toISOString()) + "</text>";
    }
  }

  const ahoraX = x(Date.now());
  const lineaAhora = (Date.now() > t0 && Date.now() < t1)
    ? '<line class="ahora-linea" x1="' + ahoraX.toFixed(1) + '" y1="' + MT +
      '" x2="' + ahoraX.toFixed(1) + '" y2="' + (MT + alto) + '"></line>' : "";

  caja.innerHTML =
    '<svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" ' +
    'role="img" aria-label="Altura de la marea y correntada">' +
    "<defs><linearGradient id=\"degradadoAltura\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\">" +
    '<stop offset="0%" stop-color="#3fb8e0" stop-opacity="0.35"></stop>' +
    '<stop offset="100%" stop-color="#3fb8e0" stop-opacity="0.02"></stop>' +
    "</linearGradient></defs>" +
    ejes + lineaAhora + marcas.join("") +
    '<path class="area" d="' + area + '"></path>' +
    '<path class="linea-altura" d="' + d + '"></path>' +
    '<path class="linea-corriente" d="' + corr + '"></path>' +
    "</svg>";
}

function dibujarRio(curva, base) {
  const caja = $("#agua-grafico");
  if (!curva || curva.length < 4) {
    caja.innerHTML = '<p class="nota">Sin datos de caudal.</p>';
    return;
  }
  const W = 900, H = 260, ML = 54, MR = 12, MT = 16, MB = 46;
  const ancho = W - ML - MR, alto = H - MT - MB;

  const valores = curva.map((p) => p.caudal);
  if (base) valores.push(base);
  let min = Math.min(...valores), max = Math.max(...valores);
  // Con caudales de miles de m³/s un margen chico deja la curva pegada al
  // borde: se usa un porcentaje del rango, pero nunca menos de 300 m³/s.
  const margen = Math.max(300, (max - min) * 0.15);
  min = Math.max(0, min - margen);
  max += margen;

  const t0 = fecha(curva[0].t).getTime();
  const t1 = fecha(curva[curva.length - 1].t).getTime();
  const x = (tm) => ML + ((tm - t0) / (t1 - t0)) * ancho;
  const y = (q) => MT + alto - ((q - min) / (max - min)) * alto;

  let d = "";
  curva.forEach((p, i) => {
    d += (i ? "L" : "M") + x(fecha(p.t).getTime()).toFixed(1) + " " +
         y(p.caudal).toFixed(1) + " ";
  });
  const area = d + "L" + x(t1).toFixed(1) + " " + (MT + alto) +
    " L" + x(t0).toFixed(1) + " " + (MT + alto) + " Z";

  let ejes = "";
  for (let i = 0; i <= 4; i++) {
    const val = min + ((max - min) * i) / 4;
    const yy = y(val);
    ejes += '<line class="eje" x1="' + ML + '" y1="' + yy.toFixed(1) +
      '" x2="' + (W - MR) + '" y2="' + yy.toFixed(1) + '"></line>' +
      '<text class="texto-eje" x="' + (ML - 6) + '" y="' + (yy + 3).toFixed(1) +
      '" text-anchor="end">' + Math.round(val / 1000) + " mil</text>";
  }
  for (let h = 0; h < 24 * 9; h += 12) {
    const tm = t0 + h * 3600 * 1000;
    if (tm > t1) break;
    const et = fecha(new Date(tm));
    ejes += '<text class="texto-eje" x="' + x(tm).toFixed(1) + '" y="' +
      (H - MB + 18) + '" text-anchor="middle">' + hhmm(et.toISOString()) +
      "</text>";
    if (et.getHours() === 0) {
      ejes += '<text class="texto-eje" x="' + x(tm).toFixed(1) + '" y="' +
        (H - MB + 32) + '" text-anchor="middle" fill="#8fa8bb">' +
        diaCorto(et.toISOString()) + "</text>";
    }
  }

  // La mediana de los últimos 30 días: la referencia de "normal".
  let mediana = "";
  if (base) {
    const yb = y(base);
    mediana = '<line class="linea-mediana" x1="' + ML + '" y1="' + yb.toFixed(1) +
      '" x2="' + (W - MR) + '" y2="' + yb.toFixed(1) + '"></line>' +
      '<text class="texto-eje" x="' + (W - MR - 4) + '" y="' + (yb - 5).toFixed(1) +
      '" text-anchor="end">mediana</text>';
  }

  const ahoraX = x(Date.now());
  const lineaAhora = (Date.now() > t0 && Date.now() < t1)
    ? '<line class="ahora-linea" x1="' + ahoraX.toFixed(1) + '" y1="' + MT +
      '" x2="' + ahoraX.toFixed(1) + '" y2="' + (MT + alto) + '"></line>' : "";

  caja.innerHTML =
    '<svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" ' +
    'role="img" aria-label="Caudal del río y su mediana">' +
    "<defs><linearGradient id=\"degradadoAltura\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\">" +
    '<stop offset="0%" stop-color="#3fb8e0" stop-opacity="0.35"></stop>' +
    '<stop offset="100%" stop-color="#3fb8e0" stop-opacity="0.02"></stop>' +
    "</linearGradient></defs>" +
    ejes + lineaAhora + mediana +
    '<path class="area" d="' + area + '"></path>' +
    '<path class="linea-altura" d="' + d + '"></path>' +
    "</svg>";
}

function dibujarNivel(curva) {
  const caja = $("#agua-grafico");
  if (!curva || curva.length < 4) {
    caja.innerHTML = '<p class="nota">Sin datos de nivel.</p>';
    return;
  }
  const W = 900, H = 260, ML = 44, MR = 12, MT = 16, MB = 46;
  const ancho = W - ML - MR, alto = H - MT - MB;

  // Nivel y batido son porcentajes: comparten eje, con el cero marcado.
  const valores = curva.map((p) => p.nivel).concat([0]);
  let min = Math.min(...valores), max = Math.max(...valores);
  const margen = Math.max(12, (max - min) * 0.2);
  min = Math.max(-100, min - margen);
  max = Math.min(100, max + margen);
  if (max - min < 20) { min -= 10; max += 10; }

  const t0 = fecha(curva[0].t).getTime();
  const t1 = fecha(curva[curva.length - 1].t).getTime();
  const x = (tm) => ML + ((tm - t0) / (t1 - t0)) * ancho;
  const y = (v) => MT + alto - ((v - min) / (max - min)) * alto;

  let d = "";
  curva.forEach((p, i) => {
    d += (i ? "L" : "M") + x(fecha(p.t).getTime()).toFixed(1) + " " +
         y(p.nivel).toFixed(1) + " ";
  });
  const y0 = y(0);
  const area = d + "L" + x(t1).toFixed(1) + " " + y0.toFixed(1) +
    " L" + x(t0).toFixed(1) + " " + y0.toFixed(1) + " Z";

  let batido = "";
  curva.forEach((p, i) => {
    batido += (i ? "L" : "M") + x(fecha(p.t).getTime()).toFixed(1) + " " +
      y(p.batido).toFixed(1) + " ";
  });

  let ejes = "";
  for (let i = 0; i <= 4; i++) {
    const val = min + ((max - min) * i) / 4;
    const yy = y(val);
    ejes += '<line class="eje" x1="' + ML + '" y1="' + yy.toFixed(1) +
      '" x2="' + (W - MR) + '" y2="' + yy.toFixed(1) + '"></line>' +
      '<text class="texto-eje" x="' + (ML - 6) + '" y="' + (yy + 3).toFixed(1) +
      '" text-anchor="end">' + Math.round(val) + "%</text>";
  }
  for (let h = 0; h <= 48; h += 6) {
    const tm = t0 + h * 3600 * 1000;
    if (tm > t1) break;
    const et = new Date(tm);
    ejes += '<text class="texto-eje" x="' + x(tm).toFixed(1) + '" y="' +
      (H - MB + 18) + '" text-anchor="middle">' + hhmm(et.toISOString()) +
      "</text>";
    if (et.getHours() === 0) {
      ejes += '<text class="texto-eje" x="' + x(tm).toFixed(1) + '" y="' +
        (H - MB + 32) + '" text-anchor="middle" fill="#8fa8bb">' +
        diaCorto(et.toISOString()) + "</text>";
    }
  }

  const ahoraX = x(Date.now());
  const lineaAhora = (Date.now() > t0 && Date.now() < t1)
    ? '<line class="ahora-linea" x1="' + ahoraX.toFixed(1) + '" y1="' + MT +
      '" x2="' + ahoraX.toFixed(1) + '" y2="' + (MT + alto) + '"></line>' : "";

  caja.innerHTML =
    '<svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" ' +
    'role="img" aria-label="Nivel del agua en la costa y batido">' +
    "<defs><linearGradient id=\"degradadoAltura\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\">" +
    '<stop offset="0%" stop-color="#3fb8e0" stop-opacity="0.35"></stop>' +
    '<stop offset="100%" stop-color="#3fb8e0" stop-opacity="0.02"></stop>' +
    "</linearGradient></defs>" +
    ejes + lineaAhora +
    '<line class="linea-cero" x1="' + ML + '" y1="' + y0.toFixed(1) +
    '" x2="' + (W - MR) + '" y2="' + y0.toFixed(1) + '"></line>' +
    '<path class="area" d="' + area + '"></path>' +
    '<path class="linea-altura" d="' + d + '"></path>' +
    '<path class="linea-batido" d="' + batido + '"></path>' +
    "</svg>";
}

/* ------------------------------------------------------------------ luna */

function renderLuna(d) {
  const l = d.luna.actual;
  const r = 46;
  $("#luna-dibujo").innerHTML = dibujoLuna(l.angulo, r);

  $("#luna-datos").innerHTML =
    '<div class="nombre">' + esc(l.nombre) + "</div>" +
    "<dl>" +
    "<dt>Iluminada</dt><dd>" + num(l.iluminacion * 100) + " %</dd>" +
    "<dt>Edad</dt><dd>" + num(l.edad_dias, 1) + " días</dd>" +
    "<dt>Fuerza</dt><dd>" + (l.fuerza > 0.75 ? "alta"
      : l.fuerza > 0.4 ? "media" : "baja") + "</dd>" +
    "<dt>Distancia</dt><dd>" + num(l.distancia_km) + " km</dd>" +
    "</dl>";

  const prox = (d.luna.proximas || []).map((p) =>
    '<div class="fase"><span>' + esc(p.tipo) + "</span><span>" +
    esc(diaCorto(p.t)) + " " + esc(hhmm(p.t)) + "</span></div>").join("");
  $("#luna-proximas").innerHTML = '<div class="rotulo">Próximas fases</div>' +
    prox;

  const hoy = (d.luna.dias || [])[0];
  if (hoy && hoy.periodos && hoy.periodos.length) {
    $("#solunar").innerHTML = hoy.periodos.map((p) => {
      const vieneDeAyer = p.inicio.slice(0, 10) < hoy.fecha;
      const etiquetaHora = (vieneDeAyer ? "desde ayer " + hhmm(p.inicio)
        : hhmm(p.inicio)) + " – " + hhmm(p.fin);
      return '<div class="tramo ' + (p.tipo === "mayor" ? "mayor" : "menor") +
      '"><div class="tipo">' + (p.tipo === "mayor" ? "Período mayor" :
        "Período menor") + "</div>" +
      '<div class="hora">' + esc(etiquetaHora) + "</div>" +
      '<div class="causa">' + esc(p.causa) + "</div></div>";
    }).join("");
  } else {
    $("#solunar").innerHTML = '<p class="nota">Sin datos.</p>';
  }

  const filas = ["<thead><tr><th>Día</th><th>Sale luna</th><th>Se pone</th>" +
    "<th>Tránsito</th><th>Sale sol</th><th>Se pone</th><th>Fase</th></tr></thead>"];
  let cuerpo = "<tbody>";
  (d.luna.dias || []).forEach((x) => {
    cuerpo += '<tr><td class="fuerte">' + esc(diaCorto(x.fecha + "T12:00")) +
      "</td><td>" + esc(hhmm(x.salida_luna)) + "</td><td>" +
      esc(hhmm(x.puesta_luna)) + '</td><td class="debil">' +
      esc(hhmm(x.transito)) + "</td><td>" + esc(hhmm(x.salida_sol)) +
      "</td><td>" + esc(hhmm(x.puesta_sol)) + "</td><td>" +
      esc(x.fase.nombre.replace("Luna ", "")) + "</td></tr>";
  });
  cuerpo += "</tbody>";
  $("#tabla-luna").innerHTML = filas.join("") + cuerpo;
}

function dibujoLuna(angulo, r) {
  const rad = (angulo * Math.PI) / 180;
  const k = (1 - Math.cos(rad)) / 2;
  const rx = Math.abs(Math.cos(rad)) * r;
  const creciente = angulo < 180;
  const s = r * 2 + 20;
  const cx = s / 2, cy = s / 2;

  const arcoExterno = creciente ? 1 : 0;
  const arcoInterno = creciente ? (k > 0.5 ? 1 : 0) : (k > 0.5 ? 0 : 1);

  const camino = "M" + cx + " " + (cy - r) +
    " A" + r + " " + r + " 0 0 " + arcoExterno + " " + cx + " " + (cy + r) +
    " A" + rx.toFixed(2) + " " + r + " 0 0 " + arcoInterno + " " + cx + " " +
    (cy - r) + " Z";

  return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 ' + s + " " +
    s + '" role="img" aria-label="Fase lunar">' +
    '<circle cx="' + cx + '" cy="' + cy + '" r="' + r +
    '" fill="#16293a" stroke="#26445c" stroke-width="1"></circle>' +
    '<path d="' + camino + '" fill="#e8eef4"></path>' +
    '<circle cx="' + cx + '" cy="' + cy + '" r="' + r +
    '" fill="none" stroke="#26445c" stroke-width="1"></circle>' +
    "</svg>";
}

/* --------------------------------------------------------------- enlaces */

function renderEnlaces(d) {
  $("#enlaces").innerHTML = (d.enlaces || []).map((e) =>
    '<a href="' + esc(e.url) + '" target="_blank" rel="noopener">' +
    esc(e.titulo) + " ↗</a>").join("");
}

function renderDiagnostico(d) {
  const partes = [];
  partes.push(d._estatico || d._origen === "github"
    ? "archivo estático de GitHub Pages" : "servidor local");
  partes.push("actualizado " + hhmm(d.generado));
  if (d.clima.modelos) partes.push("modelos: " + d.clima.modelos.join(" + "));
  if (d.errores && d.errores.length) {
    partes.push("avisos: " + d.errores.join(" · "));
  }
  $("#diagnostico").textContent = partes.join(" · ");
  $("#pie-fuentes").textContent =
    "Datos: Open-Meteo (ECMWF/GFS)" +
    (d.agua.tipo === "marea" ? ", tide-forecast.com" : "") +
    (d.agua.tipo === "rio" ? ", GloFAS (Copernicus)" : "") +
    ", cálculo astronómico propio. Generado " + hhmm(d.generado) + " hs.";
}

/* ---------------------------------------------------------- pesos y especie */

function renderEspecies(d) {
  const sel = $("#especie");
  const especies = d.pique.especies || {};
  sel.innerHTML = Object.keys(especies).map((k) =>
    '<option value="' + esc(k) + '">' + esc(especies[k]) + "</option>").join("");
  sel.value = d.pique.especie;
  sel.disabled = false;
  sel.title = d._estatico
    ? "Elegí la especie: los datos publicados traen el cálculo de cada una."
    : "";
}

/* El cálculo personal vive solo en este dispositivo: no pisa el del
   sistema y se puede usar también en la versión publicada. */
const CLAVE_PESOS_PERSONALES = "pesca.pesos-personales.";

function leerPesosPersonales(lugar = estado.lugar) {
  try {
    const crudo = localStorage.getItem(CLAVE_PESOS_PERSONALES + lugar);
    if (!crudo) return null;
    const pesos = JSON.parse(crudo);
    if (!pesos || typeof pesos !== "object" || Array.isArray(pesos)) {
      return null;
    }
    return pesos;
  } catch (e) {
    return null;
  }
}

function guardarPesosPersonales(pesos) {
  try {
    localStorage.setItem(CLAVE_PESOS_PERSONALES + estado.lugar,
      JSON.stringify(pesos));
    return true;
  } catch (e) {
    return false;
  }
}

function etiquetaDePuntaje(p) {
  if (p >= 78) return { etiqueta: "Muy bueno", consejo: "Andá seguro" };
  if (p >= 64) return { etiqueta: "Bueno", consejo: "Vale la pena" };
  if (p >= 50) return { etiqueta: "Regular", consejo: "Probá un rato" };
  if (p >= 36) return { etiqueta: "Flojo", consejo: "Cuesta" };
  return { etiqueta: "Malo", consejo: "Mejor quedarse" };
}

function calcularPuntajePersonal(d) {
  const ahora = d && d.pique && d.pique.ahora;
  const guardados = leerPesosPersonales();
  if (!ahora || !guardados) return null;

  const factores = ahora.factores || [];
  const pesos = factores.map((factor) => {
    const propio = Number(guardados[factor.clave]);
    const peso = Number.isFinite(propio) && propio >= 0
      ? propio : Number(factor.peso) || 0;
    return { factor, peso };
  });
  const total = pesos.reduce((suma, x) => suma + x.peso, 0);
  if (!(total > 0)) return null;

  let suma = 0;
  pesos.forEach(({ factor, peso }) => {
    suma += 50 * (peso / total) * (Number(factor.valor) || 0);
  });
  const puntaje = Math.max(0, Math.min(100, Math.round(50 + suma)));
  const escala = etiquetaDePuntaje(puntaje);
  return {
    puntaje,
    etiqueta: escala.etiqueta,
    consejo: escala.consejo,
    cantidad: pesos.filter((x) => x.peso > 0).length,
  };
}

function renderPersonal(d) {
  const caja = $("#ahora-personal");
  if (!caja) return;
  const personal = calcularPuntajePersonal(d);
  const circulo = $("#aro-personal-valor");

  if (!personal) {
    caja.classList.add("vacio");
    $("#personal-puntaje").textContent = "--";
    $("#personal-etiqueta").textContent = "Sin cálculo";
    $("#personal-consejo").textContent =
      "Entrá a Cálculo y tocá «Calcular».";
    $("#personal-detalle").textContent = "";
    if (circulo) {
      circulo.style.stroke = "var(--tenue)";
      circulo.style.strokeDashoffset = "327";
    }
    return;
  }

  caja.classList.remove("vacio");
  $("#personal-puntaje").textContent = personal.puntaje;
  $("#personal-etiqueta").textContent = personal.etiqueta;
  $("#personal-consejo").textContent = personal.consejo;

  const sistema = Number(d.pique.ahora.puntaje);
  let detalle = "Con tus pesos · " + personal.cantidad + " factores";
  if (Number.isFinite(sistema)) {
    const diferencia = personal.puntaje - sistema;
    detalle += diferencia === 0
      ? " · igual al sistema"
      : " · " + (diferencia > 0 ? "+" : "−") + Math.abs(diferencia) +
        " pts vs. sistema";
  }
  $("#personal-detalle").textContent = detalle;

  if (circulo) {
    const vueltas = 327;
    circulo.style.stroke = colorPuntaje(personal.puntaje);
    circulo.style.strokeDashoffset =
      vueltas - (vueltas * personal.puntaje / 100);
  }
}

function renderPesos(d) {
  const ahora = d.pique.ahora || {};
  const guardados = d.pique.pesos || {};
  const personales = leerPesosPersonales();
  const valores = {};
  (ahora.factores || []).forEach((f) => { valores[f.clave] = f; });

  const filas = (d.pique.factores || []).map((f) => {
    const actual = valores[f.clave] || {};
    let peso = actual.peso != null
      ? Number(actual.peso) : Number(guardados[f.clave]) || 0;
    if (personales && personales[f.clave] != null) {
      const propio = Number(personales[f.clave]);
      if (Number.isFinite(propio) && propio >= 0) peso = propio;
    }
    return {
      clave: f.clave,
      nombre: actual.nombre || f.nombre,
      valor: Number(actual.valor) || 0,
      peso: peso,
      texto: actual.texto || "",
    };
  }).filter((f) => f.nombre);

  const caja = $("#pesos");
  if (!filas.length) {
    caja.innerHTML = '<p class="nota">Todavía no hay factores para mostrar.</p>';
    return;
  }

  const base = {};
  filas.forEach((f) => { base[f.clave] = Number(f.peso.toFixed(2)); });
  pesosEfectivos = Object.assign({}, base);

  const signo = (v, dec = 2) => {
    const n = Number(v) || 0;
    return (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n).toFixed(dec);
  };
  const clase = (v) => v > 0.2 ? "pos" : v < -0.2 ? "neg" : "neu";

  caja.innerHTML = filas.map((f) => {
    const v = Number(f.peso).toFixed(2);
    return '<div class="peso-fila" data-clave="' + esc(f.clave) + '">' +
      '<div class="peso-nombre"><span class="nombre">' + esc(f.nombre) +
      '</span><span class="texto">' + esc(f.texto) + "</span></div>" +
      '<span class="valor">' + signo(f.valor, 2) + "</span>" +
      '<span class="peso-num" data-peso="' + esc(f.clave) + '">' + v +
      "</span>" +
      '<span class="aporte neu" data-aporte="' + esc(f.clave) + '">—</span>' +
      '<input type="range" min="0" max="1" step="0.01" value="' + v +
      '" data-clave="' + esc(f.clave) + '" aria-label="Peso de ' +
      esc(f.nombre) + '">' +
      "</div>";
  }).join("");

  const actual = Number(ahora.puntaje);
  const elActual = $("#pesos-actual");
  if (elActual) elActual.textContent = isNaN(actual) ? "—" : actual;
  const elEtiqueta = $("#pesos-actual-etiqueta");
  if (elEtiqueta) elEtiqueta.textContent = ahora.etiqueta || "";

  const inputs = Array.from(document.querySelectorAll("#pesos input"));
  const porClave = {};
  filas.forEach((f) => { porClave[f.clave] = f; });

  function calcular() {
    const crudos = inputs.map((inp) => ({
      clave: inp.dataset.clave,
      peso: Math.max(0, Number(inp.value) || 0),
    }));
    const total = crudos.reduce((s, x) => s + x.peso, 0);
    const aportes = {};
    const terminos = [];
    let suma = 0;

    crudos.forEach((x) => {
      const f = porClave[x.clave];
      const norm = total > 0 ? x.peso / total : 0;
      const punto = 50 * norm * (f ? f.valor : 0);
      aportes[x.clave] = punto;
      suma += punto;
      terminos.push((punto < 0 ? " − " : " + ") +
                    Math.abs(punto).toFixed(1));
    });

    const preview = Math.max(0, Math.min(100, Math.round(50 + suma)));
    const elPreview = $("#pesos-preview");
    if (elPreview) elPreview.textContent = preview;
    const elCalculo = $("#pesos-calculo");
    if (elCalculo) {
      elCalculo.textContent = "50" + terminos.join("") + " = " + preview;
    }

    document.querySelectorAll("#pesos .peso-fila").forEach((fila) => {
      const punto = aportes[fila.dataset.clave] || 0;
      const et = fila.querySelector("[data-aporte]");
      if (et) {
        et.textContent = signo(punto, 1);
        et.className = "aporte " + clase(punto);
      }
    });

    const delta = preview - (isNaN(actual) ? preview : actual);
    const elDelta = $("#pesos-delta");
    if (elDelta) {
      elDelta.textContent = delta === 0
        ? "igual que el puntaje actual"
        : signo(delta, 0) + " pts vs. el actual";
      elDelta.className = "nota " +
        (delta > 0 ? "pos" : delta < 0 ? "neg" : "");
    }
  }

  function refrescarNumeros() {
    inputs.forEach((inp) => {
      const et = document.querySelector(
        '#pesos .peso-num[data-peso="' + inp.dataset.clave + '"]');
      if (et) et.textContent = Number(inp.value).toFixed(2);
    });
  }

  inputs.forEach((inp) => {
    inp.addEventListener("input", () => {
      refrescarNumeros();
      calcular();
    });
  });

  const reset = $("#reset-pesos");
  if (reset) {
    reset.onclick = () => {
      inputs.forEach((inp) => { inp.value = base[inp.dataset.clave]; });
      refrescarNumeros();
      calcular();
    };
  }

  const aplicar = $("#aplicar-pesos");
  if (aplicar) {
    aplicar.onclick = () => {
      const pesos = {};
      let total = 0;
      inputs.forEach((inp) => {
        const valor = Math.max(0, Number(inp.value) || 0);
        pesos[inp.dataset.clave] = valor;
        total += valor;
      });
      if (total <= 0) {
        avisar("Poné al menos un peso mayor que cero.");
        return;
      }
      if (!guardarPesosPersonales(pesos)) {
        avisar("No pude guardar tu cálculo en este dispositivo.");
        return;
      }
      renderPersonal(estado.datos);
      avisar("Listo: tu cálculo está en Ahora.");
    };
  }

  const fijo = !!d._estatico;
  const boton = $("#guardar-pesos");
  if (boton) {
    boton.disabled = fijo;
    boton.title = fijo
      ? "Guardar en el servidor solo funciona con el servidor local"
      : "";
  }

  calcular();
}

async function guardarPesos() {
  const pesos = {};
  document.querySelectorAll("#pesos input").forEach((inp) => {
    const valor = Number(inp.value);
    const base = pesosEfectivos[inp.dataset.clave];
    if (base == null || Math.abs(valor - base) > 0.001) {
      pesos[inp.dataset.clave] = valor;
    }
  });
  if (!Object.keys(pesos).length) {
    avisar("No cambiaste ningún peso todavía.");
    return;
  }
  const boton = $("#guardar-pesos");
  boton.disabled = true;
  try {
    const qs = "?lugar=" + encodeURIComponent(estado.lugar);
    const r = await fetch("api/pesos" + qs, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pesos }),
    });
    if (!r.ok) throw new Error("HTTP " + r.status);
    estado.horaSel = null;
    await cargar(false);
    avisar("Pesos guardados para " + LUGARES[estado.lugar].nombre);
  } catch (e) {
    avisar("No pude guardar los pesos: " + e.message);
  } finally {
    boton.disabled = !!(estado.datos && estado.datos._estatico);
  }
}

/* ------------------------------------------------ avisos, compartir, instalar */

let temporizadorAviso = null;

function avisar(texto) {
  let caja = $("#aviso");
  if (!caja) {
    caja = document.createElement("div");
    caja.id = "aviso";
    caja.className = "aviso";
    document.body.appendChild(caja);
  }
  caja.textContent = texto;
  caja.classList.add("visible");
  clearTimeout(temporizadorAviso);
  temporizadorAviso = setTimeout(() => caja.classList.remove("visible"), 4200);
}

function mensajeCompartir() {
  const d = estado.datos;
  const partes = ["🎣 Pesca en " +
    ((d && d.lugar && d.lugar.nombre) || LUGARES[estado.lugar].nombre)];
  if (d) {
    const a = d.pique.ahora;
    const agua = d.agua.estado || {};
    const l = d.luna.actual;
    partes.push("Ahora: " + a.puntaje + "/100 (" + a.etiqueta + ")");
    const mejor = (d.pique.ventanas || [])[0];
    if (mejor) {
      partes.push("Mejor momento: " + diaLargo(mejor.inicio) + " " +
        hhmm(mejor.inicio) + "–" + hhmm(mejor.fin) + " (" +
        mejor.puntaje + "/100)");
    }
    if (d.agua.tipo === "marea" && agua.altura != null) {
      partes.push("Marea: " + sentidoTexto(agua.sentido) + " " +
        num(agua.altura, 2) + " m · correntada " + num(agua.correntada) + "%");
    } else if (d.agua.tipo === "rio" && agua.caudal != null) {
      partes.push("Río: " + miles(agua.caudal) + " m³/s (" +
        (agua.nivel_texto || "") + ")");
    } else if (d.agua.tipo === "laguna" && agua.nivel != null) {
      partes.push("Laguna: nivel " + num(agua.nivel) + "% (" +
        (agua.nivel_texto || "") + ") · batido " + num(agua.batido) + "%");
    }
    partes.push("Luna: " + l.nombre.toLowerCase() + ", " +
      num(l.iluminacion * 100) + "%");
  }
  return partes.join("\n");
}

async function compartir() {
  const url = location.origin + location.pathname +
    "?lugar=" + encodeURIComponent(estado.lugar);
  const texto = mensajeCompartir();
  const titulo = "Pesca en " + LUGARES[estado.lugar].nombre;
  if (navigator.share) {
    try {
      await navigator.share({ title: titulo, text: texto, url });
      return;
    } catch (e) {
      if (e && e.name === "AbortError") return;
    }
  }
  const wa = "https://wa.me/?text=" +
    encodeURIComponent(texto + "\n\n" + url);
  const ventana = window.open(wa, "_blank", "noopener");
  if (!ventana) {
    navigator.clipboard.writeText(texto + "\n" + url)
      .then(() => avisar("Copiado: pegalo en WhatsApp"))
      .catch(() => avisar("Abrí WhatsApp y pegá el link: " + url));
  }
}

let instalacion = null;

function esIOS() {
  return /iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
}

function yaInstalada() {
  return window.matchMedia("(display-mode: standalone)").matches ||
    window.navigator.standalone === true;
}

function prepararInstalacion() {
  const boton = $("#instalar");
  if (!boton) return;
  if (yaInstalada()) {
    boton.classList.add("oculto");
    return;
  }
  // El aviso automático de Chrome no siempre llega. Mostramos el botón
  // igual para poder explicar cómo instalarla desde el menú.
  boton.classList.remove("oculto");

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    instalacion = e;
    boton.classList.remove("oculto");
  });

  window.addEventListener("appinstalled", () => {
    instalacion = null;
    boton.classList.add("oculto");
    avisar("Listo, ya quedó instalada en el celular");
  });

  // En iPhone no hay aviso automático: hay que explicarlo
  if (esIOS()) boton.dataset.ios = "1";

  boton.addEventListener("click", async () => {
    if (instalacion) {
      instalacion.prompt();
      const eleccion = await instalacion.userChoice;
      if (eleccion && eleccion.outcome === "accepted") {
        boton.classList.add("oculto");
      }
      instalacion = null;
      return;
    }
    if (boton.dataset.ios) {
      avisar("En iPhone: tocá Compartir ↑ y después «Agregar a inicio»");
      return;
    }
    avisar("Abrí el menú del navegador (⋮) y elegí «Instalar app». " +
           "Si ya hay un ícono viejo, quitalo primero.");
  });
}

let recargandoPorActualizacion = false;

/* La app vieja no se entera sola de que hay una versión nueva. Cuando el
   service worker nuevo toma el control, recargamos una sola vez. */
function recargarPorActualizacion() {
  if (recargandoPorActualizacion) return;
  let ultima = 0;
  try {
    ultima = Number(sessionStorage.getItem("pesca.recarga-sw")) || 0;
  } catch (e) {
    // Sin sessionStorage recargamos igual.
  }
  if (Date.now() - ultima < 15000) return;
  recargandoPorActualizacion = true;
  try {
    sessionStorage.setItem("pesca.recarga-sw", String(Date.now()));
  } catch (e) {
    // Seguimos con la recarga.
  }
  location.reload();
}

function registrarServiceWorker() {
  if (!("serviceWorker" in navigator)) return;
  const estabaControlada = !!navigator.serviceWorker.controller;
  let registro = null;

  const buscarActualizacion = () => {
    if (registro) registro.update().catch(() => {});
  };

  const arrancar = async () => {
    try {
      registro = await navigator.serviceWorker.register("sw.js", {
        scope: "./",
        updateViaCache: "none",
      });
      buscarActualizacion();
      setInterval(buscarActualizacion, 30 * 60 * 1000);
      document.addEventListener("visibilitychange", () => {
        if (!document.hidden) buscarActualizacion();
      });
      if (estabaControlada) {
        navigator.serviceWorker.addEventListener(
          "controllerchange", recargarPorActualizacion);
      }
    } catch (e) {
      // Sin service worker la app sigue andando en línea.
    }
  };

  if (document.readyState === "complete") arrancar();
  else window.addEventListener("load", arrancar, { once: true });
}

/* Compara la versión local con la que está publicada en el service worker. */
let actualizandoApp = false;

function permitirActualizacionAutomatica() {
  try {
    const clave = "pesca.actualizacion-auto";
    const ultima = Number(sessionStorage.getItem(clave)) || 0;
    if (Date.now() - ultima < 5 * 60 * 1000) return false;
    sessionStorage.setItem(clave, String(Date.now()));
  } catch (e) {
    // Sin sessionStorage seguimos; el chequeo de versión evita el bucle.
  }
  return true;
}

/* Actualización automática: recarga la app para que el service worker nuevo
   sirva el HTML y el JavaScript publicados. El botón manual, en cambio, hace
   una limpieza profunda: desregistra el service worker y borra las cachés.
   Eso último solo se hace con internet comprobado, para no dejar la app sin
   funcionamiento sin señal. */
async function actualizarApp(automatico) {
  if (actualizandoApp) return;
  if (!navigator.onLine) {
    if (!automatico) {
      avisar("Necesitás internet para buscar la actualización.");
    }
    return;
  }
  const url = new URL(location.href);
  url.searchParams.set("actualizar", String(Date.now()));
  actualizandoApp = true;
  const boton = $("#actualizar-app");
  if (boton) {
    boton.disabled = true;
    boton.textContent = "Actualizando…";
  }
  if (automatico) {
    location.replace(url.toString());
    return;
  }
  // La limpieza profunda solo después de comprobar que hay red de verdad.
  try {
    const prueba = await fetch("index.html?ver=" + Date.now(), {
      cache: "no-store",
    });
    if (!prueba.ok) throw new Error("HTTP " + prueba.status);
  } catch (e) {
    actualizandoApp = false;
    if (boton) {
      boton.disabled = false;
      boton.textContent = "Actualizar app";
    }
    avisar("No pude conectar. Probá de nuevo cuando tengas internet.");
    return;
  }
  try {
    if ("serviceWorker" in navigator) {
      const registros = await navigator.serviceWorker.getRegistrations();
      await Promise.all(registros.map((registro) =>
        registro.unregister().catch(() => false)));
    }
  } catch (e) {
    // Aunque no se pueda desregistrar, probamos la recarga limpia.
  }
  try {
    const claves = await caches.keys();
    await Promise.all(claves.map((clave) => caches.delete(clave)));
  } catch (e) {
    // Sin Cache Storage la recarga igual sirve.
  }
  location.replace(url.toString());
}

async function mostrarVersion() {
  const salida = $("#version-app");
  if (!salida) return;
  const base = "Versión " + VERSION_APP + " · " + FECHA_APP;
  salida.textContent = base;
  try {
    const respuesta = await fetch("sw.js?ver=" + Date.now(), {
      cache: "no-store",
    });
    if (!respuesta.ok) return;
    const texto = await respuesta.text();
    const encontrada = texto.match(/const VERSION = "pesca-v(\d+)"/);
    if (!encontrada) return;
    const ultima = Number(encontrada[1]);
    salida.classList.toggle("version-vieja", ultima > VERSION_APP);
    salida.classList.toggle("version-al-dia", ultima === VERSION_APP);
    if (ultima > VERSION_APP) {
      if (navigator.onLine && permitirActualizacionAutomatica()) {
        salida.textContent = base + " · actualizando a la v" + ultima + "…";
        setTimeout(() => actualizarApp(true), 1200);
      } else {
        salida.textContent = base + " · hay una nueva (v" + ultima + ")";
      }
    } else if (ultima === VERSION_APP) {
      salida.textContent = base + " · al día";
    }
  } catch (e) {
    // Sin red queda la versión local.
  }
}

/* ---------------------------------------------------------- índice y arranque */

/* El enlace Notas lleva a una página aparte, con el lugar actual. */
function actualizarEnlaceNotas() {
  const enlace = $("#nav-notas");
  if (enlace) {
    enlace.href = "notas.html?lugar=" + encodeURIComponent(estado.lugar);
  }
}

function marcarIndice() {
  const enlaces = Array.from(document.querySelectorAll(".indice a"))
    .filter((a) => (a.getAttribute("href") || "").startsWith("#"));
  const secciones = enlaces
    .map((a) => document.querySelector(a.getAttribute("href")))
    .filter(Boolean);
  if (!("IntersectionObserver" in window) || !secciones.length) return;
  const observador = new IntersectionObserver((entradas) => {
    entradas.forEach((e) => {
      if (!e.isIntersecting) return;
      enlaces.forEach((a) => a.classList.toggle(
        "activo", a.getAttribute("href") === "#" + e.target.id));
    });
  }, { rootMargin: "-45% 0px -50% 0px" });
  secciones.forEach((s) => observador.observe(s));
}

function enlazarPestanas() {
  document.querySelectorAll("#lugares a").forEach((a) => {
    a.addEventListener("click", (ev) => {
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey ||
          ev.button !== 0) return;
      ev.preventDefault();
      cambiarLugar(a.dataset.lugar);
    });
  });
  document.querySelectorAll(".indice a[href^='#']").forEach((a) => {
    a.addEventListener("click", (ev) => {
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey ||
          ev.button !== 0) return;
      const hash = a.getAttribute("href");
      if (!VISTAS[hash]) return;
      ev.preventDefault();
      if (location.hash !== hash) {
        history.pushState({ vista: hash }, "", hash);
      }
      mostrarVista(hash, true);
    });
  });
  window.addEventListener("popstate", () => {
    const id = lugarDeUrl();
    if (id !== estado.lugar) cambiarLugar(id, false);
    mostrarVista(location.hash || "#ahora", false);
  });
  window.addEventListener("hashchange", () => {
    mostrarVista(location.hash || "#ahora", false);
  });
}

function refrescarDatosSiHaceFalta() {
  if (document.hidden || estado.cargando) return;
  if (Date.now() - ultimaCargaDatos < 60 * 1000) return;
  cargar(false);
}

function iniciar() {
  estado.lugar = lugarDeUrl();
  estado.especie = leerEspecie(estado.lugar);
  marcarPestana(estado.lugar);
  actualizarEnlaceNotas();
  enlazarPestanas();
  mostrarVista(location.hash || "#ahora", false);

  $("#refrescar").addEventListener("click", () => cargar(true));
  $("#guardar-pesos").addEventListener("click", guardarPesos);
  $("#compartir").addEventListener("click", compartir);
  $("#especie").addEventListener("change", cambiarEspecie);
  const botonActualizar = $("#actualizar-app");
  if (botonActualizar) {
    botonActualizar.addEventListener("click", () => actualizarApp(false));
  }

  prepararInstalacion();
  registrarServiceWorker();
  mostrarVersion();

  // Al volver desde segundo plano, el temporizador puede haber quedado
  // dormido: refrescamos datos y versión en ese momento.
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) return;
    mostrarVersion();
    refrescarDatosSiHaceFalta();
  });
  window.addEventListener("pageshow", (evento) => {
    if (!evento.persisted) return;
    mostrarVersion();
    refrescarDatosSiHaceFalta();
  });
  window.addEventListener("online", () => {
    mostrarVersion();
    if (!estado.cargando) cargar(false);
  });

  const detalles = document.querySelector(".plegable");
  if (detalles) {
    detalles.addEventListener("toggle", () => {
      const iframe = $("#windy");
      if (detalles.open && iframe && !iframe.src && iframe.dataset.src) {
        iframe.src = iframe.dataset.src;
      }
    });
  }

  cargar(false);
  // Refresco suave cada 10 minutos mientras la app está visible.
  setInterval(() => {
    if (!document.hidden && !estado.cargando) cargar(false);
  }, 10 * 60 * 1000);
}

document.addEventListener("DOMContentLoaded", iniciar);