// Fala com o servidor local (o service worker não sofre o bloqueio de CORS da página).
// Se o servidor estiver desligado, pede ao Windows para ligá-lo (native messaging) e tenta de novo.
const SERVIDOR = "http://127.0.0.1:5123";
const HOST_NATIVO = "com.transcritor.audios";
const ESPERA_LIGAR_MS = 20000; // tempo para o servidor subir depois do pedido

async function saude() {
  try {
    const resp = await fetch(`${SERVIDOR}/saude`, { cache: "no-store" });
    return resp.ok ? await resp.json() : null;
  } catch (_) {
    return null;
  }
}

// Pede ao host nativo para ligar o servidor e espera ele responder.
async function ligar() {
  if (await saude()) return { ok: true };
  let resp;
  try {
    resp = await chrome.runtime.sendNativeMessage(HOST_NATIVO, { acao: "ligar" });
  } catch (_) {
    return { ok: false, erro: "ligador não instalado (rode instalar.ps1)" };
  }
  if (!resp?.ok) return { ok: false, erro: resp?.erro || "não consegui ligar o servidor" };
  const limite = Date.now() + ESPERA_LIGAR_MS;
  while (Date.now() < limite) {
    await new Promise((r) => setTimeout(r, 700));
    if (await saude()) return { ok: true };
  }
  return { ok: false, erro: "o servidor não respondeu depois de ligado (veja servidor/servidor.log)" };
}

async function enviar(bytes) {
  const resp = await fetch(`${SERVIDOR}/transcrever`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: bytes,
  });
  const json = await resp.json();
  return resp.ok ? { texto: json.texto } : { erro: json.erro || `HTTP ${resp.status}` };
}

async function transcrever(base64) {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
  try {
    return await enviar(bytes);
  } catch (_) {
    const r = await ligar(); // servidor desligado: liga e tenta mais uma vez
    if (!r.ok) return { erro: r.erro };
    try {
      return await enviar(bytes);
    } catch (_) {
      return { erro: "servidor desligado" };
    }
  }
}

// O primeiro áudio depois de uma pausa espera o modelo carregar; chamadas à API
// mantêm o service worker acordado enquanto isso.
async function acordado(promessa) {
  const pulso = setInterval(() => chrome.runtime.getPlatformInfo(), 20000);
  try {
    return await promessa;
  } finally {
    clearInterval(pulso);
  }
}

chrome.runtime.onMessage.addListener((msg, _remetente, responder) => {
  if (msg?.tipo === "transcrever") acordado(transcrever(msg.base64)).then(responder);
  else if (msg?.tipo === "ligar") acordado(ligar()).then(responder);
  else return;
  return true; // resposta assíncrona
});
