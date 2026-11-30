"""
normalize.py —— 台账第一步：归一化

只做四件事，全部是规则，不调模型：
    1. 合并被拆断的短句（“签收” + “了” + “已经” → 一条）
    2. 相对时间转绝对日期（“昨天 9:09”→ 2026-11-25 09:09）
    3. 标出模糊措辞（差不多 / 没事 / 应该 …）
    4. 抽数字候选，发现同一件事的多个说法（58 vs 57）

用法：
    cd D:\\FDE学习\\项目台账
    python normalize.py

================================ 输入数据结构 ================================
v2 变更（2026-11-30）：
    speaker → sender_id + name_raw   （字符串拆成"人员ID + 原文"，原文留作回溯）
    side    → org_id                 （三值枚举换成组织ID，因为客户不止一家）
    人员与组织表：data/people.json

文件：data/chats.json —— 一份文件装多个群

{
  "chats": [                                  # 数组：每个元素是一个群/会话
    {
      "chat_id": "huabo",                     # 群唯一标识（英文短名，跨次运行不变）
      "project": "华波互感器弱电项目",          # 项目名（给人看的，会变，所以不是主键）
      "anchor":  "2026-11-24",                # 聊天当天，时间换算的支点
      "note":    "群聊「华波互感电信项目沟通群(8)」",  # 这段数据的来源说明
      "messages": [                           # 按时间先后排列的消息
        {
          "ts":        "11:29",               # 时间标签原文；空字符串 = 截图里没有
          "sender_id": "p_luyun",             # 人员ID（外键 → people.json）
          "name_raw":  "卢赟",                 # 截图里的原始写法，留作回溯
          "org_id":    "org_dx_weihu",        # 组织ID（外键 → people.json 的 orgs）
          "kind":      "text",                # text | file | emoji | system
          "text":      "确认一下，监控是58个点位，录像一个月……",
          "meta":      "8.7M"                 # 可选：附件大小、备注（如"消息被截断"）
        }
      ]
    }
  ]
}

字段与代码的对应：
    anchor    → resolve_ts() 的第二个参数，把"昨天/星期一"换成绝对日期
    ts        → resolve_ts() 的输入；为空则输出"时间不明"（不猜）
    sender_id → 查 people.json，得到姓名与组织
    name_raw  → 只在查不到 sender_id 时兜底显示，并报警
    org_id    → 查 orgs，得到组织名
    kind      → 决定走哪条分支：file 才取版本号、emoji 才标"非确认性回应"
    meta      → 可选字段，所以代码用 m.get("meta") 读，没有也不报错
    text      → 合并、模糊词、抽数字，全部基于它
    chat_id   → 【数据里有，但本脚本还没用到】留给 [L] 装载阶段

================================ 输出数据结构 ================================
现在是：只 show() 到屏幕，不落盘 —— 所以叫 [L] 缺失。

将来（明天要加的）：data/records.jsonl，一行一条，可直接被下游读取

{"chat_id":"huabo","seq":3,"ts":"2026-11-24 11:29","speaker":"卢赟","side":"客户",
 "kind":"text","text":"确认一下……","flags":["合并2条","模糊词:差不多"],"source":"原图"}

注意：seq 只是行号，每次重跑都可能变，不能当主键。
      业务主键用 chat_id + ts + speaker。
=============================================================================
"""

import datetime
import json
import os
import re
import sys

# Windows 控制台常见 GBK 编码，打印 emoji 会直接崩。
# 这里把输出统一转成当前终端能表示的字符，表示不了的就用 ? 代替。
_ENC = sys.stdout.encoding or "utf-8"


def show(*args, **kwargs):
    end = kwargs.get("end", "\n")
    text = " ".join(str(a) for a in args)
    sys.stdout.write(text.encode(_ENC, "replace").decode(_ENC) + end)


# ---------------------------------------------------------------- 配置
FUZZY_WORDS = ["差不多", "没事", "应该", "大概", "回头", "再说",
               "问题不大", "尽快", "有空", "看情况", "先这样", "稍后"]

# 只合并“语气续尾”，不合并新内容（比如人名、新话题）
MERGE_HEADS = {"了", "已经", "的", "吧", "啊", "呢", "哦", "是的", "对", "好"}

# 数字归属的实体：命中这些词，才算“在说点位”
POINT_WORDS = ["点位", "数起来", "个点"]

