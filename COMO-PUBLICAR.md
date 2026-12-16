# Cómo publicarlo, paso a paso

Esto se hace **una sola vez** y después el tablero queda andando solo, con una
dirección de internet que podés mandar por WhatsApp.

**Qué necesitás:** esta compu, conexión a internet y 15 minutos. No hace falta
saber programar ni usar la terminal.

---

## Antes que nada: por qué hay que hacer esto

El tablero hoy vive en tu compu. Para que un amigo lo abra desde su casa, tiene
que estar en internet. Y para que el celular lo deje **instalar como app**,
tiene que estar en internet *con candado* (dirección que empieza con `https`).

Hay un servicio, **Render**, que lo aloja gratis y le pone ese candado. Para
darle el código, Render lo lee de **GitHub**, que es una especie de Google Drive
para código. Por eso son dos cuentas. Las dos son gratis y se crean en dos
minutos.

---

## Paso 1 · Cuenta de GitHub

1. Entrá a **https://github.com/signup**
2. Poné tu email, una contraseña y un nombre de usuario (por ejemplo
   `manuelbertoldi`). Ese nombre va a quedar en la dirección del proyecto, así
   que elegí uno que no te moleste.
3. Te va a mandar un código por mail para confirmar. Lo pegás y listo.

> Si ya tenés cuenta de GitHub, salteá este paso.

---

## Paso 2 · Subir el proyecto

Elegí **una** de las dos formas.

### Forma A · Con GitHub Desktop (la más fácil)

1. Bajate la app gratis: **https://desktop.github.com** → instalala y abrila.
2. Arriba a la izquierda: **File** → **Add Local Repository…**
3. Tocá **Choose…** y elegí la carpeta del proyecto: `Documents/Pesca`
   (la que tiene adentro `servidor.py` y la carpeta `web`).
4. Te va a decir que no es un repositorio y te ofrece crearlo: tocá
   **create a repository** / **Create Repository**.
5. Arriba a la derecha aparece **Publish repository**. Tocalo.
6. Nombre: `pesca-berisso`. Si querés que sea privado, dejá tildado
   *Keep this code private* (Render igual lo puede leer, te va a pedir
   permiso después).
7. **Publish repository**. Esperá unos segundos.

Listo, el código está en GitHub.

### Forma B · Con la terminal

```sh
cd ~/Documents/Pesca
./publicar.sh
```

El script te va a decir el comando exacto para conectar el repositorio. Lo
pegás, corrés `./publicar.sh` otra vez y sube solo.

### Forma C · Arrastrando archivos en la web (sin instalar nada)

1. **https://github.com/new** → nombre `pesca-berisso` → **Create repository**
2. En la página que aparece, tocá **uploading an existing file**.
3. Abrí la carpeta `Pesca` en el Finder y **seleccioná los archivos de
   adentro** (no la carpeta): `servidor.py`, `iniciar.sh`, `Dockerfile`,
   `render.yaml`, y las carpetas `pesca` y `web`.
4. Arrastralos a la página del navegador. Esperá a que termine de subir.
5. Abajo, **Commit changes**.

> Ojo: hay que arrastrar **lo de adentro** de la carpeta, no la carpeta
> `Pesca`. Si no, el `Dockerfile` queda un nivel más abajo y Render no lo
> encuentra.

---

## Paso 3 · Cuenta de Render

1. Entrá a **https://dashboard.render.com/register**
2. Tocá **GitHub** (el botón de arriba). No hay que llenar nada: usa la cuenta
   del paso 1.
3. Autorizá el acceso cuando te pregunte.

---

## Paso 4 · Crear el servicio

1. Ya adentro de Render, entrá a **https://dashboard.render.com/blueprints**
2. Tocá **New Blueprint Instance**
3. Te lista tus repositorios. Elegí **pesca-berisso**.
   - Si no aparece, tocá **Configure account** y dale permiso a Render para
     ver ese repositorio.
4. Tocá **Apply** / **Create**.

No hay que configurar nada más: Render lee el archivo `render.yaml` que está en
el proyecto y arma todo solo.

Vas a ver una pantalla con los logs que van pasando. Tarda unos minutos la
primera vez. Cuando arriba diga **Live**, está andando.

---

## Paso 5 · Probar y compartir

Arriba de todo, en la ficha del servicio, aparece una dirección como:

```
https://pesca-berisso.onrender.com
```

1. Abrila en el navegador de la compu para confirmar que anda.
2. Mandala por WhatsApp (o tocá **Compartir** dentro del tablero).
3. En el celular: abrir el link en **Chrome** → tocar **Instalar**.

---

## Si algo sale mal

| Lo que ves | Qué pasa | Solución |
|---|---|---|
| Render dice *no repository found* | No le diste permiso a Render para ver tus repos | En Render: **Account Settings** → **GitHub** → **Configure account** → tildá `pesca-berisso` |
| El deploy falla con *Dockerfile not found* | Subiste la carpeta `Pesca` en vez de su contenido | Borrá el repo y repetí el Paso 2 arrastrando **los archivos de adentro** |
| Dice **Live** pero la página no abre | Todavía está arrancando | Esperá un minuto y recargá |
| La primera visita del día tarda ~30 s | El plan gratis duerme el servidor | Es normal, el tablero avisa «Despertando el servidor…» |
| No aparece el botón **Instalar** | Estás entrando por `http://` o desde la red de tu casa | Usá la dirección `https://…` de Render |

---

## Plan B · Si no querés crear cuentas

Con la compu prendida y el tablero corriendo, en la terminal:

```sh
ssh -R 80:localhost:8765 nokey@localhost.run
```

Te devuelve una dirección `https://algo.lhr.life`. Esa la podés mandar por
WhatsApp y también se instala como app. Dura mientras no cierres la terminal ni
apagues la compu.
