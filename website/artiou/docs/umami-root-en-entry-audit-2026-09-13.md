# Artiou Umami 根路径与 `/en/` 入口审计（2026-09-13）

## 结论

当前生产环境中，`https://www.artiou.com/` 在 HTTP 层返回 `301` 到 `https://www.artiou.com/en/`，因此这次根域名请求不会返回可执行 HTML，也不会执行其中的 Umami tracker。随后到达的 `/en/` 返回 `200` 并执行 tracker；核心报告应将 `/` 视为历史/旧部署入口数据，不能与 `/en/` PV 相加。当前 canonical 不变：英文首页仍 self-canonical 为 `/en/`。

现有 Umami 数值无法完成认证读回：website、stats、path、referrer、country、event metrics 仍需认证；本轮未读取、记录或猜测 token，也未把 collector HTTP 200 当成事件证据。因而不能对当前 7d/28d 的 `/`、`/en/` PV、referrer、bounce、平均停留或 CTA/download 数值作新鲜断言。

## 证据与时间

- 受控公网访问时间：`2026-09-13T09:54:40Z`（UTC）。浏览器访问根域名后最终 URL 为 `https://www.artiou.com/en/`；随后单独访问 `/en/`，最终 pathname 为 `/en/`。
- 根域名：`HTTP 301`，`Location: https://www.artiou.com/en/`，无 HTML pageview 采集机会。
- `/en/`：`HTTP 200`，`Content-Type: text/html; charset=utf-8`，响应 25,293 bytes。
- `https://www.artiou.com/static-site.js`：`HTTP 200`，`application/javascript; charset=utf-8`，8,293 bytes。
- `https://ottozhang.com/umami/tracker`：`HTTP 200`，`application/javascript; charset=UTF-8`，4,595 bytes。
- Umami heartbeat：`HTTP 200`，`{"ok":true}`，服务存活。

## 发送 URL 与 redirect 时机

生产根请求在 nginx HTTP 层先完成 301；浏览器不会收到根路径 HTML，因此根路径页面里的 tracker 不会在这次请求中发送 pageview。Umami tracker 的线上脚本把发送端点解析为 tracker script 所在 origin 的 `/api/send`，并把当前浏览器 URL 作为 payload 的 `url`；`/en/` 页面加载后才具备发送 pageview 的条件。根请求跟随重定向后，唯一可执行页面是 `/en/`，故不应把一次导航解释为两个 pageview。

本地仓库根 `website/artiou/index.html` 仍含 `location.replace("en/")` 和 tracker，是静态兜底/旧入口文件；生产验证以 nginx 301 为准，未修改 canonical 或该入口。

## 认证读回状态与统计口径

本轮未认证请求结果：

- `GET /api/websites/6f206180-48a8-454d-a1af-a8f45fdee150`：`401 Unauthorized`。
- 未带凭据的 stats 路径：未取得可用于报告的窗口数据（返回非成功读回，不能作为统计证据）。
- 因此 2026-09-05—09-12 的既有证据 `/en/` 7 PV、`/` 1 PV，以及 28d `/en/` 31 PV、`/` 5 PV，只能保留为历史观测，不能从本轮未认证请求重新验证。

报告规则：

1. `/en/` 计为当前英文首页入口；`/` 单列为 legacy/root-entry 维度。
2. 核心首页 PV、visits、bounce、平均停留、来源和 CTA/download events 只统计 `/en/`，不把 `/` 加入 `/en/`。
3. 若需要全入口总量，另报 `root + /en/`，明确这是两个 path bucket 的总和，不称为英文首页 PV。
4. 排除 probe/test 流量；不记录 IP、token 或原始敏感查询参数。事件 metrics 仍以认证后的 Umami readback 为准。

## Live SEO 验证

- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**。

- 根域名重定向到 `/en/`；无 redirect self-loop。
- robots sitemap 声明通过。
- sitemap 72 URLs 解析通过。
- 两个缺失路径均返回 404。

本轮只新增分析证据文档，没有网站/前端/SEO/静态资源代码改动，**无需部署**。任务保持 DOING，待恢复 Umami 认证后补读 7d/28d path、referrer、country、stats 与 event metrics，并验证报告分组是否实际不重复计算。

## 2026-09-13 14:00 UTC worker 复查