WEEKDAY = {"星期一": 0, "星期二": 1, "星期三": 2, "星期四": 3,
           "星期五": 4, "星期六": 5, "星期日": 6, "星期天": 6}


# ---------------------------------------------------------------- 时间
def resolve_ts(label: str, anchor: datetime.date) -> str:
    """把“昨天 9:09”这类标签换成绝对时间；换不出来就老实说不知道。"""
    if not label:
        return "时间不明"

    # 昨天 / 今天 / 前天
    for word, delta in (("前天", -2), ("昨天", -1), ("今天", 0)):
        if word in label:
            hm = re.search(r"(\d{1,2}:\d{2})", label)
            d = anchor + datetime.timedelta(days=delta)
            return f"{d} {hm.group(1)}" if hm else str(d)

    # 星期X
    for word, wd in WEEKDAY.items():
        if word in label:
            back = (anchor.weekday() - wd) % 7
            d = anchor - datetime.timedelta(days=back)
            hm = re.search(r"(\d{1,2}:\d{2})", label)
            return f"{d} {hm.group(1)}" if hm else str(d)

    # 只有时分，用聊天当天兜底
    hm = re.search(r"(\d{1,2}:\d{2})", label)
    if hm:
        return f"{anchor} {hm.group(1)}"

    return "时间不明"


# ---------------------------------------------------------------- 归一化
def merge_fragments(messages: list) -> list:
    """把被拆断的短句并回上一条。"""
    out = []
    for m in messages:
        m = dict(m)
        m["merged"] = 0
        if out and m["kind"] == "text":
            prev = out[-1]
            tiny = len(m["text"]) <= 4
            no_punct = not re.search(r"[。！？，,；;]", m["text"])
            same_speaker = prev["sender_id"] == m["sender_id"]
            continuation = m["text"] in MERGE_HEADS
            if tiny and no_punct and same_speaker and continuation:
                prev["text"] += m["text"]
                prev["merged"] += 1
                continue
        out.append(m)
    return out


def find_fuzzy(text: str) -> list:
    return [w for w in FUZZY_WORDS if w in text]


def find_point_value(text: str, kind: str):
    """命中点位相关词时，取消息里的第一个数字。规则版，只取首个。
    附件消息跳过——文件名里的 1118 不是点位数。"""
    if kind == "file":
        return None
    if not any(w in text for w in POINT_WORDS):
        return None
    nums = re.findall(r"\d+", text)
    return int(nums[0]) if nums else None


def attachment_version(name: str):
    m = re.search(r"\((\d+)\)\.\w+$", name)
    return int(m.group(1)) if m else None


def source_of(m: dict) -> str:
    """这条数据的可信度：原图抄的 / 转录的 / 推断的。
    v1 先用规则推，将来要变成数据里的显式字段。"""
    meta = m.get("meta") or ""
    if "截断" in meta:
        return "转录（原文截断）"
    if not m.get("ts"):
        return "转录（缺时间）"
    return "原图"


RUN_AT = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

# 指代/请求的线索词（v1 规则，宁可漏判，不要错判）
ASK_WORDS = ["需要", "提供", "安排", "约一下", "确认一下", "给我", "帮我", "发我",
             "准备", "报价", "核算", "对接", "签收", "支付"]
SELF_WORDS = ["我核算", "我来", "我去", "我明天", "我看一下", "我给你"]
SOFT_IMPERATIVE = ["一下", "吧", "请", "麻烦", "帮"]
QUESTION_WORDS = ["哪里", "多少", "几点", "谁", "怎么", "为什么", "是否", "差在哪"]
DONE_WORDS = ["已经", "已完成", "签收了"]


def scope_owner(text, PERSON):
    """按“谁负责这个领域”判定。多个命中或零命中都返回 None（不许猜）。"""
    hits = set()
    for pid, p in PERSON.items():
        for kw in p.get("scope", []):
            if kw and kw in text:
                hits.add(pid)
    return next(iter(hits)) if len(hits) == 1 else None


