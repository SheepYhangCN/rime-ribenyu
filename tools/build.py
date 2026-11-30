"""一条命令构建 rime-ribenyu 的全部词库与 Lua 词表。

用法：
  python tools/build.py              # 全量构建
  python tools/build.py --core       # 只出高频词（部署更快）
  python tools/build.py --limit 3000 --out build/test  # 抽样构建（必须指定 --out）
"""
import argparse
import os
import re
import sys

import alias
import emit
import jmdict
import pinyin
import romaji
import unihan

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

KATA = re.compile(r"^[\u30a0-\u30ff\u30fc]+$")
ASCII_WORD = re.compile(r"^[a-z][a-z-]{2,}$")
STOP = {"the", "and", "for", "with", "from", "that", "this", "into", "over", "out"}
LEXICON_WORDS_CAP = 50000
EN_CAP = 15000


def to_hira(text):
    return "".join(chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c for c in text)


def norm_english(s):
    s = re.sub(r"\([^)]*\)", " ", s)
    s = s.split(";")[0].strip().lower()
    s = "".join(c if (c.isascii() and c.isalpha()) or c == "-" else " " for c in s)
    s = "-".join(p for p in s.split() if p)
    s = s.strip("-")
    if len(s) < 3 or len(s) > 20 or s in STOP or "--" in s:
        return ""
    if s.count("-") >= 3:
        return ""
    if not ASCII_WORD.match(s):
        return ""
    return s


def reading_for(e, text):
    """取该表记对应的读音：优先未限定或限定包含它的读音，否则退回第一个。"""
    fallback = e.reb[0] if e.reb else ""
    for reb, restr in zip(e.reb, e.reb_restr):
        if not restr or text in restr:
            return reb
    return fallback


def note_reading(readings, text, code, kana, weight):
    """按 (词形, 编码) 记录读音，同码取权重最高的词条，避免同形异读注错。"""
    kana = to_hira(kana)
    if not kana:
        return
    key = (text, code.replace(" ", ""))
    old = readings.get(key)
    # 同码多读音时取权重最高者；权重相同保留先出现的（JMdict 词条顺序）
    if old is None or weight > old[0]:
        readings[key] = (weight, kana)