- `bw status`：`status=locked`；未读取、猜测或写入凭据。
- 公网根路径仍为 `HTTP 301`，`Location: https://www.artiou.com/en/`；`/en/` 为 `HTTP 200`、`text/html; charset=utf-8`、25293 bytes。
- Umami heartbeat 为 `HTTP 200`；website API 及带有效 epoch-millisecond 日期参数的 28d `stats`、`metrics`（path/referrer/country/event）均为 `HTTP 401`，没有新鲜统计或事件读回。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**；本轮无网站代码改动，无需部署。认证 blocker 未解除，继续保留 DOING。

## 2026-09-13 16:03 UTC worker 复查

- 受控 curl：`/` 为 `HTTP 301`、`Location: https://www.artiou.com/en/`；跟随后唯一页面为 `/en/`（`HTTP 200`，25293 bytes）。
- 持久 Chrome 实际访问 `/` 后最终 URL 为 `https://www.artiou.com/en/`；单独访问 `/en/` 后最终 pathname 仍为 `/en/`。
- `static-site.js` 与 Umami tracker 均为 `HTTP 200`（8293/4595 bytes）；heartbeat 为 `HTTP 200`、`{"ok":true}`。
- 不带凭据且带 2026-08-16—2026-09-13 UTC epoch-millisecond 窗口的 `stats`、`metrics`（path/referrer/country/event）均为 `HTTP 401`；没有新鲜 PV、来源、国家、bounce、时长或事件读回。未读取、猜测或记录 token/IP。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**（sitemap 72 URLs、两条缺失路径 404）。本轮无网站/前端/SEO/静态资源代码改动，**无需部署**；认证 blocker 未解除，继续保留 DOING。

## 2026-09-13 22:19 UTC worker 复查

- `bw status`：`status=locked`；未读取、猜测或写入凭据。
- 受控 curl：根路径为 `HTTP 301`、`Location: https://www.artiou.com/en/`、`Content-Length: 178`；`/en/` 为 `HTTP 200`、`text/html; charset=utf-8`、`Content-Length: 25293`。
- 受控浏览器分别访问 `/` 与 `/en/`：两次最终 URL/pathname 均为 `https://www.artiou.com/en/` / `/en/`；没有第二个可执行根页面。
- `/en/` 的 tracker 为同源 `/umami/tracker`，`static-site.js` 为 `/static-site.js`；两者均 `HTTP 200`（tracker 4595 bytes、static-site.js 8293 bytes）。线上 tracker 代码含 `/api/send` 与当前页面 URL payload 字段，支持按最终 `/en/` path 归组的判断。
- Umami `/api/heartbeat` 为 `HTTP 200`、`{"ok":true}`；website、7d/28d `stats` 及 `metrics`（path/referrer/country/event）均 `HTTP 401 Unauthorized`，仍无新鲜 PV、来源、bounce、时长或 CTA/download/raw event readback。未记录 IP/token。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**（sitemap 72 URLs、两条缺失路径 404）。本轮仅更新分析证据文档，**无需部署**；认证 blocker 仍未解除，继续保留 DOING。

## 2026-09-14 00:22 UTC worker 复查

- 受控公网 `curl`：`/` 为 `HTTP 301`、`Location: https://www.artiou.com/en/`、`Content-Length: 178`；`/en/` 为 `HTTP 200`、`Content-Type: text/html; charset=utf-8`、`Content-Length: 25293`。
- 持久浏览器分别打开根域名与 `/en/`：根域名最终到 `/en/`；`/en/` 最终 pathname 仍为 `/en/`。根响应没有可执行页面，故一次根域导航不会先采集 `/` 再采集 `/en/`。
- `/en/` 的线上 tracker 为 `/umami/tracker`，`static-site.js` 为 `/static-site.js`；二者均可读，tracker 使用 `/api/send` 并以当前页面 URL 作为 pageview payload。
- Umami dashboard 页面可打开，但 dashboard API 的 7d（2026-09-05—09-12）与 28d（2026-08-16—09-12）`stats`、`metrics`（path/referrer/country/browser/device）及 `events` 请求均返回 `401 Unauthorized`；页面显示的 0 不作为统计证据。未读取、猜测或记录 token/IP。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**（sitemap 72 URLs、两条缺失路径 404）。本轮仅更新分析证据文档，**无需部署**；认证 blocker 仍未解除，继续保留 DOING。

## 2026-09-14 06:30 UTC worker 复查

