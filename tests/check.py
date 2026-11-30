"""离线回归：解析已生成的词库，校验用例命中和词库完整性。

用法：python tests/check.py
不接触 Rime 运行时，也不修改 %APPDATA%\Rime。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

MIN_PINYIN = 120000
MIN_ENGLISH = 10000


def load_dict(path):
    rows = {}
    body = False
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("---"):
                body = True
                continue
            if not body:
                continue
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            text, code, weight = parts[0], parts[1].replace(" ", ""), int(parts[2])
            rows.setdefault(code, []).append((text, weight))
    for code in rows:
        rows[code].sort(key=lambda x: (-x[1], x[0]))
    return rows


def load_reading():
    path = os.path.join(ROOT, "lua", "ribenyu_lexicon.lua")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"reading = \[==\[\n(.*?)\n\]==\]", src, re.S)
    table = {}
    if not m:
        return table
    for line in m.group(1).splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0]:
            table[parts[0]] = parts[1]
    return table


def load_cases():
    cases = []
    with open(os.path.join(HERE, "cases.tsv"), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            while len(parts) < 4:
                parts.append("")
            cases.append(tuple(parts[:4]))
    return cases


def main():
    py = load_dict(os.path.join(ROOT, "ribenyu.dict.yaml"))
    en = load_dict(os.path.join(ROOT, "ribenyu_en.dict.yaml"))
    ro = load_dict(os.path.join(ROOT, "ribenyu_romaji.dict.yaml"))
    reading = load_reading()

    failures = []
    covered = 0
    for kind, inp, expected, expected_reading in load_cases():
        if kind == "mixed":
            hit = ""
            for cut in range(len(inp) - 2, 1, -1):
                head, tail = inp[:cut], inp[cut:]
                if head in py and tail in en:
                    w, e = py[head][0][0], en[tail][0][0]
                    cand = w if (len(e) <= len(w) and w.endswith(e)) else w + e
                    if cand == expected:
                        hit = cand
                        break
            if not hit:
                failures.append(f"[mixed] {inp} 未切出 {expected}")
            continue
        table = {"pinyin": py, "en": en, "romaji": ro}.get(kind)
        if table is None:
            failures.append(f"[{kind}] 未知类型 {inp}")
            continue
        texts = [t for t, _ in table.get(inp, [])]
        if expected not in texts:
            failures.append(f"[{kind}] {inp} 未命中 {expected}（同码候选 {texts[:5]}）")
            continue
        if expected_reading:
            got = reading.get(expected)
            if got != expected_reading:
                failures.append(f"[{kind}] {expected} 读音 {got!r} != {expected_reading!r}")
            else:
                covered += 1

    # 词库完整性
    def check_codes(table, pattern, name):
        bad = [c for c in table if not re.match(pattern, c)]
        if bad:
            failures.append(f"[{name}] 非法编码 {bad[:5]}（共 {len(bad)}）")
        for code, items in table.items():
            seen = set()
            for text, _w in items:
                if not text:
                    failures.append(f"[{name}] 空词条 code={code}")
                if text in seen:
                    failures.append(f"[{name}] 重复词条 {text} / {code}")
                seen.add(text)

    check_codes(py, r"^[a-z]{1,40}$", "pinyin")
    check_codes(en, r"^[a-z][a-z-]{1,19}$", "en")
    check_codes(ro, r"^[a-z'-]{1,40}$", "romaji")

    n_py = sum(len(v) for v in py.values())
    n_en = sum(len(v) for v in en.values())
    if n_py < MIN_PINYIN:
        failures.append(f"[pinyin] 词条 {n_py} < {MIN_PINYIN}")
    if n_en < MIN_ENGLISH:
        failures.append(f"[en] 词条 {n_en} < {MIN_ENGLISH}")

    print(f"pinyin rows={n_py} codes={len(py)}")
    print(f"english rows={n_en} codes={len(en)}")
    print(f"romaji rows={sum(len(v) for v in ro.values())} codes={len(ro)}")
    print(f"reading entries={len(reading)}")
    print(f"cases ok={len(load_cases()) - len([f for f in failures if f.startswith('[')])}, "
          f"readings verified={covered}")
    for f in failures:
        print("FAIL " + f)
    if failures:
        print(f"\n{len(failures)} 项失败")
        return 1
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
