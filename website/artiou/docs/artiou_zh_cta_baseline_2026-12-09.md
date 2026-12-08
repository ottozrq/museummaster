# 中文 Paris guide 到馆前 CTA 复查基线（2026-12-09）

卡片：[artiou CN][P1] 为中文 Paris guide 建立到馆前 CTA 复查基线。

只读验收，检查时间 2026-12-09 00:05–00:12 CET（Europe/Paris）。对照仓库 `ottozrq/museummaster` 当时的 main `50525f26f1ecf5585d5f9015e0bcd91976f04f5b`（`50525f2`）。没有生产变更：未改站点 HTML、JS 或分析配置。`artiou_zh_cta_baseline_2026-09-09.md` 在全部分支、PR、tag 与 git 历史中都不存在；本文件是可复查的中文入口基线。

## 目标 URL 与 live 状态

2026-12-09 00:11 CET 抓取。00:06 CET 的第一次抓取结果相同。三份响应均为 200，且与 main 上对应文件的 sha256 相同。

| URL | 状态 | 字节 | live sha256 | 与 main 一致 | 仓库文件 | 检查时间 (CET) |
| --- | --- | --- | --- | --- | --- | --- |
| `https://www.artiou.com/zh/` | 200 | 23568 | `c4ef5bb81a919bd4d3a77d5ef80349deb6a28eaab547600f3e67920a1f93ee9c` | 是 | `website/artiou/zh/index.html` | 2026-12-09 00:11:15 |
| `https://www.artiou.com/zh/paris-museum-guide/` | 200 | 44884 | `cc94cab6ecf17b58ab4359932c3fd99f5e2f2167bad35d33271f415fc5ff8fc1` | 是 | `website/artiou/zh/paris-museum-guide/index.html` | 2026-12-09 00:11:16 |
| `https://www.artiou.com/static-site.js` | 200 | 8293 | `5983a32179ddba68ef03d58ee813cd8adf70d075ac02f4106340bbec9d2bfc3d` | 是 | `website/artiou/static-site.js` | 2026-12-09 00:11:16 |

## 中文首屏核对

HTML 抓取时间 2026-12-09 00:11:18 CET。线上与 main 字节相同，下列引文即当时页面正文。

### `/zh/`（`<section class="hero">`）

四条信息都在 hero 内：

- 中国游客：「给中国游客的博物馆 AI 讲解」
- 中文语音：「用拍照识展和中文语音讲解」
- 边走边听：「到馆内打开 App 边走边听」
- 收藏路线：「旅行前收藏路线」；侧卡另有「旅行前收藏路线，离馆后回看喜欢的作品」

> 给中国游客的博物馆 AI 讲解
>
> 不跟团，也能在海外博物馆看懂作品
>
> 艺游 Artiou 用拍照识展和中文语音讲解，帮你在巴黎、伦敦、纽约等海外博物馆里听懂每一件作品：旅行前收藏路线，到馆内打开 App 边走边听。

Hero 按钮：「出发前下载 App」（`#cta-store-top`）、「先看中文指南」（`#cta-secondary`）。

### `/zh/paris-museum-guide/`（`<section class="guide-hero">`）

> 这一页给第一次来巴黎、停留时间有限的中国游客准备：先选对片区，再避开闭馆坑，用中文讲解把重点作品看懂，而不是把行程做成打卡马拉松。

Hero 按钮：「先选适合你的路线」（路线选择 CTA，不是“收藏路线”）、「到馆内听 AI 中文讲解」。

**guide-hero 缺口：**「边走边听」和「收藏路线」不在 guide-hero 内，只出现在首屏之下（below the fold）：

- 第 213 行：「出发前收藏路线」
- 第 222 行：「先收藏本页路线」
- 第 318 行：「到馆内再用中文语音边走边听」
- 第 596 行：「边坐边听、边走边听，或者同一房间里比较两件作品时都适用。」

## 事件与维度

