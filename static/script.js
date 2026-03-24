/**
 * Chat client: session persistence, WhatsApp-like bubbles, API calls
 */
(function () {
  const STORAGE_KEY = "clinic_chat_session_id";
  const messagesEl = document.getElementById("messages");
  const inputEl = document.getElementById("input");
  const sendBtn = document.getElementById("send");
  /** يمنع إرسال رسالة جديدة قبل وصول رد البوت */
  let waitingForReply = false;

  function getSessionId() {
    let id = localStorage.getItem(STORAGE_KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(STORAGE_KEY, id);
    }
    return id;
  }

  function appendMessage(text, role) {
    const div = document.createElement("div");
    div.className = "msg " + (role === "user" ? "user" : "bot");
    const body = document.createElement("div");
    body.textContent = text;
    div.appendChild(body);
    const meta = document.createElement("div");
    meta.className = "msg-meta";
    meta.textContent = new Date().toLocaleTimeString("ar-EG", {
      hour: "2-digit",
      minute: "2-digit",
    });
    div.appendChild(meta);
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function setTyping(show) {
    let el = document.getElementById("typing-indicator");
    if (show) {
      if (!el) {
        el = document.createElement("div");
        el.id = "typing-indicator";
        el.className = "typing";
        el.textContent = "… جاري الكتابة";
        messagesEl.appendChild(el);
      }
    } else if (el) {
      el.remove();
    }
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function setInputLocked(locked) {
    inputEl.disabled = locked;
    sendBtn.disabled = locked;
    inputEl.classList.toggle("is-locked", locked);
  }

  async function send() {
    const text = inputEl.value.trim();
    if (!text || waitingForReply) return;
    waitingForReply = true;
    inputEl.value = "";
    appendMessage(text, "user");
    setInputLocked(true);
    setTyping(true);
    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          session_id: getSessionId(),
        }),
      });
      const data = await res.json();
      if (data.session_id) {
        localStorage.setItem(STORAGE_KEY, data.session_id);
      }
      appendMessage(data.reply || "لا توجد استجابة.", "bot");
    } catch (e) {
      appendMessage("تعذر الاتصال بالخادم. تحقق من التشغيل.", "bot");
    } finally {
      setTyping(false);
      waitingForReply = false;
      setInputLocked(false);
      inputEl.focus();
    }
  }

  sendBtn.addEventListener("click", send);
  inputEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!waitingForReply) send();
    }
  });

  const clinic =
    document.body.getAttribute("data-clinic-name") || "العيادة";
  appendMessage(`أهلًا بك في ${clinic} — تفضّل بما تريد قوله.`, "bot");
  inputEl.focus();
})();
