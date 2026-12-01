"""离线回归：解析已生成词库，审计方案文件，并用 lupa 执行 lua/ 下的真实 translator。

用法：python tests/check.py
Lua 部分需要可选依赖 lupa（pip install lupa）；没有时跳过并在输出标注 SKIP，
混打用例退回 Python 模型（与 Lua 判定保持一致）。
不接触 Rime 运行时，也不修改 Rime 用户目录（%APPDATA%/Rime）。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

MIN_PINYIN = 120000
MIN_ENGLISH = 10000
LUA_REF = re.compile(r"lua_(?:translator|filter)@(\S+)")
# 注释与文档只写当前行为与设计理由；命中下列词即视为更新日志口吻。
CHANGELOG_MARKS = ("修复", "改成", "以前", "原来", "早期版本", "补上",
                   "这次", "上次", "更新记录", "改动记录", "新增了", "不再需要")
STYLE_SKIP = {"ribenyu_lexicon.lua", "ribenyu_romaji_table.lua"}


def load_dict(path):
    rows = {}
    body = False
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("---"):
                body = True
                continue
            if not body:
                continue
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            text, code, weight = parts[0], parts[1].replace(" ", ""), int(parts[2])
            rows.setdefault(code, []).append((text, weight))
    for code in rows:
        rows[code].sort(key=lambda x: (-x[1], x[0]))
    return rows


def load_reading():
    """返回 (词形, 编码) -> 假名读音，与 filter 使用的键一致。"""
    path = os.path.join(ROOT, "lua", "ribenyu_lexicon.lua")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"reading = \[==\[\n(.*?)\n\]==\]", src, re.S)
    table = {}
    if not m:
        return table
    for line in m.group(1).splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0] and parts[1]:
            table[(parts[0], parts[1])] = parts[2]
        elif len(parts) == 2 and parts[0]:
            table[(parts[0], "")] = parts[1]
    return table


def reading_of(table, text, code):
    """先按精确编码取；取不到时，若该词形所有编码读音一致则用之。"""
    got = table.get((text, ""))
    if got is None:
        got = table.get((text, code.replace(" ", "")))
    if got is not None:
        return got
    vals = {v for (t, _c), v in table.items() if t == text}
    return vals.pop() if len(vals) == 1 else None


def load_cases():
    cases = []
    with open(os.path.join(HERE, "cases.tsv"), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            while len(parts) < 4:
                parts.append("")
            cases.append(tuple(parts[:4]))
    return cases


def load_lexicon():
    """读取 lua/ribenyu_lexicon.lua 的投影：与 ribenyu_mixed.lua 看到的数据完全一致。"""
    path = os.path.join(ROOT, "lua", "ribenyu_lexicon.lua")
    with open(path, encoding="utf-8") as f:
        src = f.read()

    def section(name):
        m = re.search(r"\b%s = \[==\[\n(.*?)\n\]==\]" % name, src, re.S)
        return m.group(1) if m else ""

    words, english = {}, {}
    for line in section("words").splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0] and parts[0] not in words:
            words[parts[0]] = parts[1]
    for line in section("english").splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0] and parts[0] not in english:
            english[parts[0]] = parts[1]
    return words, english


def python_mixed(words, english, inp):
    """Lua 不可用时的兜底模型：同一份 lexicon 投影、同样的切分与最多 3 个候选。"""
    out = []
    for cut in range(len(inp) - 2, 1, -1):
        head, tail = inp[:cut], inp[cut:]
        w, e = words.get(head), english.get(tail)
        if w and e and re.match(r"^[a-z]+$", tail):
            out.append(w if w.endswith(e) else w + e)
            if len(out) >= 3:
                break
    return out


def top_blocks(text):
    """按 0 缩进的关键字把 YAML 切成顶层块，避免引入 PyYAML。"""
    blocks, name, cur = {}, None, []
    for raw in text.splitlines():
        if raw and not raw[0].isspace() and not raw.lstrip().startswith("#"):
            if name is not None:
                blocks[name] = cur
            m = re.match(r"^([A-Za-z_][\w-]*):", raw)
            name = m.group(1) if m else None
            cur = []
        elif name is not None:
            cur.append(raw)
    if name is not None:
        blocks[name] = cur
    return blocks


def sub_list(lines, key):
    """取块内 key: 之后、缩进更深的列表项。"""
    for i, raw in enumerate(lines):
        if raw.strip() == key + ":":
            base = len(raw) - len(raw.lstrip())
            out = []
            for nxt in lines[i + 1:]:
                s = nxt.strip()
                if not s or s.startswith("#"):
                    continue
                if not s.startswith("- ") or (len(nxt) - len(nxt.lstrip())) <= base:
                    break
                out.append(s[2:].strip())
            return out
    return []


def sub_value(lines, key):
    """取块内 key: value 的标量值（去掉引号）。"""
    for raw in lines:
        s = raw.strip()
        if s.startswith(key + ":"):
            return s[len(key) + 1:].strip().strip('"').strip("'")
    return None


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def audit_schema(root, failures):
    """审计 ribenyu.schema.yaml：lua 引用写法、依赖方案、开关。

    lua 引用少了 * 会被当成全局变量查找；词典不进依赖方案就不会被编译；
    方案里声明 switches 会让方案选单多出无用项。三者都放进回归。
    """
    path = os.path.join(root, "ribenyu.schema.yaml")
    if not os.path.exists(path):
        failures.append("[schema] 缺少 ribenyu.schema.yaml")
        return 0, 0
    blocks = top_blocks(read_text(path))
    for need in ("schema", "engine", "translator"):
        if need not in blocks:
            failures.append("[schema] 缺少 %s 段" % need)
            return 0, 0

    if sub_value(blocks["schema"], "schema_id") != "ribenyu":
        failures.append("[schema] schema_id 不是 ribenyu")

    if sub_value(blocks["translator"], "dictionary") != "ribenyu":
        failures.append("[schema] translator.dictionary 不是 ribenyu")
    if not os.path.exists(os.path.join(root, "ribenyu.dict.yaml")):
        failures.append("[schema] 缺少 ribenyu.dict.yaml")

    refs = []
    for key in ("translators", "filters"):
        for item in sub_list(blocks["engine"], key):
            refs.extend(m.group(1) for m in LUA_REF.finditer(item))
    if len(refs) != 3:
        failures.append("[schema] lua 组件应为 3 个（kana/mixed/reading），实得 %d" % len(refs))
    for ref in refs:
        if not ref.startswith("*"):
            failures.append("[schema] lua 组件 %r 缺少 *，会被当成全局变量查找" % ref)
        module = ref.lstrip("*")
        if not os.path.exists(os.path.join(root, "lua", module + ".lua")):
            failures.append("[schema] lua 组件 %r 没有对应文件 lua/%s.lua" % (ref, module))

    deps = sub_list(blocks["schema"], "dependencies")
    for dep in deps:
        dep_schema = os.path.join(root, dep + ".schema.yaml")
        if not os.path.exists(dep_schema):
            failures.append("[schema] 依赖 %r 缺少 %s.schema.yaml" % (dep, dep))
            continue
        dblocks = top_blocks(read_text(dep_schema))
        if sub_value(dblocks.get("schema", []), "schema_id") != dep:
            failures.append("[依赖 %s] schema_id 与文件名不一致" % dep)
        ddict = sub_value(dblocks.get("translator", []), "dictionary")
        if ddict != dep:
            failures.append("[依赖 %s] translator.dictionary 应为 %s，实得 %r" % (dep, dep, ddict))
        if not os.path.exists(os.path.join(root, dep + ".dict.yaml")):
            failures.append("[依赖 %s] 缺少 %s.dict.yaml" % (dep, dep))

    for item in sub_list(blocks["engine"], "translators"):
        m = re.match(r"table_translator@(\S+)", item)
        if not m:
            continue
        ns = m.group(1)
        dic = sub_value(blocks.get(ns, []), "dictionary")
        if not dic:
            failures.append("[schema] table_translator@%s 没有 %s 配置块" % (ns, ns))
            continue
        if dic not in deps:
            failures.append("[schema] %r 不在 schema.dependencies 里，部署时不会编译" % dic)
        if not os.path.exists(os.path.join(root, dic + ".dict.yaml")):
            failures.append("[schema] 缺少 %s.dict.yaml" % dic)

    if "switches" in blocks:
        failures.append("[schema] 不声明 switches（方案选单会多出无用项）")
    return len(refs), len(deps)


def audit_comments(root, failures):
    """手写文件里只允许「当前行为 / 设计理由」式注释，不留改动记录。"""
    targets = []
    for name in ("README.md", "LICENSE-DATA.md", "ribenyu.schema.yaml",
                 "ribenyu_en.schema.yaml", "ribenyu_romaji.schema.yaml"):
        path = os.path.join(root, name)
        if os.path.exists(path):
            targets.append(path)
    for sub in ("lua", "tools", "tests"):
        folder = os.path.join(root, sub)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            if name.endswith((".lua", ".py")) and name not in STYLE_SKIP:
                targets.append(os.path.join(folder, name))

    for path in targets:
        if path.endswith(".lua"):
            prefix = "--"
        elif path.endswith((".py", ".yaml")):
            prefix = "#"
        else:
            prefix = ""
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        for number, line in enumerate(read_text(path).splitlines(), 1):
            stripped = line.strip()
            if prefix and not stripped.startswith(prefix):
                continue
            for mark in CHANGELOG_MARKS:
                if mark in stripped:
                    failures.append("[style] %s:%d 注释里有改动记录式表述 %r（%s）"
                                    % (rel, number, mark, stripped[:60]))
                    break
    return len(targets)


def main():
    py = load_dict(os.path.join(ROOT, "ribenyu.dict.yaml"))
    alias_path = os.path.join(ROOT, "ribenyu_alias.dict.yaml")
    if os.path.exists(alias_path):
        for code, items in load_dict(alias_path).items():
            merged = py.setdefault(code, [])
            merged.extend(items)
            merged.sort(key=lambda x: (-x[1], x[0]))
    en = load_dict(os.path.join(ROOT, "ribenyu_en.dict.yaml"))
    ro = load_dict(os.path.join(ROOT, "ribenyu_romaji.dict.yaml"))
    reading = load_reading()

    lua = None
    lua_note = ""
    try:
        import lua_harness
        lua = lua_harness.LuaHarness()
    except Exception as exc:  # 缺少 lupa 或 Lua 运行失败
        lua_note = "SKIP Lua 覆盖（%s: %s）" % (exc.__class__.__name__, exc)

    lex_words, lex_en = load_lexicon()
    failures = []
    kana_skipped = 0
    readings_verified = 0
    lua_refs, deps = audit_schema(ROOT, failures)
    style_files = audit_comments(ROOT, failures)

    for kind, inp, expected, expected_reading in load_cases():
        if kind == "kana":
            if lua is None:
                kana_skipped += 1
                continue
            got = [c["text"] for c in lua.translate("ribenyu_kana", inp)]
            if expected not in got:
                failures.append("[kana] %s 未产出 %s（实得 %s）" % (inp, expected, got[:3]))
            continue

        if kind == "mixed":
            if lua is not None:
                cands = lua.translate("ribenyu_mixed", inp)
            else:
                cands = [{"text": t, "comment": None} for t in python_mixed(lex_words, lex_en, inp)]
            got = [c["text"] for c in cands]
            if expected not in got:
                failures.append("[mixed] %s 未切出 %s（实得 %s）" % (inp, expected, got[:3]))
                continue
            if expected_reading and lua is not None:
                comment = next(c["comment"] for c in cands if c["text"] == expected)
                if comment != expected_reading:
                    failures.append("[mixed] %s 注释 %r != %r" % (expected, comment, expected_reading))
                    continue
                readings_verified += 1
            continue

        table = {"pinyin": py, "en": en, "romaji": ro}.get(kind)
        if table is None:
            failures.append("[%s] 未知类型 %s" % (kind, inp))
            continue
        texts = [t for t, _ in table.get(inp, [])]
        if expected not in texts:
            failures.append("[%s] %s 未命中 %s（同码候选 %s）" % (kind, inp, expected, texts[:5]))
            continue
        if not expected_reading:
            continue
        got = reading_of(reading, expected, inp)
        if got != expected_reading:
            failures.append("[%s] %s 读音 %r != %r" % (kind, expected, got, expected_reading))
            continue
        if lua is not None:
            filtered = lua.filter("ribenyu_reading", expected, inp)
            comment = filtered[0]["comment"] if filtered else None
            if comment != expected_reading:
                failures.append("[filter] %s 注释 %r != %r" % (expected, comment, expected_reading))
                continue
        readings_verified += 1

    # 单引号既是编码的一部分（hon'ya），也是合法的分音节符（ch'usheng）：
    # 编码自带单引号的要精确命中，不含单引号的要在用户插引号后仍能命中。
    if lua is not None:
        mismatched = []
        for text, code in sorted((t, c) for (t, c) in reading if c):
            if "'" in code:
                raw = code
            else:
                half = len(code) // 2
                raw = code[:half] + "'" + code[half:]
            filtered = lua.filter("ribenyu_reading", text, raw)
            comment = filtered[0]["comment"] if filtered else None
            if comment != reading[(text, code)]:
                mismatched.append((text, raw, comment, reading[(text, code)]))
        for text, raw, comment, want in mismatched[:3]:
            failures.append("[filter] %s 在输入 %s 下注释 %r != %r" % (text, raw, comment, want))
        if len(mismatched) > 3:
            failures.append("[filter] 另有 %d 个逐码读音取不到注释" % (len(mismatched) - 3))

    def check_codes(table, pattern, name):
        bad = [c for c in table if not re.match(pattern, c)]
        if bad:
            failures.append("[%s] 非法编码 %s（共 %d）" % (name, bad[:5], len(bad)))
        for code, items in table.items():
            seen = set()
            for text, _w in items:
                if not text:
                    failures.append("[%s] 空词条 code=%s" % (name, code))
                if text in seen:
                    failures.append("[%s] 重复词条 %s / %s" % (name, text, code))
                seen.add(text)

    check_codes(py, r"^[a-z]{1,40}$", "pinyin")
    check_codes(en, r"^[a-z][a-z-]{1,19}$", "en")
    check_codes(ro, r"^[a-z'-]{1,40}$", "romaji")

    n_py = sum(len(v) for v in py.values())
    n_en = sum(len(v) for v in en.values())
    if n_py < MIN_PINYIN:
        failures.append("[pinyin] 词条 %d < %d" % (n_py, MIN_PINYIN))
    if n_en < MIN_ENGLISH:
        failures.append("[en] 词条 %d < %d" % (n_en, MIN_ENGLISH))

    print("pinyin rows=%d codes=%d" % (n_py, len(py)))
    print("english rows=%d codes=%d" % (n_en, len(en)))
    print("romaji rows=%d codes=%d" % (sum(len(v) for v in ro.values()), len(ro)))
    print("reading entries=%d, lexicon codes=%d/%d" % (len(reading), len(lex_words), len(lex_en)))
    print("schema audit: lua refs=%d dependencies=%d switches=none" % (lua_refs, deps))
    print("style audit: no changelog comments (%d files)" % style_files)
    if lua is None:
        print(lua_note)
    else:
        print("lua: executed (ribenyu_mixed / ribenyu_kana / ribenyu_reading)")
    print("readings verified=%d, kana skipped=%d, mixed model=%s"
          % (readings_verified, kana_skipped, "lua" if lua else "python"))
    for f in failures:
        print("FAIL " + f)
    if failures:
        print("\n%d 项失败" % len(failures))
        return 1
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
