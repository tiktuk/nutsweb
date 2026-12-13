# Debian host baseline

Notes for the shared server, independent of any one project. Move this file (and
`harden.sh` beside it) wherever host-level notes belong — nothing here refers to a
specific site.

Written 2026-12-13 against `aspas` (134.209.90.104).

## The host

| | |
|---|---|
| OS | Debian 12.15 "bookworm" (installed 2022-02-02 as Debian 11, upgraded since) |
| Kernel | 6.1.0-58-amd64 |
| Disk | 25G, one filesystem, `/` |
| Sites | nginx + per-project systemd units, several apps in `/home/*/projects` |

## How package updates work here

`unattended-upgrades` is installed and enabled, and has been since the OS was
installed in Feb 2022. It was not set up by hand: `/etc/apt/apt.conf.d/20auto-upgrades`
is byte-identical to the package's own template and `50unattended-upgrades` is
unmodified (`dpkg -V unattended-upgrades` is clean).

What runs:

| Timer | When | Does |
|---|---|---|
| `apt-daily.timer` | every ~12h | `apt update` |
| `apt-daily-upgrade.timer` | daily ~06:15 | installs pending updates |

It covers `origin=Debian,codename=bookworm,label=Debian` and the
`label=Debian-Security` suites. In practice that means 10-35 packages a month,
applied without anyone logging in.

**So "0 upgradable" is the normal state, not a sign something is broken.** Stable
Debian only moves at point releases (`bookworm/main`'s index last changed
2026-07-11, with 12.15), and the security suite is drained every morning. To
confirm the box is genuinely current, compare against the live archive rather
than the local cache:

```bash
curl -fsS -o /tmp/sec.xz https://security.debian.org/debian-security/dists/bookworm-security/main/binary-amd64/Packages.xz
xz -dc /tmp/sec.xz | awk '$1=="Package:"{p=$2} $1=="Version:"&&p=="openssl"{print p, $2}'
dpkg-query -W -f='${Version}\n' openssl
```

(As of 2026-12-13 `openssl`, `libc6`, `libssl3`, `nginx` and `tzdata` matched the
archive exactly; `curl`, `openssh-server` and `sudo` were installed *newer* than
it, because the 12.15 point release already rolled up those fixes.)

## The gap: kernels were installed but never booted

`unattended-upgrades` patches everything except the thing that is running. With
`Automatic-Reboot` at its default (`false`), new kernels land on disk and wait
indefinitely.

Measured on 2026-12-13:

```
reboot  system boot  6.1.0-29-amd64  Fri Jan 17 09:51:18 2025 - Sun Dec 13 15:02:32 2026 (695+05:11)
reboot  system boot  6.1.0-58-amd64  Sun Dec 13 15:02:58 2026   still running
```

695 days on a January-2025 kernel. Kernels 6.1.0-31 through -57 were installed
during that window and never once booted — roughly two years of kernel security
fixes sitting unused in `/boot` while the box served traffic.

`harden.sh` sets `Automatic-Reboot "true"` at 04:00, so a kernel update now costs
one automatic reboot instead of silently never applying. `Automatic-Reboot-WithUsers`
is left at its default (`true`), i.e. it will not wait for logged-in sessions.
Sites return on boot because their units are enabled; the fetch timers restart
too.

If you ever *don't* want that, set `Automatic-Reboot "false"` in
`/etc/apt/apt.conf.d/99-local-maintenance` and reboot by hand instead — but then
watch `cat /var/run/reboot-required.pkgs` and act on it.

## Disk

`/var/log/journal` grows to journald's default cap of 10% of the filesystem — on a
25G disk, 2.5G. `harden.sh` caps it at 200M via
`/etc/systemd/journald.conf.d/99-size.conf` and vacuums the rest.

Careful when checking this: as a normal user, `journalctl --disk-usage` only
reports *your own* user journal (33M here) and hides the system journals (2.5G).
Run it as root, or trust `du -sh /var/log/journal`.

Worth knowing for any cleanup pass: `apt autoremove --purge` on this host also
removes bullseye-era 5.10 kernel packages and a podman stack nothing is using
(`buildah`, `runc`, `netavark`, …).

## Debian 13 "trixie"

Not urgent: bookworm is on Long Term Support until 2028-06-30. Trixie has full
support until 2028-08-09, so moving sooner is better than later, but there is no
deadline pressure.

When it happens: finish the bookworm updates, `apt install debian-security-support
&& check-support-status` to see which packages LTS will stop covering, snapshot
the droplet, then swap `bookworm` → `trixie` in `/etc/apt/sources.list` (and in
`/etc/apt/sources.list.d/digitalocean-agent.list`), `apt update`,
`apt full-upgrade`, reboot, then re-run each project's dependency install and
restart its units. The 99-* drop-ins survive; the `digitalocean-agent` repo is
third-party and needs its own codename check.

## Checklist

Routine (nothing to do, just confirm):

```bash
apt list --upgradable                 # expect empty
cat /var/run/reboot-required.pkgs     # expect "No such file"
uname -r                              # expect the newest linux-image-* installed
df -h /
```

When something is pending:

```bash
sudo apt update && sudo apt full-upgrade
sudo apt autoremove --purge
[ -e /var/run/reboot-required ] && sudo reboot
```

Apply the baseline (idempotent):

```bash
sudo ./harden.sh --cleanup
```
