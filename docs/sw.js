/* Service worker del tablero de pesca (cuatro puntos).
   Guarda el tablero para que abra sin señal y para que se pueda instalar como
   app.

   Todo se resuelve relativo a donde vive este archivo, así funciona igual
   servido desde la raíz (servidor propio) o desde una subcarpeta
   (GitHub Pages: /Pesca/). */

const VERSION = "pesca-v11";
const CACHE_ESTATICO = VERSION + "-estatico";
const CACHE_DATOS = VERSION + "-datos";

// Base absoluta de la app, con barra final.
const BASE = new URL("./", self.location.href).href;

const IDS = ["berisso", "gualeguaychu", "hinojo", "agustina"];
const DATOS_ESTATICO = (id) => BASE + "datos/" + id + ".json";
const DATOS_SERVIDOR = (id) => BASE + "api/datos?lugar=" + id;

/* El archivo estático llega con ?v=... para saltear la caché. Guardamos
   siempre bajo la URL sin query: así no se llena la caché de copias. */
function claveDeDatos(peticion) {
  const url = new URL(peticion.url);
  if (/\/datos\/[^/]+\.json$/.test(url.pathname)) {
    url.search = "";
    return url.toString();
  }
  return peticion;
}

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
    // Sin caché HTTP: al subir de versión tiene que traer el código nuevo.
    // Si un archivo falla no se cae toda la instalación.
    await Promise.all(CAPARAZON.map(async (url) => {
      try {
        const respuesta = await fetch(url, { cache: "no-store" });
        if (respuesta && respuesta.ok) {
          await cache.put(url, respuesta);
        }
      } catch (e) {
        // Probamos con el resto del caparazón.
      }
    }));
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
    const habiaVersionAnterior = nombres.some(
      (n) => n.startsWith("pesca-") && !n.startsWith(VERSION));
    await Promise.all(nombres
      .filter((n) => !n.startsWith(VERSION))
      .map((n) => caches.delete(n)));
    await self.clients.claim();
    await calentarDatos();

    // La app vieja no sabe avisar que hay una versión nueva. Si venimos de
    // otra versión, recargamos las pestañas abiertas para que no queden
    // pegadas al HTML/JS anterior.
    if (!habiaVersionAnterior ||
        typeof self.clients.matchAll !== "function") return;
    const ventanas = await self.clients.matchAll({ type: "window" });
    await Promise.all(ventanas.map(async (ventana) => {
      try {
        if (typeof ventana.navigate === "function") {
          await ventana.navigate(ventana.url);
        }
      } catch (e) {
        // Si el navegador no deja, se recarga a mano.
      }
    }));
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
    // Sin caché HTTP: el tablero se actualiza cada media hora.
    respuesta = await fetch(peticion, { cache: "no-store" });
  } catch (e) {
    respuesta = null;
  }
  // Sin servidor (GitHub Pages) el pedido a la API da 404.
  if (respuesta && respuesta.ok) {
    cache.put(claveDeDatos(peticion), respuesta.clone());
    return respuesta;
  }

  const respaldo = await respaldoEstatico(peticion, cache);
  if (respaldo) return respaldo;

  return respuestaJson(
    { error: "Sin conexión y sin datos guardados todavía" }, 503);
}

async function navegacion(peticion) {
  const cache = await caches.open(CACHE_ESTATICO);
  try {
    const respuesta = await fetch(peticion, { cache: "no-store" });
    if (respuesta && respuesta.ok) {
      const esNotas = new URL(peticion.url).pathname.endsWith("/notas.html");
      cache.put(
        BASE + (esNotas ? "notas.html" : "index.html"),
        respuesta.clone()
      ).catch(() => null);
    }
    return respuesta;
  } catch (e) {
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
  const esCascara = CASCARA.includes(url) ||
                    CASCARA.includes(url.split("?")[0]);

  if (!esCascara) {
    const guardado = await cache.match(peticion);
    if (guardado) return guardado;
  }

  try {
    const respuesta = await fetch(
      peticion, esCascara ? { cache: "no-store" } : {});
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