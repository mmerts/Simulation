// Agent Dünyası — god mode önyüzü.
// Sunucudan WebSocket ile durum alır (canvas'a çizer), tanrı komutlarını gönderir.

const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");

let state = null;        // son durum mesajı
let activeTool = "inspect";
let selectedId = null;   // incelenen agent
let ws = null;
let lastInspectReq = 0;

function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => setStatus("bağlandı");
  ws.onclose = () => { setStatus("bağlantı koptu — yeniden bağlanılıyor…"); setTimeout(connect, 1000); };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "state") { state = msg; updateStats(msg); }
    else if (msg.type === "inspect") { renderInspector(msg.data); }
  };
}

function send(obj) { if (ws && ws.readyState === 1) ws.send(JSON.stringify(obj)); }
function setStatus(t) { document.getElementById("s-status").textContent = t; }

function updateStats(s) {
  document.getElementById("s-step").textContent = s.step;
  document.getElementById("s-pop").textContent = s.population;
  document.getElementById("s-births").textContent = s.births_total;
  document.getElementById("s-deaths").textContent = s.deaths_total;
  const btn = document.getElementById("btn-play");
  btn.textContent = s.paused ? "▶ Oynat" : "⏸ Duraklat";
  if (!s.running) setStatus("☠ nüfus tükendi — Reset'e bas");
  else setStatus(s.paused ? "duraklatıldı" : "çalışıyor");
  // incelenen agent'ı canlı tut
  if (selectedId !== null && performance.now() - lastInspectReq > 400) {
    lastInspectReq = performance.now();
    send({ cmd: "inspect", id: selectedId });
  }
}

// ---------- çizim ----------
function render() {
  requestAnimationFrame(render);
  if (!state) return;
  const W = state.width, H = state.height;
  const cw = canvas.width / W, ch = canvas.height / H;
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  // yiyecek (yeşil yoğunluk)
  const food = state.food; // idx = x*H + y, 0..9
  for (let x = 0; x < W; x++) {
    for (let y = 0; y < H; y++) {
      const v = food[x * H + y];
      if (v <= 0) continue;
      ctx.fillStyle = `rgba(46,125,50,${0.12 + 0.09 * v})`;
      ctx.fillRect(x * cw, y * ch, cw, ch);
    }
  }

  // agent'lar
  for (const a of state.agents) {
    const px = (a.x + 0.5) * cw, py = (a.y + 0.5) * ch;
    const r = Math.max(2.5, Math.min(7, 2.5 + a.age * 0.09));
    ctx.beginPath();
    ctx.arc(px, py, r, 0, Math.PI * 2);
    ctx.fillStyle = a.sex === "M" ? "#3b82f6" : "#e8559b";
    ctx.fill();
    ctx.lineWidth = 0.6; ctx.strokeStyle = "#000"; ctx.stroke();
    if (a.id === selectedId) {
      ctx.beginPath(); ctx.arc(px, py, r + 3, 0, Math.PI * 2);
      ctx.strokeStyle = "#f0a500"; ctx.lineWidth = 2; ctx.stroke();
    }
  }
}

// ---------- etkileşim ----------
function cellFromEvent(ev) {
  const rect = canvas.getBoundingClientRect();
  const W = state ? state.width : 40, H = state ? state.height : 40;
  const x = Math.floor((ev.clientX - rect.left) / (canvas.width / W) * (canvas.width / rect.width));
  const y = Math.floor((ev.clientY - rect.top) / (canvas.height / H) * (canvas.height / rect.height));
  return { x: Math.max(0, Math.min(W - 1, x)), y: Math.max(0, Math.min(H - 1, y)) };
}

function nearestAgent(x, y) {
  if (!state) return null;
  let best = null, bd = 4;
  for (const a of state.agents) {
    const d = Math.abs(a.x - x) + Math.abs(a.y - y);
    if (d < bd) { bd = d; best = a; }
  }
  return best;
}

canvas.addEventListener("click", (ev) => {
  if (!state) return;
  const { x, y } = cellFromEvent(ev);
  if (activeTool === "drop_food") send({ cmd: "drop_food", x, y, r: 2 });
  else if (activeTool === "famine") send({ cmd: "famine", x, y, r: 4 });
  else if (activeTool === "spawn") send({ cmd: "spawn", x, y });
  else if (activeTool === "smite") {
    const a = nearestAgent(x, y); if (a) send({ cmd: "smite", id: a.id });
  } else if (activeTool === "inspect") {
    const a = nearestAgent(x, y);
    if (a) { selectedId = a.id; send({ cmd: "inspect", id: a.id }); }
  }
});

// kontroller
document.getElementById("btn-play").addEventListener("click", () => {
  send({ cmd: state && state.paused ? "play" : "pause" });
});
document.getElementById("btn-step").addEventListener("click", () => send({ cmd: "step" }));
document.getElementById("btn-reset").addEventListener("click", () => { selectedId = null; hideInspector(); send({ cmd: "reset" }); });
const speed = document.getElementById("speed");
speed.addEventListener("input", () => {
  document.getElementById("speed-val").textContent = speed.value;
  send({ cmd: "speed", value: Number(speed.value) });
});

document.querySelectorAll(".tool").forEach((b) => {
  b.addEventListener("click", () => {
    document.querySelectorAll(".tool").forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
    activeTool = b.dataset.tool;
  });
});

// ---------- inceleme paneli ----------
function hideInspector() {
  document.getElementById("inspector").classList.add("hidden");
  document.getElementById("insp-hint").classList.remove("hidden");
}
function renderInspector(d) {
  if (!d) { hideInspector(); selectedId = null; return; }
  document.getElementById("insp-hint").classList.add("hidden");
  document.getElementById("inspector").classList.remove("hidden");
  const set = (id, v) => (document.getElementById(id).textContent = v);
  set("i-id", d.id);
  set("i-sex", d.sex === "M" ? "erkek ♂" : "dişi ♀");
  set("i-age", d.age);
  set("i-energy", d.energy);
  set("i-adult", d.adult ? "evet" : "hayır (çocuk)");
  set("i-genome", Object.entries(d.genome).map(([k, v]) => `${k}:${v}`).join("  "));
  set("i-parents", d.parents ? d.parents.join(" & ") : "kurucu");
  set("i-children", d.children.length ? d.children.join(", ") : "yok");
  document.getElementById("i-action").textContent = `${d.last_action} — ${d.last_reason}`;
  const mem = document.getElementById("i-memory");
  mem.innerHTML = "";
  (d.memory || []).slice().reverse().forEach((m) => {
    const li = document.createElement("li"); li.textContent = m; mem.appendChild(li);
  });
}
document.getElementById("i-smite").addEventListener("click", () => {
  if (selectedId !== null) { send({ cmd: "smite", id: selectedId }); selectedId = null; hideInspector(); }
});

connect();
render();
