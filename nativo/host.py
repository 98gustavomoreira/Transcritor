"""Host de native messaging: deixa a extensão ligar o servidor local.

O navegador abre este programa, manda uma mensagem e espera a resposta. Para ligar o
servidor ele pede ao Agendador de Tarefas que rode a tarefa criada pelo instalar.ps1;
assim o servidor não fica preso ao navegador e continua de pé se ele fechar.
"""
import json
import os
import socket
import struct
import subprocess
import sys

TAREFA = "Transcritor de áudios (localhost 5123)"
PORTA = int(os.environ.get("TRANSCRITOR_PORTA", "5123"))


def ler():
    tamanho = sys.stdin.buffer.read(4)
    if len(tamanho) < 4:
        return None
    return json.loads(sys.stdin.buffer.read(struct.unpack("<I", tamanho)[0]))


def responder(obj):
    dados = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(dados)) + dados)
    sys.stdout.buffer.flush()


def rodando() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", PORTA), timeout=1):
            return True
    except OSError:
        return False


def ligar():
    if rodando():
        return {"ok": True, "jaEstava": True}
    r = subprocess.run(
        ["schtasks", "/run", "/tn", TAREFA],
        capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if r.returncode != 0:
        return {"ok": False, "erro": "tarefa do Windows não encontrada; rode instalar.ps1"}
    return {"ok": True, "jaEstava": False}


msg = ler()
if msg and msg.get("acao") == "ligar":
    responder(ligar())
else:
    responder({"ok": False, "erro": "ação desconhecida"})
