// QRMatch phone app: send the picture, wait for the scan, show the result. No build step, no libraries.
const $ = (id) => document.getElementById(id);
const show = (id) => { document.body.dataset.view = id; ["home", "wait", "result"].forEach((v) => ($(v).hidden = v !== id)); };
// what the agent does after each step, shown as the step in progress
const NEXT = { "": "Finding and reading the QR code", "Work out what scanning would do": "Reading who the poster claims to be from",
  "Read who the surroundings claim to be from": "Opening the link in the safe box", "Open the link in the safe box": "Checking the website against the claim" };
const ICON = { Stop: "stop", Safe: "safe", Caution: "alert" };
const MARK = { Stop: ["no", "\u2260", "does not match"], Safe: ["yes", "=", "matches"], Caution: ["maybe", "?", "not sure it matches"] };

function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), use = document.createElementNS(svg.namespaceURI, "use");
  svg.setAttribute("class", "icon"); svg.setAttribute("aria-hidden", "true"); use.setAttribute("href", "#i-" + name); svg.append(use);
  return svg;
}
function detail(s) {  // a short human line for a step's raw result
  const r = s.result;
  if (typeof r === "string") return r;
  if (s.tool === "decode" && Array.isArray(r)) return r.join(", ");
  if (s.tool === "read_claim" && r) return r.org ? `Claims to be from ${r.org}` : "No name found";
  if (s.tool === "safe_visit" && r) return r.error ? "The website didn't load" : r.title || r.final_url || "";
  return "";
}
function stepRow(s) {
  const li = el("li"), what = el("span", "what", s.plan);
  const d = detail(s); if (d) what.append(el("span", "detail", d.slice(0, 140)));
  li.append(icon("check"), what, el("span", "at", `${s.at} s`));
  return li;
}

async function send(file) {
  if (!file) return;
  const body = new FormData();
  body.append("file", file, file.name || "photo.jpg");
  $("error").hidden = true;
  show("wait");
  window.scrollTo({ top: 0, behavior: "instant" });
  try {
    const r = await fetch("/api/scan", { method: "POST", body });
    const j = await r.json();
    if (!r.ok) throw new Error(j.detail || "QRMatch couldn't take that file");
    history.replaceState(null, "", `/?id=${j.id}`);
    wait(j.id);
  } catch (e) { fail(e.message); }
}

async function wait(id) {
  const t0 = Date.now();
  show("wait");
  for (;;) {
    const secs = Math.round((Date.now() - t0) / 1000);
    $("wait-secs").textContent = secs;
    let j;
    try { j = await (await fetch(`/api/scan/${encodeURIComponent(id)}`)).json(); } catch { j = { status: "running" }; }
    const done = j.steps || [], last = done.length ? done[done.length - 1].plan : "";
    const now = el("li", "now"); now.append(icon("dot"), el("span", "what", NEXT[last] || "Checking what was found"));
    $("progress").replaceChildren(...done.map(stepRow), now);
    if (j.verdict) return render(j);
    if (j.detail) return fail(j.detail);
    if (secs > 180) return fail("This is taking too long. Is the QRMatch laptop still on?");
    await new Promise((ok) => setTimeout(ok, 1200));
  }
}

function fail(msg) {
  show("home");
  $("error").textContent = msg;
  $("error").hidden = false;
  $("error").scrollIntoView({ block: "center" });
}

function render(r) {
  show("result");
  const v = r.verdict || "Can't tell";
  $("card").className = "verdict-card " + (MARK[v] ? v : "unknown");
  const [mc, mt, ml] = MARK[v] || ["", "", ""];
  $("mark").className = "mark " + mc; $("mark").textContent = mt; $("mark").setAttribute("aria-label", ml);
  $("v-icon").setAttribute("href", "#i-" + (ICON[v] || "unknown"));
  $("v-word").textContent = v;
  $("v-reason").textContent = r.reason || "";
  $("pay-note").hidden = !r.check_before_paying;
  $("pay-note").textContent = r.check_before_paying || "";
  const c = r.claim || {};
  $("says-org").textContent = c.org || "No name found";
  $("says-text").textContent = (c.says || "").slice(0, 110);
  $("does").textContent = r.action || "No QR code could be read";
  const pics = r.pictures || [];
  $("shot-box").hidden = !pics.length;
  if (pics.length) $("shot").src = `/api/scan/${encodeURIComponent(r.id)}/${pics.includes("after_click.png") ? "after_click.png" : "screenshot.png"}`;
  const f = r.findings || [];
  const signs = f.filter((x) => x.level !== "ok"), oks = f.filter((x) => x.level === "ok");
  const row = (x, ic) => { const e = el("li", x.level); e.append(icon(ic), el("span", "", x.why)); return e; };
  $("signs").replaceChildren(...signs.map((x) => row(x, "alert")));
  $("oks").replaceChildren(...oks.map((x) => row(x, "check")));
  $("signs-box").hidden = !signs.length;
  $("ok-box").hidden = !oks.length;
  document.querySelector("details").open = matchMedia("(min-width: 861px)").matches;  // room beside the verdict on a wide screen
  $("steps").replaceChildren(...(r.steps || []).map(stepRow));
  window.scrollTo({ top: 0, behavior: "instant" });
}

for (const input of [$("camera"), $("pick")])  // cleared so choosing the same file again still starts a scan
  input.addEventListener("change", () => { const f = input.files[0]; input.value = ""; send(f); });
$("cta").addEventListener("click", () => $("pick").click());
const menu = (open) => { $("nav").classList.toggle("open", open); $("menu").setAttribute("aria-expanded", open); };
$("menu").addEventListener("click", () => menu(!$("nav").classList.contains("open")));
$("nav").addEventListener("click", () => menu(false));
document.addEventListener("keydown", (e) => { if (e.key === "Escape") menu(false); });
const q = new URLSearchParams(location.search);
if (q.get("key")) {  // the laptop's printed link carries a key; keep it so later scans and shares are accepted
  document.cookie = `saydo_key=${encodeURIComponent(q.get("key"))}; path=/; max-age=31536000; SameSite=Lax`;
  history.replaceState(null, "", q.get("id") ? `/?id=${encodeURIComponent(q.get("id"))}` : "/");
}
const id = q.get("id");
if (id) wait(id);
if ("serviceWorker" in navigator && isSecureContext) navigator.serviceWorker.register("/sw.js");
