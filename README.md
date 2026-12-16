# Transcritor

**English** · [Português](README.pt-BR.md)

Transcribes audio and video **on your own computer**, with [Whisper](https://github.com/SYSTRAN/faster-whisper) running on your graphics card. No audio ever leaves your machine.

- **WhatsApp Web voice messages:** press play and the text shows up below the message.
- **Video and audio files:** pick files or folders and get `.txt`, `.srt` (subtitles) and `.md` (ready to paste into an AI chat).

![How it works](docs/how-it-works.svg)

| Window for video and audio files | Installer |
|---|---|
| ![Transcritor window](docs/janela.png) | ![Installer](docs/instalador.png) |

> The interface is in Portuguese for now. Transcription works in any language Whisper supports (the window has Portuguese, English, Spanish and auto-detect).

**Requirements:** Windows 10 or 11. An NVIDIA GPU is recommended (it also runs on the CPU, but much slower). For WhatsApp voice messages: Chrome, Brave or Edge.

## What's inside

- `instalador.py` and `Instalar Transcritor.bat`: installer with a window.
- `servidor/`: local faster-whisper server on `127.0.0.1:5123` (NVIDIA GPU if available, CPU otherwise).
- `extensao/`: browser extension for Chrome/Brave/Edge (Manifest V3).
- `arquivos/`: window and command line to transcribe files.
- `nativo/`: native messaging host that lets the extension start the server.

## Install

**Easy way:** double-click `Instalar Transcritor.bat`. If Python 3.10+ is missing, it offers to install Python 3.12 (via `winget`). Then a window opens where you choose:

- **Desktop shortcut** for the file transcription window;
- **WhatsApp Web extension.** Chrome does not let programs install extensions from outside its store, so the installer opens the extensions page and the `extensao` folder and shows the two clicks left to do (turn on *Developer mode*, then *Load unpacked*). When you click **Já carreguei** ("Done"), it runs `instalar.ps1` and starts the server.

It also installs the Python packages (the GPU ones only if an NVIDIA card is found) and downloads the model (~3 GB in total). Running it again is safe: it updates packages and finishes whatever was missing.

**Manual way:**

1. With Python 3.10+, in the project folder:
   ```
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
   (the `nvidia-*` packages are only needed for GPU use).
2. In the browser, open `chrome://extensions` (or `brave://extensions`, `edge://extensions`), turn on **Developer mode**, click **Load unpacked** and choose the `extensao` folder.
3. Run `powershell -ExecutionPolicy Bypass -File instalar.ps1`. It:
   - creates a Task Scheduler task that starts the server, without a window, when you log into Windows;
   - registers the native messaging host `com.transcritor.audios` (`nativo/`), which lets the extension start the server.

   It finds the loaded extension's id by itself; if it can't, pass `-ExtensaoId <id>`. Run it again if you move the folder or load the extension in another browser.
4. Reload the extension and WhatsApp Web. The model (~1.6 GB) is downloaded on the first transcription.

To see the server in a console (for testing), use `iniciar-servidor.bat`.

## WhatsApp Web voice messages

Press play on a voice message. The text appears below it in a few seconds (you can pause right after pressing play).
Transcriptions are stored only in this browser (`chrome.storage.local`, last 500).

## Video and audio files

**Window:** open the `Transcritor` shortcut (runs `arquivos/app.py` with `pythonw`). Add files or folders, choose the language and formats and click **Transcrever**. You can stop midway, open the text (double-click a row) and open the folder. Dropping files on the shortcut opens the window with them already listed. Errors go to `arquivos/app-erros.log`.

**Command line:** drop files or folders (`.mp4`, `.mov`, `.mkv`, `.mp3`, `.wav`, `.m4a`…) onto `transcrever-arquivos.bat`.

Next to each file you get:

- `.txt`: plain text;
- `.srt`: subtitles with timestamps, importable into Premiere and other editors;
- `.md`: for sending to an AI. A short header (name, language, length) and the text in paragraphs, each starting with its timestamp (`[12:05]`). It costs about the same tokens as the `.txt` and roughly half of the `.srt`, and the AI can point you to the moment in the video.

Example `.md`:

```markdown
# team-meeting.mp4
Transcrição automática (en, 01:29). Pode errar nomes, números e termos técnicos. [mm:ss] = início do trecho.

[00:00] Good morning, everyone. Today we're going to talk about planning the project for next semester.

[00:20] After that, we'll set priorities based on the return each task brings.
```

(The header line is in Portuguese: "Automatic transcription; may get names, numbers and technical terms wrong; [mm:ss] = start of the passage".)

In the window you choose which formats to generate (all three are checked by default); the command line generates all three.
Folders are scanned with subfolders; files that already have a `.txt`, `.srt` or `.md` next to them are skipped (in the window, check "Refazer os já transcritos" to redo them).
It uses the same model and language as the server (`TRANSCRITOR_MODELO`, `TRANSCRITOR_IDIOMA`) but loads its own copy: if the server has the model loaded at the same time, that's ~2 GB more on the GPU.

## Server and GPU memory

- The server starts with Windows and stays light: the model only loads on the first voice message, in a separate process, which is closed after 10 minutes without use. That gives the GPU memory (~2 GB) back to other programs. The first message after a pause takes a few extra seconds.
- If the server is off, the extension starts it when you play a message. The extension menu (toolbar icon) shows its status and has a **Ligar servidor** ("Start server") button.
- Without a console, messages go to `servidor/servidor.log`.

## Settings (server environment variables)

| Variable | Default | What it does |
|---|---|---|
| `TRANSCRITOR_PORTA` | `5123` | Port (also change it in `extensao/manifest.json`, `extensao/fundo.js`, `extensao/popup.js` and in the task name in `instalar.ps1` and `nativo/host.py`) |
| `TRANSCRITOR_MODELO` | `large-v3-turbo` | Whisper model (`small`, `medium`, `large-v3`…) |
| `TRANSCRITOR_IDIOMA` | `pt` | Language; empty = auto-detect |
| `TRANSCRITOR_OCIOSO_MIN` | `10` | Idle minutes before unloading the model; `0` = never |

## How it works

`captura.js` runs in the page context. WhatsApp preloads voice messages when you open a chat (`URL.createObjectURL`), so it keeps each file by its URL and, when one starts playing (`HTMLMediaElement.play`), hands the file to `pagina.js`. That script links it to the last clicked message (`[data-id]`), sends it to the server through `fundo.js` and inserts the text below the message.
The server only accepts requests whose `Origin` is a browser extension, so websites open in your browser can't use it.

## Notes

- Transcription is automatic and can get names, numbers and technical terms wrong. Check it before relying on it.
- The extension is an independent project, not affiliated with WhatsApp or Meta. It only reads voice messages you play yourself, in your own browser, but WhatsApp's terms don't cover third-party extensions: use it at your own risk.

## License

[MIT](LICENSE).
