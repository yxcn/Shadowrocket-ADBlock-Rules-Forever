# 规则文件开发说明

同一套模板生成四种配置。原有的两版为 `sr_cnip_ad_plus_dns.conf` 和 `sr_cnip_ad_plus_dns_split.conf`。完整版内嵌前四份名单，分离版在原位置用 `RULE-SET` 引用它们。两版都用 `DOMAIN-SET` 引用第五份。五份文件均由本项目的 Pages 发布，策略由主配置指定。

| 文件 | 策略 | 顺序 |
| --- | --- | --- |
| `rules/ad-domains.list` | REJECT | 手工广告域名之后，通用代理域名之前 |
| `rules/ad-ip.list` | REJECT | 手工代理网段和手工广告网段之后 |
| `rules/gfw-direct.list` | DIRECT | GFWList 的直连例外优先 |
| `rules/gfw-proxy.list` | PROXY | GFWList 的其他条目，先于国内直连 |
| `rules/china-max-no-ip-plus.list` | DIRECT | GFWList 之后，`.cn`、GEOIP 和 FINAL 之前 |

`build_confs.py` 在同一个去重过程中保留手工条目和下载来源的边界。TikTok 的接口和视频域名随本地主配置保留。分离版不写每日时间戳，单纯刷新名单时无需重新下载主配置。

## 移动版与离线应急版

`mobile.py` 从已去重的完整版依次提取相邻的同策略规则，不把隔着其他策略的条目合并。移动版 `sr_cnip_ad_plus_dns_mobile.conf` 在对应位置保留 9 条引用、22 条核心规则与 38 条其他本地规则。无需改变兼容版及其下载地址。

| `rules/v2/` 下的文件 | 策略 | 规则来源 |
| --- | --- | --- |
| `priority-direct.list` | DIRECT | 三台百度图片主机、六台国内服务主机和六台 Apple 静态资源与下载主机，均精确匹配 |
| `ai.list` | AI | `manual_ai.txt` |
| `ad-domains.list` | REJECT | 手工和上游广告域名 |
| `overseas-apps.list` | PROXY | 模板中的 TikTok、CapCut 和其他海外产品，排在广告域名后 |
| `manual-proxy.list` | PROXY | 两份手工代理源及 AMP 规则，包括域名、关键词和 IP 段 |
| `ad-ip.list` | REJECT | 手工及上游广告 IP，保留手工代理网段的优先级 |
| `gfw-direct.list` | DIRECT | GFWList 例外 |
| `gfw-proxy.list` | PROXY | GFWList 其余条目及紧随其后的代理例外 |
| `china-max-no-ip-plus.list` | DIRECT | 与已验证的增强域名集逐字节相同 |

新增域名应编辑原始规则源。移动版从三份名单中提取 `GUARDS` 指定的 3 条百度图片、11 条 AI 和 8 条 TikTok 规则，紧跟对应引用。新增远程条目不改变这些兜底。删除或更改兜底须显式调整校验并重新导入本地配置。改变策略块的顺序或本地规则数量时，构建会停止，需先复核优先级和客户端迁移。

离线应急版 `sr_cnip_ad_plus_dns_offline.conf` 将国内名单的普通主机转为 `DOMAIN`，前导点条目转为 `DOMAIN-SUFFIX`，跳过已被前序规则完全覆盖的域名。它不含远程规则引用。两种新版只在确认前一行已经拒绝同一网络时，才去掉三条带主机位的重复 CIDR。兼容版保留原始拼写。

## 验证构建与发布

每天构建时，`test_mobile.py` 读取 `routing-cases.json`，核对移动版与离线版的首条命中结果。其他配置也可复用这份公开域名样本。检查覆盖 AI 专属域名、视频资源、国内直连、广告拦截、跨境例外和误命中关键词的反例。

在 `factory/` 执行 `python3 -B -m unittest discover` 可离线核对规则、异常输入、发布校验和四版成品。重建测试沿用完整版的时间戳，逐字节对照四版配置、两组共 14 份活动名单、原版国内名单和 `factory/resultant/china-supplement.json`。默认使用仓库内的文件。也可在仓库外按原目录结构保存这些文件，用相同构建输入指定对照目录。

```bash
SR_BASELINE=/path/to/previous-release python3 -B -m unittest test_rebuild
```

日常更新运行 `./auto_build.sh`，不要设置 `SR_BASELINE`。脚本先做离线测试，再下载名单、生成配置，运行重建和异常测试，最后生成二维码并校验发布文件。

