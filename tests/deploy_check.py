r"""部署后只读自检：确认 Rime 用户目录里本方案的文件齐全、词典确实被编译。

用法：
    python tests/deploy_check.py            # 自动找 %APPDATA%\Rime
    python tests/deploy_check.py D:\Rime    # 指定别的用户目录
    python tests/deploy_check.py --log-dir D:\Temp\rime.weasel

只读：不写、不改、不部署，也不启动输入法。退出码 0 表示全部通过，1 表示有问题。
Windows 控制台如出现乱码，先 set PYTHONIOENCODING=utf-8。
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import check  # 复用方案静态审计（lua 引用、依赖、开关）

# 部署后必须存在的文件：(相对路径, 说明)
REQUIRED = [
    ("ribenyu.schema.yaml", "方案"),
    ("ribenyu.dict.yaml", "拼音词库"),
    ("ribenyu_alias.dict.yaml", "补码词库"),
    ("ribenyu_en.dict.yaml", "英文词库"),
    ("ribenyu_romaji.dict.yaml", "罗马字词库"),
    ("ribenyu_en.schema.yaml", "依赖方案（英文）"),
    ("ribenyu_romaji.schema.yaml", "依赖方案（罗马字）"),
    ("lua/ribenyu_kana.lua", "lua 组件"),
    ("lua/ribenyu_mixed.lua", "lua 组件"),
    ("lua/ribenyu_reading.lua", "lua 组件"),
    ("lua/ribenyu_lexicon.lua", "lua 词表"),
    ("lua/ribenyu_romaji_table.lua", "lua 罗马字表"),
]

# build/ 里的产物：(文件名, 最小体积, 缺失时的解释)
BUILT = [
    ("ribenyu.table.bin", 2 * 1024 * 1024, "拼音词库没有编译"),
    ("ribenyu.prism.bin", 1024, "拼音音节表没有生成"),
    ("ribenyu.reverse.bin", 16 * 1024, "反查表没有生成（可忽略，仅影响反查）"),
    ("ribenyu_en.table.bin", 200 * 1024, "英文词库没有编译：确认 ribenyu_en.schema.yaml 已复制，"
                                        "且 ribenyu.schema.yaml 的 dependencies 里有 ribenyu_en"),
    ("ribenyu_romaji.table.bin", 1024 * 1024, "罗马字词库没有编译：确认 ribenyu_romaji.schema.yaml 已复制，"
                                             "且 ribenyu.schema.yaml 的 dependencies 里有 ribenyu_romaji"),
]

# 日志里的典型故障签名：(子串, 结论)
SIGNATURES = [
    ("func type: nil", "lua 组件没有被加载：schema 里的 lua_*@ 引用缺少 *，或输入法没有 librime-lua 插件"),
    ("LuaTranslation::Next error", "同上：lua 组件初始化失败后每次按键都会报这个"),
    ("non-existent file", "有构建产物缺失：看上面 build/ 的检查项，重新部署"),
    ("Error loading table for dictionary", "词典文件没有编译出来：同上"),
    ("module not found", "lua 模块找不到：lua/ 目录名或文件不全"),
]


def default_user_dir():
    appdata = os.environ.get("APPDATA")
    if appdata:
        return os.path.join(appdata, "Rime")
    mac = os.path.join(os.path.expanduser("~"), "Library", "Rime")
    if os.path.isdir(mac):
        return mac
    return os.path.join(os.path.expanduser("~"), ".config", "ibus", "rime")


def human(n):
    if n >= 1024 * 1024:
        return "%.1fMB" % (n / 1024.0 / 1024.0)
    return "%dKB" % max(1, n // 1024)


def check_files(root, failures):
    ok = 0
    for rel, what in REQUIRED:
        path = os.path.join(root, rel.replace("/", os.sep))
        if os.path.exists(path):
            ok += 1
        else:
            failures.append("缺少 %s（%s）" % (rel, what))
    print("文件: %d/%d 就位" % (ok, len(REQUIRED)))
    return ok == len(REQUIRED)


def check_build(root, failures):
    build = os.path.join(root, "build")
    if not os.path.isdir(build):
        failures.append("缺少 build/ 目录：还没有部署过，先「重新部署」一次")
        return
    for name, min_size, why in BUILT:
        path = os.path.join(build, name)
        if not os.path.exists(path):
            failures.append("build/%s 缺失 —— %s" % (name, why))
            continue
        size = os.path.getsize(path)
        if size < min_size:
            failures.append("build/%s 只有 %s，明显偏小 —— %s" % (name, human(size), why))
        else:
            print("build/%-28s %s" % (name, human(size)))


def newest_log(log_dir):
    if not log_dir or not os.path.isdir(log_dir):
        return None
    logs = glob.glob(os.path.join(log_dir, "*.log"))
    if not logs:
        return None
    return max(logs, key=os.path.getmtime)


def scan_log(path, tail_bytes=512 * 1024):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - tail_bytes))
        data = f.read()
    return data.decode("utf-8", "replace")


def build_stamp(root):
    """build/ 里最新产物的 mtime，用来判断日志是否属于最近这一次部署。"""
    build = os.path.join(root, "build")
    if not os.path.isdir(build):
        return 0.0
    stamps = []
    for name in os.listdir(build):
        path = os.path.join(build, name)
        if os.path.isfile(path):
            stamps.append(os.path.getmtime(path))
    return max(stamps) if stamps else 0.0


def report_log(log_dir, stamp, failures):
    path = newest_log(log_dir)
    if not path:
        print("日志: 未找到（跳过；用 --log-dir 指定）")
        return
    text = scan_log(path)
    hits = []
    for needle, advice in SIGNATURES:
        count = text.count(needle)
        if count:
            hits.append((count, needle, advice))
    print("日志: %s" % path)
    if not hits:
        print("最近日志里没有已知故障签名。")
        return
    stale = os.path.getmtime(path) < stamp
    print("最近日志里出现过：")
    for count, needle, advice in hits:
        print("  %d× %s\n    → %s" % (count, needle, advice))
    if stale:
        print("  但这份日志早于 build/ 里最新的产物，可能还没覆盖到本次部署；"
              "若刚部署过仍没有新日志，说明部署没跑起来。")
        return
    for count, needle, advice in hits:
        failures.append("日志里仍有 %d× %s —— 部署后 lua/词典仍没加载起来" % (count, needle))


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    log_dir = os.path.join(os.environ.get("TEMP", "/tmp"), "rime.weasel")
    if "--log-dir" in argv:
        idx = argv.index("--log-dir")
        if idx + 1 < len(argv):
            log_dir = argv[idx + 1]
            args = [a for a in args if a != log_dir]
    root = args[0] if args else default_user_dir()
    root = os.path.abspath(root)

    print("用户目录: %s" % root)
    failures = []
    if not os.path.isdir(root):
        print("目录不存在：%s" % root)
        return 1
    check_files(root, failures)
    check_build(root, failures)
    refs, deps = check.audit_schema(root, failures)
    print("方案审计: lua 组件 %d 个，依赖方案 %d 个" % (refs, deps))
    report_log(log_dir, build_stamp(root), failures)

    for f in failures:
        print("FAIL " + f)
    if failures:
        print("\n%d 项问题：按上面的提示处理后，重新部署再跑一次。" % len(failures))
        return 1
    print("\n部署自检通过。切到「日本语」后可用 jiankangbaoxian / schedule / toukyou 冒烟。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
