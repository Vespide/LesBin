#!/bin/bash
# CPU 2000–3800 МГц на всех ядрах (Ryzen 5 5500H, Ubuntu)
# Нужен cpupower: sudo apt install linux-tools-common linux-tools-$(uname -r)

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

# Без единиц cpupower считает в кГц, поэтому обязательно пишем MHz
if sudo cpupower frequency-set -g powersave -d 2000MHz -u 3800MHz; then
    echo "Готово: 2000–3800 МГц"
else
    echo "Ошибка! Проверь, что стоит cpupower: linux-tools-common и linux-tools-$(uname -r)"
fi
read -rp "Нажми Enter, чтобы закрыть..."

