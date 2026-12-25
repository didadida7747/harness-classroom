/* ============================================================
   dom.js —— 安全 DOM 构建与高亮工具（零 innerHTML 拼接）
   ============================================================ */

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [key, val] of Object.entries(attrs)) {
      if (val === null || val === undefined || val === false) continue;
      if (key === "className") node.className = val;
      else if (key === "text") node.textContent = String(val);
      else if (key === "style" && typeof val === "object") Object.assign(node.style, val);
      else if (val === true) node.setAttribute(key, "");
      else node.setAttribute(key, String(val));
    }
  }
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    if (typeof child === "string" || typeof child === "number") {
      node.appendChild(document.createTextNode(String(child)));
    } else {
      node.appendChild(child);
    }
  }
  return node;
}

function appendMarkedText(parent, rawText) {
  const text = String(rawText ?? "");
  const parts = text.split(MARK_TOKEN_RE);
  for (const part of parts) {
    if (!part) continue;
    const cls = MARK_CLASSES[part];
    if (cls) {
      parent.appendChild(el("span", { className: cls, text: part }));
    } else {
      parent.appendChild(document.createTextNode(part));
    }
  }
  return parent;
}

function setStatus(mode, text) {
  const chips = [$("#kernel-chip"), $("#kernel-chip2"), $("#kernel-chip-inline")];
  for (const chip of chips) {
    if (!chip) continue;
    chip.className = `chip ${mode}`;
    chip.textContent = text;
  }
}
