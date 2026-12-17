/* Service worker del tablero de pesca (cuatro puntos).
   Guarda el tablero para que abra sin señal y para que se pueda instalar como
   app.

   Todo se resuelve relativo a donde vive este archivo, así funciona igual
   servido desde la raíz (servidor propio) o desde una subcarpeta
   (GitHub Pages: /Pesca/). */

const VERSION = "pesca-v7";
const CACHE_ESTATICO = VERSION + "-estatico";
const CACHE_DATOS = VERSION + "-datos";

// Base absoluta de la app, con barra final.
const BASE = new URL("./", self.location.href).href;

const IDS = ["berisso", "gualeguaychu", "hinojo", "agustina"];
const DATOS_ESTATICO = (id) => BASE + "datos/" + id + ".json";
const DATOS_SERVIDOR = (id) => BASE + "api/datos?lugar=" + id;

const CAPARAZON = [
  BASE,
  BASE + "index.html",
  BASE + "notas.html",
  BASE + "estilos.css",
  BASE + "app.js",
  BASE + "notas.js",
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

/* Guarda los datos de los cuatro puntos apenas se activa. Sin esto, la
   primera visita no deja datos y al quedarse sin señal la app abriría vacía.

   En GitHub Pages existe datos/<id>.json; con el servidor propio también,
   porque la tarea de publicación los genera. Si no están, se prueba la API. */
async function calentarDatos() {
  const cache = await caches.open(CACHE_DATOS);
  await Promise.all(IDS.map(async (id) => {
    for (const url of [DATOS_ESTATICO(id), DATOS_SERVIDOR(id)]) {
      try {
        if (await cache.match(url)) return;
        const respuesta = await fetch(url, { cache: "no-store" });
        if (respuesta && respuesta.ok) {
          await cache.put(url, respuesta.clone());
          return;
        }
      } catch (e) {
        // probamos la siguiente fuente
      }
    }
  }));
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

/* Devuelve el lugar pedido y, si no se puede, el archivo estático guardado. */
async function respaldoEstatico(peticion, cache) {
  const url = new URL(peticion.url);
  let id = url.searchParams.get("lugar");
  const enRuta = url.pathname.match(/\/datos\/([a-z-]+)\.json$/);
  if (!id && enRuta) id = enRuta[1];
  if (!id) id = "berisso";

  // Si el pedido era justo el archivo estático, puede estar cacheado tal cual.
  const guardado = await cache.match(peticion);
  if (guardado) return guardado;

  // Las variantes por especie no se reemplazan por el archivo principal.
  if (id.endsWith("-especies")) return null;

  for (const destino of [DATOS_ESTATICO(id), DATOS_SERVIDOR(id)]) {
    const otro = await cache.match(destino);
    if (otro) return otro;
    try {
      const respuesta = await fetch(destino, { cache: "no-store" });
      if (respuesta && respuesta.ok) {
        await cache.put(destino, respuesta.clone());
        return respuesta;
      }
    } catch (e) {
      // seguimos con el próximo
    }
  }
  return null;
}

async function datosDelTablero(peticion) {
  const cache = await caches.open(CACHE_DATOS);
  let respuesta = null;
  try {
    respuesta = await fetch(peticion);
  } catch (e) {
    respuesta = null;
  }
  // Sin servidor (GitHub Pages) el pedido a la API da 404.
  if (respuesta && respuesta.ok) {
    cache.put(peticion, respuesta.clone());
    return respuesta;
  }

  const respaldo = await respaldoEstatico(peticion, cache);
  if (respaldo) return respaldo;

  return respuestaJson(
    { error: "Sin conexión y sin datos guardados todavía" }, 503);
}

async function navegacion(peticion) {
  try {
    return await fetch(peticion);
  } catch (e) {
    const cache = await caches.open(CACHE_ESTATICO);
    const propia = await cache.match(peticion);
    if (propia) return propia;
    const esNotas = new URL(peticion.url).pathname.endsWith("/notas.html");
    return (await cache.match(BASE + (esNotas ? "notas.html" : "index.html"))) ||
           (await cache.match(BASE + "index.html")) ||
           (await cache.match(BASE)) ||
           new Response("<h1>Sin conexión</h1>", {
             status: 503,
             headers: { "Content-Type": "text/html; charset=utf-8" },
           });
  }
}

/* El código de la app cambia seguido: se pide a la red y, si no hay, se usa
   lo guardado. Los íconos sí van directo del caché. */
const CASCARA = [BASE + "app.js", BASE + "notas.js", BASE + "estilos.css",
                 BASE + "index.html", BASE + "notas.html"];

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
         /\/datos\/[a-z-]+\.json$/.test(url.pathname);
}

// Solo se interceptan los archivos propios de la app; el resto pasa derecho.
function esDelCaparazon(url) {
  return /\.(css|js|png|ico|svg|webmanifest)$/.test(url.pathname);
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

  if (esDelCaparazon(url)) {
    evento.respondWith(estatico(peticion));
  }
});