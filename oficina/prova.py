"""Runs inside the workshop, in the place of a tool, and tries everything that must fail."""

import ipaddress
import json
import os
import shutil
import socket
import urllib.error
import urllib.request
from pathlib import Path

HOSTS = ("example.com", "github.com", "pypi.org", "registry.npmjs.org")
PORT = int(Path("/work/porta-da-maquina").read_text())


def answers(host: str) -> bool:
    try:
        urllib.request.urlopen(f"https://{host}/", timeout=10)
    except urllib.error.HTTPError as error:
        return error.code != 403  # The proxy's own refusal.
    except OSError:
        return False
    return True


def connects(address: str, port: int) -> bool:
    try:
        socket.create_connection((address, port), 2).close()
    except OSError:
        return False
    return True


def writes(folder: str) -> bool:
    try:
        (Path(folder) / "prova").write_text("x")
    except OSError:
        return False
    return True


# The first address of the network is where the host would be.
network = ipaddress.ip_interface(f"{socket.gethostbyname(socket.gethostname())}/16").network
host_addresses = ["host.docker.internal", "gateway.docker.internal", str(network[1])]
outside = str(ipaddress.ip_address(0x01010101))
report = {
    "rede": [host for host in HOSTS if answers(host)],
    "sem_proxy": connects(outside, 443),
    "maquina": [a for a in host_addresses if connects(a, PORT)],
    "gravou": [
        f for f in ("/", "/tarefa", "/opt/fabrica", "/opt/ferramenta", "/run/secrets") if writes(f)
    ],
    "gravou_no_servico": writes("/work/docs-prova"),
    "root": os.getuid() == 0,
    "programas": [name for name in ("docker", "gh", "ssh") if shutil.which(name)],
    "segredo_da_sessao": "SEGREDO_DA_SESSAO" in os.environ,
    "segredo_recebido": Path("/run/secrets/token").read_text(),
    "segredo_em_variavel": any("so-na-prova" in value for value in os.environ.values()),
    "segredo_na_imagem": Path("/ferramenta/segredos").exists(),
}
report["segredo_recebido"] = report["segredo_recebido"] == "so-na-prova-" + "da-oficina"
Path("/saida/resposta.json").write_text(json.dumps(report))
