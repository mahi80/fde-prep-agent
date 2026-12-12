const state = {
  sessionId: null,
  mode: "explain",
  lastExchange: null,
  busy: false,
};

const el = (id) => document.getElementById(id);
const messagesEl = el("messages");

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `${response.status} ${response.statusText}`);
  }
  return data;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function inline(value) {
  return value
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>")
    .replace(/\[(\d+)\]/g, '<span class="cite">[$1]</span>');
}

function renderText(block) {
  const lines = escapeHtml(block).split("\n");
  let html = "";
  let list = null;
  let paragraph = [];

  const flushParagraph = () => {
    if (paragraph.length) {
      html += `<p>${paragraph.map(inline).join("<br>")}</p>`;
      paragraph = [];
    }
  };
  const closeList = () => {
    if (list) {
      html += `</${list}>`;
      list = null;
    }
  };

  for (const line of lines) {
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      flushParagraph();
      closeList();
      const level = Math.min(heading[1].length + 2, 6);
      html += `<h${level}>${inline(heading[2])}</h${level}>`;
      continue;
    }
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    if (bullet) {
      flushParagraph();
      if (list !== "ul") {
        closeList();
        html += "<ul>";
        list = "ul";
      }
      html += `<li>${inline(bullet[1])}</li>`;
      continue;
    }
    const numbered = line.match(/^\s*\d+\.\s+(.*)$/);
    if (numbered) {
      flushParagraph();
      if (list !== "ol") {
        closeList();
        html += "<ol>";
        list = "ol";
      }
      html += `<li>${inline(numbered[1])}</li>`;
      continue;
    }
    if (!line.trim()) {
      flushParagraph();
      closeList();
      continue;
    }
    closeList();
    paragraph.push(line);
  }
  flushParagraph();
  closeList();
  return html;
}

function renderMarkdown(source) {
  const parts = String(source).split("```");
  return parts
    .map((part, index) => {
      if (index % 2 === 1) {
        const body = part.replace(/^[a-zA-Z0-9_-]*\n/, "");
        return `<pre><code>${escapeHtml(body.trim())}</code></pre>`;
      }
      return renderText(part);
    })
    .join("");
}

function scrollDown() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function addMessage(role, content, citations = []) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;
  const who = document.createElement("div");
  who.className = "who";
  who.textContent = role === "user" ? "you" : role === "coach" ? "grader" : "agent";
  const body = document.createElement("div");
  body.className = "body";
  body.innerHTML = renderMarkdown(content);
  wrap.append(who, body);

  if (citations.length) {
    const chips = document.createElement("div");
    chips.className = "citations";
    for (const citation of citations) {
      const chip = document.createElement("span");
      chip.className = "citation";
      chip.innerHTML = `<b>[${citation.index}]</b> ${escapeHtml(citation.title)}`;
      chips.append(chip);
    }
    wrap.append(chips);
  }

  messagesEl.append(wrap);
  scrollDown();
  return wrap;
}

function addTyping() {
  const wrap = document.createElement("div");
  wrap.className = "msg assistant";
  wrap.id = "typing";
  wrap.innerHTML = '<div class="body"><span class="typing"><span></span><span></span><span></span></span></div>';
  messagesEl.append(wrap);
  scrollDown();
}

function removeTyping() {
  el("typing")?.remove();
}

function renderSources(citations) {
  const list = el("sources");
  list.innerHTML = "";
  if (!citations.length) {
    list.innerHTML = '<li class="empty">No matches for the last turn.</li>';
    return;
  }
  for (const source of citations) {
    const item = document.createElement("li");
    const meta = [source.round ? `round ${source.round}` : "", source.topic || ""]
      .filter(Boolean)
      .join(" · ");
    item.innerHTML =
      `<b>[${source.index}] ${escapeHtml(source.title)}</b>` +
      (meta ? `<div class="meta">${escapeHtml(meta)}</div>` : "");
    list.append(item);
  }
}

function renderFacts(facts) {
  const list = el("facts");
  list.innerHTML = "";
  if (!facts.length) {
    list.innerHTML = '<li class="empty">Empty. Grade an answer to fill this.</li>';
    return;
  }
  for (const fact of facts) {
    const item = document.createElement("li");
    item.innerHTML = `${escapeHtml(fact.content)}<button class="remove" title="Delete">×</button>`;
    item.querySelector(".remove").addEventListener("click", async () => {
      if (!confirm("Delete this memory?")) return;
      try {
        await api(`/api/facts/${fact.id}`, { method: "DELETE" });
        loadFacts();
      } catch (error) {
        addMessage("error", error.message);
      }
    });
    list.append(item);
  }
}

function renderSessions(sessions) {
  const list = el("sessions");
  list.innerHTML = "";
  if (!sessions.length) {
    list.innerHTML = '<li class="empty">No sessions yet.</li>';
    return;
  }
  for (const session of sessions) {
    const item = document.createElement("li");
    item.className = session.id === state.sessionId ? "active" : "";
    const when = new Date(session.created_at).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
    item.innerHTML = `${escapeHtml(session.title)}<small>${session.messages} messages · ${when}</small>`;
    item.addEventListener("click", () => loadSession(session.id));
    list.append(item);
  }
}

async function loadFacts() {
  try {
    const data = await api("/api/facts");
    renderFacts(data.facts);
  } catch {
    /* sidebar stays as-is */
  }
}

async function loadSessions() {
  try {
    const data = await api("/api/sessions");
    renderSessions(data.sessions);
  } catch {
    /* sidebar stays as-is */
  }
}

