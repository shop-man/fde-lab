"""
view.py —— 把 records.jsonl 变成能看、能标注的网页表格

产出：
    data/records.html   网页表格：可搜索、可筛选、**可直接点按钮标注**
    data/records.csv    Excel 版（带 BOM，双击不乱码）

标注怎么保存：
    点按钮 → 存在浏览器本地（localStorage），关掉再开还在
    点「导出标注」→ 下载 labels.json
    把这个文件放到 data/ 目录，我就能把它合并进 records

用法：
    cd D:\\FDE学习\\项目台账
    python view.py
"""

import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data", "records.jsonl")
OUT_HTML = os.path.join(HERE, "data", "records.html")
OUT_CSV = os.path.join(HERE, "data", "records.csv")

KIND_CN = {"text": "文本", "file": "文件", "emoji": "表情", "system": "系统"}


def load():
    rows = []
    with open(SRC, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_csv(rows):
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["群", "时间", "发送人", "组织", "类型", "内容", "标签", "来源", "责任方"])
        for r in rows:
            w.writerow([
                r.get("chat_id", ""), r.get("ts", ""), r.get("name", ""),
                r.get("org", ""), KIND_CN.get(r.get("kind"), r.get("kind", "")),
                r.get("text", ""), " / ".join(r.get("flags", [])), r.get("source", ""),
                (r["owner_name"] + "（" + r.get("owner_status", "") + "）"
                 if r.get("owner_name") else ""),
            ])


def write_html(rows):
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    chats = sorted({r.get("chat_id", "") for r in rows})
    srcs = sorted({r.get("source", "") for r in rows})
    orig = sum(1 for r in rows if r.get("source") == "原图")

    tmpl = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>项目台账 · 消息记录</title>
