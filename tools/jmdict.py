"""JMdict 解析：词形、读音、频率标签、外来语原词、英文释义。"""
import gzip
import xml.etree.ElementTree as ET

import sources

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# JMdict 频率标签 -> 权重
PRI = {
    "ichi1": 3000, "news1": 2000, "spec1": 800, "spec2": 400,
    "gai1": 600, "gai2": 300, "news2": 300, "ichi2": 200,
}


class Entry:
    __slots__ = ("keb", "keb_pri", "reb", "reb_pri", "reb_restr", "gloss", "lsrc")

    def __init__(self):
        self.keb = []
        self.keb_pri = []
        self.reb = []
        self.reb_pri = []
        self.reb_restr = []   # 与 reb 一一对应：该读音适用的表记列表（空表示不限）
        self.gloss = []
        self.lsrc = []

    @property
    def weight(self):
        best = 100
        for tag in self.keb_pri + self.reb_pri:
            if tag in PRI:
                best = max(best, PRI[tag])
            elif tag.startswith("nf") and tag[2:].isdigit():
                n = int(tag[2:])
                best = max(best, (49 - min(48, n)) * 30)
        return best


def iter_entries(limit=None):
    n = 0
    with gzip.open(sources.fetch("jmdict"), "rb") as f:
        for _event, el in ET.iterparse(f, events=("end",)):
            if el.tag != "entry":
                continue
            e = Entry()
            e.keb = [x.text for x in el.findall("k_ele/keb") if x.text]
            e.keb_pri = [x.text for x in el.findall("k_ele/ke_pri") if x.text]
            e.reb = []
            e.reb_pri = []
            e.reb_restr = []
            for r_ele in el.findall("r_ele"):
                reb = r_ele.findtext("reb")
                if not reb:
                    continue
                e.reb.append(reb)
                for tag in r_ele.findall("re_pri"):
                    if tag.text:
                        e.reb_pri.append(tag.text)
                e.reb_restr.append([x.text for x in r_ele.findall("re_restr") if x.text])
            e.gloss = [x.text for x in el.findall("sense/gloss") if x.text]
            e.lsrc = [(x.text, x.get(XML_LANG) or x.get("lang")) for x in el.findall("sense/lsource") if x.text]
            el.clear()
            yield e
            n += 1
            if limit and n >= limit:
                return