async function loadSession(sessionId) {
  if (state.busy) return;
  try {
    const data = await api(`/api/sessions/${sessionId}/messages`);
    state.sessionId = sessionId;
    state.lastExchange = null;
    updateGradeButton();
    messagesEl.innerHTML = "";
    if (!data.messages.length) {
      welcome();
    }
    for (const message of data.messages) {
      addMessage(message.role, message.content, message.citations || []);
    }
    loadSessions();
  } catch (error) {
    addMessage("error", error.message);
  }
}

function welcome() {
  addMessage(
    "assistant",
    "Local study loop for the Forward Deployed Engineer loop. I retrieve from the corpus with hybrid search (vectors + BM25), answer with citations, and remember your weak spots.\n\n- **Explain** — grounded answers with likely follow-ups\n- **Mock** — one question at a time, graded against the rubric\n- **Design** — applied AI design drills with clarifying questions\n\nTry: *Design an agent that triages support tickets for a large enterprise.*"
  );
}

function setBusy(busy) {
  state.busy = busy;
  el("send").disabled = busy;
  el("input").disabled = busy;
  el("grade-last").disabled = busy || !state.lastExchange;
  el("send").textContent = busy ? "Working…" : "Send";
}

function updateGradeButton() {
  el("grade-last").disabled = state.busy || !state.lastExchange;
}

async function sendMessage(event) {
  event.preventDefault();
  if (state.busy) return;
  const input = el("input");
  const text = input.value.trim();
  if (!text) return;

  const previous = [...messagesEl.querySelectorAll(".msg.assistant .body")].pop();
  const question = previous ? previous.textContent.trim() : "";
  if (question) {
    state.lastExchange = { question, answer: text };
  }

  input.value = "";
  addMessage("user", text);
  setBusy(true);
  addTyping();

  try {
    const data = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        message: text,
        mode: state.mode,
        session_id: state.sessionId,
        round: el("round").value || null,
      }),
    });
    state.sessionId = data.session_id;
    removeTyping();
    addMessage("assistant", data.answer, data.citations);
    renderSources(data.citations);
    loadSessions();
  } catch (error) {
    removeTyping();
    addMessage("error", error.message);
  } finally {
    setBusy(false);
    updateGradeButton();
    input.focus();
  }
}

async function gradeLast(event) {
  event.preventDefault();
  if (!state.lastExchange || state.busy) return;
  setBusy(true);
  addTyping();
  try {
    const data = await api("/api/grade", {
      method: "POST",
      body: JSON.stringify({
        question: state.lastExchange.question,
        answer: state.lastExchange.answer,
        session_id: state.sessionId,
        round: el("round").value || null,
        remember: true,
      }),
    });
    removeTyping();
    renderGrade(data);
    loadFacts();
  } catch (error) {
    removeTyping();
    addMessage("error", error.message);
  } finally {
    setBusy(false);
    updateGradeButton();
  }
}

function renderGrade(data) {
  const grading = data.grading || {};
  const wrap = document.createElement("div");
  wrap.className = "msg coach";
  const score = grading.score;
  const list = (items) =>
    items && items.length
      ? `<ul>${items.map((item) => `<li>${escapeHtml(String(item))}</li>`).join("")}</ul>`
      : '<p class="empty">None recorded.</p>';
  const raw = grading.raw ? `<p>${escapeHtml(grading.raw)}</p>` : "";
  wrap.innerHTML = `
    <div class="who">grader</div>
    <div class="body grade-card">
      <div class="grade-score"><span class="n">${score ?? "?"}</span><span>/ 5</span></div>
      ${raw}
      <h4>Strengths</h4>${list(grading.strengths)}
      <h4>Gaps</h4>${list(grading.gaps)}
      <h4>Next step</h4><p>${escapeHtml(grading.next_step || "—")}</p>
      <p class="hint">${data.facts_added ? `${data.facts_added} weak spot(s) saved to memory.` : "Nothing added to memory."}</p>
    </div>`;
  messagesEl.append(wrap);
  scrollDown();
}

function newSession() {
  if (state.busy) return;
  state.sessionId = null;
  state.lastExchange = null;
  messagesEl.innerHTML = "";
  el("sources").innerHTML = '<li class="empty">Sources appear after the first answer.</li>';
  welcome();
  updateGradeButton();
  loadSessions();
}

function bindModes() {
  for (const button of document.querySelectorAll(".mode")) {
    button.addEventListener("click", () => {
      state.mode = button.dataset.mode;
      for (const other of document.querySelectorAll(".mode")) {
        const active = other === button;
        other.classList.toggle("active", active);
        other.setAttribute("aria-selected", String(active));
      }
    });
  }
}

async function boot() {
  bindModes();
  el("composer").addEventListener("submit", sendMessage);
  el("grade-last").addEventListener("click", gradeLast);
  el("new-session").addEventListener("click", newSession);
  el("refresh-facts").addEventListener("click", loadFacts);
  el("refresh-sessions").addEventListener("click", loadSessions);
  el("input").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      el("composer").requestSubmit();
    }
  });

  welcome();
  updateGradeButton();
  loadFacts();
  loadSessions();

  try {
    const health = await api("/api/health");
    if (!health.llm_configured) {
      const banner = el("banner");
      banner.textContent = "LLM_API_KEY is not set — retrieval works, but chat and grading are disabled until you add a key to .env and restart.";
      banner.classList.remove("hidden");
    }
    if (health.database && health.database.chunks === 0) {
      const banner = el("banner");
      banner.classList.remove("hidden");
      banner.textContent = (banner.textContent ? banner.textContent + " " : "") +
        "The corpus is empty. Run: python -m app.ingest";
    }
  } catch {
    /* health is best-effort */
  }
}

boot();
