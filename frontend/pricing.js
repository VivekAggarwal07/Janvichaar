document.addEventListener("DOMContentLoaded", () => {
  let period = "monthly";
  const message = document.getElementById("plan-message");
  const buttons = document.querySelectorAll("[data-period]");
  function setPeriod(value) {
    period = value;
    buttons.forEach(button => {
      button.classList.toggle("selected", button.dataset.period === value);
      button.setAttribute("aria-pressed", String(button.dataset.period === value));
    });
    document.querySelectorAll("[data-monthly]").forEach(node => {
      node.textContent = "₹" + Number(node.dataset[value]).toLocaleString("en-IN");
    });
  }
  buttons.forEach(button => button.addEventListener("click", () => setPeriod(button.dataset.period)));
  document.querySelectorAll("[data-plan]").forEach(button => button.addEventListener("click", async () => {
    button.disabled = true;
    message.textContent = "";
    try {
      const user = await JanAuth.ready;
      if (!user) {
        const next = "/pricing.html?plan=" + encodeURIComponent(button.dataset.plan) + "&period=" + period;
        window.location.href = "/signup.html?next=" + encodeURIComponent(next);
        return;
      }
      await JanAuth.request("plan", { plan: button.dataset.plan, period });
      message.textContent = "Your " + button.dataset.plan + " plan preference was saved. No payment was taken.";
    } catch (error) {
      message.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  }));
  const params = new URLSearchParams(window.location.search);
  if (params.get("period") === "annual") setPeriod("annual");
  if (["free", "starter", "pro", "enterprise"].includes(params.get("plan"))) {
    message.textContent = "Select " + params.get("plan") + " to save your preference.";
  }
});
