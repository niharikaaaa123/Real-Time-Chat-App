const socket = io();
const me = document.body.dataset.me;
const list = document.getElementById("messages");
const title = document.getElementById("title");
const input = document.getElementById("text");
let current = "#general";

// Both people get the same room name because the two names are sorted
const roomFor = (button) =>
  button.dataset.room || "dm:" + [me, button.dataset.user].sort().join(":");

function addMessage(m) {
  const item = document.createElement("li");
  if (m.sender === me) item.className = "mine";
  const meta = document.createElement("small");
  const time = new Date(m.sent_at.replace(" ", "T") + "Z");
  meta.textContent = `${m.sender}, ${time.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
  const body = document.createElement("p");
  body.textContent = m.body; // textContent blocks HTML injection
  item.append(meta, body);
  list.append(item);
  list.scrollTop = list.scrollHeight;
}

async function open(button) {
  const room = roomFor(button);
  current = room;
  document.querySelectorAll(".room").forEach((b) => b.classList.toggle("active", b === button));
  button.classList.remove("unread");
  title.textContent = button.textContent.trim();
  const response = await fetch("/history/" + encodeURIComponent(room));
  const messages = await response.json();
  if (current !== room) return;
  list.replaceChildren();
  messages.forEach(addMessage);
}

document.querySelectorAll(".room").forEach((b) => b.addEventListener("click", () => open(b)));

document.getElementById("composer").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!input.value.trim()) return;
  socket.emit("send", { room: current, body: input.value });
  input.value = "";
});

socket.on("message", (m) => {
  if (m.room === current) return addMessage(m);
  const button = [...document.querySelectorAll(".room")].find((b) => roomFor(b) === m.room);
  if (button) button.classList.add("unread");
});

socket.on("presence", (names) => {
  document.querySelectorAll(".person").forEach((b) =>
    b.classList.toggle("online", names.includes(b.dataset.user)));
});

open(document.querySelector(".room"));
