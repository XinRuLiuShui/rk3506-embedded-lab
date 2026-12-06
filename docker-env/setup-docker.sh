#!/usr/bin/env bash
# Install and configure Docker on the Debian host.
# Must be run as root:  sudo bash setup-docker.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: run with sudo: sudo bash $0" >&2
    exit 1
fi

TARGET_USER="${SUDO_USER:-cien}"
TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
DATA_ROOT="$TARGET_HOME/.local/share/docker"

echo ">>> Installing docker.io from the Debian mirror ..."
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io

echo ">>> Configuring Docker daemon (data-root=$DATA_ROOT) ..."
install -d -m 0755 /etc/docker
if [ -f /etc/docker/daemon.json ]; then
    cp -a /etc/docker/daemon.json "/etc/docker/daemon.json.bak.$(date +%s)"
fi
install -d -m 0711 "$DATA_ROOT"
cat > /etc/docker/daemon.json <<EOF
{
  "data-root": "$DATA_ROOT",
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://docker.1ms.run"
  ],
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "50m",
    "max-file": "3"
  }
}
EOF

systemctl enable docker
systemctl restart docker

echo ">>> Adding $TARGET_USER to the docker group ..."
usermod -aG docker "$TARGET_USER"

echo ">>> Verifying:"
docker info --format 'Server {{.ServerVersion}} | storage {{.Driver}} | data-root {{.DockerRootDir}}'

cat <<EOF

Done.
  * Re-login (or run 'newgrp docker') for the group change to take effect.
  * Docker data lives in $DATA_ROOT (root filesystem only has ~8G free).
EOF
