"""
hello_llm.py —— W1 D2：第一次调用大模型 API，并观察三件事

用法（Windows PowerShell）：
    1) setx DEEPSEEK_API_KEY "sk-你的key"      # 只需一次，之后要重开终端
    2) cd D:\\FDE学习\\fde-lab
    3) python hello_llm.py

它会依次跑三个实验：
    A. 一次普通调用 —— 看 token、延迟、单次成本
    B. 结构化输出   —— 看 JSON 稳不稳，20 条里错几条
    C. 会不会瞎编   —— 同一个问题，加不加约束，输出对比

不需要 pip install，只用标准库。
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

# 输出被重定向/管道时强制 utf-8，避免中文乱码；交互式终端保持系统默认。
try:
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ---------------------------------------------------------------- 配置
API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-chat"

# 单价（元 / 百万 token）。跑之前去官网价格页核对，把这两个数改成你看到的。
# 下面这组是 deepseek-chat 的常见量级，仅用于建立"一次调用多少钱"的直觉。
PRICE_IN = 2.0     # 输入
PRICE_OUT = 8.0    # 输出

# 换成通义/智谱时，把 API_URL、MODEL、单价一起改掉即可。


def fail(msg: str) -> None:
    print(f"\n[停] {msg}\n")
    sys.exit(1)


KEY = os.environ.get("DEEPSEEK_API_KEY", "").strip()
if not KEY:
    fail(
        "没有读到环境变量 DEEPSEEK_API_KEY。\n"
        "    在 PowerShell 里执行：setx DEEPSEEK_API_KEY \"sk-你的key\"\n"
        "    然后【关掉当前终端、重新打开】，再运行本脚本。"
    )


def ask(prompt, system=None, temperature=0.0):
    """发一次请求，返回 {text, usage, cost, seconds}"""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload = json.dumps(
        {"model": MODEL, "messages": messages,
         "temperature": temperature, "max_tokens": 512}
    ).encode("utf-8")

    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {KEY}"},
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        if e.code == 401:
            fail(f"401 鉴权失败：key 不对或没生效。原始返回：{body}")
        elif e.code == 402:
            fail(f"402 余额不足：去控制台充 10 块钱。原始返回：{body}")
        else:
            fail(f"HTTP {e.code}：{body}")
    except Exception as e:  # 网络、超时
        fail(f"请求失败：{type(e).__name__}: {e}")
    seconds = time.time() - t0

    usage = data.get("usage", {})
    cost = (usage.get("prompt_tokens", 0) / 1e6 * PRICE_IN
            + usage.get("completion_tokens", 0) / 1e6 * PRICE_OUT)
    return {
        "text": data["choices"][0]["message"]["content"],
        "usage": usage,
        "cost": cost,
        "seconds": seconds,
    }


def line(title: str) -> None:
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


def collect(r: dict) -> None:
    STATS["calls"] += 1
    STATS["cost"] += r["cost"]
    STATS["seconds"] += r["seconds"]


STATS = {"calls": 0, "cost": 0.0, "seconds": 0.0}


# ---------------------------------------------------------------- 实验 A
def exp_a() -> None:
    line("实验 A｜一次普通调用：token / 延迟 / 成本")
    r = ask("用一句话解释低压断路器在配电系统里的作用。")
    collect(r)
    u = r["usage"]
    print("回答：", r["text"].strip())
    print(f"\n输入 {u.get('prompt_tokens')} tokens ｜ "
          f"输出 {u.get('completion_tokens')} tokens ｜ "
          f"合计 {u.get('total_tokens')}")
    print(f"耗时 {r['seconds']:.2f}s ｜ 这一次花了 {r['cost']:.6f} 元")
    print("\n→ 记下这个数字。以后所有方案书里的成本，都是它乘出来的。")


# ---------------------------------------------------------------- 实验 B
def exp_b() -> None:
    """结构化输出：同一套规则跑 5 条，看有几条能被 json.loads 解析。"""
    line("实验 B｜结构化输出稳不稳")
    system = (
        "你是信息抽取器。只输出一个 JSON 对象，不要任何解释、不要 markdown 代码块。"
        "字段：model(型号,字符串), current(额定电流A,数字), poles(极数,数字), "
        "mounting(安装方式,字符串), qty(数量,数字)。缺的字段填 null。"
    )
    cases = [
        "客户要 NXB-63 C16，500 只，导轨安装。",
        "DZ47-63 3P 32A 微型断路器，要 200 个，卡轨式。",
        "订 100 台 2P 40A 的漏电断路器，型号 DZ47LE-63。",
        "帮我报个价：C65N 1P 10A，数量 1000，配电箱里用。",
        "客户没说型号，只说要 63A 三相、能过 CCC，先报个大概。",
    ]

    ok, bad = 0, []
    for i, c in enumerate(cases, 1):
        r = ask(c, system=system)
        collect(r)
        raw = r["text"].strip()
        try:
            obj = json.loads(raw)
            ok += 1
            print(f"  [{i}] ✅ {json.dumps(obj, ensure_ascii=False)}")
        except json.JSONDecodeError:
            bad.append(raw)
            print(f"  [{i}] ❌ 解析失败：{raw[:120]}")

    print(f"\n结果：{ok}/{len(cases)} 条能直接当 JSON 用")
    if bad:
        print("→ 看看失败的那几条，它是加了代码块、还是多说了话。这就是你以后要写"
              "\"输出校验 + 重试\"的原因。")
    else:
        print("→ 全过了也别高兴太早：5 条太少，而且都太规整。真正的脏数据在客户手里。")


# ---------------------------------------------------------------- 实验 C
def exp_c() -> None:
    line("实验 C｜它会不会瞎编")
    q = "NXB-63 C16 的额定短路分断能力 Icn 是多少千安？"

    print("【第一遍：什么都不约束】")
    r1 = ask(q)
    collect(r1)
    print(r1["text"].strip())

    print("\n【第二遍：加了「不确定就说不知道」的约束】")
    system = ("只依据你确知的、可引用的资料回答。"
              "如果你不能确定具体数值，就只输出这一句：资料不足，需查产品样本。")
    r2 = ask(q, system=system)
    collect(r2)
    print(r2["text"].strip())

    print("\n→ 两遍对比着看：第一遍如果给了具体数字，那个数字你敢拿去报价吗？")
    print("  这就是 FDE 每天要处理的事——不是让模型更聪明，是让它在该闭嘴时闭嘴。")


# ---------------------------------------------------------------- main
def main() -> None:
    print(f"模型：{MODEL}")
    print(f"单价：输入 {PRICE_IN} 元/百万 token，输出 {PRICE_OUT} 元/百万 token")

    exp_a()
    exp_b()
    exp_c()

    line("本次小结")
    print(f"调用 {STATS['calls']} 次 ｜ 总耗时 {STATS['seconds']:.1f}s ｜ "
          f"总花费约 {STATS['cost']:.6f} 元")
    print("把这行数字抄进 日志.md，今天的成本直觉就有了。")


if __name__ == "__main__":
    main()
