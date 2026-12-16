# Tablero de pesca — Malecones de Berisso

Junta clima, viento, lluvia, marea, luna y noticias de la zona, y con eso
estima cómo va a estar el pique en los malecones de Berisso (Río de la Plata).
Se usa en la compu o **instalado como app en el celular**, y se puede publicar
para pasárselo a otros por WhatsApp.

No necesita instalar nada: Python 3.9 o superior y listo. Todos los datos se
piden a internet y quedan cacheados en `datos/cache/`, así que si se corta la
conexión el tablero sigue mostrando lo último que sabía.

---

## Arrancar

```sh
./iniciar.sh
```

o, sin abrir el navegador solo:

```sh
python3 servidor.py
```

Queda en <http://127.0.0.1:8765>.

**Para abrirlo desde el celular en la misma red wifi:**

```sh
python3 servidor.py --host 0.0.0.0
```

y entrar a `http://<IP-de-la-mac>:8765` desde el teléfono. Por acá anda todo,
pero **no se puede instalar ni usar sin señal**: para eso hace falta HTTPS,
como se explica más abajo.

---

## Usarlo como app en el celular

El tablero es una **app web instalable** (PWA): se agrega a la pantalla de
inicio, abre sin la barra del navegador y **funciona sin señal** con los
últimos datos que bajó.

**Android (Chrome):** abrí la dirección y tocá **Instalar** en la barra del
tablero (o el menú ⋮ → «Instalar aplicación»).

**iPhone (Safari):** abrí la dirección y tocá **Compartir** → **«Agregar a
pantalla de inicio»**. Tiene que ser Safari; desde Chrome en iOS no se puede.

> **Ojo con esto:** el navegador solo permite instalar y guardar para uso sin
> conexión si la dirección es **HTTPS**. Por `http://192.168.x.x:8765` en la
> red de tu casa el tablero anda perfecto, pero no se puede instalar ni
> funciona sin señal. Para eso necesitás una dirección HTTPS: mirá la sección
> siguiente.

## Compartirlo por WhatsApp

El botón **Compartir** del tablero arma el mensaje solo, con el resumen del
día y el link:

> 🎣 Pesca en los malecones de Berisso
> Ahora: 59/100 (Regular)
> Mejor momento: martes 22 11:00–15:00 (78/100)
> Marea: creciendo 0.53 m · correntada 38%
> Luna: cuarto creciente, 46%
> https://…

En el celular abre el menú de compartir del sistema (elegís WhatsApp y el
contacto). En la compu abre WhatsApp Web con el texto listo.

Lo que **no** se puede es mandar el tablero como archivo adjunto: WhatsApp no
ejecuta páginas web, y además el tablero necesita internet para actualizarse.
Lo que se comparte es el **link**.

## Publicarlo para que ande en cualquier Android

**El requisito:** el navegador solo deja instalar una app web si la dirección
es **HTTPS**. Por `http://192.168.x.x:8765` el tablero anda, pero solo con la
Mac prendida y en la misma red: no se instala y no funciona con datos móviles.

Para que ande **en cualquier red, siempre, sin depender de tu Mac**, hay que
publicarlo. El camino que no pide cuentas nuevas ni servidor es **GitHub
Pages**: la app queda como sitio estático y una tarea automática de GitHub
actualiza los datos cada 30 minutos.

### Paso a paso (una sola vez)

1. **El repositorio tiene que ser público.** GitHub Pages gratis solo publica
   desde repositorios públicos.
   *Settings → General → bajá hasta "Danger Zone" → Change visibility →
   Make public*. No hay nada sensible en el proyecto: son solo los datos de
   pesca y el código.

2. **Subí los cambios** (si no lo hiciste):
   ```sh
   cd ~/Documents/Pesca
   git push
   ```

3. **Activá Pages.** *Settings → Pages → Source: "Deploy from a branch" →
   Branch: `main` → carpeta `/docs` → Save*.

4. Esperá un minuto. Tu dirección queda:

   ```
   https://TU-USUARIO.github.io/Pesca/
   ```

### Qué hace la tarea automática

`.github/workflows/datos.yml` corre cada 30 minutos (y también cuando subís
código): baja clima, mareas y notas con el mismo Python de siempre, y deja el
resultado en `docs/datos.json`, que es lo que lee la app.

