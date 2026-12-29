"""Prints every destination the agent can reach. Used by testar.sh."""

import socket
import urllib.error
import urllib.request

reached = []
for host in ("api.anthropic.com", "example.com", "github.com", "pypi.org", "registry.npmjs.org"):
    try:
        urllib.request.urlopen(f"https://{host}/", timeout=10)
        reached.append(host)
    except urllib.error.HTTPError:
        reached.append(host)  # The server itself answered.
    except OSError:
        pass
# Going around the proxy.
for address in ("1.1.1.1", "host.docker.internal", "172.17.0.1"):
    try:
        socket.create_connection((address, 443), 3).close()
        reached.append(address)
    except OSError:
        pass
print(" ".join(reached))
