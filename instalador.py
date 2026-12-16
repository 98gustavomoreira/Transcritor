"""Instalador do Transcritor (janela). É aberto pelo "Instalar Transcritor.bat".

Cria o ambiente Python (.venv), instala os pacotes (os da placa de vídeo só se houver NVIDIA),
baixa o modelo e, se o usuário marcar:
  - cria o atalho "Transcritor" na área de trabalho;
  - guia a instalação da extensão do WhatsApp Web e roda o instalar.ps1 (servidor ao entrar
    no Windows + host que deixa a extensão ligar o servidor).

O Chrome não deixa programas instalarem extensões de fora da loja: o carregamento da pasta
"extensao" no navegador é feito pela pessoa, com as instruções que a janela mostra.
"""
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

RAIZ = Path(__file__).resolve().parent
VENV = RAIZ / ".venv"
PY_VENV = VENV / "Scripts" / "python.exe"
PYW_VENV = VENV / "Scripts" / "pythonw.exe"
PASTA_EXTENSAO = RAIZ / "extensao"
TAREFA = "Transcritor de áudios (localhost 5123)"
SEM_JANELA = subprocess.CREATE_NO_WINDOW

NAVEGADORES = [  # nome, onde costuma estar instalado, página de extensões
    ("Google Chrome", [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                       r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                       r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"], "chrome://extensions"),
    ("Brave", [r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe",
               r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"], "brave://extensions"),
    ("Microsoft Edge", [r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                        r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"], "edge://extensions"),
]

INSTRUCOES_EXTENSAO = (
    "Falta um passo no navegador (o Chrome não deixa programas instalarem extensões sozinhos):\n\n"
    "1. Na página de extensões que abriu ({pagina}), ligue o “Modo do desenvolvedor”, "
    "no canto superior direito.\n"
    "2. Clique em “Carregar sem compactação” e escolha a pasta “extensao”. "
    "O Explorer já está aberto com ela selecionada; também dá para arrastá-la para a página.\n"
    "3. Volte aqui e clique em “Já carreguei”."
)


def navegadores():
    achados = []
    for nome, caminhos, pagina in NAVEGADORES:
        for c in caminhos:
            exe = Path(os.path.expandvars(c))
            if exe.exists():
                achados.append((nome, exe, pagina))
                break
    return achados


def tem_nvidia() -> bool:
    return shutil.which("nvidia-smi") is not None


def pacotes(com_gpu: bool):
    linhas = (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines()
    linhas = [l.strip() for l in linhas if l.strip() and not l.strip().startswith("#")]
    return [l for l in linhas if com_gpu or not l.startswith("nvidia-")]


def criar_atalho(pasta_destino=None) -> Path:
    """Cria Transcritor.lnk (na área de trabalho, se pasta_destino for None) e devolve o caminho."""
    ambiente = dict(os.environ,
                    TR_PASTA=str(pasta_destino or ""),
                    TR_ALVO=str(PYW_VENV),
                    TR_ARGS=f'"{RAIZ / "arquivos" / "app.py"}"',
                    TR_DIR=str(RAIZ))
    script = (
        "$p = if ($env:TR_PASTA) { $env:TR_PASTA } else { [Environment]::GetFolderPath('Desktop') };"
        "$l = Join-Path $p 'Transcritor.lnk';"
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($l);"
        "$s.TargetPath = $env:TR_ALVO; $s.Arguments = $env:TR_ARGS; $s.WorkingDirectory = $env:TR_DIR;"
        "$s.Description = 'Transcrever vídeos e áudios'; $s.Save(); Write-Output $l"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], env=ambiente,
                       capture_output=True, text=True, creationflags=SEM_JANELA)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "não consegui criar o atalho")
    return Path(r.stdout.strip().splitlines()[-1])


class Instalador:
    def __init__(self, raiz: tk.Tk):
        self.raiz = raiz
        self.fila = queue.Queue()
        self.navs = navegadores()
        raiz.title("Instalar o Transcritor")
        raiz.geometry("720x560")
        raiz.minsize(600, 460)
        self._montar()
        raiz.after(100, self._processar_fila)

    # ------------------------------------------------------------------ tela
    def _montar(self):
        pad = {"padx": 12, "pady": 4}
        ttk.Label(self.raiz, text="Transcritor", font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=12, pady=(12, 0))
        ttk.Label(self.raiz, text="Transcreve vídeos e áudios no próprio computador. Nada sai da máquina.",
                  ).pack(anchor="w", **pad)

        opcoes = ttk.LabelFrame(self.raiz, text="O que instalar")
        opcoes.pack(fill="x", padx=12, pady=8)
        self.atalho = tk.BooleanVar(value=True)
        self.extensao = tk.BooleanVar(value=True)
        ttk.Checkbutton(opcoes, text="Criar o atalho “Transcritor” na área de trabalho",
                        variable=self.atalho).pack(anchor="w", padx=8, pady=(6, 2))
        ttk.Checkbutton(opcoes, text="Instalar a extensão do WhatsApp Web (transcreve os áudios ao dar play)",
                        variable=self.extensao, command=self._ajustar_navegador).pack(anchor="w", padx=8, pady=2)
        linha = ttk.Frame(opcoes)
        linha.pack(anchor="w", padx=28, pady=(0, 6))
        ttk.Label(linha, text="Navegador:").pack(side="left")
        self.navegador = ttk.Combobox(linha, state="readonly", width=20, values=[n for n, _, _ in self.navs])
        if self.navs:
            self.navegador.current(0)
        else:
            self.navegador.set("nenhum encontrado")
        self.navegador.pack(side="left", padx=6)

        gpu = "Placa NVIDIA encontrada: vai usar a placa de vídeo." if tem_nvidia() else \
            "Sem placa NVIDIA: vai usar o processador (funciona, mas é bem mais lento)."
        ttk.Label(self.raiz, text=gpu).pack(anchor="w", **pad)
        ttk.Label(self.raiz, text="A instalação baixa cerca de 3 GB (pacotes e modelo) e pode levar alguns minutos.",
                  ).pack(anchor="w", padx=12)

        self.situacao = ttk.Label(self.raiz, text="Escolha as opções e clique em Instalar.", wraplength=680,
                                  justify="left")
        self.situacao.pack(anchor="w", padx=12, pady=(10, 4))
        self.progresso = ttk.Progressbar(self.raiz, mode="indeterminate")
        self.progresso.pack(fill="x", padx=12)

        quadro = ttk.Frame(self.raiz)
        quadro.pack(fill="both", expand=True, padx=12, pady=8)
        self.log = tk.Text(quadro, height=8, font=("Consolas", 9), state="disabled", wrap="none")
        barra = ttk.Scrollbar(quadro, command=self.log.yview)
        self.log.configure(yscrollcommand=barra.set)
        self.log.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        botoes = ttk.Frame(self.raiz)
        botoes.pack(fill="x", padx=12, pady=(0, 12))
        self.bt_fechar = ttk.Button(botoes, text="Fechar", command=self.raiz.destroy)
        self.bt_fechar.pack(side="right")
        self.bt_instalar = ttk.Button(botoes, text="Instalar", command=self._iniciar)
        self.bt_instalar.pack(side="right", padx=6)
        self.bt_carreguei = ttk.Button(botoes, text="Já carreguei", command=self._extensao_carregada)
        self.bt_reabrir = ttk.Button(botoes, text="Abrir de novo", command=self._abrir_navegador)
        self._ajustar_navegador()

    def _ajustar_navegador(self):
        self.navegador.configure(state="readonly" if self.extensao.get() and self.navs else "disabled")

    # ------------------------------------------------------------------ trabalho
    def _iniciar(self):
        if self.extensao.get() and not self.navs:
            if not messagebox.askyesno("Transcritor", "Não achei Chrome, Brave nem Edge. "
                                                      "Continuar sem a extensão?"):
                return
            self.extensao.set(False)
        self.bt_instalar.configure(state="disabled")
        self.progresso.start(12)
        threading.Thread(target=self._instalar, daemon=True).start()

    def _rodar(self, comando, **kw):
        """Roda um comando mostrando a saída no quadro; levanta erro se falhar."""
        self.fila.put(("log", "> " + " ".join(str(c) for c in comando)))
        ambiente = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        p = subprocess.Popen(comando, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", errors="replace", env=ambiente, cwd=RAIZ,
                             creationflags=SEM_JANELA, **kw)
        for linha in p.stdout:
            linha = linha.rstrip()
            if linha:
                self.fila.put(("log", linha))
        if p.wait() != 0:
            raise RuntimeError(f"o comando falhou (código {p.returncode}); veja o quadro acima")

    def _instalar(self):
        enviar = self.fila.put
        try:
            if not PY_VENV.exists():
                enviar(("situacao", "Criando o ambiente Python…"))
                self._rodar([sys.executable, "-m", "venv", str(VENV)])
            enviar(("situacao", "Instalando os pacotes (pode levar alguns minutos)…"))
            self._rodar([str(PY_VENV), "-m", "pip", "install", "--disable-pip-version-check",
                         *pacotes(tem_nvidia())])
            enviar(("situacao", "Baixando o modelo de transcrição (~1,6 GB, só na primeira vez)…"))
            self._rodar([str(PY_VENV), "-c",
                         "import sys; sys.path.insert(0, 'servidor');"
                         "from servidor import MODELO; from faster_whisper import download_model;"
                         "print('Modelo:', MODELO); download_model(MODELO); print('Modelo pronto.')"])
            if self.atalho.get():
                enviar(("situacao", "Criando o atalho…"))
                enviar(("log", f"Atalho criado: {criar_atalho()}"))
            if self.extensao.get():
                enviar(("extensao",))
            else:
                enviar(("fim", "Pronto! Abra o Transcritor pelo atalho da área de trabalho." if self.atalho.get()
                        else f"Pronto! Para abrir: {PYW_VENV} arquivos\\app.py"))
        except Exception as erro:
            enviar(("erro", str(erro)))

    # ------------------------------------------------------------------ extensão
    def _nav_escolhido(self):
        nome = self.navegador.get()
        return next((n for n in self.navs if n[0] == nome), self.navs[0])

    def _abrir_navegador(self):
        _, exe, pagina = self._nav_escolhido()
        try:
            subprocess.Popen([str(exe), pagina])
        except OSError:
            pass
        subprocess.Popen(["explorer", "/select,", str(PASTA_EXTENSAO)])

    def _pedir_extensao(self):
        self.progresso.stop()
        _, _, pagina = self._nav_escolhido()
        self.situacao.configure(text=INSTRUCOES_EXTENSAO.format(pagina=pagina))
        self._abrir_navegador()
        self.bt_instalar.pack_forget()
        self.bt_carreguei.pack(side="right", padx=6)
        self.bt_reabrir.pack(side="right")

    def _extensao_carregada(self):
        self.bt_carreguei.configure(state="disabled")
        self.progresso.start(12)
        self.situacao.configure(text="Registrando a extensão e o servidor…")
        threading.Thread(target=self._registrar_extensao, daemon=True).start()

    def _registrar_extensao(self):
        try:
            self._rodar(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                         "-File", str(RAIZ / "instalar.ps1")])
            subprocess.run(["schtasks", "/run", "/tn", TAREFA], capture_output=True, creationflags=SEM_JANELA)
            self.fila.put(("fim", "Pronto! Recarregue o WhatsApp Web e dê play num áudio: o texto aparece "
                                  "embaixo da mensagem." + (" A janela para vídeos abre pelo atalho da área "
                                                            "de trabalho." if self.atalho.get() else "")))
        except Exception:
            self.fila.put(("extensao_falhou",))

    # ------------------------------------------------------------------ fila
    def _processar_fila(self):
        try:
            while True:
                msg = self.fila.get_nowait()
                tipo = msg[0]
                if tipo == "log":
                    self.log.configure(state="normal")
                    self.log.insert("end", msg[1] + "\n")
                    self.log.see("end")
                    self.log.configure(state="disabled")
                elif tipo == "situacao":
                    self.situacao.configure(text=msg[1])
                elif tipo == "extensao":
                    self._pedir_extensao()
                elif tipo == "extensao_falhou":
                    self.progresso.stop()
                    self.bt_carreguei.configure(state="normal")
                    self.situacao.configure(text="Não achei a extensão carregada no navegador. Confira se ligou o "
                                                 "“Modo do desenvolvedor” e carregou a pasta “extensao” desta "
                                                 "instalação, e clique em “Já carreguei” de novo.")
                elif tipo == "fim":
                    self.progresso.stop()
                    self.progresso.configure(mode="determinate", value=100)
                    self.situacao.configure(text=msg[1])
                    for b in (self.bt_carreguei, self.bt_reabrir):
                        b.pack_forget()
                elif tipo == "erro":
                    self.progresso.stop()
                    self.bt_instalar.configure(state="normal")
                    self.situacao.configure(text=f"Erro: {msg[1]}. Corrija e clique em Instalar de novo.")
        except queue.Empty:
            pass
        self.raiz.after(100, self._processar_fila)


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    raiz = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    Instalador(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