- 生成前检查关键区段、AI、DNS、直连与最终兜底。完整版至少 50,000 条，分离版至少 500 条，广告域名至少 45,000 条，GFW 代理至少 3,000 条，ChinaMaxNoIP 至少 100,000 条。广告 IP 和 GFW 直连名单均须非空。任一文件的规则数相对工作区原成品减少超过 20% 时中止，请先核实上游变化。
- 按声明位置和策略展开四份 `RULE-SET`，和完整版逐条比对，检查两版的 `DOMAIN-SET` 地址、位置、策略及关键域名的第一条命中。通过后再写入目标文件。四份配置均不写入 `update-url`，客户端通过链接导入后仍须检查。
- 移动版必须为 69 条。按允许的规则类型、条数及位置校验八份规则集，逐条剔除已核实的冗余兜底后展开，对照规范化的完整版。离线版须与国内名单内嵌结果一致且至少 15 万条。离线测试覆盖 512 种名单缺失组合下的核心域名匹配，无法模拟手机客户端编译失败或缓存被替换。
- Pages 直接读取 `build` 分支，手工推送前应在本地完成校验。工作流在部署后运行 `python3 factory/verify_pages.py --wait 780`。四份配置、14 份活动名单、一个兼容旧版的原始名单和四个二维码均须在原地址返回 HTTP 200 且 SHA-256 与构建结果一致。
- 验证通过后，Actions 将这 23 份文件连同两份版本标识、补全依据和两份上游许可文本保留 30 天。线上校验失败会标红本次运行，无法撤回已经下发的文件。可从最近一次成功构建的制品或对应 Git 提交恢复，先在本地用已验证的完整版维持分流。回退时还需核对远程名单的版本。

## ChinaMaxNoIP 来源与校验

每日构建运行 `python3 build_confs.py --refresh-china`。只有两版配置及全部名单通过校验，才会写入成品并进入后续发布步骤。

