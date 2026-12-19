# Cómo publicarlo, paso a paso

Una sola vez. Después la app queda andando sola, en una dirección fija que
podés mandar por WhatsApp y que funciona en cualquier Android, con wifi o con
datos móviles.

**Qué necesitás:** la cuenta de GitHub que ya creaste. Nada más. No hace falta
tarjeta, ni servidor, ni tener la Mac prendida.

---

## Por qué este camino

GitHub puede publicar el tablero como sitio web y, además, ejecutar una tarea
automática cada 30 minutos que baja los datos de clima, mareas y noticias y los
deja actualizados. Así la app no necesita ningún servidor: es un archivo que se
regenera solo.

La contra es que los datos pueden tener hasta media hora de antigüedad. Para
viento, marea y luna da igual.

---

## Paso 1 · Hacer público el repositorio

GitHub Pages gratis solo publica desde repositorios públicos.

1. Entrá a **https://github.com/manuelbertoldi-gif/Pesca**
2. **Settings** (arriba a la derecha)
3. Bajá hasta el final, a la caja roja **Danger Zone**
4. **Change visibility** → **Change to public** → escribí el nombre del repo
   para confirmar

No hay nada privado en el proyecto: es el código del tablero y los datos de
pesca.

---

## Paso 2 · Subir los cambios

En **Terminal**:

```sh
cd ~/Documents/Pesca
git push
```

Si te pide usuario y contraseña, la contraseña es un **token** (no la de
GitHub): se genera en <https://github.com/settings/tokens> → *Generate new
token (classic)* → tildá **repo** → copiá el texto y pegalo ahí.

---

## Paso 3 · Activar Pages

1. En el repositorio: **Settings** → **Pages** (menú de la izquierda)
2. En *Source* elegí **Deploy from a branch**
3. *Branch*: **main** · carpeta: **/docs**
4. **Save**

En un minuto aparece arriba el cartel verde con tu dirección:

```
https://manuelbertoldi-gif.github.io/Pesca/
```

Esa es la que mandás por WhatsApp.

---

## Paso 4 · Verificar que los datos se actualicen

1. En el repositorio, pestaña **Actions**
2. Tiene que aparecer *Actualizar datos*. Si no corrió todavía, entrá y tocá
   **Run workflow** → **Run workflow**
3. En un minuto el puntito se pone verde y se actualizan los archivos de
   `docs/datos/` (un archivo por punto y uno de especies por punto)

Si el puntito está rojo, entrá al detalle: el error más común es que el
repositorio no tenga permiso de escritura (*Settings → Actions → General →
Workflow permissions → Read and write permissions*).

---

## Paso 5 · Instalarla en el celular

1. Abrí la dirección en **Chrome** (no en otro navegador).
2. Menú **⋮** → **Instalar aplicación**.
3. Aceptá. Queda el ícono en el escritorio.

Abre a pantalla completa, sin barra del navegador, y **funciona sin señal** con
los últimos datos guardados.

---

## Si algo sale mal

| Lo que ves | Qué pasa | Solución |
|---|---|---|
| Pages dice *"Upgrade to GitHub Pro"* | El repo sigue privado | Repetí el Paso 1 |
| La página abre pero sin datos | La tarea todavía no corrió | Actions → *Actualizar datos* → **Run workflow** |
| La acción falla con *permission denied* | Faltan permisos de escritura | Settings → Actions → General → Workflow permissions → **Read and write** |
| No aparece **Instalar** | Estás en la dirección `http://` de tu wifi | Usá la de `https://…github.io` |
| Los datos quedaron viejos | GitHub pausa las tareas tras 60 días sin actividad | Actions → *Actualizar datos* → **Run workflow** |

---

## Cada tres semanas · refrescar la tabla de mareas

GitHub no puede leer la fuente oficial de mareas (tide-forecast le corta la
conexión a sus servidores), así que la app publicada usa una tabla de la
estación La Plata que está guardada en el proyecto. Alcanza para unas cuatro
semanas.

Cada dos o tres semanas, desde tu compu:

```sh
cd ~/Documents/Pesca
python3 herramientas/traer_mareas.py
git add pesca/oficiales
git commit -m "Tabla de mareas actualizada"
git push
```

Si te olvidás, no se rompe nada: la app sigue andando, pero la marea pasa a
decir "estimada" en vez de mostrar la tabla del puerto. Las pruebas te avisan
cuando quedan pocos días (`python3 pruebas.py`).

---

## Actualizar la app cuando cambie el código

```sh
cd ~/Documents/Pesca
git add -A
git commit -m "lo que cambié"
git push
```

GitHub Pages republica solo en un minuto, y la tarea regenera los datos. En el
celular, al abrir la app busca actualizaciones y, si hay una versión nueva, se
recarga una vez para tomarla.