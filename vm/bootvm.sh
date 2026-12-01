# bootvm.sh bios|uefi : boot + SSH forward, waits for SSH as $U
cd ~/void-build; rm -f mon.sock ser.sock
setsid nohup bash boot.sh $1 > q.log 2>&1 < /dev/null &
for i in 1 2 3 4 5 6; do [ -S mon.sock ] && break; sleep 1; done
python3 mon.py "hostfwd_add tcp:127.0.0.1:2222-:22" >/dev/null; cat q.log
for i in $(seq 50); do P="-p 2222 -o ConnectTimeout=5" ./vs ${U:-anon}@127.0.0.1 true 2>/dev/null && { echo up; exit 0; }; sleep 4; done; echo "no ssh"; exit 1
