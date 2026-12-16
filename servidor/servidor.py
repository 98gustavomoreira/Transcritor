"""Servidor local de transcrição (faster-whisper).

POST /transcrever  corpo = bytes do áudio  ->  {"texto": "...", "segundos": 1.2}
GET  /saude                                ->  {"ok": true, "estado": "pronto|carregando|parado", ...}

Só aceita transcrições vindas de extensões do navegador (Origin chrome-extension://),
para que sites abertos no navegador não usem o servidor.

O modelo roda num processo separado, criado no primeiro áudio e encerrado depois de
TRANSCRITOR_OCIOSO_MIN minutos sem uso. Assim a memória da placa de vídeo volta
inteira para os outros programas enquanto ninguém está transcrevendo.
"""
import json
import multiprocessing as mp
import os
import socket
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORTA = int(os.environ.get("TRANSCRITOR_PORTA", "5123"))
MODELO = os.environ.get("TRANSCRITOR_MODELO", "large-v3-turbo")
IDIOMA = os.environ.get("TRANSCRITOR_IDIOMA", "pt") or None
OCIOSO_S = float(os.environ.get("TRANSCRITOR_OCIOSO_MIN", "10")) * 60  # 0 = nunca descarregar
LIMITE_BYTES = 50 * 1024 * 1024
LOG = Path(__file__).resolve().parent / "servidor.log"


