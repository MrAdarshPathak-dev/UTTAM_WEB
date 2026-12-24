const STORAGE_KEY = "uttam_web_chat_history_v1";
const MAX_HISTORY_MESSAGES = 20; // 10 user/assistant turns, matching backend settings

const messagesEl = document.getElementById("messages");
const emptyStateEl = document.getElementById("empty-state");
const composerEl = document.getElementById("composer");
const inputEl = document.getElementById("message-input");
const sendBtn = document.getElementById("send-btn");
const newChatBtn = document.getElementById("new-chat-btn");
const statusTextEl = document.getElementById("status-text");
const statusDotEl = document.getElementById("status-dot");

let history = loadHistory();
let isSending = false;

function loadHistory() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter(
        (item) =>
          item &&
          (item.role === "user" || item.role === "assistant") &&
          typeof item.content === "string" &&
          item.content.trim().length > 0
      )
      .slice(-MAX_HISTORY_MESSAGES);
  } catch {
    return [];
  }
}

function saveHistory() {
  try {
    const trimmed = history.slice(-MAX_HISTORY_MESSAGES);
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
  } catch {
    // Storage may be unavailable in strict private browsing modes.
  }
}

function setStatus(label, state = "ready") {
  statusTextEl.textContent = label;
  statusDotEl.classList.remove("busy", "error");
  if (state === "busy") statusDotEl.classList.add("busy");
  if (state === "error") statusDotEl.classList.add("error");
}

function setBusy(busy) {
  isSending = busy;
  sendBtn.disabled = busy;
  inputEl.disabled = busy;
  newChatBtn.disabled = busy;
}

function toggleEmptyState() {
  if (!emptyStateEl) return;
  const hasMessages = messagesEl.querySelector(".message, .notice") !== null;
  emptyStateEl.hidden = hasMessages;
}

function scrollToBottom() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function appendMessage(role, content, provider = "") {
  const wrapper = document.createElement("article");
  wrapper.className = `message ${role}`;

  const meta = document.createElement("div");
  meta.className = "message-meta";
  const author = document.createElement("span");
  author.textContent = role === "user" ? "You" : "UTTAM";
  meta.append(author);

  if (role === "assistant" && provider) {
    const badge = document.createElement("span");
    badge.className = "provider-badge";
    badge.textContent = provider;
    meta.append(badge);
  }

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  if (role === "assistant") {
    // Render the model's markdown, sanitized so this stays as safe as textContent was.
    bubble.innerHTML = DOMPurify.sanitize(marked.parse(content));
  } else {
    // User's own input stays plain text — nothing to render here.
    bubble.textContent = content;
  }

  wrapper.append(meta, bubble);
  messagesEl.append(wrapper);
  toggleEmptyState();
  scrollToBottom();
  return wrapper;
}

function appendNotice(text) {
  const notice = document.createElement("div");
  notice.className = "notice";
  notice.textContent = text;
  messagesEl.append(notice);
  toggleEmptyState();
  scrollToBottom();
}

function appendTypingIndicator() {
  const wrapper = document.createElement("article");
  wrapper.className = "message assistant";
  wrapper.id = "typing-indicator";

  const meta = document.createElement("div");
  meta.className = "message-meta";
  meta.textContent = "UTTAM";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  const dots = document.createElement("span");
  dots.className = "typing-dots";
  dots.setAttribute("aria-label", "UTTAM is typing");
  for (let i = 0; i < 3; i += 1) {
    dots.append(document.createElement("span"));
  }
  bubble.append(dots);
  wrapper.append(meta, bubble);
  messagesEl.append(wrapper);
  toggleEmptyState();
  scrollToBottom();
}

function removeTypingIndicator() {
  const el = document.getElementById("typing-indicator");
  if (el) el.remove();
}

function autoResizeInput() {
  inputEl.style.height = "auto";
  inputEl.style.height = `${Math.min(inputEl.scrollHeight, 160)}px`;
}

function renderSavedHistory() {
  for (const item of history) {
    appendMessage(item.role, item.content, item.provider || "");
  }
  toggleEmptyState();
}

async function sendMessage(rawText) {
  const message = rawText.trim();
  if (!message || isSending) return;

  // Send only previous turns so the server doesn't receive the new message twice.
  const priorHistory = history.slice(-MAX_HISTORY_MESSAGES).map(({ role, content }) => ({
    role,
    content,
  }));

  appendMessage("user", message);
  inputEl.value = "";
  autoResizeInput();
  setBusy(true);
  setStatus("Thinking…", "busy");
  appendTypingIndicator();

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history: priorHistory }),
    });

    const data = await response.json().catch(() => ({}));
    removeTypingIndicator();

    if (!response.ok) {
      let detail = "Something went wrong. Please try again.";
      if (typeof data.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg.replace(/^Value error,\s*/i, "");
      }
      appendNotice(detail);
      setStatus("Request failed", "error");
      return;
    }

    const reply = data.reply || "";
    const provider = data.provider || "";
    appendMessage("assistant", reply, provider);

    history.push({ role: "user", content: message });
    history.push({ role: "assistant", content: reply, provider });
    history = history.slice(-MAX_HISTORY_MESSAGES);
    saveHistory();

    setStatus("Ready", "ready");
  } catch {
    removeTypingIndicator();
    appendNotice("Unable to reach the server. Check your connection and try again.");
    setStatus("Offline", "error");
  } finally {
    setBusy(false);
    inputEl.focus();
  }
}

composerEl.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage(inputEl.value);
});

inputEl.addEventListener("input", autoResizeInput);

inputEl.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    sendMessage(inputEl.value);
  }
});

newChatBtn.addEventListener("click", () => {
  if (isSending) return;
  history = [];
  saveHistory();
  messagesEl.querySelectorAll(".message, .notice").forEach((el) => el.remove());
  toggleEmptyState();
  setStatus("Ready", "ready");
  inputEl.focus();
});

document.querySelectorAll(".chip").forEach((button) => {
  button.addEventListener("click", () => {
    const prompt = button.getAttribute("data-prompt") || "";
    sendMessage(prompt);
  });
});

renderSavedHistory();
inputEl.focus();
