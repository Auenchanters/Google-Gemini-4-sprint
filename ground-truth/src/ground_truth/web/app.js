// Game client entry point. Confirms the backend is reachable and healthy.
const status = document.querySelector("#status");

async function checkBackend() {
  if (!status) return;
  try {
    const response = await fetch("/healthz", { cache: "no-store" });
    if (!response.ok) {
      status.textContent = "Backend unhealthy.";
      return;
    }
    const payload = await response.json();
    status.textContent =
      payload?.status === "ok"
        ? "Line is open. Case loading soon."
        : "Backend unhealthy.";
  } catch {
    status.textContent = "Cannot reach the backend.";
  }
}

checkBackend();