1. 从 [blackmatrix7 的同一个目录快照](https://github.com/blackmatrix7/ios_rule_script/tree/master/rule/Shadowrocket/ChinaMaxNoIP)读取两个 Git 对象 ID 和字节数。下载 `ChinaMaxNoIP_Domain.list` 及配套的 `ChinaMaxNoIP.list`，逐个核对，检查两份表头、正文类型计数和总数。旧版 `rules/china-max-no-ip.list` 继续逐字节保留纯域名集原文。
2. 核验 [MetaCubeX GeoSite CN](https://github.com/MetaCubeX/meta-rules-dat/blob/meta/geo/geosite/cn.list) 原文的字节数、Git 对象 ID 和每条记录的格式。只有 `+.` 后缀经小写去重后参与计数和交集计算。精确主机只校验格式，不扩展为后缀。交集仅保留配套关键词命中或配套后缀明确列出的多标签域名。忽略 User-Agent、单标签顶级域和任意子串直连。已有 `.cn` 规则保持原位。
3. 保留原域名集的精确匹配和前导点语义。按父域优先顺序过滤已有后缀、手工例外、广告、AI 和 GFWList 覆盖的项，只在 `rules/china-max-no-ip-plus.list` 中追加剩余后缀。两个配置只引用这份增强名单。上游许可见 [ChinaMaxNoIP](../rules/china-max-no-ip.LICENSE.txt) 和 [MetaCubeX](../rules/geosite-cn.LICENSE.txt)。
4. GeoSite CN 也须达到 10 万条。交集为空、较上次减少超过 20% 或超过上次的两倍时停止发布。复核上游后再调整基准。按首条命中检查百度、支付宝、淘宝、B 站和微博等国内域名直连，百度日本站、B 站海外版与 TikTok 走代理，AI 和广告规则仍优先。Stripe 和含 `baidu` 的无关域名应留给后续规则判断。
5. `resultant/china-supplement.json` 保存三份源文件的 Git 对象 ID、配套文件内容、GeoSite CN 数量和交集。离线运行 `python3 build_confs.py` 时，先用两份 `.git-blob` 验证原始域名集和补全依据，再用本地规则重算增强名单。恢复时使用同一版本的文件。客户端的下载与缓存状态仍需单独检查。

## 手工配置的文件

**直连例外**

在 `template/sr_cnip_ad_plus_dns.txt` 中按匹配顺序编写完整规则。例如 `DOMAIN,fonts.googleapis.com,DIRECT` 只匹配该主机，应放在覆盖它的宽泛规则之前。

百度移动页使用 `t10.baidu.com`、`t11.baidu.com` 和 `t12.baidu.com` 加载缩略图。模板对这三台主机使用精确的 `DOMAIN` 直连规则，保留 `manual_reject.txt` 中的后缀拦截。发布前按首条命中验证三台主机直连、各自下级域名仍被拒绝，并核对 `hm.baidu.com` 和 `mobads.baidu.com` 的拦截。

同一模板中六条国内服务规则也使用 `DOMAIN`，让客户端在查询 IP 前确定直连并优先使用 `direct-dns-server`。移动版只从 `rules/v2/priority-direct.list` 加载这六条。它们不增加本地兜底，也不放行父域、同级主机或下级域名。测试分别检查远程规则来源、匹配范围、直连 DNS 和离线版。

Apple 静态资源与下载也只在该名单中增加精确规则。商店图片主机 `is1-ssl.mzstatic.com` 的规则不覆盖其他图片主机。保留 `manual-proxy.list` 中的 `apple.com`、`icloud.com`、`cdn-apple.com` 和 `mzstatic.com` 后缀。若只有优先直连名单不可用，六个主机会按原后缀走代理。移动版和离线版都要核对下级域名、账号、支付、证书、iCloud 和 `ipcdn.apple.com` 等对照主机，防止扩大直连范围。

**manual_proxy.txt**

列表，手动编写。记录走代理的域名或 IP。

**manual_reject.txt**

列表，手动编写。记录需要屏蔽的域名或 IP。

**manual_ai.txt**

OpenAI / ChatGPT / Claude 的显式域名列表，由四版配置共用，生成指向 `AI` 手动组的规则。该组在 `template/sr_head_dns.txt` 定义，使用 `policy-regex-filter=^(residen-|Band|US-Band)` 从客户端已导入的节点中筛选成员，只匹配 `residen-`、`Band` 或 `US-Band` 开头的名称，区分大小写。组内不添加 `PROXY` 或其他不匹配的候选，节点由用户手动选择。筛选条件随生成的远程配置发布，客户端更新配置即可获得，无需在手机上编辑正则。

**manual_proxy_plus.txt**

`{{manual_ai}}` 放在通用规则之前。生成 `{{manual_proxy_plus_without_ai}}` 时会从 `manual_proxy_plus.txt` 排除已交给 AI 组的域名。公开配置不保存私人节点或凭据。

## 代码及自动生成的文件

**共享下载和手动工具**

广告名单和 APNIC 工具共用 `scanner.py` 的下载重试逻辑。手动检测域名时，`scan` 先请求带 `www.` 的主机，连接失败时再请求裸域名。两次都失败才归入代理名单，收到 HTTP 错误状态也算可达。`chnroutes.py` 只输出符合条件的 APNIC 记录。日常构建不运行这两项手动检测。

**resultant/ad.list**

广告列表，由 `ad.py` 自动生成。包括所有需要屏蔽的广告服务器的域名和 IP。

**ad.py**

脚本，从指定的 Adblock Rule 中提取广告服务器的域名和 IP 至 `ad.list` 文件。合并各来源后统一处理全域 `@@` 例外，按完整域名标签匹配。若父域屏蔽会覆盖已放行的子域，则略去该父域屏蔽，其他明确列出的兄弟域名仍可屏蔽。带路径、协议、端口或 `$domain` 等条件的例外无法用整域列表表达，生成时跳过。这些行为可在 `factory/` 下运行 `python3 test_ad.py` 离线核对。

-----------------------------------

**resultant/gfw.list**

每日从官方 `gfwlist/gfwlist` 下载 AutoProxy 列表，由 `gfwlist.py` 生成带策略的 Shadowrocket 规则。DNS Plus 在手工规则和广告拦截之后、宽泛直连名单之前嵌入该文件。块内先匹配上游 `@@` 例外（DIRECT），再匹配代理条目。

域名锚点转换为域名后缀；裸主机名保守地限制为精确匹配。协议、路径、通配符和正则表达式保留为 URL 规则。HTTPS 路径规则依赖客户端能看到相应 URL。转换遇到不支持的语法会中止本次构建。旧手工 GFW 补充名单及第三方来源不参与现行发布。

### DNS Plus 的匹配顺序

`sr_cnip_ad_plus_dns` 优先保留明确的资源主机和 AI 组，再拦截广告域名，然后匹配通用代理域名。广告 IP 段保留在手工代理网段之后。共享 CDN 只拦截列表指定的子域。Google 的字体、下载等资源使用精确直连，`www.gstatic.com`、`cdn.ampproject.org`、`imasdk.googleapis.com` 仍走代理。

`dns_rules.py` 只移除被更早的域名规则完全覆盖的条目。精确主机不会覆盖后续同名后缀或子域名。原始 GFWList 保留不变，发布检查会比较去重后的规则块并检查关键域名的首个匹配结果。可在 factory 下运行 `python3 test_dns_rules.py`，生成配置后运行 `python3 publications.py`。