线上 `static-site.js` 与 main 的 sha256 同为 `5983a32179ddba68ef03d58ee813cd8adf70d075ac02f4106340bbec9d2bfc3d`。四个事件名都在脚本中。离线 DOM 模拟（无网络、无 Umami）确认触发元素；两页中文事件的 `language` 均为 `zh-Hans`。

| 事件 | 脚本行 | 模拟中的触发元素 |
| --- | --- | --- |
| `homepage_download_click` | 56 | `/zh/`「出发前下载 App」（`#cta-store-top`）；`/zh/` 的 App Store 链接。`source_page_type=homepage` |
| `guide_download_click` | 57 | 指南页「到馆内听 AI 中文讲解」；指南页的 App Store 链接。`source_page_type=museum_guide` |
| `guide_cta_click` | 178 | 指南页「先选适合你的路线」 |
| `route_selector_click` | 202、212 | 指南页 `<details>` 切换「第一次去巴黎博物馆怎么选？」；`.route-card` 点击（该次模拟发出两次） |

`/zh/` 的「先看中文指南」在同一次模拟中不产生事件。

`getPageContext`（脚本第 39–48 行）字段：`page`、`path`、`page_path`、`source_path`（均为 `location.pathname`）、`source_page_type`、`language`（取 `<html lang>`，否则用 URL 前缀）。另有粗粒度标记 `has_utm_source`、`has_utm_medium`、`has_utm_campaign`。两张中文页上的每次事件都带上 `page` / `path` / `page_path` / `source_path`（等于该页路径）和 `language=zh-Hans`。同一次模拟中 `/en/` 的事件为 `language=en`。模拟时这三个 UTM 标记均为 `0`。

## 指标读回

Umami 的 7 日与 28 日 path、referrer、country、event **未读回**，原因是认证受阻（stated 401 auth blocker）。本基线不填写任何指标数值。

collector 返回 HTTP 200 不计为转化。日后读回时排除 probe / test 流量（含本复核里的 smoke 探测，例如 `nonexistent-growth-audit-test`）。

复查指标（全部 TBD，无数值）：

| 复查指标 | 状态 |
| --- | --- |
| CN visits（中国访问） | TBD |
| `/zh/` 与 `/zh/paris-museum-guide/` 的 PV | TBD |
| CTA / 下载事件 | TBD |
| bounce（跳出） | TBD |
| avg time（平均停留） | TBD |
| Google clicks（Google 点击） | TBD |

## 默认语言

默认语言未改。

- `https://www.artiou.com/` 与 `https://artiou.com/` 均为 301，目标 `https://www.artiou.com/en/`。
- 两张中文页的 `x-default` 指向英文对应页：`/zh/` → `https://www.artiou.com/en/`；`/zh/paris-museum-guide/` → `https://www.artiou.com/en/paris-museum-guide/`。
- 两页 `<html lang>` 为 `zh-Hans`。hreflang 与 canonical 与 main `50525f2` 一致。
- 线上 `/index.html` 为 200、997 字节，sha256 `e1aeb98aedbe6470f8245e3a6902040bfd9464cc1fe945c3ad52f9cf1d731b82`，与 main `website/artiou/index.html` 相同。页内为 `location.replace("en/")`、canonical `/en/`、`noindex,follow`。
- 根默认语言在 `9f5f080`（2026-06-11）由 zh 改为 en，此后未再改。

## 复核方法

在 `ottozrq/museummaster` 仓库根目录执行。脚本真实路径为 `website/artiou/scripts/live-seo-smoke.py`。2026-12-09 约 00:07 CET 与约 00:10 CET 各跑一轮：`--core-only` 与全量（sitemap 75 个 URL）均为 `Live SEO smoke PASSED`，退出码 0。

状态、字节与 sha256（期望见上表）：

