# Transcritor

[English](README.md) · **Português**

Transcreve áudios e vídeos **no seu próprio computador**, com o [Whisper](https://github.com/SYSTRAN/faster-whisper) rodando na sua placa de vídeo. Nenhum áudio sai da máquina.

- **Áudios do WhatsApp Web:** dê play e o texto aparece embaixo da mensagem.
- **Vídeos e áudios do computador:** escolha arquivos ou pastas e receba `.txt`, `.srt` (legenda) e `.md` (pronto para mandar a uma IA).

![Como funciona](docs/como-funciona.svg)

| Janela para vídeos e áudios | Instalador |
|---|---|
| ![Janela do Transcritor](docs/janela.png) | ![Instalador](docs/instalador.png) |

**Requisitos:** Windows 10 ou 11. Placa NVIDIA recomendada (sem ela funciona pelo processador, bem mais devagar). Para os áudios do WhatsApp: Chrome, Brave ou Edge.

## O que tem aqui

- `instalador.py` e `Instalar Transcritor.bat`: instalador com janela.
- `servidor/`: servidor local com faster-whisper em `127.0.0.1:5123` (GPU NVIDIA se houver; senão CPU).
- `extensao/`: extensão para Chrome/Brave/Edge (Manifest V3).
- `arquivos/`: janela e linha de comando para transcrever arquivos.
- `nativo/`: host de native messaging que deixa a extensão ligar o servidor.

## Instalar

**Jeito fácil:** dê dois cliques em `Instalar Transcritor.bat`. Se não houver Python 3.10+, ele oferece instalar o 3.12 (pelo `winget`). Depois abre uma janela onde você marca:

- **Atalho na área de trabalho** para a janela de transcrever vídeos e áudios;
- **Extensão do WhatsApp Web**. O Chrome não deixa programas instalarem extensões de fora da loja, então a janela abre a página de extensões e a pasta `extensao` e mostra os dois cliques que faltam (ligar o *Modo do desenvolvedor* e *Carregar sem compactação*). Ao clicar em **Já carreguei**, ela roda o `instalar.ps1` e liga o servidor.

Ela também instala os pacotes (os da placa de vídeo só se houver NVIDIA) e baixa o modelo (~3 GB no total). Pode rodar de novo sem problema; serve para atualizar os pacotes ou instalar o que ficou faltando.

**Jeito manual:**

1. Python 3.10+ e, na pasta do projeto:
   ```
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
   (os pacotes `nvidia-*` só são necessários para usar a GPU).
2. No navegador, abra `chrome://extensions` (ou `brave://extensions`), ligue o **Modo de desenvolvedor**, clique em **Carregar sem compactação** e escolha a pasta `extensao`.
3. Rode `powershell -ExecutionPolicy Bypass -File instalar.ps1`. Ele:
   - cria a tarefa **Transcritor de áudios (localhost 5123)** no Agendador, que liga o servidor ao entrar no Windows, sem janela;
   - registra o host de native messaging `com.transcritor.audios` (`nativo/`), que deixa a extensão ligar o servidor.

   Ele acha sozinho o id da extensão carregada; se não achar, passe `-ExtensaoId <id>`. Rode de novo se mudar a pasta de lugar ou carregar a extensão em outro navegador.
4. Recarregue a extensão e o WhatsApp Web. Na primeira transcrição o modelo é baixado (~1,6 GB).

Para ver o servidor no console (testes), use `iniciar-servidor.bat`.

## Usar

Dê play num áudio. O texto aparece embaixo da mensagem em alguns segundos (pode pausar logo depois do play).
As transcrições ficam guardadas só neste navegador (`chrome.storage.local`, últimas 500).

## Transcrever vídeos e áudios do computador

**Janela:** abra o atalho `Transcritor` (roda `arquivos/app.py` com `pythonw`). Adicione arquivos ou pastas, escolha o idioma e os formatos e clique em **Transcrever**. Dá para parar no meio, abrir o texto (duplo clique na linha) e a pasta. Arrastar arquivos sobre o atalho já abre a janela com eles na lista. Erros vão para `arquivos/app-erros.log`.

**Linha de comando:** arraste arquivos ou pastas (`.mp4`, `.mov`, `.mkv`, `.mp3`, `.wav`, `.m4a`…) sobre `transcrever-arquivos.bat`.

Ao lado de cada arquivo ficam:

- `.txt`: texto corrido;
- `.srt`: legenda com tempos, importável no Premiere;
- `.md`: para mandar a uma IA. Tem um cabeçalho curto (nome, idioma, duração) e o texto em parágrafos, cada um começando pelo horário (`[12:05]`). Gasta mais ou menos o mesmo que o `.txt` e cerca de metade do `.srt`, e a IA consegue apontar o trecho do vídeo.

Exemplo de `.md`:

```markdown
# reuniao-de-equipe.mp4
Transcrição automática (pt, 01:29). Pode errar nomes, números e termos técnicos. [mm:ss] = início do trecho.

[00:00] Bom dia a todos. Hoje vamos falar sobre o planejamento do projeto para o próximo semestre.

[00:20] Depois disso, vamos definir as prioridades com base no retorno que cada tarefa traz.
```

Na janela dá para escolher quais formatos gerar (os três vêm marcados); a linha de comando gera os três.
Pastas são varridas com subpastas; arquivos que já têm `.txt`, `.srt` ou `.md` são pulados (na janela, marque "Refazer os já transcritos").
Usa o mesmo modelo e idioma do servidor (`TRANSCRITOR_MODELO`, `TRANSCRITOR_IDIOMA`), mas carrega a própria cópia: se o servidor estiver com o modelo carregado ao mesmo tempo, são ~2 GB a mais na placa.

## Servidor ligado e memória da placa

- O servidor liga com o Windows e fica leve: o modelo só carrega no primeiro áudio, num processo separado, e esse processo é encerrado depois de 10 min sem uso. Assim a memória da placa de vídeo (~2 GB) volta inteira para os outros programas. O primeiro áudio depois de uma pausa demora alguns segundos a mais.
- Se o servidor estiver desligado, a extensão liga sozinho ao tocar um áudio. O menu da extensão (ícone na barra) mostra o estado e tem o botão **Ligar servidor**.
- Sem console, as mensagens vão para `servidor/servidor.log`.

## Ajustes (variáveis de ambiente do servidor)

| Variável | Padrão | O que faz |
|---|---|---|
| `TRANSCRITOR_PORTA` | `5123` | Porta (mude também em `extensao/manifest.json`, `extensao/fundo.js`, `extensao/popup.js` e no nome da tarefa em `instalar.ps1` e `nativo/host.py`) |
| `TRANSCRITOR_MODELO` | `large-v3-turbo` | Modelo do Whisper (`small`, `medium`, `large-v3`…) |
| `TRANSCRITOR_IDIOMA` | `pt` | Idioma; vazio = detectar sozinho |
| `TRANSCRITOR_OCIOSO_MIN` | `10` | Minutos sem uso até descarregar o modelo; `0` = nunca |

## Como funciona

`captura.js` roda no contexto da página. O WhatsApp pré-carrega os áudios ao abrir a conversa (`URL.createObjectURL`), então ele guarda cada arquivo pela URL e, quando um deles começa a tocar (`HTMLMediaElement.play`), repassa o arquivo para `pagina.js`. Este o liga à última mensagem clicada (`[data-id]`), envia ao servidor pelo `fundo.js` e insere o texto embaixo da mensagem.
O servidor só aceita pedidos com `Origin` de extensão, para que sites abertos no navegador não o usem.

## Avisos

- A transcrição é automática e pode errar nomes, números e termos técnicos. Confira antes de usar em algo importante.
- A extensão é um projeto independente, sem relação com o WhatsApp ou a Meta. Ela só lê os áudios que você mesmo toca, no seu navegador, mas os termos do WhatsApp não preveem extensões de terceiros: use por sua conta.

## Licença

[MIT](LICENSE).
