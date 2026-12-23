# Tablero de pesca — cuatro puntos

Junta clima, viento, lluvia, el estado del agua, luna y noticias de la zona, y
con eso estima cómo va a estar el pique en **cuatro puntos de pesca**. Se usa en
la compu o **instalado como app en el celular**, y se puede publicar para
pasárselo a otros por WhatsApp.

| Punto | Dónde | Tipo de agua |
|---|---|---|
| **Malecones de Berisso** | Río de la Plata, frente a Isla Paulino | marea y correntada |
| **El Point de Carlos** (Gualeguaychú) | Río Uruguay, frente a la ciudad | caudal del río |
| **Laguna Hinojo Grande** | entre Pehuajó y Trenque Lauquen | nivel por viento |
| **Laguna Agustina** | cerca de Rojas, partido de Junín | nivel por viento |

El menú de arriba cambia de punto sin recargar la app: cambia el clima, el
agua, las especies disponibles y las noticias. La dirección guarda el lugar
(`?lugar=hinojo`), así que se puede compartir el link de un punto concreto.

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

Queda en <http://127.0.0.1:8765>. Para arrancar directo en un punto:

```sh
python3 servidor.py --abrir
# y después: http://127.0.0.1:8765/?lugar=agustina
```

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
últimos datos que bajó de los cuatro puntos.

La app busca actualizaciones al abrir, al volver desde segundo plano y cada
media hora. Si hay una versión nueva, recarga sola para no quedarse con el
código viejo; los datos del pique también se refrescan al volver. Si el
navegador se queda pegado, al pie está **Actualizar app** para forzarla.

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

El botón **Compartir** arma el mensaje solo, con el resumen del punto que estás
mirando y su link:

> 🎣 Pesca en Laguna Hinojo Grande
> Ahora: 57/100 (Regular)
> Mejor momento: viernes 18 06:00–10:00 (72/100)
> Laguna: nivel -12% (nivel parejo) · batido 12%
> Luna: cuarto creciente, 44%
> https://…/?lugar=hinojo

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
actualiza los datos de los cuatro puntos cada 30 minutos.

Una vez publicado, la Mac puede estar apagada: la app la sirve GitHub y la
tarea de GitHub actualiza los datos sola. La Mac solo hace falta si abrís la
dirección local `http://192.168.x.x:8765`.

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
código): baja clima, agua y notas con el mismo Python de siempre, y deja un
archivo por punto en `docs/datos/<id>.json` (con la especie por defecto) y un
`docs/datos/<id>-especies.json` con el pique de todas las especies. Ese segundo
archivo es el que permite cambiar de especie en la app publicada.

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

- **Los datos tienen hasta ~30 minutos de antigüedad.** Para viento, agua y
  luna es indistinto; si querés el dato al instante, usá el servidor local.
- **El botón "Actualizar" no cambia el clima**: vuelve a leer el mismo archivo
  hasta que la tarea lo regenere.
- **La especie se puede cambiar también en la versión publicada**: cada punto
  publica un archivo `datos/<id>-especies.json` con el pique de todas sus
  especies. El selector de arriba lo usa y recuerda la última especie elegida.
  Si el archivo de variantes no está, la app avisa y deja la especie publicada.
- **Los pesos del modelo del servidor no se pueden guardar** en la versión
  publicada (no hay servidor que los reciba). Pero tu **cálculo personal** sí
  se puede guardar en este dispositivo desde **Cálculo** → **Calcular**.

### Mantenimiento: la tabla de mareas

GitHub no puede leer la fuente oficial de mareas, así que la versión publicada
usa la tabla que queda guardada en `pesca/oficiales/`. Cada dos o tres semanas:

```sh
python3 herramientas/traer_mareas.py
```

