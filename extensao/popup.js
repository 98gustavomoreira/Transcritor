// Menu da extensão: mostra se o servidor está ligado e permite ligá-lo.
const SERVIDOR = "http://127.0.0.1:5123";
const $ = (id) => document.getElementById(id);

function mostrar(classe, titulo, detalhe = "", { botao = false, erro = false } = {}) {
  $("ponto").className = `ponto ${classe}`;
  $("titulo").textContent = titulo;
  $("detalhe").textContent = detalhe;
  $("detalhe").classList.toggle("erro", erro);
  $("ligar").hidden = !botao;
}

async function atualizar() {
  let s = null;
  try {
    const resp = await fetch(`${SERVIDOR}/saude`, { cache: "no-store" });
    if (resp.ok) s = await resp.json();
  } catch (_) {}
  if (!s) return mostrar("desligado", "Servidor desligado", "Os áudios não serão transcritos.", { botao: true });
  const placa = s.dispositivo === "cuda" ? "na placa de vídeo" : "no processador";
  if (s.estado === "pronto") mostrar("ligado", "Ligado", `Modelo carregado ${placa}.`);
  else if (s.estado === "carregando") mostrar("carregando", "Ligado", "Carregando o modelo…");
  else mostrar("ligado", "Ligado", "Em espera: o modelo carrega no próximo áudio.");
}

$("ligar").addEventListener("click", async () => {
  $("ligar").disabled = true;
  mostrar("carregando", "Ligando…", "", { botao: true });
  const r = await chrome.runtime.sendMessage({ tipo: "ligar" });
  $("ligar").disabled = false;
  if (r?.ok) atualizar();
  else mostrar("desligado", "Não consegui ligar", r?.erro || "", { botao: true, erro: true });
});

atualizar();
setInterval(atualizar, 2000);