def _saida_para_log():
    """Sem console (pythonw, inicialização do Windows), as mensagens vão para servidor.log."""
    if sys.stdout is None or sys.stderr is None:
        arq = open(LOG, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or arq
        sys.stderr = sys.stderr or arq


def log(msg: str):
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


# ---------------------------------------------------------------- processo do modelo

def _liberar_dlls_cuda():
    """No Windows, as DLLs do cuBLAS/cuDNN instaladas pelo pip ficam em site-packages/nvidia/*/bin."""
    if os.name != "nt":
        return
    for base in sys.path:
        pasta = Path(base) / "nvidia"
        if pasta.is_dir():
            for bin_dir in pasta.glob("*/bin"):
                os.add_dll_directory(str(bin_dir))
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ["PATH"]


def _trabalhador(conexao, modelo_nome, idioma):
    """Carrega o modelo e transcreve os arquivos que chegarem pela conexão até receber None."""
    _saida_para_log()
    try:
        from faster_whisper import WhisperModel

        try:
            _liberar_dlls_cuda()
            modelo = WhisperModel(modelo_nome, device="cuda", compute_type="float16")
            dispositivo = "cuda"
        except Exception as erro:  # sem GPU ou sem bibliotecas CUDA
            log(f"GPU indisponível ({erro}); usando CPU.")
            modelo = WhisperModel(modelo_nome, device="cpu", compute_type="int8")
            dispositivo = "cpu"
    except Exception as erro:
        conexao.send(("erro", f"não consegui carregar o modelo: {erro}"))
        return
    conexao.send(("pronto", dispositivo))

    while True:
        caminho = conexao.recv()
        if caminho is None:
            return
        try:
            segmentos, _ = modelo.transcribe(caminho, language=idioma, beam_size=5, vad_filter=True)
            conexao.send(("ok", " ".join(s.text.strip() for s in segmentos).strip()))
        except Exception as erro:
            conexao.send(("erro", str(erro)))


class Motor:
    """Liga o processo do modelo sob demanda e o encerra quando fica ocioso."""

    def __init__(self):
        self.trava = threading.Lock()
        self.processo = None
        self.conexao = None
        self.estado = "parado"  # parado | carregando | pronto
        self.dispositivo = None
        self.ultimo_uso = 0.0

    def _vivo(self) -> bool:
        return self.processo is not None and self.processo.is_alive()

    def _ligar(self):
        log(f"Carregando o modelo {MODELO}...")
        self.estado = "carregando"
        inicio = time.time()
        pai, filho = mp.Pipe()
        self.processo = mp.Process(target=_trabalhador, args=(filho, MODELO, IDIOMA), daemon=True)
        self.processo.start()
        filho.close()
        self.conexao = pai
        try:
            tipo, valor = pai.recv()
        except EOFError:
            tipo, valor = "erro", "o processo do modelo fechou ao carregar"
        if tipo != "pronto":
            self._desligar()
            raise RuntimeError(valor)
        self.dispositivo = valor
        self.estado = "pronto"
        log(f"Modelo pronto ({valor}) em {time.time() - inicio:.1f}s")

    def _desligar(self):
        if self.conexao is not None:
            try:
                self.conexao.send(None)
            except OSError:
                pass
        if self.processo is not None:
            self.processo.join(10)
            if self.processo.is_alive():
                self.processo.terminate()
        self.processo = self.conexao = None
        self.estado = "parado"

    def transcrever(self, caminho: str) -> str:
        with self.trava:
            if not self._vivo():
                self._desligar()
                self._ligar()
            try:
                self.conexao.send(caminho)
                tipo, valor = self.conexao.recv()
            except (EOFError, OSError):
                self._desligar()
                raise RuntimeError("o processo do modelo caiu; tente de novo")
            finally:
                self.ultimo_uso = time.time()
        if tipo != "ok":
            raise RuntimeError(valor)
        return valor

    def vigiar(self):
        while OCIOSO_S > 0:
            time.sleep(30)
            if self.estado == "pronto" and time.time() - self.ultimo_uso > OCIOSO_S:
                if self.trava.acquire(blocking=False):
                    try:
                        self._desligar()
                        log("Modelo descarregado por falta de uso.")
                    finally:
                        self.trava.release()


motor = Motor()


# ---------------------------------------------------------------- HTTP

def transcrever(dados: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as arq:
        arq.write(dados)
        caminho = arq.name
    try:
        return motor.transcrever(caminho)
    finally:
        os.unlink(caminho)


class Tratador(BaseHTTPRequestHandler):
    def _origem_ok(self) -> bool:
        origem = self.headers.get("Origin", "")
        return origem.startswith(("chrome-extension://", "moz-extension://"))

    def _responder(self, codigo: int, corpo: dict):
        dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):
        if self.path == "/saude":
            self._responder(200, {
                "ok": True,
                "modelo": MODELO,
                "estado": motor.estado,
                "dispositivo": motor.dispositivo,
                "ocioso_min": OCIOSO_S / 60,
            })
        else:
            self._responder(404, {"erro": "não encontrado"})

    def do_POST(self):
        if self.path != "/transcrever":
            return self._responder(404, {"erro": "não encontrado"})
        if not self._origem_ok():
            return self._responder(403, {"erro": "origem não permitida"})
        tamanho = int(self.headers.get("Content-Length") or 0)
        if not 0 < tamanho <= LIMITE_BYTES:
            return self._responder(413, {"erro": "áudio vazio ou grande demais"})
        dados = self.rfile.read(tamanho)
        inicio = time.time()
        try:
            texto = transcrever(dados)
        except Exception as erro:
            return self._responder(500, {"erro": str(erro)})
        segundos = round(time.time() - inicio, 2)
        log(f"Transcrito em {segundos}s ({tamanho // 1024} KB)")
        self._responder(200, {"texto": texto, "segundos": segundos})

    def log_message(self, *args):
        pass


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # no Windows, reuse deixaria duas cópias na mesma porta

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


if __name__ == "__main__":
    _saida_para_log()
    try:
        servidor = Servidor(("127.0.0.1", PORTA), Tratador)
    except OSError:
        log(f"A porta {PORTA} já está em uso: o servidor já está rodando.")
        sys.exit(0)
    threading.Thread(target=motor.vigiar, daemon=True).start()
    log(f"Ouvindo em http://127.0.0.1:{PORTA} (o modelo carrega no primeiro áudio)")
    servidor.serve_forever()
