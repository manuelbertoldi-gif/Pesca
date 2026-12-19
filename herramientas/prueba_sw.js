/* Prueba del service worker con un entorno simulado.
   Verifica el precacheo, el respaldo sin conexión y la caída al archivo
   estático de cada lugar cuando no hay servidor (GitHub Pages). Se corre con:
       node herramientas/prueba_sw.js
*/

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const RAIZ = path.join(__dirname, "..");
const codigo = fs.readFileSync(path.join(RAIZ, "docs", "sw.js"), "utf8");

const ORIGEN = "http://local";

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
  const href = opciones.href || ORIGEN + "/sw.js";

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
    location: { origin: ORIGEN, href },
    addEventListener(tipo, fn) { manejadores[tipo] = fn; },
    skipWaiting: async () => {},
    clients: {
      claim: async () => {},
      matchAll: async () => opciones.ventanas || [],
    },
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

function json(datos, estado = 200) {
  return new Response(JSON.stringify(datos), { status: estado });
}

function baseDe(almacenes) {
  const estatico = cacheDe(almacenes, "estatico");
  const clave = [...estatico.keys()].find((k) => k.endsWith("/index.html"));
  return clave ? clave.slice(0, -"index.html".length) : null;
}

async function main() {
  console.log("Service worker: precacheo y modo sin conexión\n");

  // 1. Instalación: guarda el caparazón de la app
  {
    const { manejadores, almacenes } = nuevoEntorno({
      red: async () => new Response("ok", { status: 200 }),
    });
    await disparar(manejadores, "install", {});
    const estatico = cacheDe(almacenes, "estatico");
    chequear("crea el cache estático", !!estatico);
    chequear("guarda index.html", estatico.has(ORIGEN + "/index.html"));
    chequear("guarda app.js y estilos",
             estatico.has(ORIGEN + "/app.js")
             && estatico.has(ORIGEN + "/estilos.css"));
    chequear("guarda la página de notas y su script",
             estatico.has(ORIGEN + "/notas.html")
             && estatico.has(ORIGEN + "/notas.js"));
    chequear("guarda el manifest",
             estatico.has(ORIGEN + "/manifest.webmanifest"));
    chequear("las claves del cache son absolutas",
             [...estatico.keys()].every((k) => k.startsWith("http://")),
             [...estatico.keys()].slice(0, 2).join(","));
  }

  // 2. Sin red y sin nada guardado: 503 con JSON
  {
    const { manejadores } = nuevoEntorno();
    const r = await disparar(manejadores, "fetch", {
      request: new Request(ORIGEN + "/api/datos?lugar=hinojo"),
    });
    chequear("sin datos guardados devuelve 503", r.status === 503,
             String(r.status));
    const cuerpo = await r.json();
    chequear("el 503 explica el problema", !!cuerpo.error);
  }

  // 3. Con red guarda la respuesta; al cortarse la red la sirve de nuevo
  {
    let pedidos = 0;
    let hayRed = true;
    const { manejadores, almacenes } = nuevoEntorno({
      red: async () => {
        if (!hayRed) throw new Error("sin red");
        pedidos++;
        return json({ lugar: { id: "hinojo" },
                      pique: { ahora: { puntaje: 70 } } });
      },
    });
    const url = ORIGEN + "/api/datos?lugar=hinojo&especie=pejerrey";
    const r = await disparar(manejadores, "fetch", {
      request: new Request(url),
    });
    chequear("con red devuelve el dato", r.status === 200);
    chequear("se hizo un solo pedido de red", pedidos === 1, String(pedidos));
    const datos = cacheDe(almacenes, "datos");
    chequear("guardó la respuesta con su URL", datos.has(url));

    // 4. Se corta la red: la misma URL sale del cache
    hayRed = false;
    const r2 = await disparar(manejadores, "fetch", {
      request: new Request(url),
    });
    chequear("sin red responde con la copia guardada", r2.status === 200,
             String(r2.status));
    const guardado = await r2.json();
    chequear("el contenido guardado es el correcto",
             guardado.pique.ahora.puntaje === 70);
    chequear("no volvió a pedir a la red", pedidos === 1, String(pedidos));
  }

  // 5. Sin servidor (GitHub Pages): api/datos da 404 y cae al archivo
  {
    const pedidos = [];
    const { manejadores, almacenes } = nuevoEntorno({
      red: async (req) => {
        const url = typeof req === "string" ? req : req.url;
        pedidos.push(url);
        if (url.indexOf("/api/datos") !== -1) {
          return new Response("no existe", { status: 404 });
        }
        if (url.indexOf("/datos/hinojo.json") !== -1) {
          return json({ lugar: { id: "hinojo" }, pique: { ahora: { puntaje: 55 } } });
        }
        if (url.indexOf("/datos/hinojo-especies.json") !== -1) {
          return json({ especies: {} });
        }
        return new Response("ok", { status: 200 });
      },
    });
    await disparar(manejadores, "install", {});
    const r = await disparar(manejadores, "fetch", {
      request: new Request(ORIGEN + "/api/datos?lugar=hinojo&especie=mixto"),
    });
    chequear("sin servidor usa el archivo del lugar", r.status === 200);
    const datos = await r.json();
    chequear("y devuelve el contenido estático",
             datos.pique.ahora.puntaje === 55);
    chequear("probó primero el servidor",
             pedidos.some((u) => u.indexOf("/api/datos") !== -1),
             pedidos.join(","));
    chequear("y después el archivo del lugar",
             pedidos.some((u) => u.indexOf("/datos/hinojo.json") !== -1),
             pedidos.join(","));
    chequear("dejó el archivo guardado",
             cacheDe(almacenes, "datos").has(ORIGEN + "/datos/hinojo.json"));

    const rv = await disparar(manejadores, "fetch", {
      request: new Request(ORIGEN + "/datos/hinojo-especies.json"),
    });
    chequear("también atiende las variantes por especie", rv.status === 200);
    chequear("guarda las variantes por especie",
             cacheDe(almacenes, "datos").has(
               ORIGEN + "/datos/hinojo-especies.json"));
  }

  // 6. Al activarse guarda los cuatro lugares
  {
    const pedidos = [];
    const { manejadores, almacenes } = nuevoEntorno({
      red: async (req) => {
        const url = typeof req === "string" ? req : req.url;
        pedidos.push(url);
        if (url.indexOf("/api/datos") !== -1) {
          return new Response("no existe", { status: 404 });
        }
        return json({ lugar: { id: "x" } });
      },
    });
    await disparar(manejadores, "install", {});
    await disparar(manejadores, "activate", {});
    const datos = cacheDe(almacenes, "datos");
    for (const id of ["berisso", "gualeguaychu", "hinojo", "agustina"]) {
      chequear("guardó los datos de " + id,
               datos.has(ORIGEN + "/datos/" + id + ".json"));
    }

    // Con los cuatro guardados, sin red responde cualquier lugar.
    const sinRed = nuevoEntorno({
      red: async () => { throw new Error("sin red"); },
    });
    const r = await disparar(sinRed.manejadores, "fetch", {
      request: new Request(ORIGEN + "/api/datos?lugar=agustina"),
    });
    chequear("sin red, sin copia previa, devuelve 503",
             r.status === 503, String(r.status));
  }

  // 7. Navegación sin red: devuelve el index guardado
  {
    const { manejadores } = nuevoEntorno({
      red: async () => new Response("<h1>hola</h1>", { status: 200 }),
    });
    await disparar(manejadores, "install", {});
    const req = { url: ORIGEN + "/", method: "GET", mode: "navigate" };
    const r = await disparar(manejadores, "fetch", { request: req });
    chequear("navegación devuelve el index", r.status === 200);
  }

  // 8. Los archivos de la app se guardan al pasar; sin red se sirven igual
  {
    let hayRed = true;
    const { manejadores, almacenes } = nuevoEntorno({
      red: async () => {
        if (!hayRed) throw new Error("sin red");
        return new Response("contenido", { status: 200 });
      },
    });
    await disparar(manejadores, "install", {});
    await disparar(manejadores, "fetch", {
      request: new Request(ORIGEN + "/app.js"),
    });
    chequear("guardó app.js",
             cacheDe(almacenes, "estatico").has(ORIGEN + "/app.js"));
    hayRed = false;
    const r = await disparar(manejadores, "fetch", {
      request: new Request(ORIGEN + "/iconos/icono-192.png"),
    });
    chequear("sin red igual sirve los íconos", r.status === 200);
  }

  // 9. No intercepta POST ni rutas que no son de la app
  {
    const { manejadores } = nuevoEntorno();
    const post = await disparar(manejadores, "fetch", {
      request: new Request(ORIGEN + "/api/pesos", { method: "POST" }),
    });
    chequear("no toca los POST", post === null);
    const salud = await disparar(manejadores, "fetch", {
      request: new Request(ORIGEN + "/api/salud"),
    });
    chequear("no toca las rutas de la API que no son datos",
             salud === null);
  }

  // 10. Publicada en una subcarpeta (GitHub Pages: /Pesca/)
  {
    const href = ORIGEN + "/Pesca/sw.js";
    const base = ORIGEN + "/Pesca/";
    const pedidos = [];
    const { manejadores, almacenes } = nuevoEntorno({
      href,
      red: async (req) => {
        const url = typeof req === "string" ? req : req.url;
        pedidos.push(url);
        if (url.indexOf("/api/datos") !== -1) {
          return new Response("no existe", { status: 404 });
        }
        if (url.indexOf("/datos/berisso.json") !== -1) {
          return json({ lugar: { id: "berisso" } });
        }
        return new Response("ok", { status: 200 });
      },
    });
    await disparar(manejadores, "install", {});
    const estatico = cacheDe(almacenes, "estatico");
    chequear("la base respeta la subcarpeta",
             estatico.has(base + "index.html"), base);
    chequear("el índice se guarda en la subcarpeta",
             baseDe(almacenes) === base, String(baseDe(almacenes)));
    const r = await disparar(manejadores, "fetch", {
      request: new Request(base + "api/datos?lugar=berisso"),
    });
    chequear("en subcarpeta también cae al archivo", r.status === 200);
    chequear("pidió el archivo dentro de la subcarpeta",
             pedidos.some((u) => u.indexOf("/Pesca/datos/berisso.json") !== -1),
             pedidos.join(","));
  }

  // 11. Al actualizar desde otra versión, recarga la pestaña abierta
  {
    const navegadas = [];
    const entorno = nuevoEntorno({
      red: async () => new Response("ok", { status: 200 }),
      ventanas: [{
        url: ORIGEN + "/Pesca/?lugar=hinojo",
        navigate: async (url) => { navegadas.push(url); },
      }],
    });
    entorno.almacenes.set("pesca-v7-estatico", new Map());
    await disparar(entorno.manejadores, "install", {});
    await disparar(entorno.manejadores, "activate", {});
    chequear("al actualizar recarga la pestaña abierta",
             navegadas.length === 1 &&
             navegadas[0].indexOf("hinojo") !== -1,
             navegadas.join(","));
    chequear("al actualizar borra la caché anterior",
             !entorno.almacenes.has("pesca-v7-estatico"));
  }

  // 12. En la primera instalación no hace falta recargar nada
  {
    const navegadas = [];
    const { manejadores } = nuevoEntorno({
      red: async () => new Response("ok", { status: 200 }),
      ventanas: [{
        url: ORIGEN + "/?lugar=hinojo",
        navigate: async (url) => { navegadas.push(url); },
      }],
    });
    await disparar(manejadores, "install", {});
    await disparar(manejadores, "activate", {});
    chequear("la primera instalación no recarga la pestaña",
             navegadas.length === 0, navegadas.join(","));
  }

  console.log("");
  if (fallas) {
    console.log(fallas + " falla(s)");
    process.exit(1);
  }
  console.log("Service worker en orden.");
}

main().catch((e) => { console.error(e); process.exit(1); });