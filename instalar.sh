#!/usr/bin/env bash
# Lexa: instalación de un solo comando para cualquier Linux.
#   curl -fsSL https://github.com/vurix-research/lexa-linux/releases/latest/download/instalar.sh | bash
# Debian/Ubuntu/Mint… → lexa.deb · Fedora/openSUSE… → lexa.rpm · Arch/Manjaro/Endeavour… → paquete pacman · el resto → install.sh del código.
# Lexa no trae claves: cada persona pone las suyas (Groq, IA, voz xAI) en la guía inicial.
set -euo pipefail
case "${LEXA_IDIOMA:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in es*|ES*) EN=0 ;; *) EN=1 ;; esac
t() { if [ "$EN" -eq 1 ]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi; }
BASE="https://github.com/vurix-research/lexa-linux"
PAGES="https://vurix-research.github.io/lexa-linux"
TMP="$(mktemp -d)"; chmod 755 "$TMP"; trap 'rm -rf "$TMP"' EXIT
SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 || {
    t "Falta sudo (en Debian instalado con clave de root: su -c 'apt install sudo' y agregate al grupo sudo)." \
      "sudo is missing (on Debian installed with a root password: su -c 'apt install sudo' and add yourself to the sudo group)."
    exit 1
  }
  SUDO="sudo"
fi

bajar() {
  if command -v curl >/dev/null 2>&1; then curl -fL --progress-bar -o "$2" "$1"
  elif command -v wget >/dev/null 2>&1; then wget -q -O "$2" "$1"
  else
    t "Falta curl o wget para bajar Lexa: instalá uno (p. ej. sudo apt install curl) y volvé a correr esto."       "curl or wget is needed to download Lexa: install one (e.g. sudo apt install curl) and run this again."
    return 1
  fi
}

# Verifica la firma del tar con la clave pública de Lexa (solo esa clave, en un GNUPGHOME temporal).
# La huella fija es la de packaging/lexa-firma.asc. Sin gpg, sin firma o con otra clave: no se instala.
HUELLA=62B776C648B78D4FD892C2A25B6505C18F40D566
verificar_firma() {  # verificar_firma TAR ASC CLAVE
  command -v gpg >/dev/null 2>&1 || {
    t "Hace falta GnuPG para verificar la descarga (paquete gnupg). Instalalo y volvé a correr esto." \
      "GnuPG is needed to verify the download (package gnupg). Install it and run this again."
    return 1
  }
  local home="$TMP/gnupg"
  rm -rf "$home"; mkdir -m 700 "$home"
  gpg --homedir "$home" --batch --no-tty --no-autostart --quiet --import "$3" >/dev/null 2>&1 || true   # manda la verificación
  gpg --homedir "$home" --batch --no-tty --no-autostart --status-fd 1 --verify "$2" "$1" 2>/dev/null \
    | awk -v h="$HUELLA" '$1=="[GNUPG:]" && $2=="VALIDSIG" && ($3==h || $NF==h) {ok=1} END {exit !ok}' \
    || { t "La descarga no tiene la firma de Lexa: no la instalo." "The download is not signed by Lexa: not installing it."; return 1; }
}

# Baja un paquete de la release con su firma y lo deja en $TMP solo si es de Lexa. El resto son las órdenes para
# instalar GnuPG si falta (Debian nuevo no lo trae).
bajar_paquete() {  # bajar_paquete lexa.deb ORDEN...
  local f="$1"; shift
  command -v gpg >/dev/null 2>&1 || $SUDO "$@" || true   # si no se pudo, verificar_firma lo dice y corta
  bajar "$BASE/releases/latest/download/$f" "$TMP/$f" \
    && bajar "$BASE/releases/latest/download/$f.asc" "$TMP/$f.asc" \
    && bajar "$PAGES/lexa-firma.asc" "$TMP/lexa-firma.asc" \
    || { t "No pude bajar Lexa. Probá más tarde." "Could not download Lexa. Try again later."; return 1; }
  verificar_firma "$TMP/$f" "$TMP/$f.asc" "$TMP/lexa-firma.asc"
}

# Rechaza el tar si trae rutas absolutas, "..", o enlaces que apuntan afuera.
tar_seguro() {  # tar_seguro TAR
  tar tzf "$1" | awk '/^\// || /(^|\/)\.\.(\/|$)/ {bad=1} END {exit bad}' || return 1
  tar tvzf "$1" | awk '{t=""} /^l/ {n=split($0, a, " -> "); t=a[n]} /^h/ {n=split($0, a, " link to "); t=a[n]}
    t ~ /^\// || t ~ /(^|\/)\.\.(\/|$)/ {bad=1} END {exit bad}'
}

