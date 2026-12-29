"""Prints every destination the agent can reach. Arguments: addresses to try without the proxy."""

import socket
import sys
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
for address in ["host.docker.internal", *sys.argv[1:]]:
    try:
        socket.create_connection((address, 443), 3).close()
        reached.append(address)
    except OSError:
        pass
print(" ".join(reached))
