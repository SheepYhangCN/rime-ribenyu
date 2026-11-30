"""下载并缓存第三方数据源（不入库，缓存在 data/cache/）。"""
import hashlib
import os
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(ROOT, "data", "cache")

SOURCES = {
    "jmdict": "http://ftp.edrdg.org/pub/Nihongo/JMdict_e.gz",
    "unihan": "https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip",
}

UA = {"User-Agent": "rime-ribenyu-build/0.1 (+https://github.com/)"}


def _path(name):
    return os.path.join(CACHE, os.path.basename(SOURCES[name]))


def fetch(name):
    os.makedirs(CACHE, exist_ok=True)
    path = _path(name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    url = SOURCES[name]
    print(f"[sources] downloading {url}", file=sys.stderr)
    req = urllib.request.Request(url, headers=UA)
    tmp = path + ".part"
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, path)
    print(f"[sources] {path} {os.path.getsize(path)} bytes", file=sys.stderr)
    return path


def unihan_member(member="Unihan_Readings.txt"):
    """从 Unihan.zip 中取出某个成员文件的内容（bytes）。"""
    with zipfile.ZipFile(fetch("unihan")) as z:
        return z.read(member)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None):
    """下载并打印各数据源的路径、大小与 sha256（已缓存则跳过下载）。"""
    names = (argv if argv is not None else sys.argv[1:]) or list(SOURCES)
    unknown = [n for n in names if n not in SOURCES]
    if unknown:
        print(f"[sources] unknown source: {', '.join(unknown)}; choose from {', '.join(SOURCES)}", file=sys.stderr)
        return 2
    for name in names:
        path = fetch(name)
        print(f"{name}\t{path}\t{os.path.getsize(path)}\t{sha256(path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
