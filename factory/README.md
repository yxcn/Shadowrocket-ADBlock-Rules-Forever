# 规则文件开发说明

同一套模板生成 `sr_cnip_ad_plus_dns.conf` 和 `sr_cnip_ad_plus_dns_split.conf`。完整版内嵌前四份名单，分离版在原位置用 `RULE-SET` 引用它们。两版都用 `DOMAIN-SET` 引用第五份。五份文件均由本项目的 Pages 发布，策略由主配置指定。

| 文件 | 策略 | 顺序 |
| --- | --- | --- |
| `rules/ad-domains.list` | REJECT | 手工广告域名之后，通用代理域名之前 |
| `rules/ad-ip.list` | REJECT | 手工代理网段和手工广告网段之后 |
| `rules/gfw-direct.list` | DIRECT | GFWList 的直连例外优先 |
| `rules/gfw-proxy.list` | PROXY | GFWList 的其他条目，先于国内直连 |
| `rules/china-max-no-ip.list` | DIRECT | GFWList 之后，`.cn`、GEOIP 和 FINAL 之前 |

`build_confs.py` 在同一个去重过程中保留手工条目和下载来源的边界。TikTok 的接口和视频域名随本地主配置保留。分离版不写每日时间戳，单纯刷新名单时无需重新下载主配置。

## 验证构建与发布

在 `factory/` 执行 `python3 -B -m unittest discover` 可离线核对规则、异常输入、发布校验和两版成品。重建测试沿用完整版的时间戳，逐字节对照两个配置及五份名单。默认使用仓库内的文件。也可以在仓库外按原目录结构保存这七个文件，保持 `resultant/` 和手工名单不变后指定对照目录。

```bash
SR_BASELINE=/path/to/previous-release python3 -B -m unittest test_rebuild
```

日常更新运行 `./auto_build.sh`，不要设置 `SR_BASELINE`。脚本先做离线测试，再下载名单、生成配置，运行重建和异常测试，最后生成二维码并校验发布文件。

- 生成前检查关键区段、AI、DNS、直连与最终兜底。完整版至少 50,000 条，分离版至少 500 条，广告域名至少 45,000 条，GFW 代理至少 3,000 条，ChinaMaxNoIP 至少 100,000 条。广告 IP 和 GFW 直连名单均须非空。任一文件的规则数相对工作区原成品减少超过 20% 时中止，请先核实上游变化。
- 按声明位置和策略展开四份 `RULE-SET`，和完整版逐条比对，检查两版的 `DOMAIN-SET` 地址、位置、策略及关键域名的第一条命中。通过后再写入目标文件。两份配置均不写入 `update-url`，客户端通过链接导入后仍须检查。
- Pages 直接读取 `build` 分支，手工推送前应在本地完成校验。工作流在部署后运行 `python3 factory/verify_pages.py --wait 780`。两份配置、五份名单和两个二维码均须在原地址返回 HTTP 200 且 SHA-256 与构建结果一致。
- 验证通过后，Actions 将这九份文件连同 ChinaMaxNoIP 的上游版本标识及许可文本保留 30 天。线上校验失败会标红本次运行，无法撤回已经下发的文件。可从最近一次成功构建的制品或对应 Git 提交恢复，先在本地用已验证的完整版维持分流。回退时还需核对远程名单的版本。

## ChinaMaxNoIP 来源与校验

`index.sh.bat` 调用 `python3 build_confs.py --refresh-china`。构建时先从 GitHub 读取 [blackmatrix7 的原始域名文件](https://github.com/blackmatrix7/ios_rule_script/blob/master/rule/Shadowrocket/ChinaMaxNoIP/ChinaMaxNoIP_Domain.list)的路径、字节数和 Git 对象 ID，再下载原文并核对。保留上游署名、注释、原顺序和前导点，另附[上游许可文本](../rules/china-max-no-ip.LICENSE.txt)。不合并配套的普通规则文件。

表头的 `TOTAL` 包含其他类型的规则。校验按正文统计精确域名和带前导点的后缀，核对 `DOMAIN` 精确域名数，拒绝重复、非法域名及夹带的策略。无参数运行 `build_confs.py` 时只用本地文件，按 `resultant/china-max-no-ip.git-blob` 核对原文。下载失败或校验不通过会中止本轮自动发布，线上保留上一版。客户端能否取到该版本还取决于手机网络和缓存。

## 手工配置的文件

**直连例外**

在 `template/sr_cnip_ad_plus_dns.txt` 中按匹配顺序编写完整规则。例如 `DOMAIN,fonts.googleapis.com,DIRECT` 只匹配该主机，应放在覆盖它的宽泛规则之前。

**manual_proxy.txt**

列表，手动编写。记录走代理的域名或 IP。

**manual_reject.txt**

列表，手动编写。记录需要屏蔽的域名或 IP。

**manual_ai.txt**

OpenAI / ChatGPT / Claude 的显式域名列表，由两版配置共用，生成指向 `AI` 手动组的规则。该组在 `template/sr_head_dns.txt` 定义，使用 `policy-regex-filter=^(residen-|Band|US-Band)` 从客户端已导入的节点中筛选成员，只匹配 `residen-`、`Band` 或 `US-Band` 开头的名称，区分大小写。组内不添加 `PROXY` 或其他不匹配的候选，节点由用户手动选择。筛选条件随生成的远程配置发布，客户端更新配置即可获得，无需在手机上编辑正则。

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
