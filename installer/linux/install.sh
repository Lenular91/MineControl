#!/bin/sh
# Install or update MineControl on Debian (ADR 0065).
#
#   sudo ./install.sh              install, or update
#   sudo ./install.sh --remove     remove the program, keep the servers
#
# The program goes to /opt/minecontrol, the servers and the settings stay in
# /var/lib/minecontrol. Opens no port, downloads nothing.
set -eu

PROGRAM=/opt/minecontrol
DATA=/var/lib/minecontrol
UNIT=/etc/systemd/system/minecontrol.service
PORT=8795
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)

say() { printf '[MineControl] %s\n' "$*"; }
fail() { say "Échec : $*" >&2; exit 1; }

# Stopping MineControl stops its Minecraft servers: ask first.
stop_service() {
    systemctl is-active --quiet minecontrol 2>/dev/null || return 0
    say "MineControl est en marche. Ses serveurs Minecraft vont être arrêtés proprement."
    printf 'Continuer ? [o/N] '
    read -r answer || answer=
    case $answer in
        o | O | oui | Oui | OUI) ;;
        *) say "Rien n'a été changé."; exit 0 ;;
    esac
    say "Arrêt en cours (jusqu'à quelques minutes si un monde est gros)..."
    systemctl stop minecontrol
}

[ "$(id -u)" -eq 0 ] || fail "lancez-le avec sudo : sudo ./install.sh"
command -v systemctl >/dev/null || fail "systemd est nécessaire (Debian ou Ubuntu)."

case ${1:-} in
    --remove)
        stop_service
        systemctl disable minecontrol 2>/dev/null || true
        rm -f "$UNIT"
        systemctl daemon-reload
        rm -rf /opt/minecontrol /opt/minecontrol.old
        say "Programme retiré. Vos serveurs sont toujours dans $DATA."
        exit 0
        ;;
    "") ;;
    *) fail "option inconnue : $1" ;;
esac

[ "$(uname -m)" = x86_64 ] || fail "il faut un processeur 64 bits Intel ou AMD."
[ -x "$HERE/python/bin/python3" ] || fail "paquet incomplet : décompressez-le à nouveau."
[ "$HERE" != "$PROGRAM" ] || fail "lancez-le depuis le dossier décompressé, pas depuis $PROGRAM."

say "Copie du programme..."
trap 'rm -rf /opt/minecontrol.new' EXIT
rm -rf /opt/minecontrol.new
mkdir -p /opt/minecontrol.new
cp -R "$HERE/python" "$HERE/frontend" /opt/minecontrol.new/
chown -R root:root /opt/minecontrol.new
chmod -R u=rwX,go=rX /opt/minecontrol.new
/opt/minecontrol.new/python/bin/python3 -I -c 'import minecontrol.main' ||
    fail "MineControl ne se charge pas sur ce système. Rien n'a été changé."
# The service cannot write here: compile now, or every start would be slower.
/opt/minecontrol.new/python/bin/python3 -I -m compileall -q /opt/minecontrol.new/python/lib || true

if ! id minecontrol >/dev/null 2>&1; then
    say "Création de l'utilisateur minecontrol..."
    useradd --system --user-group --home-dir "$DATA" --shell /usr/sbin/nologin minecontrol
fi

stop_service
rm -rf /opt/minecontrol.old
[ ! -d "$PROGRAM" ] || mv "$PROGRAM" /opt/minecontrol.old
mv /opt/minecontrol.new "$PROGRAM"
install -m 0644 "$HERE/minecontrol.service" "$UNIT"
systemctl daemon-reload
systemctl enable --quiet minecontrol
systemctl restart minecontrol

say "Démarrage..."
tries=0
until "$PROGRAM/python/bin/python3" -I -c "
import urllib.request
urllib.request.urlopen('http://127.0.0.1:$PORT/api/v1/health', timeout=2)" 2>/dev/null; do
    tries=$((tries + 1))
    [ "$tries" -lt 60 ] || fail "MineControl ne répond pas. Détails : journalctl -u minecontrol -n 50"
    sleep 1
done
rm -rf /opt/minecontrol.old

address=$(hostname -I 2>/dev/null | cut -d' ' -f1)
say "C'est prêt. MineControl démarrera tout seul avec la machine."
say "Il n'est pas visible sur le réseau. Depuis votre PC, ouvrez un terminal :"
say "    ssh -L $PORT:127.0.0.1:$PORT ${SUDO_USER:-utilisateur}@${address:-adresse}"
say "puis, dans le navigateur de ce PC : http://127.0.0.1:$PORT"
