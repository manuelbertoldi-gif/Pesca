/* Tablero de pesca de Berisso — sin dependencias. */

const $ = (sel) => document.querySelector(sel);
const estado = { datos: null, especie: null, horaSel: null, cargando: false };

/* ------------------------------------------------------------------ utils */

const esc = (t) => String(t == null ? "" : t)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");

const fecha = (iso) => {
  if (!iso) return null;
  const d = new Date(iso);
  return isNaN(d) ? null : d;
};

const hhmm = (iso) => {
  const d = fecha(iso);
  if (!d) return "—";
  return String(d.getHours()).padStart(2, "0") + ":" +
         String(d.getMinutes()).padStart(2, "0");
};

const DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
const DIAS_LARGOS = ["domingo", "lunes", "martes", "miércoles", "jueves",
                     "viernes", "sábado"];

const diaCorto = (iso) => {
  const d = fecha(iso);
  if (!d) return "—";
  return DIAS[d.getDay()] + " " + d.getDate();
};

const diaLargo = (iso) => {
  const d = fecha(iso);
  if (!d) return "—";
  return DIAS_LARGOS[d.getDay()] + " " + d.getDate();
};

const num = (x, dec = 0) => (x == null || isNaN(x))
  ? "—" : (dec ? Number(x).toFixed(dec) : Math.round(x));

const colorPuntaje = (p) => {
  if (p >= 78) return "#2fd39b";
  if (p >= 64) return "#7ed37a";
  if (p >= 50) return "#e8c552";
  if (p >= 36) return "#e8914a";
  return "#e2635f";
};

const rumbo = (grados) => {
  if (grados == null) return "—";
  const nombres = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                   "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"];
  return nombres[Math.round(((grados % 360) / 22.5)) % 16];
};

const sentidoTexto = (s) => ({
  creciente: "entrando", vaciante: "saliendo", parada: "parada",
}[s] || "—");

/* ------------------------------------------------------------------ carga */

async function cargar(forzar = false) {
  if (estado.cargando) return;
  estado.cargando = true;
  const boton = $("#refrescar");
  boton.disabled = true;
  boton.textContent = "Actualizando…";
  $("#cinta").textContent = "Pidiendo datos…";

  // En un servidor gratuito que duerme, la primera visita tarda. Avisamos
  // para que no parezca que se colgó.
  const lento = setTimeout(() => {
    $("#cinta").innerHTML = '<span class="punto-alerta">Despertando el ' +
      "servidor…</span> la primera vez puede tardar hasta un minuto.";
  }, 6000);

  try {
    const params = new URLSearchParams();
    if (forzar) params.set("forzar", "1");
    if (estado.especie) params.set("especie", estado.especie);
    const r = await pedirDatos(params);
    if (!r.ok) throw new Error("HTTP " + r.status);
    const sinRed = r.headers.get("X-Tablero-Cache") === "1";
    estado.datos = await r.json();
    if (sinRed) estado.datos._origen = "cache";
    guardarUltimo(estado.datos);
    render();
    diagnostico(estado.datos);
  } catch (e) {
    // Última red de seguridad: el tablero guardado en este mismo celular.
    const guardado = leerUltimo();
    if (guardado) {
      estado.datos = guardado;
      estado.datos._origen = "cache";
      render();
      diagnostico(estado.datos);
    } else {
      $("#cinta").innerHTML =
        '<span class="punto-alerta">No pude traer los datos: ' +
        esc(e.message) + "</span>";
    }
  } finally {
    clearTimeout(lento);
    estado.cargando = false;
    boton.disabled = false;
    boton.textContent = "Actualizar";
  }
}

/* ----------------------------------------------------------------- render */

function render() {
  const d = estado.datos;
  if (!d) return;
  renderCinta(d);
  renderAhora(d);
  renderClima(d);
  renderPique(d);
  renderDias(d);
  renderMareas(d);
  renderLuna(d);
  renderNotas(d);
  renderEnlaces(d);
  renderPesos(d);
  renderEspecies(d);
  $("#pie-fuentes").innerHTML =
    "Datos: Open-Meteo (ECMWF/GFS), tide-forecast.com (estación " +
    esc(d.marea.estacion) + "), cálculo astronómico propio. " +
    "Generado " + esc(hhmm(d.generado)) + " hs.";
}

