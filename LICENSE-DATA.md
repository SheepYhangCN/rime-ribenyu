# 数据来源与许可

本仓库的**代码**（tools/、lua/、schema、测试）以 GPL-3.0 授权，见 [LICENSE](LICENSE)。
**词库数据**按来源分别授权，详见下文；分发本仓库或由它生成的词库时，请一并保留本文件与署名。

## JMdict（主体词库）

- 来源：JMdict，© Electronic Dictionary Research and Development Group (EDRDG)。
- 许可：Creative Commons Attribution-ShareAlike 4.0 International（CC BY-SA 4.0）。
- 项目主页：<https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project>
- 许可全文：<https://creativecommons.org/licenses/by-sa/4.0/legalcode>

由 JMdict 抽取并转换得到的以下文件属于 JMdict 的演绎作品，**以 CC BY-SA 4.0 分发**：

- `ribenyu.dict.yaml`（拼音 → 日文汉字词）
- `ribenyu_romaji.dict.yaml`（罗马字 → 词形）
- `ribenyu_en.dict.yaml`（英文 → 片假名外来语）
- `lua/ribenyu_lexicon.lua`、`lua/ribenyu_romaji_table.lua`（上述数据的紧凑投影）

CC BY-SA 4.0 要求：署名、注明是否修改、以相同许可分发演绎作品。**不得**对这些文件叠加非商业（NC）或其它附加限制——这与其 ShareAlike 条款冲突。因此本仓库没有把 NC 许可施加在 JMdict 派生文件上。

## Unihan（读音表）

- 来源：Unicode Han Database (Unihan)，© Unicode, Inc.
- 许可：Unicode License v3（<https://www.unicode.org/license.txt>）。
- 用途：构建时读取 `kMandarin` / `kHanyuPinyin` 等字段，得到汉字的普通话读音。构建产物中的读音由其派生，随上述词库一并分发。

## 人工补码表（data/alias.tsv）

- 许可：CC BY-NC-SA 4.0（由项目作者指定），适用于 `data/alias.tsv` 与构建产物 `ribenyu_alias.dict.yaml`。
- 内容：仅含人工整理的「编码 → 词条」补充，不含从 JMdict 复制的数据。
- **单独成库**：这些条目不会写进 `ribenyu.dict.yaml`，而是生成独立的 `ribenyu_alias.dict.yaml`，由 `ribenyu.dict.yaml` 的 `import_tables` 在部署时合并。因此 BY-SA 词库里不含 NC 内容，两种授权可以各自成立。
- 同理，`lua/ribenyu_lexicon.lua` 只投影 JMdict 派生词条，不包含补码条目（代价是补码词不参与混打切分）。
- 若要在商业场景使用，删除 `ribenyu_alias.dict.yaml` 与 `data/alias.tsv`、去掉 `ribenyu.dict.yaml` 里的 `import_tables` 后重建即可，其余词库不受影响。

## 生成脚本与构建

- `tools/` 下的抓取、解析、生成脚本以 GPL-3.0 授权。
- 构建过程只读取 `data/cache/` 中的上游数据并写出仓库内的词库文件，不修改任何第三方词典文件。

## 署名建议

若你在产品中分发本方案的词库，建议在「关于」页保留：

> 词库基于 JMdict（© EDRDG，CC BY-SA 4.0）与 Unicode Unihan 数据生成，由 rime-ribenyu 转换。