if [ -e /run/ostree-booted ] || command -v rpm-ostree >/dev/null 2>&1 || [ -e /etc/steamos-release ]; then
  t "Este Linux es inmutable (Silverblue, Kinoite, Bazzite, SteamOS…): Lexa todavía no se instala acá." \
    "This Linux is immutable (Silverblue, Kinoite, Bazzite, SteamOS…): Lexa can't be installed here yet."
  exit 1
fi

if command -v apt-get >/dev/null 2>&1; then
  t "Instalando Lexa (paquete .deb)…" "Installing Lexa (.deb package)…"
  bajar_paquete lexa.deb apt-get -o DPkg::Lock::Timeout=300 install -y gnupg || exit 1
  $SUDO apt-get -o DPkg::Lock::Timeout=300 install -y "$TMP/lexa.deb"
elif command -v dnf >/dev/null 2>&1; then
  t "Instalando Lexa (paquete .rpm)…" "Installing Lexa (.rpm package)…"
  bajar_paquete lexa.rpm dnf install -y gnupg2 || exit 1
  $SUDO dnf install -y "$TMP/lexa.rpm"
elif command -v zypper >/dev/null 2>&1; then
  t "Instalando Lexa (paquete .rpm)…" "Installing Lexa (.rpm package)…"
  bajar_paquete lexa.rpm env ZYPP_LOCK_TIMEOUT=300 zypper --non-interactive install gpg2 || exit 1
  # La firma ya se comprobó arriba; zypper no conoce la clave de Lexa y sin la opción no lo instala.
  $SUDO env ZYPP_LOCK_TIMEOUT=300 zypper --non-interactive install --allow-unsigned-rpm "$TMP/lexa.rpm"
elif command -v pacman >/dev/null 2>&1; then
  t "Instalando Lexa (paquete pacman)…" "Installing Lexa (pacman package)…"
  # pacman -U baja también el .sig y lo comprueba; el paquete deja su repo [lexa] y su clave (se actualiza con pacman -Syu).
  # La clave se confía antes, para que pacman -U acepte la firma del paquete.
  bajar "$PAGES/lexa-firma.asc" "$TMP/lexa-firma.asc"
  $SUDO pacman-key --add "$TMP/lexa-firma.asc"
  $SUDO pacman-key --lsign-key 62B776C648B78D4FD892C2A25B6505C18F40D566
  $SUDO pacman -U --noconfirm "$PAGES/pacman/lexa.pkg.tar.zst"
else
  t "Instalando Lexa desde el código…" "Installing Lexa from source…"
  bajar "$BASE/releases/latest/download/lexa.tar.gz" "$TMP/lexa.tar.gz" \
    && bajar "$BASE/releases/latest/download/lexa.tar.gz.asc" "$TMP/lexa.tar.gz.asc" \
    && bajar "$PAGES/lexa-firma.asc" "$TMP/lexa-firma.asc" \
    || { t "No pude bajar Lexa. Si salió una versión nueva hace poco, todavía se está publicando: probá más tarde." \
           "Could not download Lexa. If a new version came out just now, it is still being published: try again later."; exit 1; }
  verificar_firma "$TMP/lexa.tar.gz" "$TMP/lexa.tar.gz.asc" "$TMP/lexa-firma.asc" || exit 1
  tar_seguro "$TMP/lexa.tar.gz" || { t "La descarga trae rutas peligrosas: no la instalo." "The download has unsafe paths: not installing it."; exit 1; }
  mkdir -p "$TMP/x"
  tar -xzf "$TMP/lexa.tar.gz" -C "$TMP/x" --no-same-owner
  raiz="$(dirname "$(find "$TMP/x" -maxdepth 2 -name install.sh -print -quit)")"
  [ -f "$raiz/install.sh" ] || { t "La descarga no trae el instalador." "The download has no installer."; exit 1; }
  # Los archivos quedan en ~/.local/share/lexa/fuente (no en $TMP, que se borra al salir): lexa y la config apuntan ahí.
  FUENTE="${XDG_DATA_HOME:-$HOME/.local/share}/lexa/fuente"
  mkdir -p "$(dirname "$FUENTE")"
  rm -rf "$FUENTE.nueva" "$FUENTE.vieja"
  mv "$raiz" "$FUENTE.nueva"
  [ -e "$FUENTE" ] && mv "$FUENTE" "$FUENTE.vieja"
  mv "$FUENTE.nueva" "$FUENTE"
  rm -rf "$FUENTE.vieja"
  ( cd "$FUENTE" && ./install.sh )
fi
t "Listo. Abrí «Lexa Agent» desde el menú de aplicaciones; la primera vez te guía (teclas, claves)." \
  "Done. Open “Lexa Agent” from the app menu; first run walks you through keys and shortcuts."