function renderCinta(d) {
  const partes = [];
  const act = fecha(d.generado);
  partes.push("Actualizado " + (act ? hhmm(d.generado) : "—"));
  const acuerdo = d.clima.acuerdo;
  if (acuerdo && acuerdo.dif_kmh != null) {
    const color = acuerdo.nivel === "alta" ? "var(--verde)"
      : acuerdo.nivel === "media" ? "var(--amarillo)" : "var(--naranja)";
    partes.push('<span style="color:' + color + '">Modelos: ' +
      esc(acuerdo.texto) + " (±" + num(acuerdo.dif_kmh, 1) + " km/h)</span>");
  }
  if (d._origen === "cache") {
    partes.push('<span class="punto-alerta">sin conexión · datos guardados</span>');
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
  buenos.forEach((f) => items.push(
    '<li class="bien">' + esc(f.texto) + "</li>"));
  malos.forEach((f) => items.push(
    '<li class="mal">' + esc(f.texto) + "</li>"));
  $("#ahora-motivos").innerHTML = items.join("");

  const mejor = (d.pique.ventanas || [])[0];
  if (mejor) {
    $("#ahora-mejor").innerHTML =
      '<span class="rotulo">Mejor momento de la semana</span>' +
      '<strong>' + esc(diaLargo(mejor.inicio)) + " " + esc(hhmm(mejor.inicio)) +
      "–" + esc(hhmm(mejor.fin)) + "</strong>" +
      '<span class="valor-mini" style="color:' + colorPuntaje(mejor.puntaje) +
      '">' + mejor.puntaje + "/100 · " + esc(mejor.etiqueta) + "</span>";
  }

  const c = d.clima.actual || {};
  const m = d.marea.estado || {};
  const l = d.luna.actual;

  const fichas = [];
  fichas.push(ficha("Viento", num(c.viento) + " km/h",
    rumbo(c.dir) + " · ráfagas " + num(c.rafaga), flecha(c.dir)));
  fichas.push(ficha("Marea", (m.altura != null ? num(m.altura, 2) + " m" : "—"),
    sentidoTexto(m.sentido) + " · corriente " + (m.correntada_texto || "—")));
  fichas.push(ficha("Luna", l.nombre,
    num(l.iluminacion * 100) + "% iluminada"));
  if (c.temp != null) {
    fichas.push(ficha("Aire", num(c.temp) + " °C",
      c.cielo || "", ""));
  }
  if (c.agua != null) {
    fichas.push(ficha("Agua", num(c.agua, 1) + " °C",
      "olaje " + (c.ola != null ? num(c.ola, 2) + " m" : "—")));
  }
  $("#ahora-fichas").innerHTML = fichas.join("");
}

function flecha(grados) {
  if (grados == null) return "";
  // La flecha apunta hacia donde va el viento.
  return '<span class="flecha" style="transform:rotate(' +
    (grados + 180) + 'deg)">↑</span>';
}

function ficha(etiqueta, valor, detalle, extra = "") {
  return '<div class="ficha"><div class="etiqueta">' + esc(etiqueta) +
    '</div><div class="valor">' + valor + (extra ? " " + extra : "") +
    '</div><div class="detalle">' + esc(detalle || "") + "</div></div>";
}

function renderClima(d) {
  const c = d.clima.actual || {};
  const fichas = [];
  fichas.push(ficha("Viento", num(c.viento) + " km/h",
    rumbo(c.dir) + " · " + (c.cielo || ""), flecha(c.dir)));
  fichas.push(ficha("Ráfagas", num(c.rafaga) + " km/h",
    c.viento_alt != null ? "otro modelo: " + num(c.viento_alt) + " km/h" : ""));
  fichas.push(ficha("Lluvia", num(c.lluvia, 1) + " mm",
    "prob. " + num(c.prob_lluvia) + "%"));
  fichas.push(ficha("Presión", num(c.presion) + " hPa",
    tendenciaTexto(c.tendencia)));
  fichas.push(ficha("Nubosidad", num(c.nubes) + "%", c.cielo || ""));
  if (c.agua != null) {
    fichas.push(ficha("Agua", num(c.agua, 1) + " °C",
      "olas " + (c.ola != null ? num(c.ola, 2) + " m" : "—") +
      (c.periodo_ola ? " · " + num(c.periodo_ola, 1) + " s" : "")));
  }
  $("#fichas-clima").innerHTML = fichas.join("");

  const filas = [];
  filas.push("<thead><tr><th>Hora</th><th>Cielo</th><th>Viento</th>" +
    "<th>Ráfagas</th><th>Lluvia</th><th>Temp.</th><th>Presión</th></tr></thead>");
  const horas = (d.clima.horas || []).slice(0, 25);
  let cuerpo = "<tbody>";
  horas.forEach((h, i) => {
    if (i % 2) return;
    cuerpo += "<tr><td class=\"fuerte\">" + esc(hhmm(h.t)) + "</td>" +
      "<td class=\"debil\">" + esc(h.cielo) + "</td>" +
      "<td>" + num(h.viento) + " km/h " + esc(rumbo(h.dir)) + "</td>" +
      "<td class=\"debil\">" + num(h.rafaga) + "</td>" +
      "<td class=\"" + (h.lluvia > 0.5 ? "" : "debil") + "\">" +
        num(h.lluvia, 1) + " mm</td>" +
      "<td>" + num(h.temp) + "°</td>" +
      "<td class=\"debil\">" + num(h.presion) + "</td></tr>";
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

function renderPique(d) {
  const serie = d.pique.serie || [];
  const detalle = d.pique.detalle || {};
  $("#sello-especie").textContent =
    "especie: " + (d.pique.especies[d.pique.especie] || d.pique.especie);

  const max = 48;
  const trozos = [];
  const limite = Date.now() - 30 * 60 * 1000;
  const desdeAhora = serie.filter((h) => {
    const d = fecha(h.t);
    return d && d.getTime() >= limite;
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

function nombreDia(fecha, indice) {
  if (indice === 0) return "Hoy";
  if (indice === 1) return "Mañana";
  return diaCorto(fecha + "T12:00");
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

  // Tarjetas: el pronóstico de los próximos días, bien arriba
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
    const v = x.ventana;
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

function renderMareas(d) {
  const m = d.marea;
  const est = m.estado || {};
  const prox = est.proxima;
  $("#sello-marea").textContent = "estación " + m.estacion +
    (m.origen === "modelo" ? " · estimado" : "");

  const dias = m.dias || {};
  if (!Object.keys(dias).length) {
    // Sin datos: decirlo claro, en vez de dejar la sección vacía
    $("#marea-estado").innerHTML =
      '<div class="sin-datos"><strong>No pude traer la tabla de mareas.</strong>' +
      '<span>' + esc(m.error || "La fuente no respondió.") + "</span>" +
      '<span>Tocá «Actualizar» en un rato. El resto del tablero no se ve ' +
      "afectado.</span></div>";
    $("#grafico-marea").innerHTML = "";
    $("#tabla-mareas").innerHTML = "";
    $("#nota-mareas").textContent = "";
    return;
  }

  const fichas = [];
  fichas.push(ficha("Altura", est.altura != null ? num(est.altura, 2) + " m" : "—",
    sentidoTexto(est.sentido)));
  fichas.push(ficha("Correntada",
    (est.correntada != null ? num(est.correntada) + "%" : "—"),
    est.correntada_texto || ""));
  if (prox) {
    fichas.push(ficha(prox.tipo === "pleamar" ? "Próxima pleamar" : "Próxima bajamar",
      hhmm(prox.t) + " (" + num(prox.altura, 2) + " m)",
      "en " + Math.round((fecha(prox.t) - new Date()) / 60000) + " min"));
  }
  $("#marea-estado").innerHTML = fichas.join("");

  dibujarMarea(m.curva || []);

  const cuerpo = ["<thead><tr><th>Día</th><th>Pleamares</th><th>Bajamares</th>" +
    "<th>Amplitud</th></tr></thead>"];
  let filas = "<tbody>";
  Object.keys(dias).sort().forEach((k) => {
    const dia = dias[k];
    const ple = dia.eventos.filter((e) => e.tipo === "pleamar")
      .map((e) => hhmm(e.t) + " (" + num(e.altura, 2) + ")").join(" · ");
    const baj = dia.eventos.filter((e) => e.tipo === "bajamar")
      .map((e) => hhmm(e.t) + " (" + num(e.altura, 2) + ")").join(" · ");
    filas += "<tr><td class=\"fuerte\">" + esc(diaCorto(k + "T12:00")) +
      "</td><td>" + esc(ple || "—") + "</td><td>" + esc(baj || "—") +
      '</td><td class="debil">' + num(dia.amplitud, 2) + " m</td></tr>";
  });
  filas += "</tbody>";
  $("#tabla-mareas").innerHTML = cuerpo.join("") + filas;
  $("#nota-mareas").textContent = m.nota;
}

function dibujarMarea(curva) {
  const caja = $("#grafico-marea");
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
  const eventos = [];
  Object.values(estado.datos.marea.dias || {}).forEach((dia) => {
    dia.eventos.forEach((e) => eventos.push(e));
  });
  eventos.forEach((e) => {
    const tm = fecha(e.t).getTime();
    if (tm < t0 || tm > t1) return;
    marcas.push('<circle class="marca ' + (e.tipo === "pleamar" ? "pleamar" : "") +
      '" cx="' + x(tm).toFixed(1) + '" cy="' + y(e.altura).toFixed(1) +
      '" r="3.5"></circle>');
  });

  // Ejes y etiquetas
  let ejes = "";
  for (let i = 0; i <= 4; i++) {
    const val = min + ((max - min) * i) / 4;
    const yy = y(val);
    ejes += '<line class="eje" x1="' + ML + '" y1="' + yy + '" x2="' +
      (W - MR) + '" y2="' + yy + '"></line>' +
      '<text class="texto-eje" x="' + (ML - 6) + '" y="' + (yy + 3) +
      '" text-anchor="end">' + val.toFixed(1) + "</text>";
  }
  for (let h = 0; h < 48; h += 6) {
    const tm = t0 + h * 3600 * 1000;
    if (tm > t1) break;
    const et = fecha(new Date(tm));
    ejes += '<text class="texto-eje" x="' + x(tm) + '" y="' + (H - MB + 18) +
      '" text-anchor="middle">' + hhmm(et.toISOString()) + "</text>";
    if (et.getHours() === 0) {
      ejes += '<text class="texto-eje" x="' + x(tm) + '" y="' + (H - MB + 32) +
        '" text-anchor="middle" fill="#8fa8bb">' + diaCorto(et.toISOString()) +
        "</text>";
    }
  }

  const ahoraX = x(Date.now());
  const lineaAhora = (Date.now() > t0 && Date.now() < t1)
    ? '<line class="ahora-linea" x1="' + ahoraX + '" y1="' + MT + '" x2="' +
      ahoraX + '" y2="' + (MT + alto) + '"></line>' : "";

  caja.innerHTML =
    '<svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" ' +
    'role="img" aria-label="Curva de marea y correntada">' +
    "<defs><linearGradient id=\"degradadoAltura\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\">" +
    '<stop offset="0%" stop-color="#3fb8e0" stop-opacity="0.35"></stop>' +
    '<stop offset="100%" stop-color="#3fb8e0" stop-opacity="0.02"></stop>' +
    "</linearGradient></defs>" +
    ejes + lineaAhora +
    '<path class="area" d="' + area + '"></path>' +
    '<path class="linea-corriente" d="' + corr + '"></path>' +
    '<path class="linea-altura" d="' + d + '"></path>' +
    marcas.join("") +
    "</svg>";
}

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
      return '<div class="tramo ' + (p.tipo === "mayor" ? "mayor" : "menor") + '">' +
      '<div class="tipo">' + (p.tipo === "mayor" ? "Período mayor" :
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
    cuerpo += "<tr><td class=\"fuerte\">" + esc(diaCorto(x.fecha + "T12:00")) +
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

function renderNotas(d) {
  const notas = (d.notas && d.notas.notas) || [];
  $("#sello-notas").textContent = notas.length + " notas";
  if (!notas.length) {
    $("#notas").innerHTML =
      '<li><p class="nota">No se pudieron traer notas.</p></li>';
    return;
  }
  $("#notas").innerHTML = notas.map((n) => {
    const f = fecha(n.fecha);
    const cuando = f ? diaCorto(n.fecha) + " " + hhmm(n.fecha) : "";
    return '<li><a href="' + esc(n.url) + '" target="_blank" rel="noopener">' +
      '<div class="titulo-nota">' + esc(n.titulo) + "</div>" +
      '<div class="meta-nota">' + (cuando ? esc(cuando) + " · " : "") +
      '<span class="medio">' + esc(n.medio) + "</span></div></a></li>";
  }).join("");
}

function renderEnlaces(d) {
  $("#enlaces").innerHTML = (d.enlaces || []).map((e) =>
    '<a href="' + esc(e.url) + '" target="_blank" rel="noopener">' +
    esc(e.titulo) + " ↗</a>").join("");
}

function renderEspecies(d) {
  const sel = $("#especie");
  if (sel.options.length) return;
  const especies = d.pique.especies || {};
  sel.innerHTML = Object.keys(especies).map((k) =>
    '<option value="' + esc(k) + '">' + esc(especies[k]) + "</option>").join("");
  sel.value = d.pique.especie;
  sel.addEventListener("change", () => {
    estado.especie = sel.value;
    localStorage.setItem("especie", sel.value);
    estado.horaSel = null;
    cargar(false);
  });
}

function renderPesos(d) {
  const pesos = d.pique.pesos || {};
  const factores = d.pique.factores || [];
  $("#pesos").innerHTML = factores.map((f) => {
    const v = pesos[f.clave] != null ? pesos[f.clave] : 0.1;
    return '<div class="peso-fila"><span class="nombre">' + esc(f.nombre) +
      '</span><span class="valor" data-clave="' + esc(f.clave) + '">' +
      v.toFixed(2) + '</span>' +
      '<input type="range" min="0" max="0.4" step="0.01" value="' + v +
      '" data-clave="' + esc(f.clave) + '"></div>';
  }).join("");

  document.querySelectorAll("#pesos input").forEach((inp) => {
    inp.addEventListener("input", () => {
      const et = document.querySelector(
        '#pesos .valor[data-clave="' + inp.dataset.clave + '"]');
      if (et) et.textContent = Number(inp.value).toFixed(2);
    });
  });
}

async function guardarPesos() {
  const pesos = {};
  document.querySelectorAll("#pesos input").forEach((inp) => {
    pesos[inp.dataset.clave] = Number(inp.value);
  });
  const boton = $("#guardar-pesos");
  boton.disabled = true;
  try {
    const r = await fetch("api/pesos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pesos }),
    });
    if (!r.ok) throw new Error("HTTP " + r.status);
    estado.horaSel = null;
    await cargar(false);
  } catch (e) {
    $("#cinta").innerHTML =
      '<span class="punto-alerta">No pude guardar los pesos: ' +
      esc(e.message) + "</span>";
  } finally {
    boton.disabled = false;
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
  const partes = ["🎣 Pesca en los malecones de Berisso"];
  if (d) {
    const a = d.pique.ahora;
    const m = d.marea.estado || {};
    const l = d.luna.actual;
    partes.push("Ahora: " + a.puntaje + "/100 (" + a.etiqueta + ")");
    const mejor = (d.pique.ventanas || [])[0];
    if (mejor) {
      partes.push("Mejor momento: " + diaLargo(mejor.inicio) + " " +
        hhmm(mejor.inicio) + "–" + hhmm(mejor.fin) + " (" +
        mejor.puntaje + "/100)");
    }
    if (m.altura != null) {
      partes.push("Marea: " + sentidoTexto(m.sentido) + " " +
        num(m.altura, 2) + " m · correntada " + num(m.correntada) + "%");
    }
    partes.push("Luna: " + l.nombre.toLowerCase() + ", " +
      num(l.iluminacion * 100) + "%");
  }
  return partes.join("\n");
}

async function compartir() {
  const url = location.origin + location.pathname;
  const texto = mensajeCompartir();
  if (navigator.share) {
    try {
      await navigator.share({ title: "Pesca en Berisso", text: texto, url });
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

  if (yaInstalada()) return;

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
  if (esIOS()) {
    boton.classList.remove("oculto");
    boton.dataset.ios = "1";
  }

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
    avisar("En iPhone: tocá Compartir y elegí «Agregar a pantalla de inicio»");
  });
}

function diagnostico(d) {
  const caja = $("#diagnostico");
  if (!caja) return;
  const origen = d._origen === "cache"
    ? "datos guardados (sin conexión)"
    : "datos frescos de internet";
  let sw = "sin service worker";
  if ("serviceWorker" in navigator) {
    sw = navigator.serviceWorker.controller ? "app instalada" : "instalando";
  }
  const m = d.marea || {};
  const dias = Object.keys(m.dias || {}).length;
  const marea = m.error
    ? "sin tabla: " + m.error
    : dias + " días (" + (m.origen === "modelo" ? "estimada" : "oficial") + ")";
  const cuando = (d.generado || "").slice(11, 16);
  caja.textContent = origen + " · generado " + cuando + " · marea: " + marea +
    " · " + sw + " · " + location.origin;

  // El estado real del service worker se consulta aparte porque es asíncrono
  if ("serviceWorker" in navigator && navigator.serviceWorker.getRegistration) {
    navigator.serviceWorker.getRegistration().then((reg) => {
      if (!reg) { caja.textContent += " · sw: no registrado"; return; }
      const estado = reg.active ? "activo" : (reg.waiting ? "esperando"
        : (reg.installing ? "instalando" : "sin estado"));
      caja.textContent += " · sw: " + estado;
    }).catch(() => {});
  }
}

/* Copia del último tablero en el propio navegador. Sirve para abrir sin
   señal aunque el service worker no esté disponible. */
const CLAVE_ULTIMO = "pesca.ultimo";

function guardarUltimo(datos) {
  try {
    localStorage.setItem(CLAVE_ULTIMO, JSON.stringify({
      cuando: Date.now(), datos: datos,
    }));
  } catch (e) {
    // Sin espacio o modo privado: seguimos sin copia local
  }
}

function leerUltimo() {
  try {
    const crudo = localStorage.getItem(CLAVE_ULTIMO);
    if (!crudo) return null;
    const guardado = JSON.parse(crudo);
    if (!guardado || !guardado.datos) return null;
    // Más de 3 días es demasiado viejo para pescar con eso
    if (Date.now() - guardado.cuando > 3 * 24 * 3600 * 1000) return null;
    return guardado.datos;
  } catch (e) {
    return null;
  }
}

/* En el servidor propio los datos salen de /api/datos. Publicado como sitio
   estático (GitHub Pages) ese endpoint no existe y la app usa datos.json,
   que deja actualizado una tarea automática. */
async function pedirDatos(params) {
  const consulta = params && params.toString() ? "?" + params.toString() : "";
  try {
    const r = await fetch("api/datos" + consulta);
    if (r.ok) return r;
  } catch (e) {
    // no hay servidor: probamos el archivo estático
  }
  return fetch("datos.json" + consulta, { cache: "no-store" });
}

function marcarIndice() {
  const enlaces = Array.from(document.querySelectorAll(".indice a"));
  if (!enlaces.length || !("IntersectionObserver" in window)) return;
  const observador = new IntersectionObserver((entradas) => {
    entradas.forEach((e) => {
      if (!e.isIntersecting) return;
      enlaces.forEach((a) =>
        a.classList.toggle("activo", a.getAttribute("href") === "#" + e.target.id));
    });
  }, { rootMargin: "-40% 0px -55% 0px" });
  document.querySelectorAll("main section[id]").forEach((s) => observador.observe(s));
}

function registrarServiceWorker() {
  if (!("serviceWorker" in navigator)) return;
  const seguro = location.protocol === "https:" ||
    ["localhost", "127.0.0.1"].includes(location.hostname);
  if (!seguro) return;  // por http en la red local el navegador no lo permite
  navigator.serviceWorker.register("sw.js", { scope: "./" }).catch(() => {});
}

/* -------------------------------------------------------------------- init */

function iniciar() {
  estado.especie = localStorage.getItem("especie") || null;
  $("#refrescar").addEventListener("click", () => cargar(true));
  $("#guardar-pesos").addEventListener("click", guardarPesos);
  $("#compartir").addEventListener("click", compartir);

  prepararInstalacion();
  registrarServiceWorker();

  const detalles = document.querySelector(".plegable");
  if (detalles) {
    detalles.addEventListener("toggle", () => {
      const iframe = $("#windy");
      if (detalles.open && iframe && !iframe.src) {
        iframe.src = iframe.dataset.src;
      }
    });
  }

  marcarIndice();
  cargar(false);
  // Refresco suave cada 10 minutos (usa caché del servidor, no golpea las fuentes)
  setInterval(() => { if (!document.hidden && !estado.cargando) cargar(false); },
    10 * 60 * 1000);
}

document.addEventListener("DOMContentLoaded", iniciar);