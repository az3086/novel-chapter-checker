# novel-chapter-checker

中文网文章节发布前检查工具。零依赖，Python 3.10+ 即可运行。

长篇连载写到几百章之后，最容易翻车的不是文笔，而是机械错误：
章节标题和前面重名、章节号跳号或重复、某一章字数明显不够、
整段文字复制粘贴到两章里、平台屏蔽词混进正文。
这个工具在上传之前把这些一次性扫出来。

*A dependency-free pre-publish checker for Chinese web-novel chapters:
duplicate titles, missing or duplicated chapter numbers, chapter length
windows, repeated paragraphs, and a user-supplied block list.*

## 检查项

- **标题重复**：两章同名（忽略空白差异）
- **章节号重复 / 缺失**：如有第1、3章但缺第2章
- **字数窗口**：每章正文字数（去空白、不含标题行）是否在设定范围内
- **重复段落**：同一段落（默认 ≥30 字）出现在不同章节
- **屏蔽词**：按你自己的词表扫描正文和标题，报告出现次数
- 章节号支持阿拉伯数字和中文数字（`第12章`、`第一百二十三章` 都可以）
- 文件编码支持 UTF-8 和 GB18030

## 使用

不需要安装，直接在仓库目录运行：

```bash
PYTHONPATH=src python3 -m novel_chapter_checker 章节目录 \
  --min-chars 2000 --max-chars 2200 \
  --banned-words examples/banned-words.txt
```

也可以用 pip 安装后使用命令：

```bash
pip install .
novel-chapter-checker 章节目录 --min-chars 2000 --max-chars 2200
```

章节文件约定：每章一个 `.txt` 文件，第一行是标题，格式如
`第12章 雨夜`；没有标题行时从文件名解析，如 `第12章-雨夜.txt`。

### 参数

| 参数 | 说明 |
| --- | --- |
| `path` | 章节文件，或存放 `.txt` 章节的目录（默认递归子目录） |
| `--min-chars N` | 每章正文字数下限，0 表示不检查 |
| `--max-chars N` | 每章正文字数上限，0 表示不检查 |
| `--banned-words FILE` | 屏蔽词表，一行一个词，`#` 开头为注释 |
| `--duplicate-paragraph-min N` | 重复段落最小长度，默认 30，0 表示关闭 |
| `--no-recursive` | 只检查目录第一层 |
| `--json` | 以 JSON 输出报告，方便接进自己的发布脚本 |

退出码：检查通过为 `0`，发现问题为 `1`，路径错误为 `2`，
可以直接放进发布前的脚本或 CI 里卡住有问题的稿件。

### 示例

```bash
PYTHONPATH=src python3 -m novel_chapter_checker examples/chapters
```

## 开发

```bash
python3 -m unittest discover -s tests -v
```

## 许可证

MIT，见 [LICENSE](LICENSE)。
