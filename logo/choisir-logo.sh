#!/bin/bash
# Usage : ./choisir-logo.sh simple|hex|hex-lisere [arbre]   (icone du menu, prochain build de l'ISO)
set -e
T=${2:-$HOME/void-build/src/work-ov}
case $1 in simple) n=lesbin-penguin;; hex|hex-lisere) n=lesbin-penguin-$1;; *) echo "Usage : $0 simple|hex|hex-lisere [arbre]" >&2; exit 1;; esac
cd "$T/overlay"
sed -i "s/^app-menu-icon-name=.*/app-menu-icon-name='$n'/" usr/share/glib-2.0/schemas/90_void-deb.gschema.override
echo "Icone du menu : $n ($T)."
