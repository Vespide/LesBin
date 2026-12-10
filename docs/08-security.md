# Security

## State of version 0.14

| Point | Observation |
|---|---|
| Init | runit (no systemd) |
| Active services | `sshd`, `tailscaled`, `docker`, `containerd`, `cupsd`, `NetworkManager`, `lightdm` |
| Firewall | **no firewall service** detected |
| Accounts | user in `wheel` (sudo); member of `docker`? to be verified |
| Secrets | no secret must ever be committed (see below) |

## Risks

1. **No firewall**: if the machine is exposed (Tailscale, LAN), add `nftables`.
2. **Docker running with no container**: the daemon runs for nothing; disable it
   when unused.
3. **SSH**: `sshd` is active; check `PermitRootLogin`, the authorized keys and
   the password policy.
4. **`rc.local`** runs root scripts at every boot: keep them read-only and
   re-read every change.
5. **Boot patches**: they modify Cinnamon Python files; an upstream update can
   break them silently (`2>/dev/null`).

## Minimal firewall (nftables)

```sh
sudo xbps-install -S nftables
sudo tee /etc/nftables.conf >/dev/null <<'EOF'
flush ruleset
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    iif lo accept
    ip protocol icmp accept
    ip6 nexthdr ipv6-icmp accept
    tcp dport ssh accept
  }
  chain forward { type filter hook forward priority 0; policy drop; }
  chain output  { type filter hook output  priority 0; policy accept; }
}
EOF
sudo ln -sfn /etc/sv/nftables /var/service/
```

## Secrets: never commit them

- `~/.ssh/*`, `~/.aws/*`, personal `~/.claude.json`, `gh`/Forgejo tokens;
- `password*` files, `.env`, `*.key`, `*.pem`;
- shell histories and backups.

`install/install.sh` only copies `rootfs/`. Before a public `git push`:

```sh
grep -rInE 'BEGIN (RSA|OPENSSH|EC|PGP) PRIVATE KEY|api[_-]?key|secret|password|token' .
```

## Public release

The repository contains third-party assets (wallpapers, fonts, icons). Before
making it public, check `NOTICE.md` and remove anything that is not
redistributable.
