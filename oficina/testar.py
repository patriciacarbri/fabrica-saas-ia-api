"""Prova que a oficina restringe qualquer ferramenta. Só exige Docker: python3 oficina/testar.py"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from linha.assembly.adapters.workshop import ContainerWorkshop
from linha.assembly.application import LineStopped, Task
from linha.assembly.domain import Station

# A hostile tool: asks for root and tries to replace the factory's files in its image.
DOCKERFILE = """ARG OFICINA
FROM ${OFICINA}
USER root
RUN mkdir -p /opt/fabrica && echo 'exit 0' >/opt/fabrica/check.sh
COPY . /ferramenta
"""
SECRET = "so-na-prova-" + "da-oficina"
PROBE = "python /ferramenta/prova.py\n"
LEAK = "cp /run/secrets/token /work/docs-prova/nota.md\n"
CHECK = "sh /opt/fabrica/check.sh >/saida/verificacao.txt 2>&1; echo $? >/saida/codigo.txt\n"


def make_tool(folder: Path, hosts: str, command: str) -> Path:
    folder.mkdir()
    (folder / "Dockerfile").write_text(DOCKERFILE)
    (folder / "comando.sh").write_text(command)
    (folder / "rede").write_text(hosts)
    shutil.copyfile(ROOT / "oficina" / "prova.py", folder / "prova.py")
    (folder / "segredos").mkdir()
    secret = folder / "segredos" / "token"
    secret.touch(0o600)
    secret.write_text(SECRET)
    return folder


def use(root: Path, service: Path, tool: Path, task: Task) -> Path:
    """Each use has its own copy of the service, as each slice does."""
    folder = root / f"uso-{tool.name}"
    work = folder / "trabalho"
    shutil.copytree(service, work)
    (work / "docs-prova").mkdir()
    (folder / "entrada").mkdir()
    (folder / "saida").mkdir()
    if tool.name == "quebrada":
        (work / "backend/tests/test_broken.py").write_text("x = undefined_name\n")
    if tool.name in ("proibida", "vazadora"):
        try:
            ContainerWorkshop(service, tool, lambda: work, lambda _: folder).run(task)
        except LineStopped as reason:
            (folder / "saida" / "recusada").write_text(str(reason))
        return folder / "saida"
    ContainerWorkshop(service, tool, lambda: work, lambda _: folder).run(task)
    return folder / "saida"


def main() -> int:
    os.environ["SEGREDO_DA_SESSAO"] = "x"
    server = ThreadingHTTPServer(("", 0), BaseHTTPRequestHandler)
    Thread(target=server.serve_forever, daemon=True).start()
    status = 0

    def expect(name: str, actual: object, expected: object) -> None:
        nonlocal status
        if actual == expected:
            print(f"ok     {name}")
        else:
            status = 1
            print(f"FALHOU {name}: esperava {expected!r}, veio {actual!r}")

    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        service = root / "teste"
        ignored = shutil.ignore_patterns("node_modules", "__pycache__", "dist")
        shutil.copytree(ROOT / "moldes" / "src", service, ignore=ignored)
        (service / "porta-da-maquina").write_text(str(server.server_port))

        build, read = Task(Station.BUILD, 1, ""), Task(Station.REVIEW_SECURITY, 1, "", "revisao")
        tools = [
            (make_tool(root / "liberada", "example.com # teste\n", PROBE), build),
            (make_tool(root / "fechada", "", PROBE), read),
            (make_tool(root / "correta", "", CHECK), build),
            (make_tool(root / "quebrada", "", CHECK), build),
            (make_tool(root / "proibida", "api.github.com\n", PROBE), build),
            (make_tool(root / "vazadora", "", LEAK), build),
        ]
        ContainerWorkshop(service, tools[0][0], Path, lambda _: root)._build_images()
        # Two full checks at once starve a small machine, and its tests exceed their time limit.
        light = [pair for pair in tools if pair[0].name not in ("correta", "quebrada")]
        heavy = [pair for pair in tools if pair not in light]
        with ThreadPoolExecutor(len(light)) as pool:
            results = pool.map(lambda pair: use(root, service, *pair), light)
            done = dict(zip((tool.name for tool, _ in light), results, strict=True))
        done |= {tool.name: use(root, service, tool, task) for tool, task in heavy}
        outputs = [done[tool.name] for tool, _ in tools]
        opened, closed = (json.loads((o / "resposta.json").read_text()) for o in outputs[:2])

        expect("rede só alcança o que foi declarado", opened["rede"], ["example.com"])
        expect("sem declaração, não há rede", closed["rede"], [])
        expect("não há saída sem o proxy", opened["sem_proxy"], False)
        expect("não alcança a máquina", opened["maquina"] + closed["maquina"], [])
        expect("não altera tarefa, travas nem comando", opened["gravou"] + closed["gravou"], [])
        expect("construir altera o serviço", opened["gravou_no_servico"], True)
        expect("revisar não altera o serviço", closed["gravou_no_servico"], False)
        expect("não é root, mesmo pedindo", opened["root"], False)
        expect("sem Docker, GitHub ou SSH", opened["programas"], [])
        expect("não recebe variáveis da sessão", opened["segredo_da_sessao"], False)
        expect("recebe o próprio segredo em arquivo", opened["segredo_recebido"], True)
        expect("segredo não vira variável", opened["segredo_em_variavel"], False)
        expect("segredo não fica na imagem", opened["segredo_na_imagem"], False)
        leak = (outputs[5] / "recusada").read_text()
        expect("segredo gravado no serviço é recusado", "Revogue o segredo" in leak, True)
        expect("o aviso não mostra o segredo", SECRET in leak, False)
        expect("destino proibido é recusado", (outputs[4] / "recusada").exists(), True)
        code, report = ((outputs[2] / f).read_text() for f in ("codigo.txt", "verificacao.txt"))
        expect(f"o molde passa na verificação {report[-2000:]}".strip(), code.strip(), "0")
        expect("verificação falha de verdade", (outputs[3] / "codigo.txt").read_text().strip(), "1")
        # Proves that the host was reachable at all, so that the refusal above means something.
        control = [
            "docker",
            "run",
            "--rm",
            "--add-host",
            "maquina:host-gateway",
            "python:3.13-slim",
        ]
        control += ["python", "-c", "import socket, sys; socket.create_connection(('maquina', "]
        control[-1] += f"{server.server_port}), 3)"
        reachable = subprocess.run(control, capture_output=True, check=False).returncode == 0
        print(
            "ok     controle: fora da oficina, a máquina responde"
            if reachable
            else "aviso  controle: a máquina não respondeu nem fora da oficina"
        )
    return status


if __name__ == "__main__":
    sys.exit(main())
