document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("auth-form");
  const message = document.getElementById("auth-message");
  const params = new URLSearchParams(window.location.search);
  const next = JanAuth.safeNext(params.get("next"));
  document.querySelectorAll(".auth-footer a").forEach(link => {
    if (params.has("next")) link.search = "?next=" + encodeURIComponent(next);
  });
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const mode = form.dataset.mode;
    const password = document.getElementById("password").value;
    const body = { email: document.getElementById("email").value, password };
    if (mode === "signup") {
      body.name = document.getElementById("name").value;
      if (password !== document.getElementById("confirm-password").value) {
        message.textContent = "Passwords do not match.";
        return;
      }
      if (password.length < 12) {
        message.textContent = "Use at least 12 characters for your password.";
        return;
      }
    } else {
      body.remember = document.getElementById("remember").checked;
    }
    const button = form.querySelector("button[type=submit]");
    button.disabled = true;
    message.textContent = "";
    try {
      await JanAuth.request(mode, body);
      window.location.replace(next);
    } catch (error) {
      message.textContent = error.message;
      button.disabled = false;
    }
  });
});
