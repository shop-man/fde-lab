"""
jinkai_review.py —— 对「丁数改沟通群」2026-11-30 的聊天记录做一次方法论验收

产出：data/jinkai_review.html
"""

import datetime
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load_json(name):
    with io.open(os.path.join(HERE, "data", name), encoding="utf-8-sig") as f:
        return json.load(f)


def load_records():
    rows = []
    with io.open(os.path.join(HERE, "data", "records.jsonl"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    recs = [r for r in load_records() if r["chat_id"] == "jinkai"]
    status = load_json("items_status.json")["items"]
    items = [i for i in status if i["item_id"].startswith("jinkai")]

    total = len(recs)
    with_owner = sum(1 for r in recs if r.get("owner_name"))
    files = sum(1 for r in recs if r.get("kind") == "file")
    no_ts = sum(1 for r in recs if r.get("ts") == "时间不明")
    src_ok = sum(1 for r in recs if r.get("source") == "原图")

    have_due = sum(1 for i in items if i.get("next_due") or i.get("manual_source"))
    floating = sum(1 for i in items if i["status"] == "悬空")
    done = sum(1 for i in items if i["status"] == "已完成")

    # 四项评分（0-2）
    score = {
        "血缘": (2, "每条记录带 chat_id + seq + source，事项用 seqs 反指消息，可逐条回溯到原话"),
        "责任": (1, f"22 条消息里只有 {with_owner} 条能判到人（{with_owner/total:.0%}）；"
                    f"4 个事项里没有一件有明确期限"),
        "诚实": (2, "source 三态可分（原图/转录），事项区分“已完成/悬空”，"
                    "未把“收到”当成闭环"),
        "可用": (1, f"能看出 {len(items)} 件事和卡在谁，但 {floating} 件悬空、没有期限，"
                    "无法回答“今天必须先做哪件”"),
    }
    total_score = sum(v[0] for v in score.values())

    data = {
        "total": total, "with_owner": with_owner, "files": files,
        "no_ts": no_ts, "src_ok": src_ok, "floating": floating, "done": done,
        "items": items, "score": score, "total_score": total_score,
        "date": "2026-11-30",
    }

    html = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>验收报告 · 丁数改沟通群</title>
<style>
 body{margin:0;padding:24px 28px;background:#f7f8fa;color:#111827;
      font:14px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;}
 h1{font-size:22px;margin:0 0 4px}
 h2{font-size:16px;margin:28px 0 10px;padding-left:9px;border-left:3px solid #4f46e5}
 .sub{color:#6b7280;font-size:13px;margin-bottom:18px}
 .stats{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0 4px}
 .card{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:10px 16px;min-width:104px}
 .card b{display:block;font-size:22px;line-height:1.25}
 .card span{color:#6b7280;font-size:12px}
 table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e5e7eb;border-radius:10px;overflow:hidden}
 th,td{padding:9px 12px;text-align:left;border-bottom:1px solid #e5e7eb;vertical-align:top}
 th{background:#f3f4f6;font-size:12px;color:#374151}
 tr:last-child td{border-bottom:none}
 .tag{display:inline-block;padding:1px 9px;border-radius:999px;font-size:12px;font-weight:600}
 .悬空{background:#fef3c7;color:#92400e}
 .已完成{background:#dcfce7;color:#166534}
 .逾期{background:#fee2e2;color:#991b1b}
 .跟进中{background:#dbeafe;color:#1e40af}
 .muted{color:#6b7280;font-size:12px}
 .score b{font-size:26px}
 .big{font-size:30px;font-weight:700}
 .box{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:14px 18px}
 .li{margin:6px 0}
 .warn{color:#b45309}
 .exp{font-size:12px;color:#4f46e5;cursor:pointer;user-select:none;white-space:nowrap;margin-left:6px}
 .m{border-left:2px solid #e5e7eb;padding:3px 0 3px 10px;margin:5px 0}
 .m .who{color:#6b7280;font-size:12px}
 .m.low{opacity:.65}
 tr.detail td{background:#fbfbfd}
 .ok{color:#15803d}
</style></head><body>

<h1>验收报告 · 丁数改沟通群</h1>
<div class="sub">按《从消息到台账》方法论第七、八节验收 · 数据日期 __DATE__ · 22 条消息</div>

<div class="stats">
  <div class="card"><b>__N__</b><span>消息条数</span></div>
  <div class="card"><b>__OWNER__</b><span>能判到责任人的</span></div>
  <div class="card"><b>__FILES__</b><span>文件/附件</span></div>
  <div class="card"><b>__ITEMS__</b><span>识别出的事项</span></div>
  <div class="card"><b>__FLOAT__</b><span>悬空（无期限）</span></div>
  <div class="card"><b>__SCORE__/8</b><span>验收总分</span></div>
</div>

<h2>一、识别出的事项</h2>
<table><thead><tr>
<th style="width:80px">状态</th><th>事项</th><th style="width:88px">责任人</th>
<th style="width:180px">下一步</th><th style="width:110px">期限</th><th>说明</th>
</tr></thead><tbody>
__ITEMS_HTML__
</tbody></table>

<h2>二、四项验收</h2>
<table><thead><tr><th style="width:90px">项</th><th style="width:70px">得分</th><th>依据</th></tr></thead>
<tbody>__SCORE_HTML__</tbody></table>

<h2>三、发现的问题</h2>
<div class="box">
<div class="li">__P1__</div>
<div class="li">__P2__</div>
<div class="li">__P3__</div>
<div class="li">__P4__</div>
</div>

<h2>四、结论</h2>
<div class="box">
<p class="big">__TOTAL__/8 —— 能看，不能管</p>
<p>这张台账能回答“有几件事、卡在谁”，但<b>回答不了“今天必须先做哪件”</b>——因为 __FLOAT__ 件事全都没有期限。</p>
<p><b>根本原因不是技术，是记录方式</b>：一整天 22 条消息，没有任何一条约定了“什么时候前完成”。
“收到”“已加了”“我之前弄过的”都是回执，不是承诺。</p>
</div>

<h2>五、三条改法（按优先级）</h2>
<div class="box">
<div class="li"><b>1. 给三件事各定一个期限</b>——盖章哪天回传、明细账哪天给、材料哪天交审计。哪怕定错，也比空着强：空着永远不会被提醒。</div>
<div class="li"><b>2. “@无庂”这种称呼要落到人</b>——22 条里 19 条判不到责任人，一半是这个原因。群里出现一次，就要确认一次“这是谁”。</div>
<div class="li"><b>3. 明细账单独挂账</b>——它从 10:05 提出到 16:05 结束，全程零回应，却没有任何一条消息在追。这是最典型“悬空且没人管”的项。</div>
</div>

<div class="sub" style="margin-top:26px">
生成方式：normalize.py（归一化）→ items_report.py（状态）→ jinkai_review.py（验收）。
数据只保留结构与原文，不含任何外部信息。
</div>
<script>
document.addEventListener('click', function(e){
  var t = e.target.closest('.exp');
  if(!t) return;
  var el = document.getElementById(t.dataset.t);
  var open = el.style.display !== 'none';
  el.style.display = open ? 'none' : 'table-row';
  t.textContent = open ? ('展开 ' + el.querySelectorAll('.m').length + ' 条') : '收起';
});
</script>
</body></html>"""

    def item_row(i):
        due = i.get("next_due") or "—"
        if i.get("due_note"):
            due += f'<div class="muted">{i["due_note"]}</div>'
        note = i.get("note") or ""
        if i.get("manual_note"):
            note += f'<div class="muted">人工补录：{i["manual_note"]}</div>'

        msgs = i.get("msgs") or []
        did = "d_" + i["item_id"]
        exp = (f' <span class="exp" data-t="{did}">展开 {len(msgs)} 条</span>'
               if msgs else '')
        detail = ""
        if msgs:
            body = "".join(
                '\u003cdiv class="m%s"\u003e\u003cspan class="who"%s\u003e%s · %s（%s）\u003c/span\u003e\u003cbr%s\u003e%s\u003c/div\u003e'
                % (" low" if (m.get("source") or "") != "原图" else "",
                   "", m.get("ts") or "时间不明", m.get("name") or "",
                   m.get("org") or "", "", m.get("text") or "")
                for m in msgs)
            detail = (f'\u003ctr class="detail" id="{did}" style="display:none"\u003e'
                      f'\u003ctd colspan="6"\u003e\u003cdiv class="muted"\u003e这件事由以下 {len(msgs)} 条消息支撑：\u003c/div\u003e{body}\u003c/td\u003e\u003c/tr\u003e')

        return (f'\u003ctr\u003e\u003ctd\u003e\u003cspan class="tag {i["status"]}"\u003e{i["status"]}\u003c/span\u003e\u003c/td\u003e'
                f'\u003ctd\u003e\u003cb\u003e{i["name"]}\u003c/b\u003e{exp}\u003cdiv class="muted"\u003e{i["stage"]}\u003c/div\u003e\u003c/td\u003e'
                f'\u003ctd\u003e{i["owner"]}\u003cdiv class="muted"\u003e{i["owner_org"]}\u003c/div\u003e\u003c/td\u003e'
                f'\u003ctd\u003e{i["next_action"]}\u003c/td\u003e\u003ctd\u003e{due}\u003c/td\u003e'
                f'\u003ctd class="muted"\u003e{note}\u003c/td\u003e\u003c/tr\u003e') + detail

    def score_row(k, v):
        n, why = v
        color = "ok" if n == 2 else ("warn" if n == 1 else "")
        return (f'<tr><td><b>{k}</b></td>'
                f'<td><span class="{color}"><b>{n}</b>/2</span></td>'
                f'<td>{why}</td></tr>')

    html = (html
            .replace("__DATE__", data["date"])
            .replace("__N__", str(total))
            .replace("__OWNER__", str(with_owner))
            .replace("__FILES__", str(files))
            .replace("__ITEMS__", str(len(items)))
            .replace("__FLOAT__", str(floating))
            .replace("__SCORE__", str(total_score))
            .replace("__ITEMS_HTML__", "".join(item_row(i) for i in items))
            .replace("__SCORE_HTML__", "".join(score_row(k, v) for k, v in score.items()))
            .replace("__TOTAL__", str(total_score))
            .replace("__P1__", '<b>责任人覆盖率只有 %d/%d</b>：大量指向不明的称呼（@无庂、@岚逸蓝），程序只能标“待确认”。' % (with_owner, total))
            .replace("__P2__", '<b>4 个事项，0 个有期限</b>：全部落进“悬空”。悬空不会提醒，也不会逾期，等于静默。')
            .replace("__P3__", '<b>“明细账”零回应</b>：10:05 提出，全天没人给，也没人追——最该被盯的一项，反而最安静。')
            .replace("__P4__", '<b>“收到”“已加了”被当成进展</b>：回执只证明对方看到了，不证明事情往前走了一步。'))

    out = os.path.join(HERE, "data", "jinkai_review.html")
    with io.open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("生成：", out)
    print(f"消息 {total} 条，其中能判责任人的 {with_owner} 条；事项 {len(items)} 个，悬空 {floating} 个")
    print(f"验收得分：{total_score}/8")


if __name__ == "__main__":
    main()

