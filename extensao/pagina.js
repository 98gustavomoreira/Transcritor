// Liga o áudio capturado à mensagem em que você clicou e mostra o texto embaixo dela.
const JANELA_MS = 20000; // tempo máximo entre o clique no play e o áudio chegar
const MAX_GUARDADOS = 500;

let ultimoClique = null; // { id, quando }
const transcricoes = {}; // id da mensagem -> { texto } | { erro } | { carregando: true }

// Transcrições já feitas ficam guardadas só neste navegador.
chrome.storage.local.get("transcricoes").then(({ transcricoes: salvas }) => {
  Object.assign(transcricoes, salvas || {});
  redesenhar();
});

function salvar() {
  const prontas = Object.entries(transcricoes).filter(([, v]) => v.texto);
  chrome.storage.local.set({ transcricoes: Object.fromEntries(prontas.slice(-MAX_GUARDADOS)) });
}

const mensagemDe = (el) => el?.closest?.("[data-id]");

document.addEventListener(
  "click",
  (ev) => {
    const msg = mensagemDe(ev.target);
    if (msg) ultimoClique = { id: msg.dataset.id, quando: Date.now() };
  },
  true
);

window.addEventListener("message", async (ev) => {
  if (ev.source !== window || ev.data?.__transcritor !== "audio") return;
  const clique = ultimoClique;
  if (!clique || Date.now() - clique.quando > JANELA_MS) return;
  ultimoClique = null;
  const id = clique.id;
  if (transcricoes[id]?.texto || transcricoes[id]?.carregando) return;

  transcricoes[id] = { carregando: true };
  redesenhar();

  const base64 = await paraBase64(ev.data.blob);
  const resp = await chrome.runtime.sendMessage({ tipo: "transcrever", base64 });
  transcricoes[id] = resp?.texto !== undefined ? { texto: resp.texto || "(sem fala)" } : { erro: resp?.erro || "falhou" };
  if (transcricoes[id].texto) salvar();
  redesenhar();
});

async function paraBase64(blob) {
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  }
  return btoa(bin);
}

// A lista de mensagens do WhatsApp é redesenhada o tempo todo; recolocamos as caixas.
function redesenhar() {
  for (const [id, estado] of Object.entries(transcricoes)) {
    const msg = document.querySelector(`[data-id="${CSS.escape(id)}"]`);
    if (!msg) continue;
    let caixa = msg.querySelector(":scope .transcritor-caixa");
    if (!caixa) {
      caixa = document.createElement("div");
      caixa.className = "transcritor-caixa";
      msg.appendChild(caixa);
      alinharAoBalao(msg, caixa);
    }
    const texto = estado.carregando ? "Transcrevendo…" : estado.erro ? `Erro: ${estado.erro}` : estado.texto;
    if (caixa.textContent !== texto) caixa.textContent = texto;
    caixa.classList.toggle("transcritor-aguardando", !!estado.carregando);
    caixa.classList.toggle("transcritor-erro", !!estado.erro);
    if (estado.erro) delete transcricoes[id]; // deixa tentar de novo no próximo play
  }
}

// Põe a caixa embaixo do balão (à esquerda nas recebidas, à direita nas enviadas).
function alinharAoBalao(msg, caixa) {
  const area = msg.getBoundingClientRect();
  let el = msg.firstElementChild;
  while (el && el !== caixa && el.getBoundingClientRect().width > area.width * 0.9) {
    el = el.firstElementChild;
  }
  if (!el || el === caixa) return;
  const balao = el.getBoundingClientRect();
  const largura = Math.min(Math.max(balao.width, 260), area.width);
  const aDireita = area.right - balao.right < balao.left - area.left; // mensagem enviada
  const esquerda = aDireita ? balao.right - area.left - largura : balao.left - area.left;
  caixa.style.marginLeft = `${Math.round(Math.max(0, esquerda))}px`;
  caixa.style.width = `${Math.round(largura)}px`;
}

let agendado = false;
new MutationObserver(() => {
  if (agendado) return;
  agendado = true;
  requestAnimationFrame(() => {
    agendado = false;
    redesenhar();
  });
}).observe(document, { childList: true, subtree: true });
