#!/bin/bash

# Если запущен не из терминала — открыть терминал и перезапуститься в нём
if [ ! -t 1 ]; then
    self=$(readlink -f "$0")
    for term in alacritty xfce4-terminal xterm kitty gnome-terminal ptyxis konsole lxterminal; do
        command -v "$term" &>/dev/null || continue
        case $term in
            gnome-terminal|ptyxis) exec "$term" -- "$self" ;;
            xfce4-terminal)        exec "$term" -x "$self" ;;
            *)                     exec "$term" -e "$self" ;;
        esac
    done
    notify-send "Не найден терминал" 2>/dev/null
    exit 1
fi

# Правило sudo: cpupower без пароля
echo "$(id -un) ALL=(root) NOPASSWD: /usr/bin/cpupower frequency-set -g powersave -d *MHz -u *MHz" > /tmp/cpupower-limit
if sudo visudo -cf /tmp/cpupower-limit && sudo install -m 440 -o root -g root /tmp/cpupower-limit /etc/sudoers.d/cpupower-limit; then
    echo "Success"
else
    echo "Ошибка! Правило sudo не установлено"
fi
rm -f /tmp/cpupower-limit
read -rp "Нажми Enter, чтобы закрыть..."
