/* Service worker del tablero de pesca.
   Guarda el tablero para que abra sin señal en el malecón y para que se pueda
   instalar como app.

   Todo se resuelve relativo a donde vive este archivo, así funciona igual
   servido desde la raíz (servidor propio) o desde una subcarpeta
   (GitHub Pages: /Pesca/). */

const VERSION = "pesca-v2";
const CACHE_ESTATICO = VERSION + "-estatico";
const CACHE_DATOS = VERSION + "-datos";

// Base absoluta de la app, con barra final.
const BASE = new URL("./", self.location.href).href;
const CLAVE_ULTIMO = BASE + "__ultimo";

// Fuente con servidor propio y fuente estática (GitHub Pages).
const DATOS_SERVIDOR = BASE + "api/datos";
const DATOS_ESTATICO = BASE + "datos.json";

const CAPARAZON = [
  BASE,
  BASE + "index.html",
  BASE + "estilos.css",
  BASE + "app.js",
  BASE + "manifest.webmanifest",
  BASE + "iconos/icono-192.png",
  BASE + "iconos/icono-512.png",
  BASE + "iconos/apple-touch-icon-180.png",
  BASE + "iconos/favicon-32.png",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil((async () => {
    const cache = await caches.open(CACHE_ESTATICO);
    // Si un archivo falla no se cae toda la instalación
    await Promise.all(CAPARAZON.map((url) =>
      cache.add(url).catch(() => null)));
    self.skipWaiting();
  })());
});

/* Busca el tablero en la fuente que exista: el servidor propio o el archivo
   que publica la tarea automática. */
async function pedirDatos() {
  for (const url of [DATOS_SERVIDOR, DATOS_ESTATICO]) {
    try {
      const respuesta = await fetch(url, { cache: "no-store" });
      if (respuesta && respuesta.ok) return respuesta;
    } catch (e) {
      // probamos la siguiente
    }
  }
  return null;
}

/* Guarda el tablero apenas se instala. Sin esto, la primera visita no deja
   datos y al quedarse sin señal la app abriría vacía. */
async function calentarDatos() {
  try {
    const respuesta = await pedirDatos();
    if (!respuesta) return;
    const cache = await caches.open(CACHE_DATOS);
    await cache.put(CLAVE_ULTIMO, respuesta.clone());
  } catch (e) {
    // Sin red en el momento de instalar: se guardará en la primera visita
  }
}

self.addEventListener("activate", (evento) => {
  evento.waitUntil((async () => {
    const nombres = await caches.keys();
    await Promise.all(nombres
      .filter((n) => !n.startsWith(VERSION))
      .map((n) => caches.delete(n)));
    await self.clients.claim();
    await calentarDatos();
  })());
});

function respuestaJson(datos, estado) {
  return new Response(JSON.stringify(datos), {
    status: estado || 200,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });
}

async function datosDelTablero(peticion) {
  const cache = await caches.open(CACHE_DATOS);
  let respuesta = null;
  try {
    respuesta = await fetch(peticion);
  } catch (e) {
    respuesta = null;
  }
  // Sin servidor (GitHub Pages) el pedido da 404: buscamos el archivo estático.
  if (!respuesta || !respuesta.ok) {
    respuesta = await pedirDatos();
  }
  if (respuesta && respuesta.ok) {
    cache.put(CLAVE_ULTIMO, respuesta.clone());
    return respuesta;
  }

  const guardado = await cache.match(CLAVE_ULTIMO);
  if (!guardado) {
    return respuestaJson(
      { error: "Sin conexión y sin datos guardados todavía" }, 503);
  }
  const cuerpo = await guardado.text();
  return new Response(cuerpo, {
    status: 200,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "X-Tablero-Cache": "1",
    },
  });
}

async function navegacion(peticion) {
  try {
    return await fetch(peticion);
  } catch (e) {
    const cache = await caches.open(CACHE_ESTATICO);
    return (await cache.match(BASE + "index.html")) ||
           (await cache.match(BASE)) ||
           new Response("<h1>Sin conexión</h1>", {
             status: 503, headers: { "Content-Type": "text/html; charset=utf-8" },
           });
  }
}

/* El código de la app cambia seguido: se pide a la red y, si no hay, se usa
   lo guardado. Los íconos sí van directo del caché. */
const CASCARA = [BASE + "app.js", BASE + "estilos.css"];

async function estatico(peticion) {
  const cache = await caches.open(CACHE_ESTATICO);
  const url = peticion.url;

  if (!CASCARA.includes(url)) {
    const guardado = await cache.match(peticion);
    if (guardado) return guardado;
  }

  try {
    const respuesta = await fetch(peticion);
    if (respuesta && respuesta.ok) cache.put(peticion, respuesta.clone());
    return respuesta;
  } catch (e) {
    const guardado = await cache.match(peticion);
    if (guardado) return guardado;
    throw e;
  }
}

function esPedidoDeDatos(url) {
  return url.pathname.endsWith("/api/datos") ||
         url.pathname.endsWith("/datos.json");
}

self.addEventListener("fetch", (evento) => {
  const peticion = evento.request;
  if (peticion.method !== "GET") return;

  const url = new URL(peticion.url);
  if (url.origin !== self.location.origin) return;

  if (esPedidoDeDatos(url)) {
    evento.respondWith(datosDelTablero(peticion));
    return;
  }

  if (peticion.mode === "navigate") {
    evento.respondWith(navegacion(peticion));
    return;
  }

  evento.respondWith(estatico(peticion));
});