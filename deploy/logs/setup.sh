#!/usr/bin/env bash
# One-time setup on the VM: sudo bash logs/setup.sh
# Copies stage container logs from the journal into /var/log/sqa-stage, readable without sudo by
# the user who runs this. Safe to run again, for example after changing a config file here.
set -euo pipefail

if [[ $EUID -ne 0 || -z ${SUDO_USER:-} ]]; then
  echo "Run this with sudo from your own account." >&2
  exit 1
fi

cd "$(dirname "$0")"
log_dir=/var/log/sqa-stage
group="$(id -gn "$SUDO_USER")"

if ! command -v rsyslogd >/dev/null || ! command -v logrotate >/dev/null; then
  apt-get update
  apt-get install --yes rsyslog logrotate
fi

# Ubuntu runs rsyslog as "syslog", Debian as root.
owner=root
if id syslog >/dev/null 2>&1; then owner=syslog; fi

install -d -o "$owner" -g "$group" -m 0750 "$log_dir"
for name in backend frontend; do
  touch "$log_dir/$name.log"
  chown "$owner:$group" "$log_dir/$name.log"
  chmod 0640 "$log_dir/$name.log"
done

install -m 0644 rsyslog.conf /etc/rsyslog.d/30-sqa-stage.conf
sed -e "s/@OWNER@/$owner/" -e "s/@GROUP@/$group/" logrotate.conf >/etc/logrotate.d/sqa-stage
chmod 0644 /etc/logrotate.d/sqa-stage

# Check before restarting: the VM's other logs go through rsyslog too.
if ! rsyslogd -N1; then
  rm /etc/rsyslog.d/30-sqa-stage.conf
  echo "rsyslog rejected the config, so it was removed again." >&2
  exit 1
fi
logrotate --debug /etc/logrotate.d/sqa-stage
systemctl restart rsyslog

# Send a line the way a container would, and wait for it to reach the file.
marker="log setup check $(date +%s)"
logger --tag sqa-stage-backend-1 "$marker"
for _ in {1..10}; do
  if grep -qF "$marker" "$log_dir/backend.log"; then
    echo "OK: logs reach $log_dir, readable by group $group."
    exit 0
  fi
  sleep 1
done
echo "The test line didn't reach $log_dir/backend.log." >&2
echo "Check that ForwardToSyslog isn't set to \"no\" in journald.conf, and: journalctl -u rsyslog" >&2
exit 1