def find_owner(m, others, PERSON, last_ours=None, topic_owner=None):
    """判定"这条该谁办"。返回 (person_id, 姓名, 组织, 状态)。
    顺序：@ → 点名 → "你" → 自承诺 → 请求 → 疑问 → 判不了。
    判不了就返回空，绝不硬填。"""
    text = m.get("text", "")
    sid = m.get("sender_id")
    me = PERSON.get(sid, {})

    def pack(pid, status):
        p = PERSON[pid]
        return pid, p["name"], p["org_id"], status

    # 1) @ 某人
    at = re.search(r"@\s*(\S{1,12})", text)
    if at:
        frag = at.group(1)
        for pid, p in PERSON.items():
            for a in [p["name"]] + p.get("aliases", []):
                if a and a in frag:
                    return pack(pid, "明确")

    # 2) 点名（排除说话人本人）；但已完成陈述不算责任，称呼也不算
    you_pos = text.find("你")
    done = any(w in text for w in DONE_WORDS)
    for pid, p in PERSON.items():
        if done or pid == sid:
            continue
        for a in [p["name"]] + p.get("aliases", []):
            if not a or len(a) < 2:
                continue
            pos = text.find(a)
            if pos < 0:
                continue
            # 放在句首的称呼（'吴总，我们…'）不算责任
            if pos <= 3 and pos + len(a) < len(text) and text[pos + len(a)] in "，,：: ":
                continue
            if you_pos >= 0 and you_pos < pos:
                break          # "你和X也约一下" → 干事的是"你"，不是 X
            return pack(pid, "明确")

    # 3) 你 / 你们，且像在提要求（不是已完成的陈述）
    if you_pos >= 0 and not any(w in text for w in DONE_WORDS):
        if any(w in text for w in SOFT_IMPERATIVE):
            if len(others) == 1:
                return pack(next(iter(others)), "推断")

    # 4) 说话人自承诺
    if any(w in text for w in SELF_WORDS):
        if sid and sid in PERSON:
            return pack(sid, "明确")

    # 5) 私聊里出现请求词 → 默认是让对方办
    if len(others) == 1 and not done and any(w in text for w in ASK_WORDS):
        return pack(next(iter(others)), "推断")

    # 6) 疑问：私聊取对面；群里没人点名时，默认由我方接
    is_q = text.rstrip().endswith(("么", "吗", "？", "?")) or any(w in text for w in QUESTION_WORDS)
    if is_q and not done:
        if len(others) == 1:
            return pack(next(iter(others)), "推断")
        ours = [pid for pid in others
                if PERSON.get(pid, {}).get("org_id", "").startswith("org_dx")]
        # 群里没人点名：先看“谁负责这件事”，再看“谁最近说过话”
        if topic_owner and topic_owner in others:
            return pack(topic_owner, "推断")
        if last_ours and last_ours in ours:
            return pack(last_ours, "推断")
        if len(ours) == 1:
            return pack(ours[0], "推断")

    # 判不了
    return None, None, None, "待确认"


