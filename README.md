# rime-ribenyu（日本语）

一个 Rime 输入方案：**用拼音打日文汉字、用英文打片假名、用罗马字打假名，而且可以混着打**。

- 拼音：`jiankangbaoxian` → 健康保険（候选右侧标假名读音 けんこうほけん）
- 英文：`schedule` → スケジュール，`ice-cream` → アイスクリーム（词典里没有的英文按原样上屏）
- 罗马字：`konnichiha` → こんにちは，`toukyou` → 東京
- 混打：`liuxueshengvisa` → 留学生ビザ，`zailiucard` → 在留カード，`qijianxiandingmenu` → 期間限定メニュー

本仓库只包含**方案文件与生成脚本**，不含任何安装/部署脚本，也不会改动你的 Rime 用户目录。

## 原理

“拼音打日文”不是中译日，而是把日文汉字词按**普通话读音的音节**连写成一个编码：

```
健康保険 → jian kang bao xian → 编码 jiankangbaoxian
```

词库里的编码按音节用空格分隔（`jian kang bao xian`），交给 Rime 自带的 `script_translator` 做音节切分，所以连写、简写、音节边界都由 Rime 处理，Lua 只负责注释与混打。英文词条取自 JMdict 的片假名外来语：优先用 `lsource` 标注的英文原词，数量不足时用英文释义补码（如 パソコン → `personal-computer`、コンビニ → `convenience-store`）。

## 目录结构

```
ribenyu.schema.yaml         方案定义：speller / translator / filter / 标点
ribenyu_en.schema.yaml      依赖方案：只为让部署器编译 ribenyu_en 词典
ribenyu_romaji.schema.yaml  依赖方案：同上，对应罗马字词典
ribenyu.dict.yaml           拼音 → 日文汉字词（约 23 万词条，import_tables 引入补码库）
ribenyu_alias.dict.yaml     人工补码（独立文件、CC BY-NC-SA，默认只有表头）
ribenyu_romaji.dict.yaml    罗马字 → 词形
ribenyu_en.dict.yaml        英文 → 片假名外来语（约 6.3 万行）
lua/ribenyu_kana.lua        罗马字 → 假名（逐音节转换，支持促音、长音、拨音）
lua/ribenyu_mixed.lua       混打：贪心切成“最长拼音前缀 + 最长英文后缀”
lua/ribenyu_reading.lua     给候选加假名读音注释
lua/ribenyu_lexicon.lua     由词库生成的数据投影（混打/注释用）
lua/ribenyu_romaji_table.lua 假名转换表
tools/                      抓取与生成脚本（Python）
data/alias.tsv              人工补码表（code<TAB>词条）
tests/cases.tsv             回归用例
tests/check.py              离线校验脚本（有 lupa 时直接跑真实 Lua）
tests/deploy_check.py       部署后只读自检（文件齐全性、构建产物、日志）
tests/lua_harness.py        用 lupa 执行 lua/ 下 translator/filter 的测试脚手架
build-report.txt            最近一次构建的统计
```

## 安装

