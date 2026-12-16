const $ = (id) => document.getElementById(id);
const send = (m) => new Promise((r) => chrome.runtime.sendMessage(m, r));

async function render() {
  const s = await send({ type: "status" });
  $("s").className = "msg " + (s.backend ? "ok" : "bad");
  $("s").textContent = s.backend ? "Connected to backend" : "Backend not reachable. Start it first.";
  $("out").hidden = !s.email; $("inn").hidden = !!s.email;
  $("who").textContent = s.email || "";
}
$("inn").onsubmit = async (e) => {
  e.preventDefault();
  const r = await send({ type: "login", email: $("email").value, password: $("pw").value });
  if (!r.ok) { $("s").className = "msg bad"; $("s").textContent = r.error; return; }
  render();
};
$("logout").onclick = async () => { await send({ type: "logout" }); render(); };
$("dash").onclick = () => chrome.tabs.create({ url: "http://localhost:3000" });
render();
