/* Service worker del tablero de pesca.
   Guarda el tablero para que abra sin señal en el malecón y para que se pueda
   instalar como app. */

const VERSION = "pesca-v1";
const CACHE_ESTATICO = VERSION + "-estatico";
const CACHE_DATOS = VERSION + "-datos";
const CLAVE_ULTIMO = "/api/ultimo";

const CAPARAZON = [
  "/",
  "/index.html",
  "/estilos.css",
  "/app.js",
  "/manifest.webmanifest",
  "/iconos/icono-192.png",
  "/iconos/icono-512.png",
  "/iconos/apple-touch-icon-180.png",
  "/iconos/favicon-32.png",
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

/* Guarda el tablero apenas se instala. Sin esto, la primera visita no deja
   datos y al quedarse sin señal la app abriría vacía. */
async function calentarDatos() {
  try {
    const cache = await caches.open(CACHE_DATOS);
    const respuesta = await fetch("/api/datos");
    if (respuesta && respuesta.ok) {
      await cache.put(CLAVE_ULTIMO, respuesta.clone());
    }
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
  try {
    const respuesta = await fetch(peticion);
    if (respuesta && respuesta.ok) {
      cache.put(CLAVE_ULTIMO, respuesta.clone());
    }
    return respuesta;
  } catch (e) {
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
}

async function navegacion(peticion) {
  try {
    return await fetch(peticion);
  } catch (e) {
    const cache = await caches.open(CACHE_ESTATICO);
    return (await cache.match("/index.html")) ||
           (await cache.match("/")) ||
           new Response("<h1>Sin conexión</h1>", {
             status: 503, headers: { "Content-Type": "text/html; charset=utf-8" },
           });
  }
}

/* El código de la app cambia seguido: se pide a la red y, si no hay, se usa
   lo guardado. Los íconos sí van directo del caché. */
const CASCARA = ["/app.js", "/estilos.css"];

async function estatico(peticion) {
  const cache = await caches.open(CACHE_ESTATICO);
  const ruta = new URL(peticion.url).pathname;

  if (!CASCARA.includes(ruta)) {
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

self.addEventListener("fetch", (evento) => {
  const peticion = evento.request;
  if (peticion.method !== "GET") return;

  const url = new URL(peticion.url);
  if (url.origin !== self.location.origin) return;

  if (url.pathname === "/api/datos") {
    evento.respondWith(datosDelTablero(peticion));
    return;
  }

  if (peticion.mode === "navigate") {
    evento.respondWith(navegacion(peticion));
    return;
  }

  evento.respondWith(estatico(peticion));
});
