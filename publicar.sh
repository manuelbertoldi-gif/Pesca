#!/bin/sh
# Deja el proyecto listo para publicar en Render.
# Uso: ./publicar.sh
set -e
cd "$(dirname "$0")"

echo "Tablero de pesca — preparar publicación"
echo ""

if [ ! -d .git ]; then
  echo "· Inicializando repositorio git"
  git init -q
fi

git add -A

if ! git diff --cached --quiet 2>/dev/null; then
  git -c user.name="${GIT_AUTHOR_NAME:-Pesca}" \
      -c user.email="${GIT_AUTHOR_EMAIL:-pesca@local}" \
      commit -qm "Tablero de pesca (cuatro puntos)"
  echo "· Cambios guardados en un commit"
else
  echo "· No había cambios nuevos para guardar"
fi

rama=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)

if ! git remote get-url origin >/dev/null 2>&1; then
  usuario=$(git config user.name 2>/dev/null || echo "tu-usuario")
  usuario=$(echo "$usuario" | tr " " "-")
  echo ""
  echo "Falta conectar con GitHub. Son tres pasos:"
  echo ""
  echo "  1) Creá un repositorio vacío en https://github.com/new"
  echo "     Nombre: pesca-berisso   ·   Podés dejarlo privado."
  echo ""
  echo "  2) Conectalo y subí el código:"
  echo "     git remote add origin https://github.com/$usuario/pesca-berisso.git"
  echo "     git push -u origin $rama"
  echo ""
  echo "  3) Volvé a correr ./publicar.sh y te llevo a Render."
  exit 1
fi

echo "· Subiendo a GitHub (rama $rama)"
git push -u origin "$rama"

echo ""
echo "Listo. Últimos dos pasos en Render (gratis):"
echo ""
echo "  1) Entrá a https://dashboard.render.com/blueprints"
echo "     New Blueprint Instance → elegí el repo pesca-berisso"
echo "     Render lee render.yaml solo. Tocá Apply."
echo ""
echo "  2) En unos minutos te da la dirección:"
echo "     https://pesca-berisso.onrender.com"
echo ""
echo "Esa es la que mandás por WhatsApp. Se instala como app en cualquier Android."
command -v open >/dev/null 2>&1 && open "https://dashboard.render.com/blueprints" || true
