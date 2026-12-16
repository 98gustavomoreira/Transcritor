// Roda no contexto da própria página, antes do WhatsApp Web.
// O WhatsApp pré-carrega os áudios ao abrir a conversa (URL.createObjectURL), então guardamos
// cada arquivo pela URL e só o repassamos a pagina.js quando ele começa a tocar (play()).
(() => {
  const audios = new Map(); // url blob: -> Blob
  const LIMITE = 200;

  const criarUrl = URL.createObjectURL;
  URL.createObjectURL = function (obj) {
    const url = criarUrl.apply(this, arguments);
    try {
      if (obj instanceof Blob && obj.type.startsWith("audio/")) {
        audios.set(url, obj);
        if (audios.size > LIMITE) audios.delete(audios.keys().next().value);
      }
    } catch (_) {}
    return url;
  };

  const revogarUrl = URL.revokeObjectURL;
  URL.revokeObjectURL = function (url) {
    audios.delete(url);
    return revogarUrl.apply(this, arguments);
  };

  const tocar = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    try {
      const blob = audios.get(this.currentSrc) || audios.get(this.src);
      if (blob) window.postMessage({ __transcritor: "audio", blob }, location.origin);
    } catch (_) {}
    return tocar.apply(this, arguments);
  };
})();
