# Sécurité

## État de la version 0.14

| Point | Observation |
|---|---|
| Init | runit (pas de systemd) |
| Services actifs | `sshd`, `tailscaled`, `docker`, `containerd`, `cupsd`, `NetworkManager`, `lightdm` |
| Pare-feu | **aucun service pare-feu** détecté |
| Comptes | utilisateur dans `wheel` (sudo) ; appartient à `docker` ? à vérifier |
| Secrets | aucun secret ne doit être versionné (voir ci-dessous) |

## Risques

1. **Pas de pare-feu** : si la machine est exposée (Tailscale, LAN), ajouter
   `nftables`.
2. **Docker actif sans conteneur** : le démon tourne inutilement ; le désactiver
   si non utilisé.
3. **SSH** : `sshd` est actif ; vérifier `PermitRootLogin`, les clés autorisées
   et la politique de mot de passe.
4. **`rc.local`** exécute des scripts root à chaque boot : les garder en
   lecture seule et relire toute modification.
5. **Patchs au boot** : ils modifient des fichiers Python de Cinnamon ; une MAJ
   amont peut les casser silencieusement (`2>/dev/null`).

## Pare-feu minimal (nftables)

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

## Secrets : ne jamais committer

- `~/.ssh/*`, `~/.aws/*`, `~/.claude.json` personnel, jetons `gh`/Forgejo ;
- fichiers `mot-de-passe*`, `.env`, `*.key`, `*.pem` ;
- historiques shell et sauvegardes.

`install/install.sh` ne copie que `rootfs/`. Avant un `git push` public :

```sh
grep -rInE 'BEGIN (RSA|OPENSSH|EC|PGP) PRIVATE KEY|api[_-]?key|secret|password|token' .
```

## Publication publique

Le dépôt contient des ressources tierces (fonds d'écran, polices, icônes).
Avant de le rendre public, vérifier `NOTICE.md` et retirer ce qui n'est pas
redistribuable.
