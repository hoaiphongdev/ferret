#!/usr/bin/env bash
# ferret installer · https://github.com/hoaiphongdev/ferret
#   install / update :  curl -fsSL https://raw.githubusercontent.com/hoaiphongdev/ferret/main/install.sh | bash
#   uninstall        :  curl -fsSL https://raw.githubusercontent.com/hoaiphongdev/ferret/main/install.sh | bash -s -- --uninstall
set -euo pipefail

REPO="hoaiphongdev/ferret"
SOURCE="git+https://github.com/${REPO}"
DATA_DIR="$HOME/Library/Application Support/ferret"

if [ -t 1 ]; then B=$'\033[1m'; D=$'\033[2m'; R=$'\033[0m'; BL=$'\033[38;5;111m'; PU=$'\033[38;5;141m'; PK=$'\033[38;5;211m'; GR=$'\033[38;5;150m'; YE=$'\033[38;5;179m'
else B=""; D=""; R=""; BL=""; PU=""; PK=""; GR=""; YE=""; fi
say()  { printf "  %s\n" "$*"; }
ok()   { printf "  ${GR}✓${R} %s\n" "$*"; }
die()  { printf "  ${PK}✗ %s${R}\n" "$*" >&2; exit 1; }

printf "\n  ${BL}${B}▀█▀ ferret${R}  ${D}iPhone storage, from your terminal${R}\n\n"

[ "$(uname -s)" = "Darwin" ] || die "ferret runs on macOS (it talks to the iPhone over Apple's usbmux)."

find_uv() {
  for c in "$(command -v uv 2>/dev/null || true)" "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv"; do
    [ -n "$c" ] && [ -x "$c" ] && { echo "$c"; return 0; }
  done
  return 1
}

if [ "${1:-}" = "--uninstall" ]; then
  if UV="$(find_uv)"; then "$UV" tool uninstall ferret >/dev/null 2>&1 && ok "ferret removed" || say "ferret was not installed"
  else say "ferret was not installed"; fi
  say "${D}Your data is kept in: ${DATA_DIR}${R}"
  say "${D}Delete it too:  rm -rf \"${DATA_DIR}\"${R}"
  echo; exit 0
fi

if ! UV="$(find_uv)"; then
  say "${PU}→${R} Installing uv (Python tool manager by Astral)…"
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
  UV="$(find_uv)" || die "Could not install uv. See https://docs.astral.sh/uv/"
  ok "uv installed"
fi

say "${PU}→${R} Installing ferret from github.com/${REPO}…"
"$UV" tool install --force --python 3.13 --refresh-package ferret "$SOURCE" >/dev/null 2>&1 \
  || "$UV" tool install --force --python 3.13 --refresh-package ferret "$SOURCE"
ok "ferret $("$UV" tool list 2>/dev/null | awk '/^ferret /{print $2}') installed"

BIN_DIR="$("$UV" tool dir --bin 2>/dev/null || echo "$HOME/.local/bin")"
case ":$PATH:" in
  *":$BIN_DIR:"*) READY=1 ;;
  *) "$UV" tool update-shell >/dev/null 2>&1 || true; READY=0 ;;
esac

echo
say "${B}Plug in your iPhone, unlock it, tap “Trust”, then run:${R}"
echo
say "   ${BL}${B}ferret${R}            ${D}open the dashboard (dry-run, deletes nothing)${R}"
say "   ${BL}${B}ferret --apply${R}    ${D}allow real cleanup (always asks first)${R}"
say "   ${BL}${B}ferret update${R}     ${D}update · ${R}${BL}${B}ferret uninstall${R}${D} remove${R}"
echo
[ "$READY" = 1 ] || say "${YE}Open a new terminal window first so the ferret command is on your PATH.${R}"
echo