- 公网 readback：`/` 为 `301`、`Location: https://www.artiou.com/en/`、178 bytes；`/en/` 为 `200`、25,293 bytes；`/static-site.js` 为 `200`、8,293 bytes；Umami tracker 为 `200`、4,595 bytes。
- 认证 API 复查（以当前 UTC 往前 28 天的 epoch-millisecond 窗口）：website、`stats`、`metrics?type=path`、`events` 均 `401 Unauthorized`；没有新鲜 PV、referrer、country/device、bounce、平均停留或 CTA/download event readback。未读取、猜测或记录 token/IP。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**（sitemap 72 URLs、两条缺失路径 404）。本轮仅更新分析证据文档，**无需部署**；认证 blocker 仍未解除，继续保留 DOING。

## 2026-09-14 08:34 UTC worker 复查

- 公网 readback：根域名 `HTTP 301`，跟随后 `/en/` 为 `HTTP 200`；`/static-site.js`、Umami tracker、heartbeat 分别为 `HTTP 200`（8293、4595、11 bytes）。
- `bw status` 显示 `locked`；website、28d `stats` 与 `metrics?type=path` 的未认证请求均为 `401 Unauthorized`，无新鲜 PV、来源、bounce、平均停留或 CTA/download/raw event readback。未读取、猜测或记录 token/IP。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**（sitemap 72 URLs、两条缺失路径 404）。本轮仅更新分析证据文档，**无需部署**；认证 blocker 仍未解除，继续保留 DOING。

## 2026-09-14 10:37 UTC worker 复查

- 公网 HTTP readback：根路径为 `301`、`Location: https://www.artiou.com/en/`、`Content-Length: 178`；`/en/` 为 `200`、`Content-Type: text/html; charset=utf-8`、`Content-Length: 25293`。
- 持久浏览器受控访问各一次：请求 `/` 最终为 `https://www.artiou.com/en/`，请求 `/en/` 最终仍为 `/en/`；两次页面均只加载同源 `https://www.artiou.com/umami/tracker`。
- 线上 tracker readback：脚本 4,595 bytes，包含 `/api/send` 和 URL payload 字段；因此受控根域名导航不会产生一个独立可执行的 `/` HTML pageview，最终页面按 `/en/` 归组。
- 认证状态：`bw status` 为 `locked`。未认证的 website、28d `stats`、`metrics?type=path`、`events` API 均返回 `401 Unauthorized`；没有新鲜 PV、Google/Bing referrer、country/device、bounce、平均停留或 CTA/download/raw event readback。未记录 IP/token。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**（sitemap 72 URLs、两条缺失路径 404）。本轮仅更新分析证据文档，**无需部署**；认证 blocker 仍未解除，继续保留 DOING。

## 2026-09-14 12:40 UTC worker 收尾复查

- 公网 HTTP readback：根路径为 `301`、`Location: https://www.artiou.com/en/`、178 bytes；`/en/` 为 `200`、`text/html; charset=utf-8`、25293 bytes。
- 持久浏览器各访问一次：根域名最终 URL/pathname 为 `https://www.artiou.com/en/` / `/en/`；直接访问 `/en/` 仍为 `/en/`。最终页面加载的 tracker/static 脚本为同源 `/umami/tracker` 与 `/static-site.js`，没有可执行的根路径 HTML pageview。
- 线上 tracker 为 200、4595 bytes，代码含 `/api/send` 与 `url` payload；heartbeat 为 200、`{"ok":true}`。根路径与 `/en/` 因此应按前述 legacy root-entry 与当前英文首页规则分组，不重复相加。
- `bw status` 为 `locked`；website、stats、path metrics 的未认证请求均为 `401`，无法新增认证后的 7d/28d PV、Google/Bing referrer、country/device、bounce、平均停留或 CTA/download event readback。未读取、猜测或记录 token/IP。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：**PASSED**（sitemap 72 URLs、两条缺失路径 404）。本轮仅更新分析证据文档，**无需部署**；无网站代码变更。

## 2026-09-28 UTC worker 复查

