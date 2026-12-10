#!/bin/bash
# Builds claude-src/claude-code.tar.xz (/opt/lesbin-claude). Runs in a container, see the docker run line in claude-src/README.
set -euo pipefail
o=/opt/lesbin-claude
cp -a /in-nm/rea-agents $o/rea-agents; cp -a /in-nm/ccusage $o/ccusage
echo "d8b4eb85b7df544a72d690779048ec5eff60c1475f00cdd4f73d0c473634967b  /in-claude" | sha256sum -c
cp /in-claude $o/claude; chmod 755 $o/claude
cp -r /in-slim $o/claude-slim
# plugins: same layout as ~/.claude/plugins, read through CLAUDE_CODE_PLUGIN_SEED_DIR
mkdir -p $o/seed; cp -r /in-cache $o/seed/cache; cp -r /in-mkt $o/seed/marketplaces
find $o/seed -name .git -prune -exec rm -rf {} +; find $o/seed -name .in_use -prune -exec rm -rf {} +
cat > $o/seed/known_marketplaces.json <<J
{"claude-plugins-official":{"source":{"source":"github","repo":"anthropics/claude-plugins-official"},"installLocation":"$o/seed/marketplaces/claude-plugins-official","lastUpdated":"2026-12-01T00:00:00.000Z"},
"ponytail":{"source":{"source":"github","repo":"DietrichGebert/ponytail"},"installLocation":"$o/seed/marketplaces/ponytail","lastUpdated":"2026-12-01T00:00:00.000Z"},
"claude-slim-isole":{"source":{"source":"directory","path":"$o/claude-slim"},"installLocation":"$o/claude-slim","lastUpdated":"2026-12-01T00:00:00.000Z"}}
J
# graphify with its own Python: a Void Python update must not break it
export HOME=/tmp/h UV_PYTHON_INSTALL_DIR=$o/python UV_TOOL_DIR=$o/tools UV_TOOL_BIN_DIR=$o/bin UV_CACHE_DIR=/tmp/uvc
/in-uv tool install --managed-python --python 3.12 graphifyy==0.9.124
rm -rf $o/python/.temp $o/python/.lock $o/tools/.lock
chmod -R u=rwX,go=rX $o
if grep -rIlE 'lstr512|sk-ant-[a-z0-9]{6}|gh[op]_[A-Za-z0-9]{20}' $o --exclude=claude | head; then :; fi
du -sm $o/*
tar -C / --sort=name --owner=0 --group=0 --mtime=@0 -cf - opt/lesbin-claude | XZ_OPT='-T4 -6' xz > /out/claude-code.tar.xz.part
mv /out/claude-code.tar.xz.part /out/claude-code.tar.xz; ls -la /out
