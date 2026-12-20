# 分支更新记录（Fork 独立变更）

本文件按版本时间线记录当前 fork 仓库（`One-Piecs/trend-workbench`，相对上游 `nhovongoc0-max/trend-workbench`）的独立发版改动；历史变更详情见 [CHANGELOG.md](CHANGELOG.md)。

版本号遵循 `<上游基础版本>.<YYYYMMDDHHMM>` 格式（北京时间，如 `3.0.0.202612201930`），与 `One-Piecs/OpenBar` 保持一致。

## 3.0.0.202612202110 (基于上游 v3.0.0)

- **同步上游 V3（`v3.0.0`）**：合入极光脉冲默认主题与仪表组件、15 种主图画线工具、独立 Meme 雷达进程、9 个市场分类（含国内/港股/美股期货、永续与股票代币筛选）及官方港交所 `XHKG` 交易日历。
- **保留并整合 Fork 核心能力**：`longbridge-hub` 多市场接入（美股含盘前/盘后/夜盘、港股及 `cnRealtime` 自动门控 A 股）、WebSocket → SSE `/api/live-stream` 实时推流桥、桌面端多路径 `hub.env` 自动发现、SQLite 按行历史缓存（`history-v2.sqlite`）与后台自选同步、缓存滚动回测、美股盘前/盘后/夜盘图表着色与双时钟坐标轴、可折叠侧栏与 Linux 多地址侦听部署脚本。
- **修复 macOS Meme 雷达离线误报**：修复上游 V3 `radar.mjs` 在 `WKWebView` 因未声明 `scheduler` 触发 `ReferenceError`、导致界面误显示「无法连接 · 本地服务离线」的问题。
- **CI 与 Fork 自动发版流水线**：新增 GitHub Actions `CI`（Ubuntu / Windows 双平台测试与服务校验）与 `Release`（macOS arm64 / Windows x64 并行打包、归档版本核验与 `SHA256SUMS` 发布），配套 `tools/release.sh` 与 `tools/release_meta.py`。