- 受控公网 readback：`https://www.artiou.com/` 为 HTTP 301，Location 指向 `/en/`；`/en/` 为 HTTP 200（25,293 bytes）。
- Umami heartbeat HTTP 200；Bitwarden 状态为 `locked`，未认证 website API 返回 HTTP 401。没有新鲜 7d/28d stats、path、referrer、country/device、bounce、duration 或 CTA/download event metrics；未读取或记录 token/IP。
- `python3 website/artiou/scripts/live-seo-smoke.py --core-only`：PASSED（sitemap 72 URLs、缺失路径 404）。
- 根路径 301 后只执行 `/en/` HTML；`/` 与 `/en/` 不应作为同一导航重复相加。`/` 仅作 legacy/root-entry 单列，首页核心指标按 `/en/` 统计。历史数字不可冒充新鲜 readback。
- 本轮仅更新分析证据文档，无网站可上线代码改动，**无需部署**。认证 blocker 未解除，继续保留 DOING。

## 2026-09-29 09:14 UTC worker 复查

- 公网入口复查：`https://www.artiou.com/` 返回 HTTP 301 并指向 `/en/`；Umami dashboard origin `https://ottozhang.com/umami/` 可访问，tracker/heartbeat 状态沿用服务端点，公开数据不等于认证读回。
- 认证仍受阻：既有本轮状态为 Bitwarden locked；未认证网站 API 以及 7d/28d stats、path/referrer/country/event metrics 返回 HTTP 401。未读取、猜测或记录 token/IP；不使用历史数字替代新鲜统计。
- 入口口径仍成立：根路径在 HTTP 层重定向，核心首页只计最终 `/en/`；`/` 单列为 legacy/root-entry，避免重复计算。
- 根因无法由本机只读公开验证解决，需 Bitwarden 解锁后取得授权再认证读回；没有网站代码改动，无需部署。任务继续保留 DOING。

## 2026-09-29 05:09 UTC worker 复查

- `bw status` 为 `locked`；未读取或记录凭据。
- 公网验证：Umami heartbeat `HTTP 200`；网站根路径 `HTTP 301` 到 `/en/`、`/en/` `HTTP 200`、tracker `HTTP 200`。
- 未认证 website API 返回 `401`；新鲜窗口（7d：2026-09-22 至 2026-09-29；28d：2026-09-01 至 2026-09-29）的 stats 及 path/referrer/country/event metrics 请求均返回 `401`。无本轮可认证统计或事件数据，不沿用历史值冒充读回。
- 入口解释不变：`/` 在 HTTP 层 301 到 `/en/`，单次导航只对最终 `/en/` 加载页面 tracker；分析中将 `/` 单列为 legacy/root-entry，不与 `/en/` 核心 PV 重复相加。CTA/download 事件名仅能由脚本契约确认，事件数值不可读。
- 本轮只更新本分析证据文档，无网站/前端/SEO/静态资源改动，**无需部署**；Bitwarden locked 是认证阻塞，任务保持 DOING。

## Re-check 2026-12-09

- `https://www.artiou.com/` 返回 `301` 到 `https://www.artiou.com/en/`，响应体为 nginx 默认 301 页面（178 bytes）。该响应体没有 script，也没有 tracker。
- `https://artiou.com/` 返回 `301` 到 `https://www.artiou.com/en/`（194-byte 响应体，没有 tracker）。
- `https://www.artiou.com/en/` 返回 `200`（25,293 bytes），self-canonical，`index,follow`。页面加载同源 `/umami/tracker`（4,595 bytes）与 `/static-site.js`（8,293 bytes）。
- tracker 发送的 `url` 为 `location.href`。没有 before-send hook。`static-site.js` 只对事件调用 `umami.track`，从不改写 URL。
- 此前未覆盖的另一种 `/` 来源：`https://www.artiou.com/index.html` 返回 `200`。页面含内联 `location.replace("en/")` 与 defer 的 Umami tracker。访问 `/index.html` 因此可能在跳转前记下一次 pageview，Umami 也可能把 `/index.html` 归一为 `/`。更早的服务器若在根路径直接提供该文件，同样会记下 `/`。仓库 `website/artiou/index.html` 与这一描述一致：内联 `location.replace("en/")`，Umami tracker 为 `defer`。
- `/` 仍出现在后续周报：2026-11-07 周报为 6 PV，2026-11-21 周报为 2 PV。因此 `/` 不只是历史数据。
- 报告口径不变：核心首页指标只统计 `/en/`。`/`（root/index.html 入口）单独列出，不并入 `/en/`。
- 事件指标读回仍需要已认证的 Umami API。未认证的 website/stats 端点返回 `401`。线上 `static-site.js` 仍包含事件名 `homepage_download_click`、`guide_download_click`、`entity_download_click`、`route_selector_click`。仓库 `website/artiou/static-site.js` 中这四个事件名均存在。
