#!/bin/bash
set -e
export PYTHONUNBUFFERED=1
echo "Implementation under test:"; sed 's/^/  /' /VERSIONS
sysrepocfg --copy-from=startup -d running -m ietf-netconf-server
netopeer2-server -v1   # daemonizes
# wait until the NETCONF/SSH endpoint accepts connections
for i in $(seq 1 30); do (echo > /dev/tcp/127.0.0.1/830) 2>/dev/null && break; sleep 0.5; done
sleep 2
exec "$@"
