const CLOSE_AT = Date.parse("2026-09-14T20:00:00+05:30");
const CAP = 200;
const SEED_TAKEN = 73;
const STORAGE_KEY = "grphx-drop07";

const TEE = {
  ink: { S: "43536184999995", M: "43536185032763", L: "43536185065531", XL: "43536185098299" },
  bone: { S: "43456480706619", M: "43456480739387", L: "43456480772155", XL: "43456480804923" }
};

const LOWER = {
  S: "43507617431611",
  M: "43507617464379",
  L: "43507617497147",
  XL: "43507617529915"
};

const SIZE_STOCK = { S: 28, M: 45, L: 32, XL: 22 };

const ASSETS = Object.assign(
  {
    ink: {
      hero: "assets/hero-ink.jpg",
      campaign: "assets/campaign-ink.jpg",
      folded: "assets/folded-ink.jpg"
    },
    bone: {
      hero: "assets/hero-bone.jpg",
      campaign: "assets/campaign-bone.jpg",
      folded: "assets/folded-bone.jpg"
    }
  },
  window.GRPHX_DROP_ASSETS || {}
);

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw);
  } catch (_) {}
  return { taken: SEED_TAKEN, stock: { ...SIZE_STOCK }, reservations: [] };
}

function saveState(state) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

let state = loadState();
if (typeof state.taken !== "number") state.taken = SEED_TAKEN;
if (!state.stock) state.stock = { ...SIZE_STOCK };
if (!Array.isArray(state.reservations)) state.reservations = [];

const ui = {
  color: "ink",
  size: "",
  lower: false
};

function padId(n) {
  return String(n).padStart(3, "0");
}

function remaining() {
  return Math.max(0, CAP - state.taken);
}

function renderRemain() {
  const left = remaining();
  const usedPct = Math.min(100, (state.taken / CAP) * 100);
  $$("[data-remain]").forEach((el) => {
    el.textContent = `${left} / ${CAP} left`;
  });
  $$("[data-bar]").forEach((el) => {
    el.style.width = `${usedPct}%`;
  });
  $$("[data-taken]").forEach((el) => {
    el.textContent = String(state.taken).padStart(3, "0");
  });
}

function tick() {
  const now = Date.now();
  let diff = Math.max(0, CLOSE_AT - now);
  const closed = diff === 0;
  const d = Math.floor(diff / 86400000);
  diff -= d * 86400000;
  const h = Math.floor(diff / 3600000);
  diff -= h * 3600000;
  const m = Math.floor(diff / 60000);
  const s = Math.floor((diff - m * 60000) / 1000);
  const set = (key, val) => {
    $$("[data-count='" + key + "']").forEach((el) => {
      el.textContent = String(val).padStart(2, "0");
    });
  };
  set("d", d);
  set("h", h);
  set("m", m);
  set("s", s);
  if (closed) {
    $$("[data-lock]").forEach((el) => {
      el.disabled = true;
      if (el.tagName === "BUTTON" && el.dataset.lock === "cta") el.textContent = "Drop closed";
    });
  }
}

function applyColor(color) {
  ui.color = color;
  $$("[data-color]").forEach((btn) => {
    btn.classList.toggle("is-on", btn.dataset.color === color);
  });
  const pack = ASSETS[color];
  $$("[data-hero]").forEach((img) => {
    img.src = pack.hero;
  });
  $$("[data-campaign]").forEach((img) => {
    img.src = pack.campaign;
  });
  $$("[data-folded]").forEach((img) => {
    img.src = pack.folded;
  });
}

function applySize(size) {
  if (size === "XXL") return;
  if ((state.stock[size] || 0) <= 0) return;
  ui.size = size;
  $$("[data-size]").forEach((btn) => {
    btn.classList.toggle("is-on", btn.dataset.size === size);
  });
}

function renderSizes() {
  $$("[data-size]").forEach((btn) => {
    const size = btn.dataset.size;
    const off = size === "XXL" || (state.stock[size] || 0) <= 0;
    btn.classList.toggle("is-off", off);
    btn.disabled = off;
    if (size === "XXL") btn.title = "XXL not on Shopify yet";
  });
}

function readForm() {
  return {
    name: $("#name").value.trim(),
    email: $("#email").value.trim(),
    phone: $("#phone").value.replace(/\D/g, ""),
    address: $("#address") ? $("#address").value.trim() : "",
    city: $("#city") ? $("#city").value.trim() : "",
    pincode: $("#pincode") ? $("#pincode").value.replace(/\D/g, "") : "",
    state: $("#state") ? $("#state").value.trim() : ""
  };
}

function validate() {
  const f = readForm();
  if (!f.name) return "Enter your name.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email)) return "Enter a valid email.";
  if (!/^[6-9]\d{9}$/.test(f.phone)) return "Enter a 10-digit Indian mobile.";
  if (!f.address) return "Enter your address.";
  if (!f.city) return "Enter your city.";
  if (!/^\d{6}$/.test(f.pincode)) return "Enter a 6-digit PIN code.";
  if (!f.state) return "Enter your state.";
  if (!ui.color) return "Choose Ink or Bone.";
  if (!ui.size) return "Choose a size.";
  if (remaining() <= 0) return "The run of 200 is full.";
  if ((state.stock[ui.size] || 0) <= 0) return "That size is gone.";
  if (Date.now() >= CLOSE_AT) return "The drop is closed.";
  return "";
}