y subir el cambio. Cubre unas cuatro semanas; si se vence, la marea pasa a
"estimada" (el respaldo por modelo).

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
| **Pique ahora** | Puntaje de 0 a 100 con un veredicto ("Malo" a "Muy bueno") y los dos motivos que más empujan para arriba y para abajo. Al lado aparece **tu cálculo**, con tus propios pesos. Abajo, el mejor momento de la semana. |
| **Próximos días** | Una tarjeta por día con el puntaje, la etiqueta y **su mejor ventana de cuatro horas**. El mejor día marcado con distintivo. Más abajo, la tabla con viento, lluvia, temperaturas y luna. Al día en curso solo le cuentan las horas que faltan. |
| **Viento, lluvia y cielo** | Viento, ráfagas, dirección, lluvia y probabilidad, presión y su tendencia, nubosidad, temperatura del aire y del agua. Tabla hora por hora de las próximas 24 h. |
| **Pique hora por hora** | Las 48 h que vienen en barras de color; tocás una hora y ves el desglose de los once factores. Abajo, las mejores ventanas de la semana. |
| **El agua** | Cambia según el punto: en Berisso, **mareas y correntada**; en Gualeguaychú, **caudal del río**; en las lagunas, **nivel y batido**. Siempre con estado actual, gráfico y tabla de 7 días. |
| **Guía de especies** | Cómo se comporta cada pez de ese punto: mejor época, horario, temperatura, turbidez y viento que prefiere, con una nota de conducta. |
| **Luna** | Fase, porcentaje iluminado, edad, salida y puesta, tránsito, y los períodos solunares mayores y menores (los "horarios" clásicos de actividad). |
| **Cómo se calcula** | Fórmula, valor y aporte de cada factor, y un simulador de pesos que recalcula el puntaje al instante. El botón **Calcular** guarda tu resultado en este dispositivo y lo muestra al lado del sistema en **Pique ahora**. |
| **Notas** (pestaña) | Notas de pesca de la zona del punto, con medio y fecha, que abren la nota original. Se abren en una página aparte desde el índice; no ocupan una sección del tablero. |

Las **notas** no van dentro del tablero: la pestaña **Notas** del índice abre
`notas.html?lugar=<punto>` (también se puede enlazar directo).

Al abrir, el tablero muestra solo **Ahora** y **Próximos días**. Las demás
secciones se abren desde las pestañas de arriba.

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

### El agua: tres modelos distintos

