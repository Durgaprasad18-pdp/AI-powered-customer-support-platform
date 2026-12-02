"use strict";

const messages = document.querySelector("#messages");
const welcome = document.querySelector("#welcome");
const feedback = document.querySelector("#feedback");
const form = document.querySelector("#chat-form");
const question = document.querySelector("#question");
const send = document.querySelector("#send");
const newChat = document.querySelector("#new-chat");
const presets = [...document.querySelectorAll("[data-prompt]")];
const ticketList = document.querySelector("#ticket-list");
const ticketCount = document.querySelector("#ticket-count");
let sessionId = null;

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function replyText(parent, text) {
  text.split(/(\*\*[^*]+\*\*)/g).forEach((part) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      parent.append(element("strong", "", part.slice(2, -2)));
    } else {
      parent.append(document.createTextNode(part));
    }
  });
}

function addMessage(role, text, details) {
  welcome.hidden = true;
  const message = element("article", `message ${role}`);
  message.append(element("span", "message-name", role === "customer" ? "Customer" : "Store assistant"));
  const bubble = element("div", "bubble");
  if (details?.language === "hi" || /[\u0900-\u097f]/.test(text)) bubble.lang = "hi";
  replyText(bubble, text);
  for (const source of details?.sources ?? []) {
    const citation = element("div", "source");
    citation.append(element("strong", "", `${source.source} / ${source.section}`),
      element("p", "", source.text));
    bubble.append(citation);
  }
  if (details?.ticket) {
    bubble.append(element("div", "source",
      `Ticket #${details.ticket.reference} · ${details.ticket.category}`));
  }
  message.append(bubble);
  if (details?.trace.length) {
    const steps = details.steps_taken;
    message.append(element("span", "trace",
      `${details.trace.join(" → ")} · ${steps} of 3 agent steps`));
  }
  messages.append(message);
  messages.scrollTop = messages.scrollHeight;
  return message;
}

async function request(path, options) {
  const result = await fetch(path, options);
  if (!result.ok) throw new Error(`Request failed (${result.status})`);
  return result.json();
}

async function loadTickets() {
  try {
    const tickets = await request("/tickets");
    ticketCount.textContent = `${tickets.filter((ticket) => ticket.status === "open").length} open`;
    if (!tickets.length) {
      ticketList.replaceChildren(element("p", "empty", "Escalated requests will appear here."));
      return;
    }
    ticketList.replaceChildren(...tickets.map(renderTicket));
  } catch {
    ticketList.replaceChildren(element("p", "empty", "Couldn’t load the review queue."));
  }
}

function renderTicket(ticket) {
  const card = element("article", "ticket-card");
  const heading = element("div", "ticket-heading");
  heading.append(element("h3", "", ticket.category), element("span",
    `ticket-state ${ticket.status}`, ticket.status));
  card.append(heading, element("p", "ticket-ref", `#${ticket.reference}`),
    element("p", "", ticket.summary), element("p", "ticket-reason", ticket.reason));
  if (ticket.status === "open") {
    const button = element("button", "secondary", "Mark resolved");
    button.type = "button";
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await request(`/tickets/${ticket.id}/resolve`, {method: "PATCH"});
        await loadTickets();
      } catch {
        button.disabled = false;
        button.textContent = "Retry resolving";
      }
    });
    card.append(button);
  }
  return card;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = question.value.trim();
  if (!message || send.disabled) return;
  [send, newChat, ...presets].forEach((item) => { item.disabled = true; });
  feedback.textContent = "";
  question.value = "";
  addMessage("customer", message);
  const pending = addMessage("assistant", "Checking…");
  try {
    const result = await request("/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({message, session_id: sessionId}),
    });
    pending.remove();
    sessionId = result.session_id;
    addMessage("assistant", result.reply, result);
    if (result.ticket) await loadTickets();
  } catch {
    pending.remove();
    feedback.textContent = "Couldn’t send the message. Please try again.";
    if (!question.value) question.value = message;
  } finally {
    [send, newChat, ...presets].forEach((item) => { item.disabled = false; });
    question.focus();
  }
});

question.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});
presets.forEach((button) => button.addEventListener("click", () => {
  question.value = button.dataset.prompt;
  form.requestSubmit();
}));
newChat.addEventListener("click", () => {
  messages.replaceChildren(welcome);
  welcome.hidden = false;
  feedback.textContent = "";
  question.value = "";
  sessionId = null;
  question.focus();
});

loadTickets();
request("/health").then((info) => {
  document.querySelector("#mode").textContent = info.mode === "gemini" ? "Gemini mode" : "Key-free demo";
}).catch(() => {
  document.querySelector("#mode").textContent = "Disconnected";
});
