# 趋势判断工作台 V3

[下载 Windows 版][win-v3] · [下载 Mac 版][mac-v3] · [全部版本](https://github.com/nhovongoc0-max/trend-workbench/releases) · [开发者 DeFi狙击手](https://x.com/bi_9527zx) · [Telegram 社群](https://t.me/jujishou9527)

在电脑上打开一张 K 线图，画趋势线、找中枢、对照不同周期的方向。V3 默认使用「极光脉冲」主题，左下角可以打开独立的 Meme 雷达。主图看盘无需填写密钥。

![V3 极光脉冲主题，主图与多空结构面板](docs/v3-chart-fixture.png)

*上图使用测试行情演示界面，图中的价格和时间仅用于展示。*

| 功能 | 用法 |
| --- | --- |
| 市场导航 | 从加密货币、美股、A 股、港股、大宗商品、期货与永续分类进入，按名称或代码搜索，常看的标的可加入自选。 |
| 看盘和画线 | 在 K 线上叠加分型、笔、线段和中枢。用「画线」添加趋势线、水平线和平行通道，按 Alt+T 快速切换到趋势线。 |
| 多周期复盘 | 对照不同周期已收盘的 K 线、成交量与 MACD。切换做多或做空视角，查看参考区间、止损和两档止盈。结构倾向百分比只描述当前图表的评分，不能用作胜率。 |
| 多空之战 | 在支持逐笔成交的加密现货图表顶部点击「多空之战」，查看当前行情源最近 60 秒的主动买入与卖出。 |
| 本机数据 | 支持导入 OHLCV CSV、导出图表数据。行情覆盖范围与延迟取决于标的、交易时段和数据源。 |

## Meme 雷达

点左下角的 **Meme 雷达**，在「AVE API」中填入自己的 AVE 只读行情 Key，点击「保存 / 测试」。验证通过后选择要看的链，按代币名称、符号或合约地址筛选候选。没有 Key 时仍可打开界面，AVE 扫描会等待授权。

![Meme 雷达首次打开时等待用户授权](docs/v3-radar-no-key.png)

- 发行包不提供共享 Key。雷达在独立的本机进程中运行，使用自己的临时端口。验证和取行情会把 Key 发给 AVE，主图不接收该 Key。
- 验证通过的 Key **以明文保存在本机**。Windows 目录为 `%LOCALAPPDATA%\TrendWorkbenchPublicV3\meme-radar`，Mac 目录为 `~/Library/Application Support/TrendWorkbenchPublicV3/meme-radar`。请勿上传或分享这个目录。在雷达设置点「移除 Key」可清除本机保存的 Key。
- 雷达用于观察市场线索，不连接钱包，请勿填写私钥或助记词。未经核实的风险项会保留待确认状态。

## 下载和使用

V3.0.0 默认中文，可切换英文。请解压到新目录，V3 的本地服务端口和数据目录独立于旧版本。

| 系统 | 打开方式 | 下载 |
| --- | --- | --- |
| Windows 10/11 x64 | 完整解压到可写文件夹，双击「启动工作台.vbs」。 | **[下载 Windows 版（ZIP）][win-v3]** |
| macOS 15 或更高版本，Apple 芯片 | 解压，把「趋势判断工作台.app」拖到「应用程序」后双击。 | **[下载 Mac 版（ZIP）][mac-v3]** |

[win-v3]: https://github.com/nhovongoc0-max/trend-workbench/releases/download/v3.0.0/Trend-Workbench-Windows-x64.zip
[mac-v3]: https://github.com/nhovongoc0-max/trend-workbench/releases/download/v3.0.0/Trend-Workbench-macOS-arm64.zip

**Mac 首次打开。** 本版本采用临时签名，尚未经 Apple 公证。如首次打开时系统提示无法验证开发者，请先确认应用来自本项目的 GitHub 发行页，然后到「系统设置」→「隐私与安全性」，在「趋势判断工作台」的提示旁点「仍要打开」，按系统提示确认。详情见 [Apple 的首次打开说明](https://support.apple.com/zh-cn/102445)。

两个压缩包都包含运行环境。行情通过网络获取，工作台在本机运行，无需 GPT 账号或交易账户。图表只展示分析结果，不提交订单。

**行情断开时**，工作台会按当前网络尝试其他现货来源，保持交易对和报价币一致。电脑可直连，也可沿用 Windows 或 macOS 的系统手动 HTTP/HTTPS 代理。刷新失败时，已经打开的图会保留同一标的、同一周期上次取得的 K 线。网络恢复后可点「刷新行情」。

## 从源码运行

安装 Node.js 24.14.1 和 npm 后，在仓库根目录运行以下命令。

```sh
npm ci --prefix work/chan-market
npm run build --prefix work/chan-market
node outputs/shared/server.mjs
```

浏览器打开 [本机工作台](http://127.0.0.1:43137/)。关掉最后一个页面后，本地服务会自动退出。测试和打包步骤见 [构建说明](work/local-workbench/BUILD.md)。

## 源码与许可

[行情、分析与界面](work/chan-market)及桌面启动程序采用 [Apache License 2.0](LICENSE)。独立的 [Meme 雷达](work/local-workbench/meme-radar) 保留其 [AGPL-3.0-only 许可](work/local-workbench/meme-radar/LICENSE)，桌面包附带雷达可读源码。多空之战录音按各自许可分发，详见 [署名](NOTICE) 和 [录音来源](work/chan-market/public/battle-audio/credits.txt)。
