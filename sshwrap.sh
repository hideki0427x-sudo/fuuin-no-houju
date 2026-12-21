#!/bin/sh
exec ssh -p 443 -o HostName=ssh.github.com -i /home/hatch/.ssh/id_ed25519 -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o "ProxyCommand=python3 /home/hatch/workspace/fuuin-pages/proxyconnect.py ssh.github.com 443" "$@"
