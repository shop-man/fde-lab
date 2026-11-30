"""
desensitize.py —— 把真实数据脱敏成可上传的版本

真实数据：data-local/（本地保留，不进仓库）
脱敏数据：data/（进仓库，可公开）

规则：人名、公司名、项目名 → 代号；其余结构、时间、业务词保持不变。
"""

import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data-local")
DST = os.path.join(HERE, "data")

# 长串在前，避免被短串先替换掉
PAIRS = [
    ("浙江平凡凡电气企业咨询管理", "丙咨询项目"),
    ("温州晋开电气有限公司", "丁智能有限公司"),
    ("温州晋开电气", "丁智能"),
    ("华波互感器", "甲电气"),
    ("科耐达电气", "乙机电"),
    ("中国电信", "甲方单位"),
    ("电信子公司-信产", "甲方-信产"),
    ("电信-维护支局", "甲方-维护部"),
    ("华波新工厂", "甲厂新厂区"),
    ("华波", "甲"),
    ("健峰", "戊咨询"),
    ("苏木", "己软件"),

    ("黄圆圆 Ada Wong", "赵敏"),
    ("黄圆圆", "赵敏"),
    ("黄总", "赵总"),
    ("张俊杰", "李明"),
    ("俊杰", "李明"),
    ("卢赟", "王强"),
    ("吴婷婷", "孙婷"),
    ("吴总", "钱总"),
    ("王总", "周总"),
    ("沈立", "郑立"),
    ("赵赛霞", "刘敏"),
    ("肖明", "吴明"),
    ("赵国杰", "陈杰"),
    ("晋开", "丁"),
    ("科耐达", "乙"),
    ("平凡凡", "丙"),
    ("岚逸蓝", "某某甲"),
    ("无庂", "某某乙"),
]
# 注意：'甲方单位'里含'甲'，替换顺序已保证长串先行


def clean(text):
    if not isinstance(text, str):
        return text
    for a, b in PAIRS:
        text = text.replace(a, b)
    return text


def walk(obj):
    if isinstance(obj, dict):
        return {k: walk(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [walk(v) for v in obj]
    if isinstance(obj, str):
        return clean(obj)
    return obj


def main():
    for name in ("chats.json", "people.json", "items.json"):
        src = os.path.join(SRC, name)
        if not os.path.exists(src):
            print("跳过（源不存在）：", name)
            continue
        with io.open(src, encoding="utf-8-sig") as f:
            data = json.load(f)
        out = walk(data)
        with io.open(os.path.join(DST, name), "w", encoding="utf-8", newline="") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print("脱敏完成：", name)


if __name__ == "__main__":
    main()

