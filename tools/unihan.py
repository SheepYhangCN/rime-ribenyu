"""Unihan 读音与变体：汉字 -> 普通话读音列表（含异体映射）。"""
import unicodedata

import sources

# ü 及其带调形式统一记作 v（rime 拼音习惯）
U_UMLAUT = {"ü": "v", "ǖ": "v", "ǘ": "v", "ǚ": "v", "ǜ": "v", "Ü": "V"}


def clean_pinyin(s):
    out = []
    for ch in s:
        ch = U_UMLAUT.get(ch, ch)
        out.append("".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c)))
    return "".join(out).lower()


def _cp(ch):
    return "U+%04X" % ord(ch)


class Readings:
    def __init__(self):
        self.km = {}
        self.hy = {}
        self.variants = {}

    def char(self, ch):
        """按 km -> hy -> 变体 的顺序给出候选读音（去重）。"""
        cp = _cp(ch)
        out = []

        def add(v):
            v = clean_pinyin(v)
            if v and v.isascii() and v.isalpha() and v not in out:
                out.append(v)

        if cp in self.km:
            add(self.km[cp])
        if cp in self.hy:
            for part in self.hy[cp].split(":", 1)[-1].split(","):
                add(part)
        for vcp in self.variants.get(cp, ()):
            if vcp in self.km:
                add(self.km[vcp])
            if vcp in self.hy:
                for part in self.hy[vcp].split(":", 1)[-1].split(","):
                    add(part)
        return out


def load():
    r = Readings()
    for line in sources.unihan_member("Unihan_Readings.txt").decode("utf-8", "replace").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        cp, field, value = parts[0], parts[1], parts[2]
        if field == "kMandarin":
            r.km[cp] = value.split()[0]
        elif field == "kHanyuPinyin":
            r.hy[cp] = value
    for line in sources.unihan_member("Unihan_Variants.txt").decode("utf-8", "replace").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        cp, field, value = parts[0], parts[1], parts[2]
        if field in ("kTraditionalVariant", "kSimplifiedVariant"):
            r.variants.setdefault(cp, [])
            for v in value.split():
                vcp = v.split("<")[0]
                if vcp not in r.variants[cp]:
                    r.variants[cp].append(vcp)
    return r
