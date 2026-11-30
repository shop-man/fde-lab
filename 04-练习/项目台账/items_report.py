"""
items_report.py —— 事项台账：算状态、挂在消息上、出网页

输入：
    data/items.json        事项定义（阶段、下一步、截止、完成条件、关联消息、人工补录）
    data/people.json       人员与组织
    data/records.jsonl     消息记录

输出：
    data/items.html        网页
    data/items_status.json 机器可读

状态规则：
    manual.status 有值   → 用人工补录的状态（面访/电话等无记录事实）
    next_due 为空        → 悬空
    next_due 已过        → 逾期
    next_due 等于今天    → 今天到期
    在未来              → 跟进中

用法：
    cd D:\\FDE学习\\项目台账
    python items_report.py
"""

import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_ENC = sys.stdout.encoding or "utf-8"


def show(*args, **kwargs):
    end = kwargs.get("end", "\n")
    text = " ".join(str(a) for a in args)
    sys.stdout.write(text.encode(_ENC, "replace").decode(_ENC) + end)


def load_json(name):
    with open(os.path.join(HERE, "data", name), encoding="utf-8-sig") as f:
        return json.load(f)


def load_records():
    rows = []
    path = os.path.join(HERE, "data", "records.jsonl")
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def status_of(item, today):
    man = item.get("manual") or {}
    if man.get("status"):
        return man["status"], None
    due = item.get("next_due")
    if not due:
        return "悬空", None
    d = datetime.date.fromisoformat(due)
    if d < today:
        return "逾期", (today - d).days
    if d == today:
        return "今天到期", 0
    return "跟进中", (d - today).days


