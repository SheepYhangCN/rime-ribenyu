"""汉字词 -> 拼音码（普通话读音连写）。"""
import unihan

MAX_SYLLABLES = 16


def is_kanji(ch):
    o = ord(ch)
    return (0x4E00 <= o <= 0x9FFF      # CJK 统一表意文字
            or 0x3400 <= o <= 0x4DBF   # 扩展 A
            or 0xF900 <= o <= 0xFAFF   # 兼容汉字
            or 0x20000 <= o <= 0x3FFFF # 扩展 B 及以后（含兼容补充）
            or ch == "々")


def has_kanji(text):
    return any(is_kanji(c) and c != "々" for c in text)


def word_codes(text, rd, max_variants=2, max_codes=3):
    """返回按优先级排序的拼音码；每个码是按音节切分的元组，含假名的词条只取汉字部分。"""
    choices = []
    for ch in text:
        if ch == "々":
            if not choices:
                return []
            choices.append(choices[-1][:1])
            continue
        if not is_kanji(ch):
            continue
        rs = rd.char(ch)
        if not rs:
            # 少数日本专用兼容汉字（如 髙 U+FA1F）在 Unihan 里没有普通话读音，
            # 没有任何正字可映射，只能略过该音节，避免整条词从词库里消失。
            continue
        choices.append(rs[:max_variants])
    if not choices or len(choices) > MAX_SYLLABLES:
        return []
    codes = [[]]
    for rs in choices:
        codes = [c + [r] for c in codes for r in rs][:max_codes]
    seen = []
    out = []
    for c in codes:
        key = tuple(c)
        if key not in seen:
            seen.append(key)
            out.append(key)
    return out
