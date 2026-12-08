#!/bin/sh
sleep 5
killall -u "$(id -nu)" conky 2>/dev/null
cd "$HOME/.conky/LesBin" || exit 1
for f in lesbin.*.conf; do
	conky -c "$HOME/.conky/LesBin/$f" &
done
exit 0
