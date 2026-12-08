# Artiou 中文页 GSC referring URL 组合语言路径 QA（2026-12-08）

只读复核。检查时间 2026-12-08 23:05–23:20（巴黎时间）。线上站点为 `https://www.artiou.com`，HTTP 检查使用 Googlebot UA。对照仓库 `ottozrq/museummaster` 的 main `800dd4a`。本次不修改站点代码。

## 背景

2026-09-07 的 GSC URL Inspection 中，`/zh/` 与 `/zh/paris-museum-guide/` 的 referring URL 含有组合语言路径，形态如 `/zh/news/<slug>/en/fr/`。

2026-09-09 声称写入仓库的 `website/artiou/docs/artiou_zh_referring_url_language_path_qa_2026-09-09.md` 在 GitHub main、已查看的 5 个分支（plans、cursor/*）以及线上 docs 路径中都不存在（线上为 404）。本记录依据 2026-12-08 的线上实测，以及同日只读 GSC URL Inspection（未执行 Request Indexing）。

## 异常 URL 清单与状态

下表为证据中的全部异常组合语言路径及其变体。检查日 2026-12-08。HTTP 均为 404，跳转次数为 0，Location 为空，响应为 nginx 默认 404（162 字节）。主检查记录的 sha256 为 `340c8464c2007ce3`。这些响应没有 canonical，也没有 robots。

| URL | HTTP | 跳转 | canonical | robots | 检查日 |
| --- | --- | --- | --- | --- | --- |
| `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/fr/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/en/fr/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/fr/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/fr` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/fr/en/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/en/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/zh/fr/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/index.html` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/fr/index.html` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/en/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/en/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/fr/zh/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/artiou-newsroom-launch/en/fr/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/news/en/fr/` | 404 | 无 | 无 | 无 | 2026-12-08 |
| `https://www.artiou.com/zh/paris-museum-guide/en/fr/` | 404 | 无 | 无 | 无 | 2026-12-08 |

对应的正常新闻页：`/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/`、`/zh/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/`、`/en/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/` 均为 200、无跳转、canonical 指向自身、robots `noindex,follow,max-image-preview:large`。

## 核心中文页状态

| 页面 | HTTP | 跳转 | canonical | robots | hreflang |
| --- | --- | --- | --- | --- | --- |
| `https://www.artiou.com/zh/` | 200 | 无 | 自身 `https://www.artiou.com/zh/` | `index,follow,max-image-preview:large` | zh-Hans=`/zh/`，en=`/en/`，fr=`/fr/`，x-default=`/en/`（en、fr 首页反向一致） |
| `https://www.artiou.com/zh/paris-museum-guide/` | 200 | 无 | 指向自身 | `index,follow,max-image-preview:large` | zh-Hans、en、fr、x-default 均正确（fr 巴黎页反向一致） |

两页正文与仓库 main 的 sha256 一致，页内没有组合语言路径链接。

## 来源排查

- 仓库：验收扫描 `website/` 下 131 个文本文件，`/<lang>/<lang>/` 出现 0 次。写入本记录前，在当前工作树执行 `grep -rnE '/(en|zh|fr)/(en|zh|fr)/' website/artiou`，无输出（退出码 1）。
- `website/artiou/scripts/build-news.mjs` 的 `buildHreflangLinks` 与 `buildLangLinks` 使用根相对或绝对路径 `/${locale}/news/${slug}/`，语言切换由该函数生成。线上旧新闻页的语言切换同样是 `/zh|en|fr/news/<slug>/`。
- 线上抓取：sitemap 75 个 URL，加上 3 个 news 索引及其链出的站内 news 页，共 797 个页面，全部 200。将 href、src、action 与 JS `location.replace` 按页面 URL 解析为绝对地址后，组合语言路径为 0。
- 线上 `sitemap.xml`：75 个 URL，news 0 个，组合路径 0 个，与仓库 main 逐项一致。
- 语言首页的切换为相对路径 `../en/`、`../fr/`，guide 页为 `../../en/<slug>/`。在各自正常深度下解析结果正确。
- GSC 当前 referring URL（2026-12-08 只读 URL Inspection）：
  - `/zh/`：PASS，Submitted and indexed。Google canonical 与用户 canonical 均为 `/zh/`。lastCrawl 2026-11-25 23:27（巴黎时间）。referringUrls 仍包含 `https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/fr/`，另一条为 sitemap.xml。
  - `/zh/paris-museum-guide/`：PASS，Submitted and indexed，canonical 指向自身。lastCrawl 2026-11-26 03:14（巴黎时间）。referringUrls 为 `/zh/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/`、`/en/paris-museum-guide/`、`/zh/`，其中不含 `…/en/fr/`。
  - 上述两条 `/en/fr/` 异常 URL 本身：URL is unknown to Google。
  - 正常中文新闻 braille、immersion：Excluded by noindex，lastCrawl 在 2026-07。
- 服务器日志本轮未能读取。

## 结论与来源假设

这些组合路径目前只出现在 Google 保留的历史 referring URL 中。线上对应深层路径为 nginx 默认 404，无跳转；797 个已抓取页面没有指向它们的链接。`/zh/` 的 referringUrls 仍保留 braille 文章的 `/en/fr/` 地址。`/zh/paris-museum-guide/` 的当前 referringUrls 为正常地址。按本卡范围，不修改代码。

**假设（本轮没有服务器日志或旧 fallback 配置可以证实）：** 根跳转页 `website/artiou/index.html` 使用相对语言链接。当前为 `<script>location.replace("en/")</script>`，正文有 `<a href="en/">`、`<a href="zh/">`、`<a href="fr/">`，canonical 为 `/en/`。线上 `/index.html` 返回 200，内容与仓库一致。2026-04 的历史版本（`fafabee`、`4f7c618`、`5eda1e6`）为 `location.replace("zh/")`，canonical 为 `/zh/`。线上 `/` 现为 nginx 301 到 `/en/`，根路径本身不执行这段 JS。

若该跳转页曾在某个深层 URL 上以 200 返回，相对解析会拼出：

- 在 `/zh/news/<slug>/` 上，相对 `en/` 解析为 `/zh/news/<slug>/en/`；
- 在 `/zh/news/<slug>/en/` 上，相对 `fr/` 解析为 `/zh/news/<slug>/en/fr/`，同时 JS 的 `en/` 解析为 `…/en/en/`；
- 早期相对 `zh/` 可以把爬虫或链接带到 `/zh/` 一类页面，Google 可能把该深层 URL 记为 `/zh/` 的 referring URL。

当前这些深层路径均为 404，该假设在线上不能复现。

## 复核方法

对每一条异常 URL 取状态码与跳转目标（期望 `404`，`redirect_url` 为空）：

```bash
while IFS= read -r url; do
  printf '%s ' "$url"
  curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' "$url"
done <<'EOF'
https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/fr/
https://www.artiou.com/zh/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/en/fr/
https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/
https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/fr/
https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/fr
https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/fr/en/
https://www.artiou.com/en/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/zh/fr/
https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/index.html
https://www.artiou.com/zh/news/exhibition-the-adventure-of-braille-two-centuries-of-innovations/en/fr/index.html
https://www.artiou.com/zh/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/en/
https://www.artiou.com/en/news/exposition-immersion-dialogue-entre-libert-crative-et-rigueur-scientifiq/fr/zh/
https://www.artiou.com/zh/news/artiou-newsroom-launch/en/fr/
https://www.artiou.com/zh/news/en/fr/
https://www.artiou.com/zh/paris-museum-guide/en/fr/
EOF
```

两条核心中文页的 canonical、robots、hreflang：

```bash
curl -sS https://www.artiou.com/zh/ | tr '\n' ' ' | grep -oE '<link[^>]*(canonical|hreflang)[^>]*>|<meta[^>]*name="robots"[^>]*>' | tr -s ' '
curl -sS https://www.artiou.com/zh/paris-museum-guide/ | tr '\n' ' ' | grep -oE '<link[^>]*(canonical|hreflang)[^>]*>|<meta[^>]*name="robots"[^>]*>' | tr -s ' '
```

仓库内扫描组合语言路径：

```bash
grep -rnE '/(en|zh|fr)/(en|zh|fr)/' website/artiou
```

无匹配时命令无输出，退出码为 1。

仓库已有线上 SEO 冒烟脚本，路径为 `website/artiou/scripts/live-seo-smoke.py`。README 中的调用方式：

```bash
python3 website/artiou/scripts/live-seo-smoke.py
```

2026-12-08 全量结果为 `Live SEO smoke PASSED`，sitemap 75 个 URL（2026-09-09 评论写的是 72，其后新增了中文指南页）。该脚本只在检查失败时逐页输出。

## 观察项（不在本卡范围）

- 无尾斜杠的 URL（`/zh`、`/zh/paris-museum-guide`、`/zh/news/<slug>`）301 到 `http://www.artiou.com:85/…/`，https 降为 http。
- 线上 `/index.html` 返回 200，是 noindex 的跳转壳页，页内为相对语言链接。
- 线上 `/zh/news/` 列出 239 篇，仓库内为 220 篇。生成的 news 被 gitignore，只存在于服务器。这些旧的自动生成文章线上仍为 200、noindex，且不在 sitemap 中。
- 线上 `/zh/news/` 的 robots 为 `noindex,follow`。
