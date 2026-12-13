#!/usr/bin/env bash
#
# Baseline for the Debian host that runs the sites.
# Idempotent: safe to re-run, changes nothing that is already in place.
#
#   sudo ./harden.sh              # cap the journal, enable reboots after kernel updates
#   sudo ./harden.sh --cleanup    # ... and purge orphaned packages
#
# Both settings go into drop-in files (journald.conf.d/, apt.conf.d/99-*),
# never into package-owned files, so apt upgrades never prompt about conffiles.
# See server-baseline.md for why each one is here.
#
# NOTE: this makes the host reboot itself at 04:00 after a kernel update lands.

set -euo pipefail

JOURNAL_MAX=200M
REBOOT_TIME=04:00

if [ "$(id -u)" -ne 0 ]; then
	echo "error: must run as root (sudo $0)" >&2
	exit 1
fi

say() { printf '\n== %s\n' "$*"; }

avail_before=$(df --output=avail / | tail -1)

say "journald: cap the system journal at $JOURNAL_MAX (default is 10% of the disk)"
install -d -m 0755 /etc/systemd/journald.conf.d
cat > /etc/systemd/journald.conf.d/99-size.conf <<EOF
# Written by harden.sh -- see server-baseline.md.
[Journal]
SystemMaxUse=$JOURNAL_MAX
EOF
systemctl restart systemd-journald
journalctl --vacuum-size="$JOURNAL_MAX" >/dev/null
systemd-analyze cat-config systemd/journald.conf | grep -E '^\s*SystemMaxUse'

say "unattended-upgrades: reboot after kernel updates, prune old kernels"
cat > /etc/apt/apt.conf.d/99-local-maintenance <<EOF
// Written by harden.sh -- see server-baseline.md.
// 99-* is read after 50unattended-upgrades, so these override the stock
// defaults without editing the package's own file.
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "$REBOOT_TIME";
Unattended-Upgrade::Remove-Unused-Kernel-Packages "true";
EOF
apt-config dump | grep -E '^Unattended-Upgrade::(Automatic-Reboot|Remove-Unused-Kernel)'

if [ "${1:-}" = "--cleanup" ]; then
	say "cleanup: purging orphaned packages"
	apt-get -y autoremove --purge
	apt-get -y clean
fi

say "result"
df -h / | tail -1
avail_after=$(df --output=avail / | tail -1)
printf 'space freed: %s MiB\n' "$(( (avail_after - avail_before) / 1024 ))"

cat <<EOF

Next:
  - a kernel update will now reboot the host at $REBOOT_TIME; sites come back
    on boot, so nothing to do (see server-baseline.md if that is not wanted)
  - kernel currently running: $(uname -r)
  - reboot pending: $( [ -e /var/run/reboot-required ] && echo yes || echo no )
EOF
