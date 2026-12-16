"""Transcreve vídeos e áudios do computador, gerando .txt e .srt ao lado de cada arquivo.

Uso:  python arquivos/transcrever_arquivos.py <arquivo ou pasta> [...]
      (ou arraste os arquivos/pastas sobre transcrever-arquivos.bat)

Pastas são varridas por inteiro (subpastas incluídas). Arquivos que já têm .srt ao lado
são pulados; apague o .srt para transcrever de novo.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "servidor"))
from servidor import IDIOMA, MODELO, _liberar_dlls_cuda  # mesmas configurações do servidor

EXTENSOES = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mts", ".mxf",
    ".mp3", ".wav", ".m4a", ".ogg", ".opus", ".aac", ".flac", ".wma",
}


class Cancelado(Exception):
    pass


def achar_arquivos(caminhos):
    for c in map(Path, caminhos):
        if c.is_dir():
            yield from sorted(p for p in c.rglob("*") if p.suffix.lower() in EXTENSOES)
        elif c.is_file():
            yield c
        else:
            print(f"Não encontrado: {c}")


def ja_transcrito(arquivo: Path) -> bool:
    return arquivo.with_suffix(".srt").exists() or arquivo.with_suffix(".txt").exists()


def tempo_srt(s: float) -> str:
    ms = int(round(s * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    seg, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{seg:02},{ms:03}"


def carregar_modelo():
    """Devolve (modelo, dispositivo)."""
    from faster_whisper import WhisperModel

    try:
        _liberar_dlls_cuda()
        return WhisperModel(MODELO, device="cuda", compute_type="float16"), "cuda"
    except Exception:
        return WhisperModel(MODELO, device="cpu", compute_type="int8"), "cpu"


def transcrever(modelo, arquivo: Path, idioma=IDIOMA, formatos=(".txt", ".srt"),
                ao_progredir=None, parar=None):
    """Transcreve `arquivo` e grava os formatos pedidos ao lado dele. Devolve a duração em segundos.

    ao_progredir(fração) é chamado a cada trecho; se parar() ficar verdadeiro, levanta Cancelado
    sem gravar nada.
    """
    segmentos, info = modelo.transcribe(str(arquivo), language=idioma, beam_size=5, vad_filter=True)
    duracao = info.duration or 0
    linhas_srt, textos = [], []
    for i, s in enumerate(segmentos, 1):
        if parar and parar():
            raise Cancelado()
        texto = s.text.strip()
        textos.append(texto)
        linhas_srt.append(f"{i}\n{tempo_srt(s.start)} --> {tempo_srt(s.end)}\n{texto}\n")
        if ao_progredir and duracao:
            ao_progredir(min(s.end / duracao, 1.0))

    conteudos = {".txt": "\n".join(textos) + "\n", ".srt": "\n".join(linhas_srt)}
    # Grava primeiro em arquivo temporário: se cair no meio, não fica um arquivo pela metade.
    for sufixo in formatos:
        destino = arquivo.with_suffix(sufixo)
        temp = destino.with_suffix(sufixo + ".parcial")
        temp.write_text(conteudos[sufixo], encoding="utf-8")
        os.replace(temp, destino)
    return duracao


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    arquivos = list(achar_arquivos(sys.argv[1:]))
    pendentes = [a for a in arquivos if not ja_transcrito(a)]
    for a in arquivos:
        if a not in pendentes:
            print(f"Já transcrito, pulando: {a.name}")
    if not pendentes:
        print("Nada para transcrever.")
        return 0

    print(f"Carregando o modelo {MODELO}...")
    modelo, dispositivo = carregar_modelo()
    if dispositivo == "cpu":
        print("GPU indisponível; usando o processador (bem mais lento).")
    falhas = 0
    for n, arquivo in enumerate(pendentes, 1):
        print(f"[{n}/{len(pendentes)}] {arquivo}")
        inicio = time.time()
        try:
            duracao = transcrever(
                modelo, arquivo, ao_progredir=lambda f: print(f"\r  {f:6.1%}", end="", flush=True)
            )
            print(f"\r  ok: {duracao / 60:.1f} min de mídia em {time.time() - inicio:.0f}s")
        except Exception as erro:
            falhas += 1
            print(f"\r  ERRO: {erro}")
    print(f"\nPronto: {len(pendentes) - falhas} transcrito(s), {falhas} com erro.")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
