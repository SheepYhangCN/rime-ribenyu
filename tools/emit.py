"""把内存中的词条写成 Rime 词库、Lua 词表与构建报告（输出确定性）。"""
import os

DICT_HEADER = """# Rime dictionary: {name}
# 由 tools/build.py 生成，请勿手工编辑；重新生成见 README。
---
name: {name}
version: "0.1.0"
sort: by_weight
use_preset_vocabulary: false
{imports}columns:
  - text
  - code
  - weight
...
"""

LUA_HEADER = """-- 由 tools/build.py 生成，请勿手工编辑。
-- 供 ribenyu_mixed / ribenyu_kana / ribenyu_reading 读取的紧凑词表。
return {{
  words = [==[
{words}
]==],
  english = [==[
{english}
]==],
  reading = [==[
{reading}
]==],
}}
"""


def write_dict(path, name, rows, imports=()):
    """rows: iterable of (text, code, weight)；按 code/权重 稳定排序。

    imports: 需要 import_tables 引入的其它词库名（用于把不同授权的词库分文件存放）。
    """
    rows = sorted(rows, key=lambda r: (r[1], -r[2], r[0]))
    imports_s = ""
    if imports:
        imports_s = "import_tables:\n" + "".join("  - %s\n" % n for n in imports)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(DICT_HEADER.format(name=name, imports=imports_s))
        for text, code, weight in rows:
            f.write("%s\t%s\t%d\n" % (text, code, weight))
    return len(rows)


def write_romaji_table(path, pairs):
    """romaji -> kana 对照表，供 ribenyu_kana.lua 做任意罗马字转假名。"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("-- 由 tools/build.py 生成，请勿手工编辑。\n")
        f.write("return [==[\n%s\n]==]\n" % "\n".join("%s\t%s" % p for p in sorted(pairs)))


def write_lua(path, words, english, reading):
    """words: code->rows 列表；english 同；reading: (text, code)->读音。"""
    def dump_words(d):
        lines = []
        for code in sorted(d):
            for text, w in d[code]:
                lines.append("%s\t%s\t%d" % (code, text, w))
        return "\n".join(lines)

    words_s = dump_words(words)
    english_s = dump_words(english)
    reading_lines = []
    for t, c in sorted(reading):
        if c:
            reading_lines.append("%s\t%s\t%s" % (t, c, reading[(t, c)]))
        else:
            reading_lines.append("%s\t%s" % (t, reading[(t, c)]))
    reading_s = "\n".join(reading_lines)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(LUA_HEADER.format(words=words_s, english=english_s, reading=reading_s))
    return len(words_s.splitlines()) + len(english_s.splitlines()) + len(reading_s.splitlines())
