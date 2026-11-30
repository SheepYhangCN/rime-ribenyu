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
        self.fallback = {}   # 近似异体（仅在主读音缺失时使用）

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
        if not out:
            for vcp in self.fallback.get(cp, ()):
                if vcp in self.km:
                    add(self.km[vcp])
                if vcp in self.hy:
                    for part in self.hy[vcp].split(":", 1)[-1].split(","):
                        add(part)
        if not out:
            # 兼容汉字/扩展区有时没有独立读音，按 NFKC 折回正字再查
            nk = unicodedata.normalize("NFKC", ch)
            if nk != ch and len(nk) == 1:
                return self.char(nk)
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
        target = None
        if field in ("kTraditionalVariant", "kSimplifiedVariant"):
            target = r.variants
        elif field in ("kSemanticVariant", "kZVariant", "kSpoofingVariant"):
            target = r.fallback
        if target is not None:
            target.setdefault(cp, [])
            for v in value.split():
                vcp = v.split("<")[0]
                if vcp not in target[cp]:
                    target[cp].append(vcp)
    return r
