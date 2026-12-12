#!/usr/bin/env bash
# Publicar una versión de Lexa: del repo privado al público (vurix-research/lexa-agent-public).
#
#   scripts/release.sh X.Y.Z               paso 1: pone VERSION, mueve [Unreleased] del CHANGELOG a [X.Y.Z] - fecha
#                                          y corre los chequeos baratos. Después revisá el CHANGELOG y commiteá
#                                          VERSION y CHANGELOG.md en este repo (git commit VERSION CHANGELOG.md).
#   scripts/release.sh X.Y.Z RUTA_CLON     paso 2: exporta HEAD de este repo (git archive, sin nada sin commitear) al
#                                          clon del público, lo commitea con el autor del proyecto y MUESTRA el push.
#                                          No pushea: el push a main dispara .github/workflows/publicar.yml.
set -euo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$AQUI")"
cd "$REPO"

V="${1:-}"
CLON="${2:-}"
[[ "$V" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "uso: scripts/release.sh X.Y.Z [RUTA_CLON_PUBLICO]" >&2; exit 2; }
ACTUAL="$(head -n1 VERSION | tr -d '[:space:]')"

chequeos() {
  echo "== chequeos baratos"
  local f
  for f in install.sh instalar.sh instalar-lexa uninstall.sh lib/*.sh packaging/*.sh scripts/release.sh; do
    bash -n "$f" || { echo "bash -n falló en $f" >&2; exit 1; }
  done
  if command -v shellcheck >/dev/null 2>&1; then
    shellcheck -S error install.sh instalar.sh instalar-lexa uninstall.sh scripts/release.sh || exit 1
  else
    echo "   (shellcheck no está: solo bash -n)"
  fi
  python3 - <<'PY' || { echo "py_compile falló" >&2; exit 1; }
import py_compile, subprocess, tempfile, os
archivos = subprocess.run(["git", "ls-files", "*.py"], capture_output=True, text=True, check=True).stdout.split()
tmp = tempfile.mkdtemp()
for f in archivos:
    py_compile.compile(f, cfile=os.path.join(tmp, "x.pyc"), doraise=True)
print(f"   py_compile: {len(archivos)} archivos")
PY
  if [ -f packaging/test-armar.sh ]; then
    bash packaging/test-armar.sh >/dev/null || { echo "packaging/test-armar.sh falló" >&2; exit 1; }
    echo "   test-armar.sh: OK"
  fi
}

if [ -z "$CLON" ]; then
  # ---- paso 1: VERSION y CHANGELOG
  [ "$(printf '%s\n%s\n' "$ACTUAL" "$V" | sort -V | tail -n1)" = "$V" ] && [ "$V" != "$ACTUAL" ] \
    || { echo "la versión nueva ($V) tiene que ser mayor que la actual ($ACTUAL)" >&2; exit 1; }
  python3 - "$V" <<'PY'
import datetime, pathlib, re, sys
v = sys.argv[1]
p = pathlib.Path("CHANGELOG.md")
texto = p.read_text(encoding="utf-8")
m = re.search(r"^## \[Unreleased\][ \t]*\n", texto, re.M)
if not m:
    sys.exit("no encuentro '## [Unreleased]' en CHANGELOG.md")
resto = texto[m.end():]
prox = re.search(r"^## \[", resto, re.M)
cuerpo = resto[: prox.start()] if prox else resto
if f"## [{v}]" in texto:
    sys.exit(f"CHANGELOG.md ya tiene [{v}]")
if not cuerpo.strip():
    sys.exit("[Unreleased] está vacío: escribí los cambios antes de publicar")
fecha = datetime.date.today().isoformat()
nuevo = texto[: m.end()] + "\n" + f"## [{v}] - {fecha}\n" + cuerpo.rstrip("\n") + "\n\n" + resto[len(cuerpo):]
p.write_text(nuevo, encoding="utf-8")
print(f"CHANGELOG.md: [Unreleased] pasó a [{v}] - {fecha}")
PY
  printf '%s\n' "$V" > VERSION
  echo "VERSION: $ACTUAL -> $V"
  chequeos || { echo "Los chequeos fallaron. VERSION y CHANGELOG ya cambiaron: revertí con  git checkout -- VERSION CHANGELOG.md" >&2; exit 1; }
  echo
  echo "Revisá el CHANGELOG y después commiteá (en este repo, privado):"
  echo "  git commit -m \"Lexa Agent $V\" -- VERSION CHANGELOG.md"
  echo "Luego exportá y publicá:"
  echo "  scripts/release.sh $V /ruta/al/clon/de/lexa-agent-public"
  exit 0
fi

# ---- paso 2: exportar HEAD al clon del público
[ "$(head -n1 VERSION | tr -d '[:space:]')" = "$V" ] || { echo "VERSION de HEAD no es $V: primero el paso 1 y el commit" >&2; exit 1; }
git diff --quiet HEAD -- VERSION CHANGELOG.md || { echo "VERSION o CHANGELOG.md sin commitear: commiteá antes de exportar" >&2; exit 1; }
git show "HEAD:CHANGELOG.md" | grep "^## \[$V\] - " >/dev/null || { echo "HEAD no tiene [$V] en el CHANGELOG" >&2; exit 1; }
chequeos

[ -d "$CLON/.git" ] || { echo "$CLON no es un clon git" >&2; exit 1; }
URL="$(git -C "$CLON" remote get-url origin)"
case "$URL" in
  *vurix-research/lexa-agent-public*) ;;
  *) echo "el origin del clon no es vurix-research/lexa-agent-public: $URL" >&2; exit 1 ;;
esac
[ "$(git -C "$CLON" rev-parse --abbrev-ref HEAD)" = "main" ] || { echo "el clon no está en main" >&2; exit 1; }
[ -z "$(git -C "$CLON" status --porcelain)" ] || { echo "el clon tiene cambios sin commitear: revisalo" >&2; exit 1; }

git -C "$CLON" fetch -q origin main
git -C "$CLON" merge-base --is-ancestor origin/main HEAD \
  || { echo "el clon está atrás de origin/main: git -C \"$CLON\" pull --ff-only" >&2; exit 1; }

# el árbol público queda igual al archivo de HEAD (sin lo que no está en git)
find "$CLON" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
git archive HEAD | tar -x -C "$CLON"
git -C "$CLON" add -A
if git -C "$CLON" diff --cached --quiet; then
  echo "el público ya tiene este contenido: no hay nada que commitear" >&2; exit 1
fi
git -C "$CLON" -c user.name="Vurix Research" -c user.email="contact@vurix.site" \
  commit -q -m "Lexa Agent $V"
echo "Commit listo en $CLON: $(git -C "$CLON" log --format='%h %an <%ae> %s' -1)"
echo
echo "NO se pushó. Para publicar (dispara publicar.yml cuando CI pasa en main):"
echo "  git -C \"$CLON\" push origin main"
