/* Prueba del service worker con un entorno simulado.
   Verifica el precacheo, el respaldo sin conexión y la caída al archivo
   estático cuando no hay servidor (GitHub Pages). Se corre con:
       node herramientas/prueba_sw.js
*/

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const RAIZ = path.join(__dirname, "..");
const codigo = fs.readFileSync(path.join(RAIZ, "docs", "sw.js"), "utf8");

const ORIGEN = "http://local";
const BASE = ORIGEN + "/";

let fallas = 0;
function chequear(nombre, cond, detalle) {
  if (cond) {
    console.log("  ok   " + nombre);
  } else {
    console.log("  FALLA " + nombre + (detalle ? "  (" + detalle + ")" : ""));
    fallas++;
  }
}

function nuevoEntorno(opciones = {}) {
  const almacenes = new Map();
  const manejadores = {};
  const red = opciones.red || (async () => { throw new Error("sin red"); });

  const caches = {
    async open(nombre) {
      if (!almacenes.has(nombre)) almacenes.set(nombre, new Map());
      const mapa = almacenes.get(nombre);
      return {
        async add(url) {
          const r = await red(new Request(url));
          if (!r || !r.ok) throw new Error("no se pudo " + url);
          mapa.set(url, r);
        },
        async put(clave, respuesta) {
          mapa.set(typeof clave === "string" ? clave : clave.url, respuesta);
        },
        async match(clave) {
          const k = typeof clave === "string" ? clave : clave.url;
          return mapa.get(k);
        },
      };
    },
    async keys() { return [...almacenes.keys()]; },
    async delete(n) { return almacenes.delete(n); },
  };

  const self = {
    location: { origin: ORIGEN, href: ORIGEN + "/sw.js" },
    addEventListener(tipo, fn) { manejadores[tipo] = fn; },
    skipWaiting: async () => {},
    clients: { claim: async () => {} },
  };

  const contexto = {
    self, caches, fetch: red, Response, Request, URL, console,
    Promise, JSON, setTimeout,
  };
  vm.createContext(contexto);
  vm.runInContext(codigo, contexto);
  return { manejadores, almacenes, self, contexto };
}

function disparar(manejadores, tipo, evento) {
  let promesa = null;
  const ev = Object.assign({}, evento, {
    waitUntil(p) { promesa = p; },
    respondWith(r) { promesa = r; },
  });
  manejadores[tipo](ev);
  return promesa;
}

function cacheDe(almacenes, parte) {
  const nombre = [...almacenes.keys()].find((n) => n.includes(parte));
  return nombre ? almacenes.get(nombre) : null;
}

