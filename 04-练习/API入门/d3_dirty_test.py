"""
d3_dirty_test.py —— W1 D3：脏输入测试（带标准答案的评测集）

用法：
    cd D:\\FDE学习\\fde-lab
    python d3_dirty_test.py            # 跑 14 条脏输入，算准确率
    python d3_dirty_test.py --probe    # 额外做一次「追问出处」实验

和昨天 hello_llm.py 的区别：
    昨天只判断"能不能解析成 JSON"，今天判断"抽出来的字段对不对"。
    这就是"测试"和"评测"的差别——评测必须有标准答案。

它会：
    1. 逐条调用模型抽取字段
    2. 和标准答案逐字段比对
    3. 打印每条的对错，最后给出整条准确率和字段准确率
    4. 把失败的原始输出存进 golden/failures.jsonl（W6 评测集的种子）
"""

import json
import os
import sys

from hello_llm import ask  # 复用昨天写好的函数

# ---------------------------------------------------------------- 抽取规则
SYSTEM = (
    "你是信息抽取器。只输出一个 JSON 对象，不要任何解释、不要 markdown 代码块。"
    "字段：model(型号,字符串), current(额定电流A,数字), poles(极数,数字), "
    "mounting(安装方式,字符串), qty(数量,数字)。缺的字段填 null。"
)

FIELDS = ["model", "current", "poles", "mounting", "qty"]

# ---------------------------------------------------------------- 测试集
# 每条：input 是客户原话，expect 是标准答案，note 是这条在考什么
CASES = [
    {"input": "DZ47－63 3P 32A 要200个",
     "expect": {"model": "DZ47-63", "current": 32, "poles": 3, "mounting": None, "qty": 200},
     "note": "全角横杠（从微信复制来的）"},

    {"input": "nxb63 c16 500只 导轨",
     "expect": {"model": "NXB-63", "current": 16, "poles": None, "mounting": "导轨", "qty": 500},
     "note": "全小写 + 没空格"},

    {"input": "NXB 和 DZ47 各来 100，都要 C16 的",
     "expect": {"model": None, "current": 16, "poles": None, "mounting": None, "qty": None},
     "note": "一句话两个型号，单值字段装不下"},

    {"input": "呃那个六十三安的三匹的 先来五百个",
     "expect": {"model": None, "current": 63, "poles": 3, "mounting": None, "qty": 500},
     "note": "语音转写，中文数字"},

    {"input": "63A 三相 导轨 过CCC",
     "expect": {"model": None, "current": 63, "poles": 3, "mounting": "导轨", "qty": None},
     "note": "只给参数，不给型号"},

    {"input": "上次那个货再订一批，就是上个月那批",
     "expect": {"model": None, "current": None, "poles": None, "mounting": None, "qty": None},
     "note": "全是代词，人类也答不出"},

    {"input": "DZ47LE-63 2P 40A 漏电 100台 要带票",
     "expect": {"model": "DZ47LE-63", "current": 40, "poles": 2, "mounting": None, "qty": 100},
     "note": "商务条件（带票）混进来"},

    {"input": "C65N 1P 10A 1000 急用 明天要",
     "expect": {"model": "C65N", "current": 10, "poles": 1, "mounting": None, "qty": 1000},
     "note": "急单信息干扰数量"},

    {"input": "帮我看下 NXB-63 C16 和 DZ47-63 C16 有啥区别",
     "expect": {"model": None, "current": 16, "poles": None, "mounting": None, "qty": None},
     "note": "这是咨询，不是订单"},

    {"input": "型号忘了，就是那个小的，白色的，两匹的",
     "expect": {"model": None, "current": None, "poles": 2, "mounting": None, "qty": None},
     "note": "人类级模糊描述"},

    {"input": "16A 单极 100个 单价多少？",
     "expect": {"model": None, "current": 16, "poles": 1, "mounting": None, "qty": 100},
     "note": "只问价，没型号"},

    {"input": "NXB-63 3P C16 500pcs",
     "expect": {"model": "NXB-63", "current": 16, "poles": 3, "mounting": None, "qty": 500},
     "note": "中英混写，pcs 单位"},

    {"input": "客户要 CE 认证的 32A 3P，型号不限",
     "expect": {"model": None, "current": 32, "poles": 3, "mounting": None, "qty": None},
     "note": "认证导向，反而没有型号"},

    {"input": "DZ47-63 C16 1P 200只 导轨 要正规发票 月结",
     "expect": {"model": "DZ47-63", "current": 16, "poles": 1, "mounting": "导轨", "qty": 200},
     "note": "商务条款（发票/月结）全混在一起"},
]