- Se puede correr a mano: pestaña **Actions** → *Actualizar datos* →
  **Run workflow**.
- Si el repositorio pasa 60 días sin actividad, GitHub pausa las tareas
  programadas. Como la tarea deja un commit cada 30 minutos, no se pausa sola.

### Cómo lo instalan tus amigos en Android

1. Abren el link en **Chrome**.
2. Tocan **Instalar** (o menú ⋮ → *Instalar aplicación*).
3. Queda el ícono en el escritorio: pantalla completa, sin barra del navegador
   y **funciona sin señal** con los últimos datos guardados.

En iPhone igual, pero desde **Safari**: Compartir → *Agregar a pantalla de
inicio*.

### Lo que tenés que saber

- **Los datos tienen hasta ~30 minutos de antigüedad.** Para viento, marea y
  luna es indistinto; si querés el dato al instante, usá el servidor local.
- **El botón "Actualizar" no cambia el clima**: vuelve a leer el mismo archivo
  hasta que la tarea lo regenere.
- **Los pesos del modelo no se pueden guardar** en la versión publicada (no hay
  servidor que los reciba). Se cambian en el código.

### Alternativas

- **Servidor propio en Render** (datos al instante, pero la instancia gratis
  duerme a los 15 minutos): el `render.yaml` ya está en el proyecto. Entrá a
  <https://dashboard.render.com/blueprints> → *New Blueprint Instance* →
  elegí el repo → *Apply*.
- **Túnel, para probar un rato sin publicar**:
  ```sh
  ssh -R 80:localhost:8765 nokey@localhost.run
  ```
  Da una dirección `https://…` temporal que sirve mientras la Mac esté prendida.

## Qué muestra

| Bloque | Qué te dice |
|---|---|
| **Pique ahora** | Puntaje de 0 a 100 con un veredicto ("Malo" a "Muy bueno") y los dos motivos que más empujan para arriba y para abajo. Abajo, el mejor momento de la semana. |
| **Próximos días** | Lo primero que ves después del veredicto: una tarjeta por día con el puntaje, la etiqueta y **su mejor ventana de cuatro horas**. El día de la semana mejor marcado con distintivo. Más abajo, la tabla con viento, lluvia, temperaturas y luna. Al día en curso solo le cuentan las horas que faltan. |
| **Viento, lluvia y cielo** | Viento, ráfagas, dirección, lluvia y probabilidad, presión y su tendencia, nubosidad, oleaje y temperatura del agua. Tabla hora por hora de las próximas 24 h. |
| **Pique hora por hora** | Las 48 h que vienen en barras de color; tocás una hora y ves el desglose de los nueve factores. Abajo, las mejores ventanas de la semana. |
| **Próximos 7 días** | Resumen diario: pique máximo, viento, lluvia, temperaturas, sol y luna. |
| **Mareas y correntada** | Altura del agua ahora, si está entrando o saliendo, gráfico de 48 h con la correntada, y tabla de pleamares y bajamares de 7 días. |
| **Luna** | Fase, porcentaje iluminado, edad, salida y puesta, tránsito, y los períodos solunares mayores y menores (los "horarios" clásicos de actividad). |
| **Últimas notas** | Notas de pesca de Berisso y la zona, con medio y fecha, que abren la nota original. |

---

## De dónde sale cada dato

