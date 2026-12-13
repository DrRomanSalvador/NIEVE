(() => {
  const banner = document.getElementById("pwa-banner");
  const status = document.getElementById("pwa-status");
  const installButton = document.getElementById("pwa-install");
  let installPrompt = null;
  let readyStatus = "unknown";

  function render() {
    if (!banner || !status) return;
    const online = navigator.onLine;
    const mode = new URLSearchParams(location.search).get("mode");
    const demo = mode === "demo" || document.getElementById("source")?.value === "demo";
    banner.hidden = false;
    const parts = [];
    parts.push(online ? "Conexión de red disponible" : "Sin conexión");
    parts.push(readyStatus === "ready" ? "servicio preparado" : "servicio no disponible o no verificado");
    if (demo) parts.push("MODO DEMOSTRACIÓN · EJEMPLO – NO REAL");
    status.textContent = parts.join(" · ");
    banner.dataset.offline = String(!online);
    banner.dataset.demo = String(demo);
  }

  async function checkReady() {
    try {
      const response = await fetch("/ready", { cache: "no-store" });
      const payload = await response.json().catch(() => ({}));
      readyStatus = response.ok && payload.status === "ready" ? "ready" : "not_ready";
    } catch {
      readyStatus = "offline";
    }
    render();
  }

  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    installPrompt = event;
    if (installButton) installButton.hidden = false;
  });
  installButton?.addEventListener("click", async () => {
    if (!installPrompt) return;
    installPrompt.prompt();
    await installPrompt.userChoice;
    installPrompt = null;
    installButton.hidden = true;
  });
  window.addEventListener("appinstalled", () => {
    if (installButton) installButton.hidden = true;
    installPrompt = null;
  });
  window.addEventListener("online", () => { render(); checkReady(); });
  window.addEventListener("offline", render);
  document.getElementById("source")?.addEventListener("change", render);

  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    window.addEventListener("load", () => navigator.serviceWorker.register("/static/sw.js").catch(() => {
      readyStatus = "service_worker_error";
      render();
    }));
  }
  render();
  checkReady();
})();
