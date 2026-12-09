#!/bin/bash

CACHE="$HOME/.cache/conky_display"

RES=$(xdpyinfo | awk '/dimensions/{print $2}')

# Берём Hz
HZ=$(xrandr --current | awk '/\*/{
    gsub(/\*/,"",$2)     # убираем *
    split($2,a,".")      # разбиваем на целую и дробную часть
    printf "%s.%s", a[1], substr(a[2],1,1)
    exit  # keep only 1 знак после точки
}')

# Сохраняем в кеш
echo "$RES" > "$CACHE"
echo "$HZ Hz" > "$CACHE.hz"

# Выводим
#cat "$CACHE"
#cat "$CACHE.hz"
