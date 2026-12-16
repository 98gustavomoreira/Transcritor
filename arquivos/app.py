"""Transcritor: janela para transcrever vídeos e áudios do computador (.txt, .srt e .md)."""
import os
import queue
import sys
import threading
import time
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import transcrever_arquivos as ta

IDIOMAS = {"Português": "pt", "Inglês": "en", "Espanhol": "es", "Detectar sozinho": None}
LOG_ERROS = Path(__file__).resolve().parent / "app-erros.log"


class App:
    def __init__(self, raiz: tk.Tk, iniciais):
        self.raiz = raiz
        self.fila_ui = queue.Queue()  # mensagens da thread de trabalho para a janela
        self.itens = {}  # id da linha -> Path
        self.modelo = None
        self.trabalhando = False
        self.parar = False

        raiz.title("Transcritor")
        raiz.geometry("820x520")
        raiz.minsize(640, 400)
        self._montar()
        self.adicionar(ta.achar_arquivos(iniciais))
        self.raiz.after(100, self._processar_fila)
        raiz.protocol("WM_DELETE_WINDOW", self._fechar)

    # ------------------------------------------------------------------ tela
    def _montar(self):
        pad = {"padx": 8, "pady": 4}
        topo = ttk.Frame(self.raiz)
        topo.pack(fill="x", **pad)
        ttk.Button(topo, text="Adicionar arquivos…", command=self._escolher_arquivos).pack(side="left")
        ttk.Button(topo, text="Adicionar pasta…", command=self._escolher_pasta).pack(side="left", padx=4)
        ttk.Button(topo, text="Remover", command=self._remover).pack(side="left")
        ttk.Button(topo, text="Limpar lista", command=self._limpar).pack(side="left", padx=4)

        meio = ttk.Frame(self.raiz)
        meio.pack(fill="both", expand=True, **pad)
        self.lista = ttk.Treeview(meio, columns=("arquivo", "pasta", "status"), show="headings",
                                  selectmode="extended")
        for col, titulo, largura in (("arquivo", "Arquivo", 260), ("pasta", "Pasta", 340),
                                     ("status", "Situação", 140)):
            self.lista.heading(col, text=titulo)
            self.lista.column(col, width=largura, anchor="w")
        barra = ttk.Scrollbar(meio, orient="vertical", command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        self.lista.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        self.lista.bind("<Double-1>", lambda e: self._abrir_texto())

        opcoes = ttk.Frame(self.raiz)
        opcoes.pack(fill="x", **pad)
        ttk.Label(opcoes, text="Idioma:").pack(side="left")
        self.idioma = ttk.Combobox(opcoes, values=list(IDIOMAS), state="readonly", width=16)
        self.idioma.set("Português")
        self.idioma.pack(side="left", padx=(4, 16))
        self.gerar_txt = tk.BooleanVar(value=True)
        self.gerar_srt = tk.BooleanVar(value=True)
        self.gerar_md = tk.BooleanVar(value=True)
        self.refazer = tk.BooleanVar(value=False)
        ttk.Checkbutton(opcoes, text="Texto (.txt)", variable=self.gerar_txt).pack(side="left")
        ttk.Checkbutton(opcoes, text="Legenda (.srt)", variable=self.gerar_srt).pack(side="left", padx=8)
        ttk.Checkbutton(opcoes, text="Para IA (.md)", variable=self.gerar_md).pack(side="left")
        ttk.Checkbutton(opcoes, text="Refazer os já transcritos", variable=self.refazer).pack(side="left", padx=8)

        base = ttk.Frame(self.raiz)
        base.pack(fill="x", **pad)
        self.progresso = ttk.Progressbar(base, mode="determinate", maximum=1.0)
        self.progresso.pack(fill="x")
        self.situacao = ttk.Label(base, text="Adicione vídeos ou áudios e clique em Transcrever.")
        self.situacao.pack(anchor="w", pady=(4, 0))

        botoes = ttk.Frame(self.raiz)
        botoes.pack(fill="x", padx=8, pady=(4, 10))
        self.bt_transcrever = ttk.Button(botoes, text="Transcrever", command=self._iniciar)
        self.bt_transcrever.pack(side="right")
        self.bt_parar = ttk.Button(botoes, text="Parar", command=self._pedir_parar, state="disabled")
        self.bt_parar.pack(side="right", padx=6)
        ttk.Button(botoes, text="Abrir texto", command=self._abrir_texto).pack(side="left")
        ttk.Button(botoes, text="Abrir pasta", command=self._abrir_pasta).pack(side="left", padx=6)

    # ------------------------------------------------------------------ lista
    def adicionar(self, caminhos):
        ja = set(self.itens.values())
        for p in caminhos:
            p = Path(p)
            if p in ja or p.suffix.lower() not in ta.EXTENSOES:
                continue
            status = "Já transcrito" if ta.ja_transcrito(p) else "Na fila"
            iid = self.lista.insert("", "end", values=(p.name, str(p.parent), status))
            self.itens[iid] = p
            ja.add(p)

    def _escolher_arquivos(self):
        tipos = " ".join(f"*{e}" for e in sorted(ta.EXTENSOES))
        nomes = filedialog.askopenfilenames(title="Escolha vídeos ou áudios",
                                            filetypes=[("Vídeos e áudios", tipos), ("Todos", "*.*")])
        self.adicionar(nomes)

    def _escolher_pasta(self):
        pasta = filedialog.askdirectory(title="Escolha uma pasta (subpastas incluídas)")
        if pasta:
            self.adicionar(ta.achar_arquivos([pasta]))

    def _remover(self):
        if self.trabalhando:
            return
        for iid in self.lista.selection():
            self.lista.delete(iid)
            self.itens.pop(iid, None)

    def _limpar(self):
        if self.trabalhando:
            return
        self.lista.delete(*self.lista.get_children())
        self.itens.clear()

    def _selecionado(self):
        sel = self.lista.selection() or self.lista.get_children()[:1]
        return self.itens.get(sel[0]) if sel else None

    def _abrir_texto(self):
        p = self._selecionado()
        if not p:
            return
        for sufixo in ta.FORMATOS:
            if p.with_suffix(sufixo).exists():
                return os.startfile(p.with_suffix(sufixo))
        messagebox.showinfo("Transcritor", "Este arquivo ainda não foi transcrito.")

    def _abrir_pasta(self):
        p = self._selecionado()
        if p:
            os.startfile(p.parent)

    def _status(self, iid, texto):
        if self.lista.exists(iid):
            self.lista.set(iid, "status", texto)

    # ------------------------------------------------------------------ trabalho
    def _iniciar(self):
        formatos = tuple(s for s, v in ((".txt", self.gerar_txt), (".srt", self.gerar_srt),
                                        (".md", self.gerar_md)) if v.get())
        if not formatos:
            return messagebox.showwarning("Transcritor", "Marque pelo menos um formato.")
        tarefas = [(iid, p) for iid, p in self.itens.items()
                   if self.refazer.get() or not ta.ja_transcrito(p)]
        if not tarefas:
            return messagebox.showinfo("Transcritor", "Nada para transcrever. Para refazer, marque "
                                                      "“Refazer os já transcritos”.")
        self.trabalhando, self.parar = True, False
        self.bt_transcrever.configure(state="disabled")
        self.bt_parar.configure(state="normal")
        idioma = IDIOMAS[self.idioma.get()]
        threading.Thread(target=self._trabalhar, args=(tarefas, idioma, formatos), daemon=True).start()

    def _pedir_parar(self):
        self.parar = True
        self.situacao.configure(text="Parando depois do trecho atual…")

    def _trabalhar(self, tarefas, idioma, formatos):
        enviar = self.fila_ui.put
        try:
            if self.modelo is None:
                enviar(("situacao", "Carregando o modelo (alguns segundos)…"))
                self.modelo, disp = ta.carregar_modelo()
                if disp == "cpu":
                    enviar(("situacao", "Sem placa de vídeo: usando o processador (mais lento)."))
            feitos = falhas = 0
            for n, (iid, arquivo) in enumerate(tarefas):
                if self.parar:
                    break
                enviar(("status", iid, "Transcrevendo…"))
                enviar(("situacao", f"[{n + 1}/{len(tarefas)}] {arquivo.name}"))
                inicio = time.time()

                def progresso(f, iid=iid, n=n):
                    enviar(("status", iid, f"{f:.0%}"))
                    enviar(("progresso", (n + f) / len(tarefas)))

                try:
                    duracao = ta.transcrever(self.modelo, arquivo, idioma=idioma, formatos=formatos,
                                             ao_progredir=progresso, parar=lambda: self.parar)
                    feitos += 1
                    gasto = time.time() - inicio
                    midia = f"{duracao / 60:.0f} min" if duracao >= 60 else f"{duracao:.0f}s"
                    enviar(("status", iid, f"Pronto ({midia} em {gasto:.0f}s)"))
                except ta.Cancelado:
                    enviar(("status", iid, "Parado"))
                except Exception as erro:
                    falhas += 1
                    enviar(("status", iid, "Erro"))
                    self._registrar_erro(arquivo, erro)
                enviar(("progresso", (n + 1) / len(tarefas)))
            fim = "Parado." if self.parar else "Concluído."
            extra = f" {falhas} com erro (detalhes em arquivos\\app-erros.log)." if falhas else ""
            enviar(("situacao", f"{fim} {feitos} transcrito(s).{extra}"))
        except Exception as erro:
            self._registrar_erro(None, erro)
            enviar(("situacao", f"Erro: {erro}"))
        finally:
            enviar(("fim",))

    def _registrar_erro(self, arquivo, erro):
        with open(LOG_ERROS, "a", encoding="utf-8") as log:
            log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {arquivo}\n{traceback.format_exc()}\n")

    def _processar_fila(self):
        try:
            while True:
                msg = self.fila_ui.get_nowait()
                if msg[0] == "status":
                    self._status(msg[1], msg[2])
                elif msg[0] == "situacao":
                    self.situacao.configure(text=msg[1])
                elif msg[0] == "progresso":
                    self.progresso["value"] = msg[1]
                elif msg[0] == "fim":
                    self.trabalhando = False
                    self.bt_transcrever.configure(state="normal")
                    self.bt_parar.configure(state="disabled")
        except queue.Empty:
            pass
        self.raiz.after(100, self._processar_fila)

    def _fechar(self):
        if self.trabalhando and not messagebox.askyesno(
                "Transcritor", "Ainda está transcrevendo. Fechar mesmo assim?"):
            return
        self.raiz.destroy()


def main():
    try:  # texto nítido em telas com escala (125%, 150%…)
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    raiz = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    App(raiz, sys.argv[1:])
    raiz.mainloop()


if __name__ == "__main__":
    main()
