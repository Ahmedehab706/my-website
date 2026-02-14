document.addEventListener("DOMContentLoaded", () => {
  const startBtn = document.getElementById("startBtn");
  if (startBtn) {
    startBtn.addEventListener("click", () => {
      alert("Ready! Tell me what you want to build.");
    });
  }

  const form = document.getElementById("contactForm");
  if (!form) return;

  const status = document.getElementById("formStatus");

  const setStatus = (text, type) => {
    if (!status) return;
    status.textContent = text;
    status.className = `form-status ${type || ""}`.trim();
  };

  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const data = new FormData(form);
    const name = String(data.get("name") || "").trim();
    const email = String(data.get("email") || "").trim();
    const message = String(data.get("message") || "").trim();

    if (!name || !email || !message) {
      setStatus("Please fill out all fields.", "error");
      return;
    }

    setStatus("Sending...", "");

    try {
      const res = await fetch("/api/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, email, message }),
      });

      const out = await res.json().catch(() => ({}));

      if (!res.ok || !out.ok) {
        setStatus(out.error || "Something went wrong. Please try again.", "error");
        return;
      }

      if (out.emailed) {
        setStatus("Thanks! Your message was sent.", "success");
      } else {
        // Saved locally but SMTP not configured
        setStatus("Saved, but email not configured yet (check server .env).", "error");
      }

      form.reset();
    } catch (err) {
      setStatus("Server not reachable. Make sure the backend is running.", "error");
    }
  });
});
