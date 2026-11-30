"""人工补码表：code<TAB>text（编码在前、词条在后），用于中文习惯读音、异体读不出来的词。

编码按音节用空格分隔，例如 zai liu；ü 写 v。
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(os.path.dirname(HERE), "data", "alias.tsv")


def load(path=PATH):
    table = {}
    if not os.path.exists(path):
        return table
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            code, text = parts[0].strip(), parts[1].strip()
            if not code or not text:
                continue
            table.setdefault(text, [])
            if code not in table[text]:
                table[text].append(code)
    return table
