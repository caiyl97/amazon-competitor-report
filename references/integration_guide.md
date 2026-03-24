# 通用接入指南（OpenClaw / Dify）

目标：同一套 Skill 在有网/无网环境都可运行。

## 推荐调用协议（统一）
- `mode`: `auto`（优先在线抓取，失败回退 data）
- `asins`: 传 ASIN 列表
- `data`: 可选。无网时必须提供
- `requirements`:
  - `marketplace`: 站点（默认 US）
  - `language`: `zh` 或 `en`
  - `fetcher`: `playwright` 或 `crawlbase`

## Online / Offline 兼容策略
- 有网络能力：
  - `mode=auto`，只传 `asins`
- 无网络能力：
  - `mode=offline`，传 `data`
- 不确定是否有网络：
  - `mode=auto`，同时传 `asins` + `data`

## OpenClaw 调用注意
- 如 OpenClaw 无抓取能力：必须传 `data`。
- 如可运行浏览器自动化：
  - 安装 Playwright 并确保浏览器可用
  - 设置环境变量 `AMZ_FETCHER=playwright`

## Dify 调用注意
- 如 Dify 有浏览器工具或可执行 Playwright：
  - 使用 `AMZ_FETCHER=playwright`
- 若 Dify 仅允许 HTTP 抓取：
  - 使用 `AMZ_FETCHER=crawlbase` 并配置 `CRAWLBASE_TOKEN`/`CRAWLBASE_JS_TOKEN`

## 错误提示标准
- 无数据：`No competitor data available. Provide data or enable online fetching.`
- 在线不可用：`Playwright is not installed in this environment.`
