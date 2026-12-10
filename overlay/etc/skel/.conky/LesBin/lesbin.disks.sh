#!/bin/sh
# Extra local disks for lesbin.system.conf, 4 at most. Labels are reduced to safe characters.
F='${font Perfect DOS VGA 437:size=9}'
df -l --output=pcent,target 2>/dev/null | grep -E ' (/home|/mnt/.*|/media/.*|/run/media/.*)$' | head -4 | while read -r pc target; do
	label=$(basename "$target" | tr -cd 'A-Za-z0-9._-' | tr a-z A-Z | cut -c1-8)
	printf '\n${voffset 1}${offset 4}${color0}%s%s${alignr 6}${color1}%s' "$F" "${label:-DISK}" "$pc"
done