def build(limit=None, core=False, out=None):
    out = out or ROOT
    os.makedirs(os.path.join(out, "lua"), exist_ok=True)
    rd = unihan.load()
    alias_table = alias.load()

    py, ro, en = {}, {}, {}            # (text, code) -> weight
    alias_rows = {}                    # (text, code) -> weight（单独成库，避免许可证混入）
    readings = {}                      # (text, code) -> (weight, 假名读音)
    stats = {"entries": 0, "kanji_word": 0, "no_reading": 0, "romaji": 0, "english": 0, "skipped": 0}

    for e in jmdict.iter_entries(limit):
        stats["entries"] += 1
        w = e.weight
        reb0 = e.reb[0] if e.reb else ""

        # 1) 拼音 -> 日文汉字词
        for text in e.keb:
            if not pinyin.has_kanji(text):
                continue
            codes = [" ".join(syl) for syl in pinyin.word_codes(text, rd)]
            extras = []
            for extra in alias_table.get(text, []):
                c = extra.strip()
                if c and len(c.replace(" ", "")) <= 40 and c not in codes:
                    extras.append(c)
            if not codes and not extras:
                stats["no_reading"] += 1
                continue
            stats["kanji_word"] += 1
            for c in codes:
                if len(c.replace(" ", "")) > 40:
                    continue
                key = (text, c)
                if w > py.get(key, 0):
                    py[key] = w
                note_reading(readings, text, c, reading_for(e, text), w)
            for c in extras:
                key = (text, c)
                if w > alias_rows.get(key, 0):
                    alias_rows[key] = w

        # 2) 罗马字 -> 词形
        if reb0:
            text = e.keb[0] if e.keb else reb0
            r0 = reading_for(e, text)
            for c in romaji.variants(r0):
                if len(c) > 40:
                    continue
                key = (text, c)
                if w > ro.get(key, 0):
                    ro[key] = w
                note_reading(readings, text, c, r0, w)
            stats["romaji"] += 1

        # 3) 英文 -> 片假名
        kat = ""
        for cand in e.keb + e.reb:
            if KATA.match(cand):
                kat = cand
                break
        if not kat:
            continue
        codes = []
        for src, lang in e.lsrc:
            if lang == "eng" and src:
                c = norm_english(src)
                if c:
                    codes.append(c)
        for g in e.gloss:
            if len(codes) >= 3:
                break
            c = norm_english(g)
            if c and c not in codes:
                codes.append(c)
        if not codes:
            continue
        stats["english"] += 1
        for c in codes[:3]:
            key = (kat, c)
            if w > en.get(key, 0):
                en[key] = w
            note_reading(readings, kat, c, kat, w)

    if core:
        py = {k: v for k, v in py.items() if v >= 400}
        ro = {k: v for k, v in ro.items() if v >= 400}
        en = {k: v for k, v in en.items() if v >= 400}
        alias_rows = {k: v for k, v in alias_rows.items() if v >= 400}

    n_alias = emit.write_dict(os.path.join(out, "ribenyu_alias.dict.yaml"), "ribenyu_alias",
                              [(t, c, w) for (t, c), w in alias_rows.items()])
    n_py = emit.write_dict(os.path.join(out, "ribenyu.dict.yaml"), "ribenyu",
                           [(t, c, w) for (t, c), w in py.items()],
                           imports=("ribenyu_alias",))
    n_ro = emit.write_dict(os.path.join(out, "ribenyu_romaji.dict.yaml"), "ribenyu_romaji",
                           [(t, c, w) for (t, c), w in ro.items()])
    n_en = emit.write_dict(os.path.join(out, "ribenyu_en.dict.yaml"), "ribenyu_en",
                           [(t, c, w) for (t, c), w in en.items()])

    # 4) Lua 词表（受规模上限约束）
    def top_codes(table, cap, per_code, compact=False):
        norm = (lambda c: c.replace(" ", "")) if compact else (lambda c: c)
        best = {}
        for (_text, code), w in table.items():
            c = norm(code)
            if w > best.get(c, 0):
                best[c] = w
        keep = {c for c, _ in sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))[:cap]}
        out = {}
        for (text, code), w in table.items():
            c = norm(code)
            if c in keep:
                out.setdefault(c, []).append((text, w))
        for code, lst in out.items():
            lst.sort(key=lambda x: (-x[1], len(x[0]), x[0]))
            out[code] = lst[:per_code]
        return out

    # 补码库是 CC BY-NC-SA，单独成文件；lua 词表只投影 BY-SA 的 py，避免许可证混流。
    words = top_codes(py, LEXICON_WORDS_CAP, 5, compact=True)
    english = top_codes(en, EN_CAP, 2)
    keep = {t for lst in words.values() for t, _ in lst} | {t for lst in english.values() for t, _ in lst}
    # 同一词形所有编码读音一致时压成两列，只有同形异读才逐码记录，控制 lua 体积
    lex_readings = {}
    by_text = {}
    for (text, code), (_w, kana) in readings.items():
        if text in keep:
            by_text.setdefault(text, {})[code] = kana
    for text, codes in by_text.items():
        vals = set(codes.values())
        if len(vals) == 1:
            lex_readings[(text, "")] = vals.pop()
        else:
            for code, kana in codes.items():
                lex_readings[(text, code)] = kana
    n_lex = emit.write_lua(os.path.join(out, "lua", "ribenyu_lexicon.lua"), words, english, lex_readings)
    emit.write_romaji_table(os.path.join(out, "lua", "ribenyu_romaji_table.lua"), romaji.kana_table())

    report = [
        "rime-ribenyu build report",
        "source: JMdict (EDRDG, CC BY-SA 4.0) + Unihan (Unicode, Unicode License)",
        "output mode: %s" % ("core" if core else "full"),
        "entries parsed: %d" % stats["entries"],
        "pinyin rows: %d (from %d kanji words, %d without mandarin reading)"
        % (n_py, stats["kanji_word"], stats["no_reading"]),
        "alias rows: %d (separate NC dict, imported by ribenyu)" % n_alias,
        "romaji rows: %d" % n_ro,
        "english rows: %d (from %d katakana words)" % (n_en, stats["english"]),
        "lexicon lines: %d (words cap %d, english cap %d)" % (n_lex, LEXICON_WORDS_CAP, EN_CAP),
    ]
    with open(os.path.join(out, "build-report.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report))
    return n_py, n_ro, n_en


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--core", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    out = args.out
    if args.limit is not None and not args.out:
        ap.error("--limit 只是抽样自测，请同时用 --out build/test 指定输出目录，避免覆盖仓库里的正式词库")
    out = args.out or ROOT
    build(limit=args.limit, core=args.core, out=out)


if __name__ == "__main__":
    main()
