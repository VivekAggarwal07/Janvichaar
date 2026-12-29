const JanAuth = (() => {
  async function request(path, body) {
    const options = { credentials: "same-origin" };
    if (body !== undefined) {
      options.method = "POST";
      options.headers = { "Content-Type": "application/json" };
      options.body = JSON.stringify(body);
    }
    const response = await fetch("/auth/" + path, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = typeof data.detail === "string" ? data.detail : "Request failed. Please try again.";
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data;
  }
  function safeNext(value) {
    if (!value) return "/";
    try {
      const url = new URL(value, window.location.origin);
      if (url.origin === window.location.origin &&
          ["/", "/index.html", "/pricing.html", "/profile.html"].includes(url.pathname)) {
        return url.pathname + url.search;
      }
    } catch (_) {}
    return "/";
  }
  const ready = request("me").catch(error => {
    if (error.status === 401) return null;
    throw error;
  });
  return { request, safeNext, ready };
})();

document.addEventListener("DOMContentLoaded", async () => {
  const demo = document.querySelector(".demo-login");
  if (demo && ["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname)) demo.hidden = false;
  const root = document.documentElement;
  const toggle = document.getElementById("theme-toggle");
  function setTheme(dark) {
    root.classList.toggle("dark", dark);
    document.body.classList.toggle("dark-mode", dark);
    localStorage.setItem("theme-preference", dark ? "dark" : "light");
    if (toggle) toggle.setAttribute("aria-pressed", String(dark));
  }
  const saved = localStorage.getItem("theme-preference");
  setTheme(saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches);
  if (toggle) toggle.addEventListener("click", () => {
    setTheme(!root.classList.contains("dark"));
    if (typeof updateChartTheme === "function") updateChartTheme();
  });
  function updateNavigation() {
    const path = window.location.pathname;
    const home = path === "/" || path === "/index.html";
    const hashes = { "#sentiment": "sentiment", "#top-comments": "comments", "#emotions": "emotions" };
    const key = path === "/pricing.html" ? "pricing" : home ? (hashes[window.location.hash] || "dashboard") : null;
    document.querySelectorAll("[data-nav]").forEach(link => {
      const active = link.dataset.nav === key;
      link.classList.toggle("current", active);
      if (active) link.setAttribute("aria-current", key === "dashboard" || key === "pricing" ? "page" : "location");
      else link.removeAttribute("aria-current");
    });
  }
  updateNavigation();
  window.addEventListener("hashchange", updateNavigation);
  document.querySelectorAll("[data-logout]").forEach(button => button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await JanAuth.request("logout", {});
      window.location.href = "/login.html";
    } catch (error) {
      button.disabled = false;
      alert(error.message);
    }
  }));
  try {
    const user = await JanAuth.ready;
    document.querySelectorAll("[data-guest]").forEach(node => { node.hidden = !!user; });
    document.querySelectorAll("[data-user], [data-logout]").forEach(node => { node.hidden = !user; });
    if (!user && document.body.hasAttribute("data-require-auth")) {
      const next = path + window.location.search;
      window.location.replace("/login.html?next=" + encodeURIComponent(next));
    }
  } catch (error) {
    const notice = document.createElement("p");
    notice.className = "site-notice";
    notice.textContent = "Unable to check your session. Please refresh and try again.";
    document.body.prepend(notice);
  }
});
