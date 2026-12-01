#!/usr/bin/env bash
set -euo pipefail

dir="$HOME/.local/share/nemo/actions"
mkdir -p "$dir"

cat > "$dir/make-exec.nemo_action" <<'EOF'
[Nemo Action]
Name=Make file as exe
Comment=chmod +x
Exec=chmod +x %F
Selection=NotNone
Extensions=any;
Icon-Name=system-run
EOF

nemo -q 2>/dev/null || true