async function main() {
  console.log("Service worker: precacheo y modo sin conexión\n");

  // 1. Instalación: guarda el caparazón
  {
    const { manejadores, almacenes } = nuevoEntorno({
      red: async () => new Response("ok", { status: 200 }),
    });
    await disparar(manejadores, "install", {});
    const estatico = cacheDe(almacenes, "estatico");
    chequear("crea el cache estático", !!estatico);
    chequear("guarda index.html", estatico.has(BASE + "index.html"));
    chequear("guarda app.js y estilos",
             estatico.has(BASE + "app.js") && estatico.has(BASE + "estilos.css"));
    chequear("guarda el manifest", estatico.has(BASE + "manifest.webmanifest"));
  }

  // 2. Sin red y sin nada guardado: responde 503 con JSON
  {
    const { manejadores } = nuevoEntorno();
    const respuesta = await disparar(manejadores, "fetch", {
      request: new Request(BASE + "api/datos"),
    });
    chequear("sin datos guardados devuelve 503", respuesta.status === 503,
             String(respuesta.status));
  }

  // 3. Con red: pasa la respuesta y la guarda
  {
    const cuerpo = JSON.stringify({ pique: { ahora: { puntaje: 70 } } });
    let pedidos = 0;
    const { manejadores } = nuevoEntorno({
      red: async () => { pedidos++; return new Response(cuerpo, { status: 200 }); },
    });
    const r1 = await disparar(manejadores, "fetch", {
      request: new Request(BASE + "api/datos?especie=mixto"),
    });
    chequear("con red devuelve el dato", r1.status === 200);
    chequear("con red no marca cache", !r1.headers.get("X-Tablero-Cache"));
    chequear("se hizo un solo pedido de red", pedidos === 1, String(pedidos));
  }

  // 4. El respaldo real: misma sesión, se corta la red
  {
    const cuerpo = JSON.stringify({ pique: { ahora: { puntaje: 70 } } });
    let hayRed = true;
    const { manejadores } = nuevoEntorno({
      red: async () => {
        if (!hayRed) throw new Error("sin red");
        return new Response(cuerpo, { status: 200 });
      },
    });
    await disparar(manejadores, "install", {});
    const r1 = await disparar(manejadores, "fetch", {
      request: new Request(BASE + "api/datos"),
    });
    chequear("primera visita con red", r1.status === 200);

    hayRed = false;
    const r2 = await disparar(manejadores, "fetch", {
      request: new Request(BASE + "api/datos?especie=corvina"),
    });
    chequear("con la red caída igual responde", r2.status === 200);
    chequear("marca que viene del cache",
             r2.headers.get("X-Tablero-Cache") === "1");
    const datos = await r2.json();
    chequear("el contenido guardado es el correcto",
             datos.pique.ahora.puntaje === 70);
  }

  // 5. Sin servidor (GitHub Pages): el pedido a api/datos cae en datos.json
  {
    const cuerpo = JSON.stringify({ pique: { ahora: { puntaje: 55 } } });
    const pedidos = [];
    const { manejadores } = nuevoEntorno({
      red: async (req) => {
        const url = typeof req === "string" ? req : req.url;
        pedidos.push(url);
        if (url.indexOf("/api/datos") !== -1) {
          return new Response("no existe", { status: 404 });
        }
        if (url.indexOf("datos.json") !== -1) {
          return new Response(cuerpo, { status: 200 });
        }
        return new Response("ok", { status: 200 });
      },
    });
    await disparar(manejadores, "install", {});
    const r = await disparar(manejadores, "fetch", {
      request: new Request(BASE + "api/datos"),
    });
    chequear("sin servidor usa datos.json", r.status === 200);
    const datos = await r.json();
    chequear("y devuelve el contenido estático", datos.pique.ahora.puntaje === 55);
    chequear("probó primero el servidor",
             pedidos.some((u) => u.indexOf("/api/datos") !== -1), pedidos.join(","));
    chequear("y después el archivo",
             pedidos.some((u) => u.indexOf("datos.json") !== -1), pedidos.join(","));
  }

  // 6. Navegación sin red: devuelve el index guardado
  {
    const { manejadores } = nuevoEntorno({
      red: async () => new Response("<h1>hola</h1>", { status: 200 }),
    });
    await disparar(manejadores, "install", {});
    // Node no deja construir un Request con mode "navigate": lo simulamos
    const req = { url: BASE, method: "GET", mode: "navigate" };
    const r = await disparar(manejadores, "fetch", { request: req });
    chequear("navegación sin red devuelve el index", r.status === 200);
  }

  // 7. Al activarse guarda el tablero, para que la primera visita ya sirva
  {
    const pedidos = [];
    const { manejadores, almacenes } = nuevoEntorno({
      red: async (req) => {
        pedidos.push(typeof req === "string" ? req : req.url);
        return new Response(JSON.stringify({ ok: true }), { status: 200 });
      },
    });
    await disparar(manejadores, "install", {});
    await disparar(manejadores, "activate", {});
    const datos = cacheDe(almacenes, "datos");
    chequear("al activarse pide el tablero",
             pedidos.some((u) => u.indexOf("/api/datos") !== -1),
             pedidos.join(","));
    chequear("y lo deja guardado", !!datos && datos.has(BASE + "__ultimo"));
  }

  // 8. Las claves del cache quedan absolutas (sirven en subcarpeta)
  {
    const { manejadores, almacenes } = nuevoEntorno({
      red: async () => new Response("ok", { status: 200 }),
    });
    await disparar(manejadores, "install", {});
    const estatico = cacheDe(almacenes, "estatico");
    chequear("las claves del cache son absolutas",
             [...estatico.keys()].every((k) => k.startsWith("http://")),
             [...estatico.keys()].slice(0, 2).join(","));
  }

  console.log("");
  if (fallas) {
    console.log(fallas + " falla(s)");
    process.exit(1);
  }
  console.log("Service worker en orden.");
}

main().catch((e) => { console.error(e); process.exit(1); });