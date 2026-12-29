document.addEventListener("DOMContentLoaded", async () => {
  const message = document.getElementById("profile-message");
  try {
    const user = await JanAuth.ready;
    if (!user) return;
    document.getElementById("profile-summary").textContent = "Account plan · " + user.plan;
    document.getElementById("profile-name").value = user.name;
    document.getElementById("profile-email").value = user.email;
  } catch (error) {
    message.textContent = error.message;
  }
  document.getElementById("profile-form").addEventListener("submit", async event => {
    event.preventDefault();
    try {
      await JanAuth.request("profile", { name: document.getElementById("profile-name").value });
      message.textContent = "Name saved.";
    } catch (error) { message.textContent = error.message; }
  });
  document.getElementById("password-form").addEventListener("submit", async event => {
    event.preventDefault();
    try {
      await JanAuth.request("password", {
        current_password: document.getElementById("current-password").value,
        new_password: document.getElementById("new-password").value
      });
      event.target.reset();
      message.textContent = "Password updated. Other sessions have been signed out.";
    } catch (error) { message.textContent = error.message; }
  });
});