1. 安装一个带 **librime-lua** 插件的 Rime 发行版：Windows 用 [Weasel](https://github.com/rime/weasel/releases)（0.16+ 自带），macOS 用鼠须管，Linux 用 ibus-rime / fcitx5-rime。
2. 把以下文件复制到 Rime 用户目录（Windows：`%APPDATA%\Rime`；macOS：`~/Library/Rime`）：
   `ribenyu.schema.yaml`、`ribenyu_en.schema.yaml`、`ribenyu_romaji.schema.yaml`、`ribenyu.dict.yaml`、`ribenyu_alias.dict.yaml`、`ribenyu_romaji.dict.yaml`、`ribenyu_en.dict.yaml`，以及整个 `lua/` 目录（保持目录名为 `lua`）。
   两个 `ribenyu_*.schema.yaml` 是**依赖方案**：它们不出现在方案选单里，作用只是让部署器去编译 `ribenyu_en` / `ribenyu_romaji` 这两本词典，不能漏。
3. 把 `default.custom.yaml.snippet` 里的内容合并进 `default.custom.yaml` 的 `patch` 节点，把 `ribenyu` 加进 `schema_list`。若你已经在用 rime-ice，只需加一行 `- schema: ribenyu`，不要整段覆盖。
4. 重新部署（Weasel：右键托盘图标 →「重新部署」；鼠须管：菜单 →「重新部署」）。首次部署要编译三本词典（约 40 万 + 6 万 + 33 万条），**可能要好几分钟**，中途不要关掉；部署完成后跑一次 `python tests/deploy_check.py` 确认 `build/` 里三本 `table.bin` 都在。
5. 用 `F4` 之类的方式切换到「日本语」，按下面的「用法」冒烟。

本方案不依赖 rime-ice，只用到 Rime 自带的 `default` 预设（标点、按键绑定），因此单独安装也能运行。

> **依赖 librime-lua**：混打、罗马字转假名、读音注释三个功能由 Lua 实现，需要输入法自带 lua 插件（Weasel / 鼠须管 / ibus-rime 的发行版一般已包含）。若插件缺失，这三个 translator 会静默失效，只剩拼音、英文、罗马字的查表功能，日志里通常能看到 `lua_translator` 相关的加载错误。

## 用法

| 输入 | 说明 | 例子 |
| --- | --- | --- |
| 拼音 | 日文汉字词的普通话读音连写；ü 用 `v` | `jiankangbaoxian` → 健康保険，`lvxing` → 旅行 |
| 罗马字 | 平文式/训令式混排，长音可写 `ou`/`oo`（按主码），也可用 `-` 表示长音；Hepburn 的 `tch` 促音（`matchi`）与 `m` 拨音（`shimbun`）同样支持，词库里两种拼法都有编码；扩展片假名按赫本式拼写，`fa`/`fi`/`fe`/`fo`、`wi`/`we`、`ti`/`di`、`tsa`/`tsi`/`tse`/`tso`、`she`/`je`/`che` 等均可直接输入 | `toukyou` → 東京，`ko-hi-` → 珈琲（こーひー），`fan` → ファン，`ti-` → ティー，`shimbun` → 新聞 |
| 英文 | JMdict 外来语的英文来源（`lsource` 原词优先，缺失时用英文释义）；含连字符的词直接按 `-` | `schedule` → スケジュール，`ice-cream` → アイスクリーム |
| 混打 | 最长拼音前缀 + 最长英文后缀，两边都查不到时英文原样上屏 | `liuxueshengvisa` → 留学生ビザ |

方案里**没有声明任何开关**，所以方案选单里只会有「日本语」，不会多出「日文→西文」「。，→.，」这类条目。`ascii_mode` 在运行时依然存在且默认关闭，切换方式：**Shift+Space**（方案里显式绑定）或 **Ctrl+Shift+2**（Rime `default` 预设自带），临时打大写也可以长按左 Shift 走行内输入；标点默认输出 `。，`，`ascii_punct` 保持关闭。

候选列表里，拼音/罗马字命中的词条右侧会显示假名读音；按空格或数字选词，`Esc` 取消。同形异读词按实际编码分别注音（`paichuu` → 白酒 ぱいちゅう，`baijiu` → 白酒 しろざけ），不会把另一个读音标上去。读音注释与混打依赖 `lua/ribenyu_lexicon.lua` 的规模上限（拼音/罗马字取权重最高的 5 万个编码，英文 1.5 万个），超出上限的冷僻词仍能正常打出，只是不带注释、也不参与混打切分。

## 从源码构建

需要 Python 3.9+（开发时用 3.13），仅标准库：

```bash
python tools/sources.py        # 下载 JMdict / Unihan 到 data/cache/
python tools/build.py          # 全量：生成四个 dict + 两个 lua 词表 + build-report.txt
python tools/build.py --core   # 精简模式：四个词库都只保留权重 ≥ 400 的词条
python tools/build.py --limit 20000 --out build   # 小样本构建；--limit 必须配 --out，避免覆盖正式词库
pip install lupa               # 可选：让测试直接执行 lua/ 下的代码
python tests/check.py          # 离线回归：用例命中、读音注释、编码合法性、规模下限
```

构建是确定性的：同样的输入数据与参数两次构建，七个产物（四个 dict、两个 lua 表、report）的 sha256 完全一致。`data/cache/`、`build/` 已被 `.gitignore` 忽略。

## 测试

`tests/cases.tsv` 每行 `kind<TAB>输入<TAB>期望候选<TAB>期望读音`，`kind` 为 `pinyin` / `en` / `romaji` / `mixed` / `kana`。

`tests/check.py` 会解析实际生成的四个词库，检查用例命中、读音注释、编码合法性与规模下限（汉字词 ≥ 12 万、外来语 ≥ 1 万）。装了 `lupa` 时，`mixed` / `kana` 用例与读音注释会直接调用 `lua/` 下的真实代码执行，而不是在 Python 里另写一套模型；没装则混打用例退回等价模型，输出里标注 `SKIP`。

默认不校验候选排序、注释在真实输入法里的渲染效果，以及真实上屏行为——这些需要部署到 Weasel 后人工自检（冒烟四条：`jiankangbaoxian` → 健康保険、`schedule` → スケジュール、`toukyou` → 東京、`liuxueshengvisa` → 留学生ビザ）。

`tests/check.py` 还会静态审计方案文件：lua 引用是否带 `*`、每个 `table_translator@` 的词典是否在 `dependencies` 里且配有依赖方案、方案是否又冒出了多余的 `switches`。

## 部署自检与排错

部署完先跑（只读，不会改动你的 Rime 目录）：

~~~bash
set PYTHONIOENCODING=utf-8
python tests/deploy_check.py                  # 默认扫 %APPDATA%\Rime
python tests/deploy_check.py D:\Rime\user     # 或指定目录
~~~

它会检查：文件是否齐全、`build/` 里的构建产物是否都在且体积正常、已部署的方案里 lua 引用与依赖是否正确，并扫一遍最新的 Weasel 日志。日志里命中已知故障签名**且日志晚于最近一次构建产物**时同样计入失败；日志更旧则只提示、不计入失败（避免拿上一次部署的旧日志误判）。

`build/` 里应有的东西（体积是量级，不是精确值）：

| 文件 | 量级 | 说明 |
| --- | --- | --- |
| `ribenyu.table.bin` | 9MB | 拼音词库 |
| `ribenyu.prism.bin` | 14KB | 拼音音节表，几十 KB 属正常（rime_ice 是 40KB），不要误判为空 |
| `ribenyu.reverse.bin` | 300KB | 反查表 |
| `ribenyu_en.table.bin` | 1–2MB | 英文词库 |
| `ribenyu_romaji.table.bin` | 9–10MB | 罗马字词库 |

三条典型故障（前两条本仓库早期版本都踩过，现在应已消失）：

- 日志 `Lua Compoment of initialize error: ... func type: nil`，随后每次按键 `LuaTranslation::Next error ... attempt to call a nil value`：
  librime-lua 的引用必须写成 `lua_translator@*模块名` / `lua_filter@*模块名`，**带 `*` 才用 `require` 加载**；不带 `*` 会被当成全局变量查找，永远是 nil。
- 日志 `attempt to open non-existent file ...\build\ribenyu_en.table.bin` → `Error loading table for dictionary 'ribenyu_en'`：
  部署器只编译方案自己 `translator/dictionary` 指向的那本词典，其余词典必须由 `schema/dependencies` 里的**依赖方案**带进来（rime-ice 用 `dependencies: [melt_eng, radical_pinyin]` 就是这个原因）。缺 `ribenyu_en.schema.yaml` 或 `dependencies` 少一项，英文/罗马字就一个候选都没有。
- 能打出组合（带下划线）却**没有任何候选**，日志里每次按键都有 `LuaTranslation::Next error ... lua\ribenyu_reading.lua:NN: attempt to call a nil value` 或 `bad argument #N to '?' (string expected, got no value)`：
  lua 组件崩了，filter 产出 0 个候选，表现就是「有组合、无候选」。遍历候选列表要用 `input:iter()`（不是 `env:iter()`），而 `Candidate()` 的参数个数又随 librime-lua 版本而变，所以**改了 `lua/` 就要把整个 `lua/` 目录连同 schema 一起复制过去再重新部署**；只换 schema 不换 lua 会继续崩。

## 许可

- **代码**（`tools/`、`lua/`、schema、测试）：GPL-3.0，见 [LICENSE](LICENSE)。
- **词库数据**：由 JMdict（© EDRDG，CC BY-SA 4.0）与 Unihan 生成，按 CC BY-SA 4.0 分发，不得叠加非商业限制；人工补码表 `data/alias.tsv` 及其产物 `ribenyu_alias.dict.yaml` 为 CC BY-NC-SA 4.0，单独成文件、由 `import_tables` 引入，不改变 BY-SA 词库的授权。完整说明见 [LICENSE-DATA.md](LICENSE-DATA.md)。

## 已知限制

- 只做“词形 + 读音 + 编码”，不做动词变形、敬语、生词本、皮肤。
- 拼音编码取的是普通话读音，多音字可能给出多种编码（如 学校 → `xuexiao` / `xuejiao` / `huaxiao`），但不保证覆盖所有方言/古音读法。
- 词库覆盖取决于 JMdict：词典里没有的词打不出来；英文外来语取自片假名词，编码优先用 `lsource` 英文原词，缺失时回退英文释义（因此会出现 `personal-computer` 这类释义码）。
- 排序依赖权重（JMdict 的 `nf`、`ichi1`、`news1` 等），并非按使用频率精确拟合。
- 片假名长音写作 `-` 的编码需要输入 `-`；键盘上 `-` 已被 speller 占用，不会再输出破折号。
- 少数日本专用兼容汉字（如 U+FA1F 髙）在 Unihan 里没有普通话读音，也没有可映射的正字，编码会略过该音节（如 上髙 → `shang`）；这类词可以改用罗马字输入。
