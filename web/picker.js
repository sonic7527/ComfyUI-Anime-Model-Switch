// 挑畫師視窗：看參考圖與簡介，多選／全選，寫回節點的「畫師名單」。送出時把每位畫師拆成獨立工作，跑完一張就存一張、可中途取消。
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
const TYPE = "AnimaArtistPrompt", FIELD = "畫師名單", BASE = new URL(".", import.meta.url).href;
const rows = t => String(t || "").split("\n").map(s => s.trim()).filter(Boolean);

const send = api.queuePrompt.bind(api);
api.queuePrompt = async (number, data, ...rest) => {
  const id = Object.keys(data?.output || {}).find(k => data.output[k].class_type === TYPE);
  const list = id ? rows(data.output[id].inputs[FIELD]) : [];
  if (list.length < 2) return send(number, data, ...rest);
  let r;
  for (const a of list) {
    const d = structuredClone(data);
    d.output[id].inputs[FIELD] = a;
    const n = d.workflow?.nodes?.find(n => String(n.id) === id), i = n?.widgets_values?.indexOf?.(data.output[id].inputs[FIELD]);
    if (i >= 0) n.widgets_values[i] = a;
    r = await send(number, d, ...rest);
  }
  return r;
};

const CSS = `.apk{position:fixed;inset:0;z-index:9999;background:#000b;display:flex;padding:2vh 2vw;font-family:"Microsoft JhengHei",sans-serif;color:#eee}
.apk>div{flex:1;background:#1b1d24;border-radius:10px;display:flex;flex-direction:column;overflow:hidden}
.apk header,.apk footer{display:flex;gap:10px;align-items:center;padding:12px 16px;background:#252833;flex-wrap:wrap}
.apk button,.apk select,.apk input[type=text]{background:#363b4a;color:#eee;border:1px solid #505870;border-radius:6px;padding:8px 14px;font-size:15px;cursor:pointer}
.apk button.go{background:#2f7d4f;border-color:#46a46c}.apk .sp{flex:1}
.apk main{flex:1;overflow:auto;padding:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:12px;align-content:start;grid-auto-rows:max-content}
.apk .c{background:#282c38;border:3px solid transparent;border-radius:8px;overflow:hidden;cursor:pointer}
.apk .c.on{border-color:#ffd84a;background:#3a3725}.apk .p{display:flex;height:190px;background:#14161c}
.apk .p img{flex:1;min-width:0;object-fit:cover;object-position:top}.apk .p span{margin:auto;color:#889}
.apk .t{padding:8px 10px}.apk .t b{font-size:16px;word-break:break-word}.apk .t p{margin:4px 0 0;font-size:13px;line-height:1.5;color:#b9bfce}
.apk .z{float:right;padding:2px 8px;font-size:13px}.apk .big{position:absolute;inset:0;background:#000d;display:flex;justify-content:center;align-items:center;gap:12px}.apk .big img{max-height:92vh;max-width:31vw}`;
const el = (t, p = {}, ...k) => { const e = Object.assign(document.createElement(t), p); e.append(...k); return e; };

async function open(node) {
  const w = node.widgets.find(w => w.name === FIELD);
  const data = await (await fetch(BASE + "artists.json", { cache: "no-store" })).json();
  if (!document.getElementById("apk-css")) document.head.append(el("style", { id: "apk-css", textContent: CSS }));
  const old = rows(w.value), sel = new Set(old.flatMap(r => r.split("+").map(s => s.trim().replace(/^@/, ""))));
  const cards = new Map(), main = el("main"), count = el("b"), q = el("input", { type: "text", placeholder: "搜尋名字或風格" });
  const known = new Set(data.map(a => a.n));
  const LV = ["畫風明顯", "畫風中等", "畫風不明顯"];
  const group = el("select", {}, ...["全部", ...LV.filter(v => data.some(a => a.v === v)), ...new Set(data.map(a => a.g).filter(g => !LV.includes(g))), "已選的"].map(t => el("option", { textContent: t })));
  const mix = el("input", { type: "checkbox", checked: old.length === 1 && old[0].includes("+") });
  const shown = () => data.filter(a => !cards.get(a.n).hidden);
  const refresh = () => {
    for (const [n, c] of cards) c.classList.toggle("on", sel.has(n));
    const jobs = mix.checked && sel.size ? 1 : sel.size, m = Math.ceil(jobs * 18 / 60);
    count.textContent = `已選 ${sel.size} 位，會出 ${jobs} 張，約 ${m < 90 ? m + " 分鐘" : (m / 60).toFixed(1) + " 小時"}`;
  };
  const filter = () => {
    const s = q.value.trim().toLowerCase(), g = group.value;
    for (const a of data) cards.get(a.n).hidden = !((g === "全部" || a.g === g || a.v === g || (g === "已選的" && sel.has(a.n))) && (!s || (a.n + a.d).toLowerCase().includes(s)));
  };
  const src = (a, i) => `${BASE}ref/${encodeURIComponent(a.s)}_${i}.jpg`;
  for (const a of data) {
    const p = el("div", { className: "p" });
    if (a.r) for (const i of a.r3 ? [3, 1, 2] : [1]) p.append(el("img", { loading: "lazy", src: src(a, i) })); else p.append(el("span", { textContent: "參考圖還沒畫" }));
    const z = el("button", { className: "z", textContent: "放大", onclick: e => { e.stopPropagation(); const b = el("div", { className: "big", onclick: () => b.remove() }, ...(a.r3 ? [3, 1, 2] : [1]).map(i => el("img", { src: src(a, i) }))); box.append(b); } });
    const c = el("div", { className: "c", onclick: () => { sel.has(a.n) ? sel.delete(a.n) : sel.add(a.n); refresh(); } }, p, el("div", { className: "t" }, ...(a.r ? [z] : []), el("b", { textContent: a.n }), el("p", { textContent: a.d })));
    cards.set(a.n, c); main.append(c);
  }
  const btn = (t, f, c = "") => el("button", { textContent: t, onclick: f, className: c });
  const save = () => { const l = [...data.map(a => a.n).filter(n => sel.has(n)), ...[...sel].filter(n => !known.has(n))]; w.value = l.join(mix.checked ? " + " : "\n"); w.callback?.(w.value); node.setDirtyCanvas(true, true); box.remove(); };
  q.oninput = group.onchange = () => { filter(); main.scrollTop = 0; }; mix.onchange = refresh;
  const box = el("div", { className: "apk" }, el("div", {},
    el("header", {}, el("b", { textContent: "挑畫師" }), q, group, btn("全選（目前列出的）", () => { shown().forEach(a => sel.add(a.n)); refresh(); }), btn("全部取消", () => { sel.clear(); refresh(); }), el("span", { className: "sp" }), btn("關閉不存", () => box.remove())),
    main,
    el("footer", {}, count, el("label", {}, mix, " 選的人混成一張（建議 2 位）"), el("span", { className: "sp" }), btn("選好了", save), btn("選好了，全部生成", () => { if (!sel.size) return; save(); app.queuePrompt(0, 1); }, "go"))));
  for (const e of ["keydown", "keyup", "wheel", "pointerdown"]) box.addEventListener(e, x => x.stopPropagation());
  refresh(); document.body.append(box);
}
app.registerExtension({ name: "AnimeArtistPicker", nodeCreated(node) {
  if (node.comfyClass !== TYPE) return;
  const b = node.addWidget("button", "🎨 挑畫師（看圖、多選、全選）", null, () => open(node)); b.serialize = false;
} });
