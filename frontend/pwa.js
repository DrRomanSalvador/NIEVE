(() => {
  const banner = document.getElementById("pwa-banner");
  const status = document.getElementById("pwa-status");
  const installButton = document.getElementById("pwa-install");
  let installPrompt = null;
  let readyStatus = "unknown";
  let offlineSnapshotAge = null;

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
    if (!online && offlineSnapshotAge !== null) parts.push("Último snapshot almacenado hace " + offlineSnapshotAge);
    status.textContent = parts.join(" · ");
    banner.dataset.offline = String(!online);
    banner.dataset.demo = String(demo);
    document.body.dataset.demo = String(demo);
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

  if (!window.matchMedia("(display-mode: standalone)").matches && !navigator.standalone && installButton) {
    installButton.hidden = false;
    installButton.textContent = "Cómo instalar";
  }
  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    installPrompt = event;
    if (installButton) { installButton.hidden = false; installButton.textContent = "Instalar aplicación"; }
  });
  installButton?.addEventListener("click", async () => {
    if (!installPrompt) {
      alert(/iPad|iPhone|iPod/.test(navigator.userAgent)
        ? "En Safari: pulsa Compartir y selecciona Añadir a pantalla de inicio."
        : "Usa la opción Instalar aplicación del menú del navegador.");
      return;
    }
    installPrompt.prompt();
    await installPrompt.userChoice;
    installPrompt = null;
    installButton.hidden = true;
  });
  window.addEventListener("appinstalled", () => {
    if (installButton) installButton.hidden = true;
    installPrompt = null;
  });
  navigator.serviceWorker?.addEventListener("message", event => {
    if (event.data?.type === "offline_snapshot_age") {
      offlineSnapshotAge = event.data.age_seconds + " s";
      render();
    }
  });
  window.addEventListener("online", () => { render(); checkReady(); });
  window.addEventListener("offline", render);
  document.getElementById("source")?.addEventListener("change", render);

  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      readyStatus = "service_worker_error";
      render();
    }));
  }
  render();
  checkReady();
})();
