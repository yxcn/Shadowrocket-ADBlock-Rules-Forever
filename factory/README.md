# 规则文件开发说明

项目只发布 DNS Plus。`build_confs.py` 按顺序读取 `template/sr_head_dns.txt`、`template/sr_cnip_ad_plus_dns.txt` 和 `template/sr_foot.txt`，填入规则后生成根目录的 `sr_cnip_ad_plus_dns.conf`。`publications.py` 会检查配置和二维码，缺少文件或有多余的发布文件都会使构建失败。

## 验证重构前后的配置

在 `factory/` 目录执行 `python3 -B -m unittest discover` 可离线核对规则、辅助工具和 DNS Plus。`test_rebuild.py` 从对照文件读取构建时间，使用当前模板和本地名单在内存中重建配置，逐字节比较所有内容，包括空行、注释和规则顺序。默认对照仓库根目录的 `sr_cnip_ad_plus_dns.conf`。

单独检查一次重构时，先在仓库外保留原版 `sr_cnip_ad_plus_dns.conf`，保持 `resultant/` 和手工名单不变。在 `factory/` 下将 `SR_BASELINE` 指向备份目录即可复核。

```bash
SR_BASELINE=/path/to/previous-release python3 -B -m unittest test_rebuild
```

日常更新用 `./auto_build.sh`。它先运行规则和辅助工具测试，再通过 `bash ./index.sh.bat` 下载广告名单和 GFWList、生成配置。最后校验本轮配置能否重现，生成二维码并运行 `publications.py`。更新上游时请保持 `SR_BASELINE` 未设置，避免拿新名单和旧版订阅比较。

## 手工配置的文件

**直连例外**

在 `template/sr_cnip_ad_plus_dns.txt` 中按匹配顺序编写完整规则。例如 `DOMAIN,fonts.googleapis.com,DIRECT` 只匹配该主机，应放在覆盖它的宽泛规则之前。

**manual_proxy.txt**

列表，手动编写。记录走代理的域名或 IP。

**manual_reject.txt**

列表，手动编写。记录需要屏蔽的域名或 IP。

**manual_ai.txt**

OpenAI / ChatGPT / Claude 的显式域名列表，仅供 `sr_cnip_ad_plus_dns` 使用，生成指向 `AI` 手动组的规则。该组在 `template/sr_head_dns.txt` 定义，使用 `policy-regex-filter=^(residen-|Band|US-Band)` 从客户端已导入的节点中筛选成员，只匹配 `residen-`、`Band` 或 `US-Band` 开头的名称，区分大小写。组内不添加 `PROXY` 或其他不匹配的候选，节点由用户手动选择。筛选条件随生成的远程配置发布，客户端更新配置即可获得，无需在手机上编辑正则。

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