# ---------------------------------------------------------------- 主流程
#
# 整条流水线（ETL）在这一个函数里：
#   [E] 抽取：读 JSON → 按群分组 → 取出原始消息
#   [T] 转换：合并断句 → 时间归一 → 贴标签 → 抽数字
#   [L] 装载：!!! 缺这一步 !!!
#       现在只 show() 到屏幕，不落盘。
#       所以重跑一次，上一次的结果就没了，下游也拿不到数据。
#
def main() -> None:
    # [E-1] 抽取：读整份 JSON，按文件位置定位，不写死绝对路径
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "data", "chats.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    # [E-3] 主数据：人员与组织，当成两张查询表用（相当于数据库的外键表）
    with open(os.path.join(here, "data", "people.json"), encoding="utf-8") as f:
        people = json.load(f)
    ORG = {o["org_id"]: o["name"] for o in people["orgs"]}
    PERSON = {p["person_id"]: p for p in people["people"]}
    unknown = set()   # 记下查不到 sender_id 的人，最后统一报警
    records = []      # [L] 装载：所有加工结果先攒在这里，最后一次性写盘

    # [E-2] 分组：一次处理一个群；换群时 point_values 会重置，避免跨群串数据
    for chat in data["chats"]:
        anchor = datetime.date.fromisoformat(chat["anchor"])
        raw = chat["messages"]

        # [T-1] 转换：合并被拆断的短句（"签收" + "了" + "已经" → 一条）
        msgs = merge_fragments(raw)

        show("=" * 72)
        show(f"{chat['project']}   （原始 {len(raw)} 条 → 归一化 {len(msgs)} 条）")
        show("=" * 72)

        point_values = []

        # 本会话有哪些人（不含系统），用来判断"是不是私聊"、以及"对面是谁"
        participants = {x.get("sender_id") for x in msgs
                        if x.get("sender_id") and x.get("sender_id") != "p_system"}

        # [T-2] 转换：逐条走一遍，同时做三件事——时间归一、贴标签、抽数字
        last_ours = None      # 最近一次我方人员发言
        topic_owner = None    # 当前议题的负责人（按职责词判定）
        for i, m in enumerate(msgs, 1):
            ts = resolve_ts(m["ts"], anchor)   # "昨天 9:09" → "2026-11-25 9:09"
            flags = []                         # 每条消息一个独立的标签清单

            if m.get("merged"):
                flags.append(f"合并{m['merged']}条")
            if m["kind"] == "emoji":
                flags.append("非确认性回应")
            if m.get("meta"):
                flags.append(m["meta"])
            fuzzy = find_fuzzy(m["text"])
            if fuzzy:
                flags.append("模糊词:" + "/".join(fuzzy))

            if m["kind"] == "file":
                v = attachment_version(m["text"])
                if v:
                    flags.append(f"附件第{v}版")

            # [E-4] 用 ID 查主数据：字符串"黄总"→ 人 p_huangzong → 组织 华波互感器
            person = PERSON.get(m.get("sender_id"))
            if person:
                who = person["name"]
                org = ORG.get(person["org_id"], person["org_id"])
            else:
                unknown.add(m.get("sender_id"))
                who = m.get("name_raw", "?")
                org = "未登记"

            prefix = f"[{i:02}] {ts:<17} {who if who == org else who + '（' + org + '）'}"
            show(f"{prefix} {m['text']}")
            if flags:
                show(f"{'':<6} -> {' | '.join(flags)}")

            val = find_point_value(m["text"], m["kind"])
            if val is not None:
                point_values.append((val, who, org, ts))

            if (m.get("org_id") or "").startswith("org_dx"):
                last_ours = m.get("sender_id")
            # 本条提到某人的职责领域，就把“当前议题”挂到他名下
            hit = scope_owner(m.get("text", ""), PERSON)
            if hit:
                topic_owner = hit

            # [L-1] 装载：把这一条加工结果攒成一条标准记录
            owner_id, owner_name, owner_org, owner_status = find_owner(
                m, participants - {m.get("sender_id")}, PERSON, last_ours, topic_owner)

            records.append({
                "chat_id": chat["chat_id"],
                "seq": i,
                "ts": ts,
                "sender_id": m.get("sender_id"),
                "name": who,
                "org_id": m.get("org_id"),
                "org": org,
                "kind": m["kind"],
                "text": m["text"],
                "flags": flags,
                "source": source_of(m),
                "owner_id": owner_id,
                "owner_name": owner_name,
                "owner_org": ORG.get(owner_org, owner_org) if owner_org else None,
                "owner_status": owner_status,
                "run_at": RUN_AT,
            })

        # [T-3] 校验：冲突必须"全看完再判"，所以只能放在循环外
        show("-" * 72)
        if point_values:
            show("数字候选（监控点位）：")
            for v, who, org, ts in point_values:
                show(f"    {v}  ← {who}（{org}） @ {ts}")
            distinct = {item[0] for item in point_values}
            if len(distinct) > 1:
                show(f"    [!] 冲突：同一件事出现 {sorted(distinct)} 两个值，不取任何一方")
            else:
                show(f"    [ok] 一致：{sorted(distinct)}")
        else:
            show("数字候选：无")
        show()

        # [L] 装载在循环外统一做：见文件末尾

    show("=" * 72)
    show("本次只做归一化，不做抽取、不做判断。")
    show("请人工检查：合并对不对、时间对不对、模糊词标得对不对。")

    # [L-2] 装载：一次性写盘。
    # 用 "w"（覆盖），不用 "a"（追加）——否则每跑一次就多一份，越积越多。
    # 这叫"幂等"：同样的输入，跑多少次，结果都一样。
    out_path = os.path.join(here, "data", "records.jsonl")
    with open(out_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    src_count = {}
    for r in records:
        src_count[r["source"]] = src_count.get(r["source"], 0) + 1

    show()
    show("=" * 72)
    show(f"[L] 已写入 {len(records)} 条记录 → data/records.jsonl")
    for k, v in src_count.items():
        show(f"    数据来源：{k} {v} 条")
    if unknown:
        show(f"    [!] 未登记的人员 ID：{sorted(unknown)}")


if __name__ == "__main__":
    main()




