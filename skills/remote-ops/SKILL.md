---
name: remote-ops
description: >-
  Reach the user's many SSH servers and Kubernetes clusters from this machine —
  run commands on a host with `tssh`, and list, switch, or tunnel to k8s clusters
  with `sshkube` (alias `ssk`). Use whenever a prompt refers to remote environments,
  named hosts, or clusters (e.g. `sit`, `dev17`, `dev*`, `uat`, `staging`, `prod`),
  asks to inspect remote services/pods/logs/status, connects or runs commands over SSH,
  uses `kubectl` against a cluster, opens/closes cluster tunnels, or mentions `tssh`,
  `sshkube`, or `ssk`.
---

# remote-ops — `tssh` (servers) and `sshkube` (k8s clusters)

- `tssh` (trzsz-ssh, via mise) is an OpenSSH-compatible client. Hosts and their
  credentials live in `~/.ssh/config`: `Host` lines carry names plus aliases,
  `#!! encPassword` holds a password, and `#!! GroupLabels` holds tags.
- `sshkube` (`/usr/local/bin/sshkube`, source
  `~/workspace/knowl/toolkits/sshkube.sh`) runs k8s clusters over tssh tunnels.
  Run `sshkube help` for the full surface. **Do not read the source unless a
  command misbehaves.**

## Golden rule: stay non-interactive

- **Never run bare `tssh`.** It opens an interactive host menu and hangs a
  non-interactive shell.
- Bare `sshkube` without a TTY prints `ls` and exits 1. That's safe, but useless
  for acting on a cluster.
- Always use an exact Host name or cluster name. To find one, list first.

## Servers — `tssh`

```bash
grep -E '^Host ' ~/.ssh/config          # every host name + its aliases (first word after Host)
grep -B1 -A6 -E '^Host .*\b<kw>\b' ~/.ssh/config   # inspect one (never print encPassword values)
tssh <host> -- <cmd...>                 # or: tssh <host> '<cmd>'   <-- preferred, non-interactive
tssh -T <host> 'cmd' < input            # pipe data in
tssh <host>                             # interactive login - only if a human is driving
```

- Add `-o ConnectTimeout=8` when probing whether a host is reachable.
- A host that keeps prompting for a password, or warns `password configuration
  ... is incorrect`, has a stale stored password. Tell the user; don't loop.
- Don't print `#!! encPassword` values. They are only obfuscated, not encrypted.
- `ts <host>` is the user's shell wrapper around `tssh`: it also appends to
  `~/.ssh/usage.log`. It only exists in interactive shells, so use `tssh`.

## Clusters — `sshkube`

Each cluster gets an SSH tunnel from `127.0.0.1:<port>` to the remote
apiserver, plus a prefixed context (`<name>-…`) merged into `~/.kube/config`.
State lives in `~/.kube/clusters/<name>.{env,kubeconfig,pid,log}`. The `.env`
file holds `KC_SSH` (a `~/.ssh/config` Host), the port and the aliases. It holds
no password.

```bash
sshkube ls [--probe]            # name, ssh host, address, port, tunnel up/down, API ok/fail, * current
sshkube use <name>              # open the tunnel (if down) + switch kube context
sshkube up   <name>|--all       # just open the tunnel(s)
sshkube down <name>|--all       # just close the tunnel(s)
sshkube alias add <name> <a,b>  # add alias(es) to an existing cluster
sshkube alias rm  <name> <a,b>  # drop alias(es)
```

- Before running `kubectl` against a managed cluster, run `sshkube use <name>`
  so the tunnel is live and the context is selected.
- `<name>` can be a unique keyword or an alias. A keyword that matches more than
  one cluster errors out when there's no TTY: pick the exact name from `ls`.
- A failed `up` prints tssh's error, which is also kept in `<name>.log`.
- Tunnels can die on their own (network, sleep). `ls` then shows them as down,
  so run `sshkube use <name>` again before `kubectl`.
- In interactive shells the user types `ssk` (alias for `sshkube`). Always call
  `sshkube` yourself: aliases don't exist in non-interactive shells.
- Bare `sshkube` in a terminal is the user's selector: Enter = use, `u` = up,
  `d` = down, `r` = refresh and check the apiserver, Tab = multi-select,
  `/` = filter, `q` = quit. Mention it to the user; don't run it yourself.
- For contexts sshkube doesn't manage, use plain `kubectl config use-context`.

## Ask the user, don't run these yourself

- **New host:** the user edits `~/.ssh/config`. To get a password line, they
  run `tssh --enc-secret` (it needs a TTY) and paste the result as
  `#!! encPassword …`.
- **`sshkube add <name> <ssh-host>`:** it may prompt for a sudo password on the
  remote host, so give the user the exact command to run.
- `sshkube alias add/rm` on an existing cluster is safe to run yourself.
- Ask before `sshkube rm`.
