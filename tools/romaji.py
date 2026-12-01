"""假名 -> 罗马字（赫本式为主，另出长音字面变体与 m 拨音变体）。"""

import re

BASE = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "ゐ": "i", "ゑ": "e", "を": "wo", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
    "ゃ": "ya", "ゅ": "yu", "ょ": "yo", "ゎ": "wa", "ゔ": "vu",
    "ゕ": "ka", "ゖ": "ke", "ー": "-",
}

# 拗音：基字(去 i) + 小字
GLIDE = {"ゃ": "a", "ゅ": "u", "ょ": "o"}
STEM = {"き": "ky", "し": "sh", "ち": "ch", "に": "ny", "ひ": "hy", "み": "my",
        "り": "ry", "ぎ": "gy", "じ": "j", "び": "by", "ぴ": "py", "て": "ty",
        "で": "dy", "ふ": "fy", "う": "w", "ゔ": "v"}

# 扩展片假名（外来语）：基字 + 小写元音，按赫本式拼写，不能由上面的词干规则推出
EXT = {
    ("ふ", "ぁ"): "fa", ("ふ", "ぃ"): "fi", ("ふ", "ぇ"): "fe", ("ふ", "ぉ"): "fo",
    ("う", "ぃ"): "wi", ("う", "ぇ"): "we", ("う", "ぉ"): "wo",
    ("て", "ぃ"): "ti", ("で", "ぃ"): "di",
    ("と", "ぅ"): "tu", ("ど", "ぅ"): "du",
    ("つ", "ぁ"): "tsa", ("つ", "ぃ"): "tsi", ("つ", "ぇ"): "tse", ("つ", "ぉ"): "tso",
    ("し", "ぇ"): "she", ("じ", "ぇ"): "je", ("ち", "ぇ"): "che", ("い", "ぇ"): "ye",
}

KANA = {k: v for k, v in BASE.items()}
for k in list(KANA):
    # 片假名 -> 同一罗马字
    kata = "".join(chr(ord(c) + 0x60) if 0x3041 <= ord(c) <= 0x3096 else c for c in k)
    if kata not in KANA:
        KANA[kata] = KANA[k]


def _to_hira(kana):
    return "".join(chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c for c in kana)


def romanize(kana):
    k = _to_hira(kana)
    out = []
    i = 0
    while i < len(k):
        ch = k[i]
        nxt = k[i + 1] if i + 1 < len(k) else ""
        if ch in ("っ", "ッ"):
            # 促音：后续辅音双写
            if nxt and nxt in KANA:
                r = KANA[nxt]
                out.append("t" if r.startswith("ch") else r[0])
            i += 1
            continue
        if ch == "ー":
            if out and out[-1][-1] in "aiueo":
                out.append(out[-1][-1])
            i += 1
            continue
        if ch == "ゔ" and nxt in ("ぁ", "ぃ", "ぅ", "ぇ", "ぉ"):
            out.append("v" + {"ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o"}[nxt])
            i += 2
            continue
        if (ch, nxt) in EXT:
            out.append(EXT[(ch, nxt)])
            i += 2
            continue
        if ch in STEM and nxt in GLIDE:
            out.append(STEM[ch] + GLIDE[nxt])
            i += 2
            continue
        if ch == "ん":
            if nxt in ("あ", "い", "う", "え", "お", "や", "ゆ", "よ"):
                out.append("n'")
            else:
                out.append("n")
            i += 1
            continue
        if ch in KANA:
            out.append(KANA[ch])
        i += 1
    return "".join(out)


def kana_table():
    """罗马字 -> 假名 对照（仅平假名），供 Lua 端任意罗马字转假名。"""
    rev = {}
    for kana, r in KANA.items():
        if any(0x30A1 <= ord(c) <= 0x30F6 for c in kana) or kana == "ー":
            continue
        rev.setdefault(r, kana)
    for kana, stem in STEM.items():
        if kana in ("う", "ゔ"):
            continue
        for small, vowel in GLIDE.items():
            rev.setdefault(stem + vowel, kana + small)
    # ヴァ行与 wu：不能由 う/ゔ 词干拗音推导，单独补齐
    for roman, kana in (("va", "ゔぁ"), ("vi", "ゔぃ"), ("ve", "ゔぇ"),
                        ("vo", "ゔぉ"), ("wu", "う")):
        rev.setdefault(roman, kana)
    # 扩展片假名：与 romanize 的 EXT 一一对应
    for roman, kana in (("fa", "ふぁ"), ("fi", "ふぃ"), ("fe", "ふぇ"), ("fo", "ふぉ"),
                        ("wi", "うぃ"), ("we", "うぇ"), ("ti", "てぃ"), ("di", "でぃ"),
                        ("tu", "とぅ"), ("du", "どぅ"), ("tsa", "つぁ"), ("tsi", "つぃ"),
                        ("tse", "つぇ"), ("tso", "つぉ"), ("she", "しぇ"), ("je", "じぇ"),
                        ("che", "ちぇ"), ("ye", "いぇ")):
        rev.setdefault(roman, kana)
    return [(r, k) for r, k in rev.items()]


# 传统赫本式在 b/p/m 前把 ん 写作 m（しんぶん -> shimbun、せんぱい -> sempai）。
# 只替换后接 b/p/m 的 n；词尾（ほん -> hon）与 n'（しんい -> shin'i）保持原样。
_NASAL_M = re.compile(r"n(?=[bpm])")


def variants(kana):
    """主码 + 长音字面写法 + m 拨音写法，覆盖三种输入习惯。"""
    main = romanize(kana)
    alt = main.replace("oo", "o-").replace("ou", "o-").replace("uu", "u-").replace("aa", "a-")
    alt = alt.replace("ii", "i-").replace("ee", "e-")
    out = [main, alt]
    for c in (main, alt):
        m = _NASAL_M.sub("m", c)
        if m != c:
            out.append(m)
    return [c for c in dict.fromkeys(out) if c]