```bash
curl -sS -o /tmp/artiou-zh.html -w 'status=%{http_code} bytes=%{size_download}\n' 'https://www.artiou.com/zh/'
sha256sum /tmp/artiou-zh.html website/artiou/zh/index.html

curl -sS -o /tmp/artiou-zh-paris.html -w 'status=%{http_code} bytes=%{size_download}\n' 'https://www.artiou.com/zh/paris-museum-guide/'
sha256sum /tmp/artiou-zh-paris.html website/artiou/zh/paris-museum-guide/index.html

curl -sS -o /tmp/artiou-static-site.js -w 'status=%{http_code} bytes=%{size_download}\n' 'https://www.artiou.com/static-site.js'
sha256sum /tmp/artiou-static-site.js website/artiou/static-site.js
```

首屏引文（`/zh/` 的 grep 也会命中 meta 第 9、31、42 行；指南页 grep 也会命中 hero 第 108、111、112 行，该 hero 为第 102–125 行）：

```bash
grep -n '给中国游客的博物馆 AI 讲解\|用拍照识展和中文语音讲解\|到馆内打开 App 边走边听\|旅行前收藏路线' website/artiou/zh/index.html
grep -n '第一次来巴黎、停留时间有限的中国游客\|用中文讲解把重点作品看懂\|先选适合你的路线\|到馆内听 AI 中文讲解\|出发前收藏路线\|先收藏本页路线\|到馆内再用中文语音边走边听\|边坐边听、边走边听' website/artiou/zh/paris-museum-guide/index.html
```

事件名：

```bash
grep -n 'homepage_download_click\|guide_download_click\|guide_cta_click\|route_selector_click\|getPageContext' website/artiou/static-site.js
```

默认语言与 x-default：

```bash
curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' 'https://www.artiou.com/'
curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' 'https://artiou.com/'
curl -sS -o /tmp/artiou-index.html -w 'status=%{http_code} bytes=%{size_download}\n' 'https://www.artiou.com/index.html'
sha256sum /tmp/artiou-index.html website/artiou/index.html
grep -n 'location.replace\|canonical\|noindex' website/artiou/index.html
curl -sS 'https://www.artiou.com/zh/' | tr '\n' ' ' | sed 's/  */ /g' | grep -oE '<link rel="alternate" hreflang="x-default" [^>]*>'
curl -sS 'https://www.artiou.com/zh/paris-museum-guide/' | tr '\n' ' ' | sed 's/  */ /g' | grep -oE '<link rel="alternate" hreflang="x-default" [^>]*>'
```

线上 SEO 冒烟（仓库根目录，脚本路径 `website/artiou/scripts/live-seo-smoke.py`）：

```bash
python3 website/artiou/scripts/live-seo-smoke.py --core-only
python3 website/artiou/scripts/live-seo-smoke.py
```

第二条不加 `--core-only`，检查 sitemap 中的全部 URL。2026-12-09 为 75 个。

## 观察项

以下为 2026-12-09 00:11:37 CET 记录的范围外事项，本基线不据此改站点。

1. 线上 `/en/` 与 main 的 `en/index.html` 不一致（删除 24 行、增加 32 行）。线上 Last-Modified 为 Mon, 13 Jul 2026 19:46:15 GMT。追踪脚本：仓库为 `src="https://ottozhang.com/umami/tracker"`，线上 `/en/` 为 `src="/umami/tracker"`。
2. Umami tracker 的 src 不一致。线上 `/zh/` 使用相对路径 `/umami/tracker`；线上 `/zh/paris-museum-guide/` 使用绝对地址 `https://ottozhang.com/umami/tracker`。两者都返回 200。该 200 只表示脚本可达，不是转化。
3. 无尾斜杠的 `/zh` 与 `/zh/paris-museum-guide` 301 到 `http://` URL，https 降为 http。记录省略了目标 host 与端口。
4. `/index.html` 返回 200，是 noindex 跳转壳页，与 main 一致。
5. 线上 `/sitemap.xml` 与 main `website/artiou/sitemap.xml` 是同一组 75 个 URL，条目顺序不同。
6. 验收时 `website/artiou/docs/artiou-route-selector-download-funnel-2026-10-24.md` 第 5 行引用不存在的 `artiou_zh_cta_baseline_2026-09-09.md`。该引用现改为本文件。
