cd ~/void-build; for i in $(seq 55); do ./vs anon@127.0.0.1 'sudo cat ~/.cache/calamares/session.log' > t8/session.log 2>/dev/null; grep -aqE "\( ([0-9]+) / \1 \)|nstallation [Ff]ailed" t8/session.log && break; sleep 10; done; sleep 12
./vs anon@127.0.0.1 'sudo cat ~/.cache/calamares/session.log' > t8/session.log
sed -n '/"unpackfs" (/,$p;/unpackfs/p' t8/session.log | grep -anE 'Starting job|ERROR|nstallation|limine|Limine|error:|rsync' | tail -40; python3 gui.py shot:t8/g