function nextId() {
  return "G07-" + padId(state.taken + 1);
}

function noteText(record) {
  return `GRPHX Drop 07 ${record.id} | ${record.name} | ${record.email} | ${record.phone} | ${record.address}, ${record.city} ${record.pincode}, ${record.state}`;
}

function checkoutUrl(record) {
  const teeId = TEE[ui.color][ui.size];
  const parts = [`${teeId}:1`];
  if (ui.lower) parts.push(`${LOWER[ui.size]}:1`);
  return `https://www.grphx.in/cart/${parts.join(",")}?note=${encodeURIComponent(noteText(record))}`;
}

function onShopify() {
  const host = location.hostname;
  return host.endsWith("grphx.in") || host.includes("myshopify.com");
}

function sendToSheet(record) {
  const url = (window.GRPHX_SHEET_WEBHOOK || "").trim();
  if (!url) return Promise.resolve();
  return fetch(url, {
    method: "POST",
    mode: "no-cors",
    headers: { "Content-Type": "text/plain" },
    body: JSON.stringify(record)
  }).catch(() => {});
}

async function pushShopifyCart(record) {
  const items = [
    {
      id: Number(TEE[record.color][record.size]),
      quantity: 1,
      properties: { _Drop: "07", _Reservation: record.id }
    }
  ];
  if (record.lower) {
    items.push({
      id: Number(LOWER[record.size]),
      quantity: 1,
      properties: { _Drop: "07", _Reservation: record.id }
    });
  }
  await fetch("/cart/clear.js", { method: "POST" });
  await fetch("/cart/add.js", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ items })
  });
  await fetch("/cart/update.js", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({
      note: noteText(record),
      attributes: {
        Drop: "07",
        "Reservation ID": record.id,
        Name: record.name,
        Email: record.email,
        Phone: record.phone,
        Address: record.address,
        City: record.city,
        Pincode: record.pincode,
        State: record.state,
        Color: record.color === "bone" ? "Bone" : "Ink",
        Size: record.size
      }
    })
  });
  return `/checkout?checkout[email]=${encodeURIComponent(record.email)}`;
}

function showTicket(res) {
  $("#ticket-id").textContent = res.id;
  $("#ticket-color").textContent = res.color === "bone" ? "Bone" : "Ink";
  $("#ticket-size").textContent = res.size;
  $("#ticket-tee").textContent = "₹799";
  $("#ticket-lower").textContent = res.lower ? "₹1,099" : "—";
  $("#ticket-total").textContent = res.lower ? "₹1,898" : "₹799";
  $("#ticket-pay").href = res.url;
  $("#ticket").classList.add("is-on");
}

async function reserve(event) {
  event.preventDefault();
  const err = validate();
  const box = $("#form-error");
  box.textContent = err;
  if (err) return;

  const f = readForm();
  const id = nextId();
  const record = {
    id,
    name: f.name,
    email: f.email,
    phone: f.phone,
    address: f.address,
    city: f.city,
    pincode: f.pincode,
    state: f.state,
    color: ui.color,
    size: ui.size,
    lower: ui.lower,
    amount: ui.lower ? 1898 : 799,
    at: new Date().toISOString()
  };
  record.url = checkoutUrl(record);

  state.taken += 1;
  state.stock[ui.size] -= 1;
  state.reservations.push(record);
  saveState(state);
  renderRemain();
  renderSizes();

  sendToSheet(record);

  let payUrl = record.url;
  if (onShopify()) {
    try {
      payUrl = await pushShopifyCart(record);
    } catch (_) {
      payUrl = record.url;
    }
  }

  record.url = payUrl;
  const opened = window.open(payUrl, "_blank");
  showTicket(record);
  if (!opened) {
    window.location.href = payUrl;
  }
}

function bind() {
  $$("[data-color]").forEach((btn) => {
    btn.addEventListener("click", () => applyColor(btn.dataset.color));
  });
  $$("[data-size]").forEach((btn) => {
    btn.addEventListener("click", () => applySize(btn.dataset.size));
  });
  $("#lower").addEventListener("change", (e) => {
    ui.lower = e.target.checked;
  });
  $("#chart-toggle").addEventListener("click", () => {
    $("#chart").classList.toggle("is-open");
  });
  $("#reserve-form").addEventListener("submit", reserve);
  $$("[data-scroll]").forEach((el) => {
    el.addEventListener("click", (e) => {
      const id = el.getAttribute("href");
      if (id && id.startsWith("#")) {
        e.preventDefault();
        document.querySelector(id)?.scrollIntoView({ behavior: "smooth" });
      }
    });
  });
  $$("[data-faq]").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.parentElement.classList.toggle("is-open");
    });
  });
  $("#ticket-close").addEventListener("click", () => {
    $("#ticket").classList.remove("is-on");
  });
}

applyColor("ink");
renderRemain();
renderSizes();
bind();
tick();
setInterval(tick, 1000);
