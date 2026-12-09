#!/bin/sh

if [ "$DESKTOP_SESSION" = "cinnamon" ]; then 
   sleep 20s
   killall conky
   cd "$HOME/.conky/LesBin"
   conky -c "$HOME/.conky/LesBin/lesbin.agents.conf" &
   cd "$HOME/.conky/LesBin"
   conky -c "$HOME/.conky/LesBin/lesbin.audio.conf" &
   cd "$HOME/.conky/LesBin"
   conky -c "$HOME/.conky/LesBin/lesbin.clock.conf" &
   cd "$HOME/.conky/LesBin"
   conky -c "$HOME/.conky/LesBin/lesbin.net.conf" &
   cd "$HOME/.conky/LesBin"
   conky -c "$HOME/.conky/LesBin/lesbin.usb.conf" &
   cd "$HOME/.conky/LesBin"
   conky -c "$HOME/.conky/LesBin/lesbin.vm.conf" &
   # Optional third-party dock, not shipped in this repo (see docs/03-desktop.md)
   if [ -d "$HOME/.conky/shor12NarrowDock44[purple-pink.X11]" ]; then
      cd "$HOME/.conky/shor12NarrowDock44[purple-pink.X11]"
      conky -c "$HOME/.conky/shor12NarrowDock44[purple-pink.X11]/conf.conf" &
   fi
   exit 0
fi