**Berisso — marea.** [tide-forecast.com](https://www.tide-forecast.com/locations/La-Plata-Argentina/tides/latest),
estación **La Plata (Puerto La Plata)**, a unos 8 km del malecón. Trae 28 días
de pleamares y bajamares. La página solo publica los extremos, no la curva:
entre dos extremos la altura se interpola con una cosenoide (la forma estándar
de reconstruir la marea astronómica) y **la derivada de esa curva es la
correntada**: máxima a media marea, nula en las paradas. Si la tabla oficial no
responde, se usa un modelo global y el tablero lo aclara.

**Gualeguaychú — caudal.** Modelo hidrológico **GloFAS** (Copernicus), servido
por Open-Meteo: caudal diario en m³/s, 30 días atrás y 14 adelante. Se compara
contra la **mediana de los últimos 30 días** del propio río, no contra una
tabla fija:

| Caudal / mediana | Nivel |
|---|---|
| menos de 0,55 | bajante fuerte |
| 0,55 – 0,80 | bajante |
| 0,80 – 1,15 | normal |
| 1,15 – 1,60 | crecida |
| más de 1,60 | crecida grande |

El índice de corriente llega a 100 cuando el río viene a 1,8 veces su mediana.
La serie diaria se interpola con coseno para puntuar hora por hora.

**Lagunas — nivel por viento.** No hay marea ni caudal: lo que mueve el agua es
el viento. El modelo acumula el empuje del viento contra la costa con un
"tanque" que se llena y se vacía con 6 horas de memoria:

```
esfuerzo = cos(dirección − rumbo del agua) · (viento / 25)²
s       ← s · e^(−Δt / 6 h) + esfuerzo · Δt
nivel   = 100 · tanh(s / 6)          (índice, no metros)
batido  = 100 · (0,6 · |s| / 6 + 0,4 · (viento / 38)²)
```

- **Nivel positivo**: el viento arrima agua a la costa (el agua sube).
- **Nivel negativo**: el viento la retira y queda barro al descubierto.
- **Batido**: mezcla y oleaje; agua turbia y peces dispersos.

En Hinojo Grande y Agustina la costa de acceso está al norte y el agua al sur,
así que el viento del **sur** arrima agua y el del **norte** la retira. El
número es **relativo** (‑100 a +100), no una altura en metros: sirve para
comparar horas y días, no para saber cuánta agua hay.

### Temperatura del agua
En la costa (Berisso) sale de la API marina de Open-Meteo. En el río y en las
lagunas no hay medición: se estima con **inercia térmica**, un filtro de primer
orden sobre la temperatura del aire (72 h de memoria en el río, 48 h en una
laguna poco profunda). El tablero lo marca como **estimada**.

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
RSS de **Google Noticias** (no pide clave). Cada punto tiene sus búsquedas
(seis en Berisso, cinco o seis en el resto), su ventana de 180 días y sus
**anclas**: la nota tiene que hablar de pesca y nombrar la zona. Se descartan
las de otro país y las que son de otro lugar con lagunas homónimas (por
ejemplo, Mar Chiquita de Córdoba cuando se busca la laguna de Rojas).

---

## Cómo se calcula el pique

Cada factor devuelve un valor entre **-1 y +1**. El puntaje es:

```
pique = 50 + 50 · Σ (peso_i · valor_i)      →  0 a 100
```

En el tablero, **Cómo se calcula el pique** muestra el valor actual de cada
factor, su aporte en puntos y un simulador. Los pesos que se ven son los
efectivos (ya incluyen el ajuste de la especie); al moverlos, el puntaje se
recalcula al instante. En la versión publicada, **Calcular** guarda tus pesos
en este dispositivo y muestra tu puntaje al lado del sistema. **Guardar en
servidor** solo funciona con el servidor local.

Los otros diez factores son comunes; el que describe el movimiento del agua
cambia según el tipo de lugar:

| Factor | Qué premia | Qué castiga |
|---|---|---|
| **Fuerza del viento** | la ventana de la especie (8–20 km/h en el mixto, 0–10 en la tararira, 10–28 en la corvina) | calma total para unas, viento fuerte para todas |
| **Dirección** | viento de la costa, que deja el agua limpia | viento del sector del agua, sobre todo sudestada |
| **Presión** | estable o subiendo despacio, 1013–1020 hPa | caída rápida (frente que entra) |
| **Lluvia** | seco o llovizna | lluvia fuerte, que enturbia y ensucia |
| **Temporada** | los meses de mejor pesca de la especie | fuera de temporada o en veda |
| **Luna** | nueva y llena (máxima influencia) | cuartos |
| **El agua** | marea con correntada / caudal normal o en crecida / nivel estable y poco batido | marea parada / bajante fuerte / agua retirada y batida |
| **Temperatura del agua** | dentro del rango de la especie | muy fría o muy caliente |
| **Claridad del agua** | la turbidez que prefiere: clara para el pejerrey, chocolate para el surubí | agua que no le sirve: chocolate para los visuales, demasiado clara para los de fondo |
| **Hora** | el horario de la especie: amanecer y atardecer, noche o pleno día | el horario opuesto |
| **Solunar** | período mayor o menor activo | fuera de período |

La temporada es la de **mejor pesca**, no la de desove: el dorado se pesca
mejor de marzo a julio aunque desove en primavera, y el sábalo tiene picos en
abril y octubre.

Hay doce perfiles de especie que cambian los pesos, el rango de temperatura,
la temporada, el horario, la turbidez y la ventana de viento:

| Especie | Agua | Mejor época | Actividad | Agua que busca |
|---|---|---|---|---|
| **Mixto** | 17–23 °C | todo el año | todo el día | se adapta |
| **Pejerrey** | 12–22 °C | abril a septiembre | amanecer y atardecer | clara a algo turbia |
| **Corvina** | 18–24 °C | noviembre a marzo | amanecer y atardecer | turbia |
| **Bagre** | 20–26 °C | octubre a marzo | noche | turbia |
| **Sábalo** | 19–25 °C | abril y octubre | día | turbia |
| **Boga** | 20–26 °C | octubre a marzo | amanecer y atardecer | turbia |
| **Dorado** | 18–26 °C | marzo a julio (y enero) | día | turbia |
| **Patí** | 20–26 °C | noviembre a marzo | noche | turbia |
| **Surubí** | 21–29 °C | noviembre a marzo | noche | bien turbia |
| **Tararira** | 20–26 °C | marzo–abril y octubre–noviembre | noche | turbia |
| **Carpa** | 20–27 °C | octubre a abril | amanecer y atardecer | turbia |
| **Mojarra** | 20–25 °C | octubre a marzo | día | clara |

Los perfiles salen de **FishBase**, Wikipedia, la **CARU** y trabajos de la
cuenca del Plata. Donde la fuente no da un número propio (sábalo, boga, patí,
bagre) se usa el rango general de la cuenca y queda anotado en el código: es
un supuesto explícito, no un dato inventado.

Bagre, patí, surubí y tararira son nocturnos; el pejerrey, la corvina, la boga
y la carpa se mueven en los crepúsculos; el dorado, el sábalo y la mojarra son
de día.

Cada punto trae solo las especies que tienen sentido: las lagunas no ofrecen
dorado ni surubí; Berisso no ofrece tararira; Gualeguaychú suma surubí,
tararira y dorado.

**Los pesos se editan desde el tablero** (sección "Cómo se calcula el pique"),
se guardan **por punto** en `datos/pesos/<id>.json` y se recalculan al
instante. Al guardar solo se guardan los que cambiaste; el resto sigue usando
el ajuste de la especie. Si la experiencia de años dice otra cosa, se corrige
ahí sin tocar el código. En GitHub Pages, **Calcular** guarda tu cálculo
personal solo en este dispositivo; **Guardar en servidor** queda para el
servidor local.

---

## Límites, dichos de frente

- **La marea es astronómica.** Una sudestada puede levantar el agua 1–2 m por
  encima de lo que dice la tabla. El viento entra en el modelo de pique, pero
  **no corrige la altura**. Si hay sudestada fuerte, la tabla se queda corta.
- **El nivel de las lagunas es un índice relativo**, no una cota. Sirve para
  saber si el agua está arrimada o retirada y cómo viene la tendencia; no para
  calcular profundidad ni para saber si llegás con el auto hasta la orilla.
- **GloFAS es un modelo global de ~5 km** y el caudal llega con retraso. Para
  el Río Uruguay sirve para ver la tendencia, no para clavar el nivel exacto
  contra el muelle.
- **La temperatura del agua en el río y las lagunas es estimada.** En días de
  viento fuerte o de entrada de agua de otra cuenca puede errarle varios grados.
- **El modelo de pique es heurístico.** Sale de prácticas conocidas de pesca
  (agua movida, agua limpia, presión estable, luna, nivel), no de un estudio
  estadístico de capturas. Es una ayuda para decidir, no una promesa.
- **Más allá de 72 h** el pronóstico vale poco; los días 5 a 7 son orientativos.
- **Las notas dependen de lo que indexe Google.** Si un medio local no aparece
  ahí, no va a estar en la lista.
- **La temporada y la actividad salen de la biología de cada especie**, no de
  una serie propia de capturas. Para pejerrey, dorado y tararira hay buena
  base; para sábalo, boga, patí y bagre el mes es orientativo.
- **La presión y los períodos solunares pesan poco a propósito.** La evidencia
  de que "activen" la pesca es débil o folclórica; quedan con peso mínimo.
- **La turbidez es estimada**, no medida: sale del viento, la lluvia de las
  últimas horas y el tipo de agua. Sirve para comparar horas, no para saber
  los centímetros de visibilidad.
- **No se modelan salinidad ni oxígeno disuelto.** La corvina es eurihalina y
  en verano el oxígeno puede caer en lagunas someras y calmas; son las dos
  variables que faltarían para afinar más.

---

## Estructura

```
Pesca/
├── iniciar.sh              arranca el servidor y abre el navegador
├── servidor.py             servidor HTTP + API JSON (?lugar=)
├── pruebas.py              pruebas de sanidad (python3 pruebas.py)
├── pesca/
│   ├── config.py           modos, factores, pesos base, especies y fuentes
│   ├── lugares.py          los cuatro puntos: coordenadas, especies, noticias
│   ├── util.py             HTTP con reintentos, caché en disco, rumbos
│   ├── astronomia.py       luna, sol, salidas/puestas y períodos solunares
│   ├── mareas.py           mareas de Berisso: parseo, curva y correntada
│   ├── rio.py              caudal del Uruguay con GloFAS
│   ├── laguna.py           nivel y batido por viento en las lagunas
│   ├── clima.py            Open-Meteo multi-modelo + temperatura del agua
│   ├── notas.py            RSS de noticias con filtro por lugar
│   ├── pique.py            el modelo de puntaje (tres modos de agua)
│   └── servicio.py         arma el paquete que consume el tablero
├── docs/
│   ├── index.html          estructura del tablero y menú de puntos
│   ├── estilos.css         estilos
│   ├── app.js              lógica de la interfaz y ruteo por lugar
│   ├── notas.html          página aparte con las notas de cada punto
│   ├── notas.js            carga y dibuja las notas de esa página
│   ├── manifest.webmanifest  datos para instalarlo como app
│   ├── sw.js               service worker (funcionar sin señal)
│   ├── datos/<id>.json     datos publicados de cada punto (los genera la tarea)
│   ├── datos/<id>-especies.json  pique de todas las especies de ese punto
│   └── iconos/             íconos de la app (PNG)
├── herramientas/
│   ├── construir_datos.py  arma docs/datos/<id>.json y <id>-especies.json
│   ├── iconos.py           genera los íconos (necesita Pillow, una sola vez)
│   └── prueba_sw.js        prueba del service worker (node)
├── Dockerfile              imagen para publicarlo
├── render.yaml             despliegue en Render (lo lee el Blueprint)
├── publicar.sh             prepara el repo y te guía para publicar
├── fly.toml                despliegue en Fly.io
└── datos/
    ├── cache/              respuestas guardadas (se regeneran solas)
    └── pesos/<id>.json     tus pesos del modelo, por punto
```

---

## Cambiar cosas

- **Un punto: nombre, coordenadas, especies o noticias** →
  `pesca/lugares.py`. Cada entrada tiene `lat`, `lon`, `tz`, `tipo`
  (`marea`, `rio` o `laguna`), `rumbo_agua` (hacia dónde está el agua desde la
  costa), `especies`, `especie_por_defecto`, `seccion` (títulos del bloque de
  agua) y `noticias` (búsquedas, anclas y medios).
- **Agregar un quinto punto** → copiar una entrada de `lugares.py`, sumarla a
  `ORDEN` y agregar su pestaña en `docs/index.html` (los datos se generan
  solos). Si es de un tipo nuevo de agua, hay que sumar el factor y el módulo.
- **Especies y pesos** → `ESPECIES` y `PESOS_BASE` en `pesca/config.py`. Cada
  perfil lleva `nombre`, `agua_opt`/`agua_tol` (temperatura), `nivel_opt`
  (nivel en laguna), `temporada` (meses de mejor pesca), `temporada_fuerza`,
  `desove`, `actividad` (`crepuscular`, `nocturno`, `diurno` o `continuo`),
  `turbidez` (0 clara – 1 turbia), `viento_opt`/`viento_tol`, `nota` (la que
  sale en la guía) y `pesos`.
- **Búsquedas de noticias** → `noticias["consultas"]` de cada lugar.
- **Cada cuánto refresca** → `TTL` en `pesca/config.py`.
- **Puerto del servidor** → `--puerto`.

### La API

| Ruta | Qué hace |
|---|---|
| `GET /api/datos?lugar=hinojo&especie=pejerrey` | paquete completo del punto |
| `GET /api/pesos?lugar=hinojo` | pesos efectivos y base |
| `POST /api/pesos?lugar=hinojo` | guarda `{"pesos": {...}}` |
| `GET /api/lugares` | lista de los cuatro puntos |
| `GET /api/salud` | chequeo rápido |

`lugar` es opcional en todas: sin él se usa Berisso.

## Pruebas

```sh
python3 pruebas.py                # backend, modelo, noticias y archivos
node herramientas/prueba_sw.js    # service worker: precacheo y sin conexión
```

Verifica la astronomía contra valores del USNO, la forma de la curva de marea,
el modelo de nivel de las lagunas (viento del sur arrima, del norte retira), la
interpolación del caudal, que el puntaje quede entre 0 y 100 y que la suma de
aportes cierre, y el filtro de noticias con casos reales (incluidos los falsos
positivos de Mar Chiquita de Córdoba y Ensenada, Baja California).

Para regenerar los datos publicados a mano:

```sh
python3 herramientas/construir_datos.py            # los cuatro
python3 herramientas/construir_datos.py --lugar hinojo
```

---

## Fuentes

- Clima y mar: [Open-Meteo](https://open-meteo.com) (ECMWF IFS, GFS)
- Mareas: [tide-forecast.com](https://www.tide-forecast.com/locations/La-Plata-Argentina/tides/latest)
- Caudal: [GloFAS / Copernicus](https://globalfloods.eu) vía Open-Meteo
- Noticias: [Google Noticias](https://news.google.com)
- Contraste visual: [Windy](https://www.windy.com/?-34.861,-57.873,10) · [Windguru](https://www.windguru.cz/)
- Tabla oficial: [Servicio de Hidrografía Naval](https://www.hidro.gov.ar/oceanografia/Tmareas/Form_Mareas.asp)
- Peces: [FishBase](https://www.fishbase.se) · [CARU](https://caru.org.uy) · [Wikipedia](https://es.wikipedia.org)
- Veda del dorado: CARU, Res. 111/2023
- Evidencia sobre presión, luna y turbidez: Stoner (2004), Journal of Fish Biology; revisión de turbidez en Freshwater Biology (2024)
- Referencias astronómicas: USNO, JPL Horizons