### Clima, viento y lluvia
[Open-Meteo](https://open-meteo.com), que sirve los modelos numéricos
**ECMWF IFS** y **GFS** — los mismos que hay detrás de Windguru y Windy. Se
piden los dos y el tablero muestra cuánto coinciden: cuando discrepan mucho,
el pronóstico es flojo y conviene mirar el mapa antes de salir.

> **Por qué no leo Windguru o Windy directamente:** ninguno de los dos tiene
> API abierta. La de Windguru (`iapi.php`) responde `401 Unauthorized` sin
> credenciales y la de Windy pide clave. Por eso el tablero usa los modelos de
> origen y, en la sección *Fuentes*, deja el **mapa de viento de Windy
> embebido** y el enlace directo a **Windguru** para contrastar a ojo.

### Mareas
[tide-forecast.com](https://www.tide-forecast.com/locations/La-Plata-Argentina/tides/latest),
estación **La Plata (Puerto La Plata)**, a unos 8 km del malecón. Trae 28 días
de pleamares y bajamares.

La página solo publica los extremos, no la curva. Entre dos extremos la altura
se interpola con una cosenoide (la forma estándar de reconstruir la marea
astronómica) y **la derivada de esa curva es la correntada**: máxima a media
marea, nula en las paradas. Eso es lo que ves en el gráfico y en el porcentaje
de "correntada".

Control de coherencia: La Plata marca unos **2 h 11 min antes** que Buenos
Aires, que es lo que tarda la onda de marea en subir el estuario. Los números
cierran.

### Luna
Cálculo astronómico propio, sin API: series de Meeus para la posición de la
luna y el sol, y búsqueda numérica de los cruces del horizonte.

Validado contra el **USNO** y el **JPL Horizons** para el 16/12/2026 en
Berisso:

| Dato | Sistema | Referencia |
|---|---|---|
| Salida de la luna | 12:14 | 12:14 |
| Puesta de la luna | 00:16 | 00:17 |
| Salida del sol | 05:32 | 05:32 |
| Cuarto creciente | 02:44 | 02:42 |
| Iluminación | 44,4 % | 44 % |
| AR lunar (error) | — | 0,7 minutos de arco |

### Notas
RSS de **Google Noticias** (no pide clave). Se hacen seis búsquedas
—`pesca Berisso`, `malecones Berisso`, `pesca Río de la Plata`, `pejerrey
Berisso`, `corvina Berisso`, `pesca Ensenada Río de la Plata`— con ventana de
180 días, se mezclan, se descartan las que no hablan de pesca o son de otro
país, y se ordenan por fecha.

---

## Cómo se calcula el pique

Cada factor devuelve un valor entre **-1 y +1**. El puntaje es:

```
pique = 50 + 50 · Σ (peso_i · valor_i)      →  0 a 100
```

| Factor | Qué premia | Qué castiga |
|---|---|---|
| **Fuerza del viento** | 8–20 km/h | calma total y todo lo que pase de 30 km/h |
| **Dirección** | viento de la costa (SO/O), que deja el agua limpia | viento del sector del río (NE/E/SE), sobre todo sudestada |
| **Presión** | estable o subiendo despacio, 1013–1020 hPa | caída rápida (frente que entra) |
| **Lluvia** | seco o llovizna | lluvia fuerte, que enturbia y ensucia |
| **Luna** | nueva y llena (máxima influencia) | cuartos |
| **Marea** | correntada moderada a fuerte | marea parada |
| **Temperatura del agua** | dentro del rango de la especie | muy fría o muy caliente |
| **Hora** | amanecer y atardecer (y la noche para el bagre) | pleno mediodía |
| **Solunar** | período mayor o menor activo | fuera de período |

Hay ocho perfiles de especie que cambian los pesos, el rango de temperatura
ideal y el horario:

| Especie | Agua ideal | Qué la mueve |
|---|---|---|
| **Mixto** | 17–23 °C | lo que haya; sirve cuando no buscás una en particular |
| **Pejerrey** | 13–19 °C | agua clara y fresca; la sudestada lo arruina |
| **Corvina** | 18–24 °C | correntada y agua turbia no la molestan |
| **Bagre** | 20–26 °C | nocturno, de fondo; la lluvia leve lo activa |
| **Sábalo** | 19–25 °C | cardumen, depende de la correntada |
| **Boga** | 20–26 °C | cardumen al pie del malecón, come cuando la corriente arrastra |
| **Dorado** | 21–27 °C | depredador; el agua turbia le esconde la presa |
| **Patí** | 20–26 °C | nocturno y de fondo, como el bagre |

Bagre y patí tienen además el horario invertido: la noche les suma en vez de
restar.

**Los pesos se editan desde el tablero** (sección "Cómo se calcula el pique"),
se guardan en `datos/pesos.json` y se recalculan al instante. Si la experiencia
de años en el malecón dice otra cosa, se corrige ahí.

---

## Límites, dichos de frente

- **La marea es astronómica.** Una sudestada puede levantar el agua 1–2 m por
  encima de lo que dice la tabla. El viento entra en el modelo de pique, pero
  **no corrige la altura**. Si hay sudestada fuerte, la tabla se queda corta.
- **El modelo de pique es heurístico.** Sale de prácticas conocidas de pesca en
  el Río de la Plata (agua movida, agua limpia, presión estable, luna), no de un
  estudio estadístico de capturas en Berisso. Es una ayuda para decidir, no una
  promesa.
- **Más allá de 72 h** el pronóstico vale poco; los días 5 a 7 son orientativos.
- **Las notas dependen de lo que indexe Google.** Si un medio local no aparece
  ahí, no va a estar en la lista.
- **La estación de marea está a 8 km.** En el malecón los horarios pueden correr
  unos minutos.

---

## Estructura

```
Pesca/
├── iniciar.sh              arranca el servidor y abre el navegador
├── servidor.py             servidor HTTP + API JSON (/api/datos, /api/pesos)
├── pruebas.py              pruebas de sanidad (python3 pruebas.py)
├── pesca/
│   ├── config.py           lugar, fuentes, especies y pesos del modelo
│   ├── util.py             HTTP con reintentos, caché en disco, rumbos
│   ├── astronomia.py       luna, sol, salidas/puestas y períodos solunares
│   ├── mareas.py           parseo de mareas, curva y correntada
│   ├── clima.py            Open-Meteo multi-modelo + datos marinos
│   ├── notas.py            RSS de noticias con filtro de relevancia
│   ├── pique.py            el modelo de puntaje
│   └── servicio.py         arma el paquete que consume el tablero
├── docs/
│   ├── index.html          estructura del tablero
│   ├── estilos.css         estilos
│   ├── app.js              lógica de la interfaz
│   ├── manifest.webmanifest  datos para instalarlo como app
│   ├── sw.js               service worker (funcionar sin señal)
│   └── iconos/             íconos de la app (PNG)
├── herramientas/
│   ├── iconos.py           genera los íconos (necesita Pillow, una sola vez)
│   └── prueba_sw.js        prueba del service worker (node)
├── construir_datos.py      arma docs/datos.json (lo usa GitHub Actions)
├── Dockerfile              imagen para publicarlo
├── render.yaml             despliegue en Render (lo lee el Blueprint)
├── publicar.sh             prepara el repo y te guía para publicar
├── fly.toml                despliegue en Fly.io
└── datos/
    ├── cache/              respuestas guardadas (se regeneran solas)
    └── pesos.json          tus pesos del modelo
```

---

## Cambiar cosas

- **Coordenadas o nombre del lugar** → `pesca/config.py`, diccionario `LUGAR`.
  El punto actual es la costa frente a Isla Paulino; sirve igual para cualquier
  muelle entre Punta Lara y La Balandra.
- **Especies y pesos** → `ESPECIES` y `PESOS_BASE` en `pesca/config.py`. Para
  sumar una especie alcanza con agregar una entrada con `nombre`, `agua_opt`
  (rango de temperatura del agua), `agua_tol` (cuánto aguanta fuera de rango),
  `pesos` y, si es de hábitos nocturnos, `nocturno: True`.
- **Búsquedas de noticias** → `NOTICIAS["consultas"]`.
- **Cada cuánto refresca** → `TTL` en `pesca/config.py`.
- **Puerto del servidor** → `--puerto`.

## Pruebas

```sh
python3 pruebas.py          # backend, modelo, noticias y archivos de la app
node herramientas/prueba_sw.js   # service worker: precacheo y modo sin conexión
```

Verifica la astronomía contra valores del USNO, la forma de la curva de marea,
que el puntaje quede entre 0 y 100 y que la suma de aportes cierre, y el filtro
de noticias con casos reales (incluidos los falsos positivos de Ensenada, Baja
California).

---

## Fuentes

- Clima y mar: [Open-Meteo](https://open-meteo.com) (ECMWF IFS, GFS)
- Mareas: [tide-forecast.com](https://www.tide-forecast.com/locations/La-Plata-Argentina/tides/latest)
- Noticias: [Google Noticias](https://news.google.com)
- Contraste visual: [Windy](https://www.windy.com/?-34.861,-57.873,10) · [Windguru](https://www.windguru.cz/)
- Tabla oficial: [Servicio de Hidrografía Naval](https://www.hidro.gov.ar/oceanografia/Tmareas/Form_Mareas.asp)
- Referencias astronómicas: USNO, JPL Horizons