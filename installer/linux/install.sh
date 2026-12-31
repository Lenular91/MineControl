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
DATABASE=$DATA/database/minecontrol.db
SAVED=/opt/minecontrol.saved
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
    STOPPED=yes
    systemctl stop minecontrol
}

# Whatever stops this script (a full disk...), MineControl does not stay stopped.
STOPPED=
leave() {
    rm -rf /opt/minecontrol.new
    [ -z "$STOPPED" ] || systemctl restart minecontrol || true
}

answers() {
    "$PROGRAM/python/bin/python3" -I -c "
import urllib.request
urllib.request.urlopen('http://127.0.0.1:$PORT/api/v1/health', timeout=2)" 2>/dev/null
}

wait_for_answer() {
    tries=0
    until answers; do
        tries=$((tries + 1))
        [ "$tries" -lt 90 ] || return 1
        sleep 1
    done
}

# What the newer program may change, kept while nobody knows whether it works. The service
# is stopped. The Minecraft worlds are not concerned: MineControl does not change them.
save() {
    rm -rf "$SAVED"
    (umask 077 && mkdir "$SAVED")
    [ ! -f "$UNIT" ] || cp -p "$UNIT" "$SAVED/"
    for file in "$DATABASE" "$DATABASE-wal" "$DATABASE-shm"; do
        [ ! -f "$file" ] || cp -p "$file" "$SAVED/"
    done
}

# Back to the program that worked, with its database. What the newer one wrote is kept aside.
go_back() {
    say "La nouvelle version ne répond pas. Retour à celle d'avant..."
    journalctl -u minecontrol -n 30 --no-pager 2>/dev/null || true
    STOPPED=yes
    systemctl stop minecontrol || true
    rm -rf /opt/minecontrol.refused
    mv "$PROGRAM" /opt/minecontrol.refused
    mv /opt/minecontrol.old "$PROGRAM"
    if [ -f "$SAVED/minecontrol.db" ]; then
        aside="$(dirname "$DATABASE")/refused-$(date +%Y%m%d-%H%M%S)"
        (umask 077 && mkdir "$aside")
        chown minecontrol:minecontrol "$aside"
        for file in "$DATABASE" "$DATABASE-wal" "$DATABASE-shm"; do
            [ ! -f "$file" ] || mv "$file" "$aside/"
        done
        for file in "$SAVED"/minecontrol.db*; do
            cp -p "$file" "$(dirname "$DATABASE")/"
        done
    fi
    [ ! -f "$SAVED/minecontrol.service" ] || cp -p "$SAVED/minecontrol.service" "$UNIT"
    sync
    systemctl daemon-reload
    STOPPED=
    systemctl restart minecontrol
    wait_for_answer ||
        fail "la version d'avant ne répond pas non plus. Détails : journalctl -u minecontrol -n 50"
    rm -rf /opt/minecontrol.refused "$SAVED"
    fail "la nouvelle version ne marche pas ici. La version d'avant est de nouveau en marche."
}

[ "$(id -u)" -eq 0 ] || fail "lancez-le avec sudo : sudo ./install.sh"
command -v systemctl >/dev/null || fail "systemd est nécessaire (Debian ou Ubuntu)."

case ${1:-} in
    --remove)
        stop_service
        systemctl disable minecontrol 2>/dev/null || true
        rm -f "$UNIT"
        systemctl daemon-reload
        rm -rf /opt/minecontrol /opt/minecontrol.old /opt/minecontrol.refused "$SAVED"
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
trap leave EXIT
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

# An older program still here: an update was cut before anyone knew whether the newer one
# worked. If that one answers, it does. If not, the older one stays the version to go back to.
if answers; then rm -rf /opt/minecontrol.old "$SAVED"; fi

stop_service
if [ -d /opt/minecontrol.old ]; then
    rm -rf "$PROGRAM"
elif [ -d "$PROGRAM" ]; then
    save
fi
# First the unit: it repairs a cut between the two moves below
install -m 0644 "$HERE/minecontrol.service" "$UNIT"
systemctl daemon-reload
sync
if [ -d "$PROGRAM" ]; then mv "$PROGRAM" /opt/minecontrol.old; fi
mv /opt/minecontrol.new "$PROGRAM"
systemctl enable --quiet minecontrol
STOPPED=
systemctl restart minecontrol

say "Démarrage..."
if ! wait_for_answer; then
    [ -d /opt/minecontrol.old ] ||
        fail "MineControl ne répond pas. Détails : journalctl -u minecontrol -n 50"
    go_back
fi
rm -rf /opt/minecontrol.old "$SAVED"

address=$(hostname -I 2>/dev/null | cut -d' ' -f1)
say "C'est prêt. MineControl démarrera tout seul avec la machine."
say "Il n'est pas visible sur le réseau. Depuis votre PC, ouvrez un terminal :"
say "    ssh -L $PORT:127.0.0.1:$PORT ${SUDO_USER:-utilisateur}@${address:-adresse}"
say "puis, dans le navigateur de ce PC : http://127.0.0.1:$PORT"