<style>
  :root { --line:#e5e7eb; --muted:#6b7280; --bg:#f9fafb; }
  * { box-sizing: border-box; }
  body { margin:0; padding:22px; font:14px/1.6 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;
         color:#111827; background:var(--bg); }
  h1 { font-size:20px; margin:0 0 4px; }
  .sub { color:var(--muted); font-size:13px; margin-bottom:14px; }
  .stats { display:flex; gap:10px; flex-wrap:wrap; margin-bottom:14px; }
  .card { background:#fff; border:1px solid var(--line); border-radius:10px; padding:8px 14px; min-width:92px; }
  .card b { display:block; font-size:20px; line-height:1.2; }
  .card span { color:var(--muted); font-size:12px; }
  .card.on { border-color:#6366f1; }
  .bar { display:flex; gap:8px; margin-bottom:12px; flex-wrap:wrap; align-items:center; }
  input[type=text], select { padding:7px 10px; border:1px solid var(--line); border-radius:8px;
                  background:#fff; font:inherit; }
  input[type=text] { flex:1; min-width:200px; }
  button.act { padding:7px 12px; border:1px solid var(--line); background:#fff; border-radius:8px;
               font:inherit; cursor:pointer; }
  button.act:hover { background:#f3f4f6; }
  label.chk { display:flex; align-items:center; gap:5px; color:#374151; font-size:13px; }
  table { width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line);
          border-radius:10px; overflow:hidden; }
  th, td { padding:8px 10px; text-align:left; border-bottom:1px solid var(--line); vertical-align:top; }
  th { background:#f3f4f6; font-size:12px; color:#374151; position:sticky; top:0; z-index:1; }
  tr:last-child td { border-bottom:none; }
  tr.warn td { background:#fffbeb; }
  tr.bad td { background:#fef2f2; }
  .badge { display:inline-block; padding:1px 8px; border-radius:999px; font-size:12px;
           background:#eef2ff; color:#3730a3; margin:0 4px 4px 0; white-space:nowrap; }
  .badge.f { background:#fef3c7; color:#92400e; }
  .muted { color:var(--muted); }
  td.t { color:#374151; min-width:240px; }
  .lab { display:flex; gap:4px; flex-wrap:wrap; width:190px; }
  .lb { padding:2px 7px; font-size:12px; border:1px solid var(--line); background:#fff;
        border-radius:6px; cursor:pointer; color:#6b7280; }
  .lb:hover { border-color:#9ca3af; }
  .lb[data-k="系统"]   { }
  .lb.active { color:#fff; border-color:transparent; font-weight:600; }
  .lb.active[data-k="系统"]   { background:#6b7280; }
  .lb.active[data-k="回执"]   { background:#3b82f6; }
  .lb.active[data-k="我方办"] { background:#f59e0b; }
  .lb.active[data-k="对方办"] { background:#8b5cf6; }
  .lb.active[data-k="事实"]   { background:#10b981; }
  .lb.active[data-k="待确认"] { background:#ef4444; }
  .own { display:inline-block; padding:1px 7px; border-radius:6px; font-size:12px; }
  .own.ok { background:#dcfce7; color:#166534; }
  .own.guess { background:#fef3c7; color:#92400e; }
  .empty { padding:36px; text-align:center; color:var(--muted); }
  .hint { color:var(--muted); font-size:12px; margin-top:10px; }
</style>
</head>
<body>
  <h1>项目台账 · 消息记录</h1>
  <div class="sub">共 __N__ 条 · 来自 data/records.jsonl · 生成于 __AT__</div>

  <div class="stats">
    <div class="card"><b>__N__</b><span>总条数</span></div>
    <div class="card"><b>__ORIG__</b><span>原文可读</span></div>
    <div class="card"><b>__TRANS__</b><span>转录/推断</span></div>
    <div class="card" id="c我方办"><b>0</b><span>我方办</span></div>
    <div class="card" id="c对方办"><b>0</b><span>对方办</span></div>
    <div class="card" id="c事实"><b>0</b><span>事实</span></div>
    <div class="card" id="c待确认"><b>0</b><span>待确认</span></div>
    <div class="card" id="c未标注"><b>0</b><span>未标注</span></div>
  </div>

  <div class="bar">
    <input type="text" id="q" placeholder="搜索内容、人名、组织…">
    <select id="fc"><option value="">全部会话</option>__CHATOPTS__</select>
    <select id="fs"><option value="">全部来源</option>__SRCOPTS__</select>
    <label class="chk"><input type="checkbox" id="fu"> 只看未标注</label>
    <button class="act" id="exp">导出标注</button>
    <button class="act" id="clr">清空标注</button>
  </div>

  <table>
    <thead><tr>
      <th style="width:40px">#</th><th style="width:126px">时间</th><th style="width:64px">发送人</th>
      <th style="width:112px">组织</th><th style="width:52px">类型</th><th>内容</th>
      <th style="width:150px">自动标签</th><th style="width:100px">来源</th><th style="width:118px">责任方</th><th style="width:190px">我的标注</th>
    </tr></thead>
    <tbody id="tb"></tbody>
  </table>
  <div id="empty" class="empty" style="display:none">没有匹配的记录</div>
  <div class="hint">点右侧按钮标注，可多选；标注存在浏览器本地。标完点「导出标注」，把 labels.json 放到 data/ 目录。</div>

<script>
const DATA = __DATA__;
const LABELS = ["系统","回执","我方办","对方办","事实","待确认"];
const KIND = {"text":"文本","file":"文件","emoji":"表情","system":"系统"};
const STORE = 'ledger_labels_v1';

let state = {};
try { state = JSON.parse(localStorage.getItem(STORE) || '{}'); } catch(e) { state = {}; }

const tb = document.getElementById('tb');
const q = document.getElementById('q');
const fc = document.getElementById('fc');
const fs = document.getElementById('fs');
const fu = document.getElementById('fu');
const empty = document.getElementById('empty');

const keyOf = r => r.chat_id + '|' + r.seq + '|' + r.ts;

function save(){ localStorage.setItem(STORE, JSON.stringify(state)); }
function esc(s){ return String(s==null?'':s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }

function counts(){
  const c = {'我方办':0, '对方办':0, '事实':0, '待确认':0, '未标注':0};
  DATA.forEach(r => {
    const ls = state[keyOf(r)] || [];
    if (!ls.length) c.未标注++;
    ls.forEach(l => { if (c[l] !== undefined) c[l]++; });
  });
  return c;
}

function drawStats(){
  const c = counts();
  ['我方办','对方办','事实','待确认','未标注'].forEach(k => {
    const el = document.getElementById('c'+k);
    if (el) el.querySelector('b').textContent = c[k];
  });
}

function ownerCell(r){
  if(!r.owner_name) return '<span class="muted">—</span>';
  const cls = r.owner_status === '明确' ? 'own ok' : 'own guess';
  return '<span class="'+cls+'">'+esc(r.owner_name)+'（'+esc(r.owner_status||'')+'）</span>';
}

function render(){
  const kw = q.value.trim().toLowerCase();
  const ch = fc.value, sc = fs.value, only = fu.checked;

  const rows = DATA.filter(r => {
    if (ch && r.chat_id !== ch) return false;
    if (sc && r.source !== sc) return false;
    const ls = state[keyOf(r)] || [];
    if (only && ls.length) return false;
    if (!kw) return true;
    return (r.text+' '+r.name+' '+r.org+' '+(r.flags||[]).join(' ')).toLowerCase().includes(kw);
  });

  empty.style.display = rows.length ? 'none' : 'block';
  tb.innerHTML = rows.map(r => {
    const bad = (r.source||'').includes('截断');
    const warn = !bad && (r.source||'') !== '原图';
    const cls = bad ? 'bad' : (warn ? 'warn' : '');
    const flags = (r.flags||[]).map(f => '<span class="badge f">'+esc(f)+'</span>').join('');
    const k = keyOf(r);
    const active = state[k] || [];
    const btns = LABELS.map(l =>
      '<button class="lb'+(active.includes(l)?' active':'')+'" data-k="'+l+'" data-key="'+esc(k)+'">'+l+'</button>'
    ).join('');
    return '<tr class="'+cls+'">'
      + '<td class="muted">'+r.seq+'</td>'
      + '<td>'+esc(r.ts)+'</td>'
      + '<td>'+esc(r.name)+'</td>'
      + '<td>'+esc(r.org)+'</td>'
      + '<td>'+esc(KIND[r.kind]||r.kind)+'</td>'
      + '<td class="t">'+esc(r.text)+'</td>'
      + '<td>'+(flags||'<span class="muted">—</span>')+'</td>'
      + '<td class="muted">'+esc(r.source)+'</td>'
      + '<td>'+ownerCell(r)+'</td>'
      + '<td><div class="lab">'+btns+'</div></td>'
      + '</tr>';
  }).join('');
  drawStats();
}

tb.addEventListener('click', e => {
  const b = e.target.closest('.lb');
  if (!b) return;
  const k = b.dataset.key, l = b.dataset.k;
  const cur = state[k] || [];
  const i = cur.indexOf(l);
  if (i >= 0) cur.splice(i,1); else cur.push(l);
  if (cur.length) state[k] = cur; else delete state[k];
  save();
  b.classList.toggle('active');
  drawStats();
});

q.addEventListener('input', render);
fc.addEventListener('change', render);
fs.addEventListener('change', render);
fu.addEventListener('change', render);

document.getElementById('exp').addEventListener('click', () => {
  const out = DATA.map(r => ({
    chat_id: r.chat_id, seq: r.seq, ts: r.ts, text: r.text, labels: state[keyOf(r)] || []
  })).filter(x => x.labels.length);
  const blob = new Blob([JSON.stringify(out, null, 2)], {type:'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'labels.json';
  a.click();
});

document.getElementById('clr').addEventListener('click', () => {
  if (!confirm('确定清空所有标注？')) return;
  state = {}; save(); render();
});

render();
</script>
</body>
</html>"""

    tmpl = (tmpl
            .replace("__DATA__", data)
            .replace("__N__", str(len(rows)))
            .replace("__ORIG__", str(orig))
            .replace("__TRANS__", str(len(rows) - orig))
            .replace("__AT__", rows[0].get("run_at", "") if rows else "")
            .replace("__CHATOPTS__", "".join(f'<option value="{c}">{c}</option>' for c in chats))
            .replace("__SRCOPTS__", "".join(f'<option value="{s}">{s}</option>' for s in srcs)))

    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(tmpl)


def main():
    rows = load()
    write_csv(rows)
    write_html(rows)
    print(f"共 {len(rows)} 条")
    print(f"  网页：{OUT_HTML}")
    print(f"  Excel：{OUT_CSV}")


if __name__ == "__main__":
    main()

