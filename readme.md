## 最完善的 iOS Shadowrocket规则

### 试更新公告

由于原作者 [h2y](https://github.com/h2y) 已停止维护 [Shadowrocket-ADBlock-Rules](https://github.com/h2y/Shadowrocket-ADBlock-Rules)，Shadowrocket 再无划分如此细致精美的规则。因此我决定用自己有限的能力和技术对该项目以个人的理解进行更新与维护。**所有规则都会在每天北京时间 07:00 触发构建，验证通过后发布。**

### 写在前面 —— 请保护好自己

谷歌中英文的搜索体验都优于百度，而刷美剧、ins 追星、去推特看看特朗普也都挺有意思。但是，随着看到的人和事越多，我越发想要在这里说一些话，告诫路过的各位：

**请务必保护好自己** 我们自认为打破了信息的壁垒，其实打破的是保护我们的屏障。因为外网真的存在很多误导性言论，来自各个利益集团对中国网民疯狂洗脑，他们往往还喜欢以平等自由等旗号自称，但仔细想想真的是这样吗？我只知道美国是最善于运用舆论的国家，会结合大数据潜移默化地改变你的观念。如果大家在上网过程中不经意看到了某些观点，务必保留自己独立思考的能力，如果你是一个容易被带偏的人，则建议回到屏障之中。

本规则只提供给大家用于更便捷地学习和工作。如果你是对上述观点持反对意见的极端政治人士，或者已被洗脑，请立即离开，本项目不对你开放。

------------------------------------------------------

[Shadowrocket](https://liguangming.com/Shadowrocket) 的 **DNS Plus** 提供移动版、离线应急版、分离版与完整版。它按域名和 IP 分流，支持广告过滤、国内直连 DNS 和独立的 AI 代理组。配置不包含代理节点，使用前请自行导入节点。

**正在使用手机浏览本页面的用户 [请点击这里](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/) ，查看完整的说明文档。**

**本规则具有以下特点：**

- 自动转换最新版本的 `EasyList`, `EasyList China`, `Peter Lowe 广告和隐私跟踪域名`，`乘风规则` 为 SR 规则，全面去除广告且去除重复；
- 包括自定义的广告过滤规则，针对 iOS 端的网页广告、App 广告和视频广告；
- `apple.cn`、`apple.com.cn` 和 `icloud.com.cn` 优先直连，其他 Apple 服务按 Plus 规则分流。
- 移动版保留本地配置，自动刷新手工分流、广告、GFWList 和国内域名等九份名单。离线应急版内嵌同一批规则。
- **所有发布的规则都会在每天北京时间 07:00 触发构建，验证通过后发布**


DNS Plus 每天同步官方 GFWList，在宽泛直连规则之前匹配。上游例外优先于同一名单内的代理条目，AI、广告和手工规则保持各自优先级。

## 规则列表

| 版本 | 适用场景 | 远程规则集 |
| --- | --- | --- |
| [移动版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns_mobile.conf) · [二维码](figure/sr_cnip_ad_plus_dns_mobile.png) | 日常使用，69 条本地规则中含 22 条核心兜底和 9 条引用 | 8 份规则集和 1 份国内域名集，使用 `rules/v2/` |
| [离线应急版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns_offline.conf) · [二维码](figure/sr_cnip_ad_plus_dns_offline.png) | 独立保存，名单失效或无法下载时切换 | 0 份，所有分流规则内嵌 |
| [分离版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns_split.conf) · [二维码](figure/sr_cnip_ad_plus_dns_split.png) | 兼容原有用户，手工规则内嵌 | 4 份广告和 GFWList 名单，加上 ChinaMaxNoIP Plus，共 5 份 |
| [完整版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns.conf) · [二维码](figure/sr_cnip_ad_plus_dns.png) | 沿用原地址，或作为本地回退副本 | 内嵌广告和 GFWList，仅 ChinaMaxNoIP Plus 远程更新 |

四版采用同一份 [ChinaMaxNoIP Plus 国内域名集](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/rules/china-max-no-ip-plus.list)。它保留 [blackmatrix7 原始域名集](https://github.com/blackmatrix7/ios_rule_script/tree/master/rule/Shadowrocket/ChinaMaxNoIP)的精确域名和后缀，并从 [MetaCubeX GeoSite CN](https://github.com/MetaCubeX/meta-rules-dat/blob/meta/geo/geosite/cn.list) 补入配套规则所覆盖的具体后缀。例如，百度首页、网盘和地图可按 `baidu.com` 直连。关键词和 User-Agent 不作为直连规则下发。广告拦截、AI、手工代理和 GFWList 仍优先匹配。上游许可见 [ChinaMaxNoIP](rules/china-max-no-ip.LICENSE.txt) 和 [MetaCubeX](rules/geosite-cn.LICENSE.txt)。

百度移动页的三台缩略图主机 `t10.baidu.com`、`t11.baidu.com` 和 `t12.baidu.com` 按完整主机名直连。它们的下级域名仍被拦截。同一主机提供的推广图也可能显示。这三条例外写在主配置中，旧版用户需要另存新版才能生效。

移动版的[优先直连名单](rules/v2/priority-direct.list)还包含六个国内服务主机。它们在 DNS 查询前按完整主机名匹配，优先使用阿里和腾讯的直连 DNS。同一域名下的其他主机沿用原有规则。已使用九份远程名单的用户刷新规则集即可，离线版需另存新快照。

Apple 的 `s.mzstatic.com`、`apps.mzstatic.com`、`is1-ssl.mzstatic.com`、`updates.cdn-apple.com`、`swcdn.apple.com` 和 `osxapps.itunes.apple.com` 也通过这份名单直连并优先使用国内 DNS。精确规则覆盖该主机上的所有路径。其他 Apple 主机沿用原规则，包括 iCloud、账号和支付接口。实际下载速度取决于网络和 CDN 缓存。

**旧版迁移**　旧版主配置和名单地址保留。首次迁移需要另存移动版，仅刷新旧名单无法增加新的引用。移动版将百度图片精确例外、AI 域名、海外产品、手工代理及手工广告纳入每日构建。远程规则在主配置内按指定位置匹配，广告域名优先于 TikTok 通用代理。

## 规则使用方法

1. 保留当前可用配置。分别下载移动版与离线应急版，在「配置」中另存为两个独立文件。
2. 通过 URL 导入后在「纯文本编辑」检查两份文件，删除客户端可能补写的 `update-url`，保存后确认文件菜单中不再显示「更新」。分别给 AI 组选择已导入的节点。公开版本不保存用户的选择。
3. 先编译并验证应急版。它没有远程规则引用，仍需已有节点和网络才能访问网站。应急版是构建时的快照，需另存新版才能更新。独立模块、节点订阅和 DNS 不包含在离线名单保证内。
4. 编译移动版，确认「规则集 URL」显示 9/9。全局路由选择「配置」。核对 `api.openai.com` 走 AI，`api-h2.tiktokv.com` 走首页代理，`ads.tiktok.com` 被拒绝，`t10.baidu.com` 直连，`sub.t10.baidu.com` 被拒绝。重新连接后查看日志确认生效。
5. 如果编译失败、名单持续缺失、规则数变为零或实际分流异常，切回已经验证的应急版或旧配置。下载成功并不保证已重新编译，也不能假定更新失败时总能使用之前的缓存。

移动版紧跟在对应引用后保留 3 条百度图片、11 条 AI 和 8 条 TikTok 规则。只要本地规则仍在工作，这些域名在名单缺失时仍有明确策略。其他名单失效可能影响广告拦截和国内分流。新增远程域名可经名单下发，撤销或改动这 22 条本地兜底、调整优先级或变更引用地址则需要更换主配置。

## 如何自动更新

在 iOS 允许后台 App 刷新，在 Shadowrocket 的「设置 → 配置」开启自动后台更新。按[客户端使用指南](https://github.com/LOWERTOP/Shadowrocket/blob/main/README.md#自动更新)，当前本地配置没有 `update-url` 时会刷新其远程资源。可用「编译配置」手动检查。模块、节点订阅各自更新。

不要再用定时快捷指令覆盖本地配置。北京时间 07:00 是计划触发时间，构建、部署和缓存刷新均可能延后。主配置中的 DNS、AI 筛选条件或本地兜底有变化时，请另存新版本，验证后切换。保留更新地址会允许整份文件被替换。

如果出现无法正常跳转 Safari 对 google.cn 的请求的情况，请在每次更新后点击规则后方的ℹ️，点击 HTTPS 解密，将 HTTPS 解密关闭，返回，再开启，即可正常跳转。

## 一些推荐的网站

**[IP111](http://ip111.cn/)**

这是一个很棒的 IP 查询网站，支持同时查询你的境内境外 IP，以及谷歌 IP。

**[hzy的博客](https://hzy.pw/)**

我是一名大学生，沉迷技术无法自拔。这是我的个人博客，会分享一些有趣的东西和自己的观点，欢迎来逛逛~

**[DuckSoft的博客](https://www.ducksoft.site/)**

INTP | Jack of all trades | I use Arch BTW

**[Blog](https://diazepam.cc/)**

一个喜欢生命和阳光的孩子。


## 常见问题

- **上千行的代理规则，会对上网速度产生影响吗？**

> 不会的。
>
> 我之前也认为这是一个每次网络数据包经过都会执行一次的规则文件，逐行匹配规则，所以需要尽可能精简。但后来和 SR 作者交流后发现这是一个误区，SR 在每次加载规则时都会生成一棵搜索树，可以理解为对主机名从后往前的有限状态机 DFA，并不是逐行匹配，并且对每次的匹配结果还有个哈希缓存。
>
> 换句话说，2000 行的规则和 50 行的规则在 SR 中均为同一量级的时间复杂度 O(1)。


- **如何添加自定义规则？**

> 请参阅[自定义规则修改与发布](IOS%20Shadowrocket%20Config/自定义规则修改与发布.md)。有建议或疑问可[反馈问题](#问题反馈)。

- **广告过滤不完全？**

> 该规则并不保证 100% 过滤所有的广告，尤其是视频广告，与网页广告不同的是，优酷等 App 每次升级都有可能更换一次广告策略，因此难以保证其广告屏蔽的实时有效性。而油管广告则不能通过简单的 url 匹配实现完全去广告。

- **外区 Apple Podcasts 无法正常加载** (感谢 [@jesuiseric](https://t.me/jesuiseric))

> 请将 `podcasts.apple.com`、`bookkeeper.itunes.apple.com`、`play.itunes.apple.com`、`xp.apple.com` 加入代理，详见 [#214](https://github.com/DivineEngine/Profiles/issues/214)

- **无法正常跳转 Safari 对 google.cn 的请求**

> 轻击配置 -> 轻击本地文件中正在使用的规则文件后的ℹ️ -> HTTPS 解密 -> 将右上角开关启动 -> 安装证书 -> 允许 -> 打开系统设置 -> 已下载描述文件 -> 安装 -> 输入密码 -> 安装 -> 通用 -> 关于本机 -> 证书信任设置 -> 对刚刚安装的根证书完全信任 即可正常跳转。

## 问题反馈

任何问题欢迎在 [Issues](https://github.com/Johnshall/Shadowrocket-ADBlock-Rules-Forever/issues) 中反馈。

你的反馈会让此规则变得更加完美。

**如何贡献代码？**

代理、AI 和广告规则可以在 [factory 目录](factory/README.md) 修改。直连例外写入 `factory/template/sr_cnip_ad_plus_dns.txt`。**Pull requests 请发送至 build 分支。**

**如何拥有自己的定制化规则？**

点击右上角 Fork，取消勾选`Copy the release branch only`，在自己的仓库开启 Actions 功能即可。


## 捐助

本项目不接受任何形式的捐助，因为自由地上网本来就是大家的权利，没有必要为此付出更多的代价。

但是，作为一个翻墙规则，不可避免的会对网站有所遗漏，需要大家来共同完善，当发现不好用的地方时，请打开 SR 的日志功能，检查一下是哪一个被墙的域名走了直连，或者是哪一个可以直连的域名走了代理。

将需要修改的信息反馈给我，大家的努力会让这个规则越来越完善！


----------------------------------------

## 国内外划分 + 广告 + Plus 代理 + DNS 防泄漏

本配置启用 Shadowrocket None/TUN 兼容模式、私有 IP 应答，并接入 [ChinaMaxNoIP Plus](factory/README.md#chinamaxnoip-来源与校验)。命中国内域名直连规则时优先使用阿里或腾讯 DoH。`always-ip-address = true` 让 Shadowrocket 也解析代理域名，默认和备用的 Cloudflare、Google DoH 地址均带 `#proxy`，随首页当前选择的节点发送查询。

- 直连：社区国内域名集、`.cn` 后缀及 GEOIP,CN 兜底，受前面的手工代理与广告屏蔽规则约束
- 代理：默认代理其余的所有境外网站
- 包含广告过滤
- **Plus 域名强制代理**

本配置包含 `AI` 手动代理组，将 OpenAI / ChatGPT / Claude 的 11 个显式域名交给该组，优先于通用代理与国内域名规则。组内仅列出手机已导入、名称以 `residen-`、`Band` 或 `US-Band` 开头的节点（区分大小写），筛选表达式为 `^(residen-|Band|US-Band)`。在 `AI` 组内手动选择所需节点。本组不添加 `PROXY` 候选，也不筛减首页的节点列表。使用前需确保至少已导入一个匹配名称的节点。公开配置不包含节点凭据，也不会添加住宅节点。住宅或链式节点需要先在客户端配置。

更新主配置时，核对「代理分组」中的 `AI` 选择。只更新远程规则集或首页节点订阅不会调整筛选条件。使用新请求日志确认 OpenAI 和 Claude 的实际出口。

TikTok 的 `tiktokv.com`、`tiktokv.eu`、`tiktokv.us`、`tiktok.com` 及 `tiktokcdn.com`、`tiktokcdn-us.com`、`tiktokcdn-eu.com`、`tiktokrow-cdn.com` 保留在主配置中，具体广告拦截优先。它们和 CapCut 海外域名、`qwen.ai`、`lv-api.ulikecam.com`、`lv-pc-api.ulikecam.com` 的代理例外都在社区国内名单之前。共享 CDN 只能按域名判断。仅凭 GEOIP 判为直连的连接可能已使用默认 DNS 完成查询。国内直连 DNS 解析失败时也可回退到经代理的备用 DoH。

为衔接原 Domestic-DNS 覆盖，保留 `tongyi.aliyun.com` 及其子域名、`document-ai-public-prod.oss-cn-beijing.aliyuncs.com` 两项手工直连例外。其他阿里云域名按前置规则及增强名单匹配。使用其他配置时可参考[国内服务 DNS 模块](IOS%20Shadowrocket%20Config/国内服务DNS模块.md)。

在 Shadowrocket 更新并使用本配置，确认远程 Rule Set URL 已更新后，可关闭 `Domestic-DNS` 并重连。保留模块文件可供其他主配置或回退使用。每日构建保留本 DNS 策略；社区域名内容通过规则集 URL 单独拉取，更新节点订阅不等于更新配置或规则集。验证请同时查看 DNS 与实际连接日志，不能仅凭配置名称或规则匹配判断 App 提速。

[移动版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns_mobile.conf) · [二维码](figure/sr_cnip_ad_plus_dns_mobile.png) · [离线应急版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns_offline.conf) · [二维码](figure/sr_cnip_ad_plus_dns_offline.png)

[分离版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns_split.conf) · [完整版](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/sr_cnip_ad_plus_dns.conf)

![分离版二维码](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/figure/sr_cnip_ad_plus_dns_split.png) ![完整版二维码](https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/figure/sr_cnip_ad_plus_dns.png)


## 鸣谢

- 感谢 [@h2y](https://github.com/h2y) 及所有给予 [Shadowrocket-ADBlock-Rules](https://github.com/h2y/Shadowrocket-ADBlock-Rules) 无私帮助的社区开发者们；
- 感谢懒人规则的建立和维护者们；
- 感谢 [@hfdem](https://github.com/hfdem) 给予我的帮助、肯定与支持！

### 本项目引用
- [gfwlist](https://github.com/gfwlist/gfwlist)
- [Greatfire Analyzer](https://github.com/Loyalsoldier/cn-blocked-domain)
- [乘风广告过滤规则](https://github.com/xinggsf/Adblock-Plus-Rule)
- [EasyList China](https://adblockplus.org/)
- [Peter Lowe 广告和隐私跟踪域名](https://pgl.yoyo.org/)
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script)
- [LOWERTOP/Shadowrocket](https://github.com/LOWERTOP/Shadowrocket)

## Stargazers over time

[![Stargazers over time](https://starchart.cc/Johnshall/Shadowrocket-ADBlock-Rules-Forever.svg)](https://starchart.cc/Johnshall/Shadowrocket-ADBlock-Rules-Forever)