def main():
    items = load_json("items.json")["items"]
    people = load_json("people.json")
    records = load_records()

    PERSON = {p["person_id"]: p for p in people["people"]}
    ORG = {o["org_id"]: o["name"] for o in people["orgs"]}

    today = datetime.date.today()
    rows = []
    for it in items:
        st, gap = status_of(it, today)
        p = PERSON.get(it.get("owner"), {})
        seqs = set(it.get("seqs", []))
        msgs = [r for r in records
                if r.get("chat_id") == it.get("chat_id") and r.get("seq") in seqs]
        msgs.sort(key=lambda r: r.get("seq", 0))
        man = it.get("manual") or {}
        rows.append({
            "item_id": it["item_id"],
            "project": it["project"],
            "stage": it["stage"],
            "name": it["name"],
            "owner": p.get("name", "未登记"),
            "owner_org": ORG.get(p.get("org_id"), ""),
            "next_action": it.get("next_action") or "",
            "next_due": it.get("next_due") or "",
            "due_note": it.get("due_note") or "",
            "status": st,
            "gap": gap,
            "done_when": it.get("done_when") or "",
            "evidence": it.get("evidence") or "",
            "note": it.get("note") or "",
            "manual_note": man.get("note") or "",
            "manual_source": man.get("source") or "",
            "msgs": [{"seq": m.get("seq"), "ts": m.get("ts"), "name": m.get("name"),
                      "org": m.get("org"), "text": m.get("text"),
                      "source": m.get("source")} for m in msgs],
        })

    order = {"逾期": 0, "今天到期": 1, "悬空": 2, "跟进中": 3, "已完成": 4}
    rows.sort(key=lambda r: (order.get(r["status"], 9), -(r["gap"] or 0)))

    kinds = ["逾期", "今天到期", "悬空", "跟进中", "已完成"]
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in kinds}

    show("=" * 72)
    show(f"事项台账  ·  {today}  ·  共 {len(rows)} 项")
    show("=" * 72)
    for r in rows:
        if r["status"] == "逾期":
            gap = f"逾期 {r['gap']} 天"
        elif r["status"] == "跟进中":
            gap = f"还有 {r['gap']} 天"
        elif r["status"] == "今天到期":
            gap = "今天到期"
        elif r["status"] == "已完成":
            gap = "人工补录"
        else:
            gap = "无时间约定"
        show(f"[{r['status']}] {gap:<10} {r['name']}  ← {r['owner']}  （{len(r['msgs'])} 条消息）")
    show()
    for k in kinds:
        show(f"    {k}：{counts[k]}")

    with open(os.path.join(HERE, "data", "items_status.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": str(today), "items": rows}, f, ensure_ascii=False, indent=2)

    # ---------------------------------------------------------------- 网页
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>事项台账</title>
<style>
 body{margin:0;padding:22px;background:#f9fafb;color:#111827;
      font:14px/1.6 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;}
 h1{font-size:20px;margin:0 0 4px}
 .sub{color:#6b7280;font-size:13px;margin-bottom:16px}
 .stats{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px}
 .card{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:10px 16px;min-width:104px;cursor:pointer}
 .card:hover{border-color:#9ca3af}
 .card.on{border-color:#4f46e5;box-shadow:0 0 0 2px #e0e7ff}
 .card b{display:block;font-size:24px;line-height:1.2}
 .card span{color:#6b7280;font-size:12px}
 table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e5e7eb;border-radius:10px;overflow:hidden}
 th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #e5e7eb;vertical-align:top}
 th{background:#f3f4f6;font-size:12px;color:#374151}
 tr.main:last-child td{border-bottom:none}
 tr.detail td{background:#fcfcfd}
 .tag{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:600}
 .逾期{background:#fee2e2;color:#991b1b}
 .悬空{background:#fef3c7;color:#92400e}
 .跟进中{background:#dbeafe;color:#1e40af}
 .今天到期{background:#ede9fe;color:#5b21b6}
 .已完成{background:#dcfce7;color:#166534}
 .muted{color:#6b7280;font-size:12px}
 td.n{min-width:200px}
 .exp{font-size:12px;color:#4f46e5;cursor:pointer;user-select:none;white-space:nowrap}
 .m{border-left:2px solid #e5e7eb;padding:4px 0 4px 10px;margin:4px 0}
 .m .who{color:#6b7280;font-size:12px}
 .m.low{opacity:.65}
 .manual{background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:6px 10px;margin-top:6px;font-size:12px;color:#166534}
</style></head><body>
<h1>事项台账</h1>
<div class="sub">按“有没有下一步和时间”排序 · __DATE__ · 共 __N__ 项 · 点“展开”看原话</div>

<div class="stats">
  <div class="card on" data-f=""><b>__N__</b><span>全部</span></div>
  <div class="card" data-f="逾期"><b>__OVER__</b><span>逾期</span></div>
  <div class="card" data-f="悬空"><b>__FLOAT__</b><span>悬空</span></div>
  <div class="card" data-f="跟进中"><b>__GOING__</b><span>跟进中</span></div>
  <div class="card" data-f="已完成"><b>__DONE__</b><span>已完成</span></div>
</div>

<table><thead><tr>
 <th style="width:96px">状态</th><th>事项</th><th style="width:58px">阶段</th>
 <th style="width:88px">责任人</th><th style="width:170px">下一步</th>
 <th style="width:120px">截止</th><th style="width:150px">完成条件</th>
</tr></thead><tbody id="tb"></tbody></table>

<script>
const DATA = __DATA__;
let filter = "";
const tb = document.getElementById('tb');

function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}

function gapText(r){
  if(r.status==='逾期') return '逾期 '+r.gap+' 天';
  if(r.status==='跟进中') return '还有 '+r.gap+' 天';
  if(r.status==='今天到期') return '今天';
  if(r.status==='已完成') return '人工补录';
  return '无时间约定';
}

function msgHtml(m){
  const low = (m.source||'') !== '原图' ? ' low' : '';
  return '<div class="m'+low+'"><span class="who">'+esc(m.ts)+' · '+esc(m.name)
       + '（'+esc(m.org)+'）</span><br>'+esc(m.text)+'</div>';
}

function render(){
  const rows = DATA.filter(r => !filter || r.status === filter);
  tb.innerHTML = rows.map((r,i) => {
    const id = 'd'+i;
    const detail = r.msgs.length
      ? '<tr class="detail" id="'+id+'" style="display:none"><td colspan="7">'
        + '<div class="muted">这件事由以下 '+r.msgs.length+' 条消息支撑：</div>'
        + r.msgs.map(msgHtml).join('') + '</td></tr>'
      : '';
    const dueTxt = r.next_due
        ? esc(r.next_due) + (r.due_note ? '<div class="muted">'+esc(r.due_note)+'</div>' : '')
        : '<span class="muted">—</span>';
    return '<tr class="main">'
      + '<td><span class="tag '+r.status+'">'+r.status+'</span><div class="muted">'+gapText(r)+'</div></td>'
      + '<td class="n"><b>'+esc(r.name)+'</b>'
        + (r.msgs.length ? ' <span class="exp" data-t="'+id+'">展开 '+r.msgs.length+' 条</span>' : '')
        + '<div class="muted">'+esc(r.project)+'</div>'
        + (r.note?'<div class="muted">'+esc(r.note)+'</div>':'')
        + (r.manual_note?'<div class="manual">人工补录（'+esc(r.manual_source)+'）：'+esc(r.manual_note)+'</div>':'')
        + '</td>'
      + '<td>'+esc(r.stage)+'</td>'
      + '<td>'+esc(r.owner)+'<div class="muted">'+esc(r.owner_org)+'</div></td>'
      + '<td>'+esc(r.next_action)+'</td>'
      + '<td>'+dueTxt+'</td>'
      + '<td class="muted">'+esc(r.done_when)+'</td>'
      + '</tr>' + detail;
  }).join('');
}

tb.addEventListener('click', e => {
  const t = e.target.closest('.exp');
  if(!t) return;
  const el = document.getElementById(t.dataset.t);
  const open = el.style.display !== 'none';
  el.style.display = open ? 'none' : 'table-row';
  t.textContent = open ? ('展开 ' + el.querySelectorAll('.m').length + ' 条') : '收起';
});

document.querySelectorAll('.card').forEach(c => {
  c.addEventListener('click', () => {
    document.querySelectorAll('.card').forEach(x => x.classList.remove('on'));
    c.classList.add('on');
    filter = c.dataset.f;
    render();
  });
});

render();
</script></body></html>"""

    html = (html.replace("__DATA__", data)
                .replace("__DATE__", str(today))
                .replace("__N__", str(len(rows)))
                .replace("__OVER__", str(counts["逾期"]))
                .replace("__FLOAT__", str(counts["悬空"]))
                .replace("__GOING__", str(counts["跟进中"]))
                .replace("__DONE__", str(counts["已完成"])))

    with open(os.path.join(HERE, "data", "items.html"), "w", encoding="utf-8") as f:
        f.write(html)
    show()
    show("已生成 data/items.html")


if __name__ == "__main__":
    main()