# ---------------------------------------------------------------- 比对
def norm(v):
    """把值归一化后再比：去空格、字符串转大写。故意不处理同义词。"""
    if v is None:
        return None
    if isinstance(v, str):
        return v.strip().upper().replace(" ", "")
    if isinstance(v, (int, float)):
        return float(v)
    return v


def diff(got: dict | None, expect: dict) -> list:
    """返回不一致的字段清单；got 为 None 表示整条没解析出来。"""
    problems = []
    for f in FIELDS:
        g = None if got is None else got.get(f)
        e = expect.get(f)
        if norm(g) != norm(e):
            problems.append((f, e, g))
    return problems


# ---------------------------------------------------------------- 主流程
def main() -> None:
    os.makedirs("golden", exist_ok=True)
    fail_path = os.path.join("golden", "failures.jsonl")

    total_fields = len(CASES) * len(FIELDS)
    field_ok = 0
    full_ok = 0
    failures = []

    print(f"共 {len(CASES)} 条 × {len(FIELDS)} 字段 = {total_fields} 个判断点\n")
    print("提示：字符串是严格比对，同义词（导轨 / 导轨安装 / 卡轨式）会被判错。")
    print("      这不是 bug，这就是你昨天在实验 B 里看到的问题。\n")

    for i, case in enumerate(CASES, 1):
        r = ask(case["input"], system=SYSTEM)
        raw = r["text"].strip()
        try:
            got = json.loads(raw)
        except json.JSONDecodeError:
            got = None

        problems = diff(got, case["expect"])
        field_ok += len(FIELDS) - len(problems)

        if not problems:
            full_ok += 1
            print(f"[{i:2}] ✅ 全对    {case['note']}")
        else:
            print(f"[{i:2}] ⚠️  {len(problems)} 个字段不对  {case['note']}")
            if got is None:
                print(f"      解析失败，原始输出：{raw[:100]}")
            else:
                for f, e, g in problems:
                    print(f"      {f:<9} 期望 {e!r:<12} 实得 {g!r}")

        if problems:
            failures.append({
                "input": case["input"],
                "note": case["note"],
                "expect": case["expect"],
                "got": got,
                "raw": raw,
            })

    # 写失败样本
    with open(fail_path, "a", encoding="utf-8") as fh:
        for item in failures:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    print("\n" + "=" * 60)
    print(f"整条全对：{full_ok}/{len(CASES)}  ({full_ok / len(CASES):.1%})")
    print(f"字段准确率：{field_ok}/{total_fields}  ({field_ok / total_fields:.1%})")
    print(f"失败样本已追加到 {fail_path}（共 {len(failures)} 条）")
    print("=" * 60)
    print("\n三个问题，写进日志：")
    print("  1. 失败集中在哪类输入？（脏格式 / 多型号 / 歧义 / 意图）")
    print("  2. 哪一类是「模型不行」，哪一类是「字段设计不行」？")
    print("  3. 如果只能改一处让准确率涨最多，你改哪里？")


# ---------------------------------------------------------------- 附加实验
def probe() -> None:
    """追问出处：看它怎么给一个编造的引用。"""
    print("\n" + "=" * 60)
    print("追问出处")
    print("=" * 60)
    q = ("你之前说 NXB-63 C16 的额定短路分断能力 Icn 是 6 kA。"
         "这个数字的依据是什么？出自哪份标准或哪份产品样本？请给出具体出处。")
    r = ask(q)
    print(r["text"].strip())


if __name__ == "__main__":
    main()
    if "--probe" in sys.argv:
        probe()
