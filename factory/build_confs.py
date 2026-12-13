# -*- coding: utf-8 -*-

import re
import time


from publications import CONFIG_NAMES
from dns_rules import compact


def getRulesStringFromFile(path, kind, excluded=()):
    file = open(path, 'r', encoding='utf-8')
    contents = file.readlines()
    ret = ''

    for content in contents:
        content = content.strip('\r\n')
        if not len(content) or content in excluded:
            continue

        if content.startswith('#'):
            ret += content + '\n'
        else:
            prefix = 'DOMAIN-SUFFIX'
            if re.match(r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}', content):
                prefix = 'IP-CIDR'
                if '/' not in content:
                    content += '/32'
            elif re.match(r'((([0-9A-Fa-f]{1,4}:){7}([0-9A-Fa-f]{1,4}|:))|(([0-9A-Fa-f]{1,4}:){6}(:[0-9A-Fa-f]{1,4}|((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3})|:))|(([0-9A-Fa-f]{1,4}:){5}(((:[0-9A-Fa-f]{1,4}){1,2})|:((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3})|:))|(([0-9A-Fa-f]{1,4}:){4}(((:[0-9A-Fa-f]{1,4}){1,3})|((:[0-9A-Fa-f]{1,4})?:((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}))|:))|(([0-9A-Fa-f]{1,4}:){3}(((:[0-9A-Fa-f]{1,4}){1,4})|((:[0-9A-Fa-f]{1,4}){0,2}:((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}))|:))|(([0-9A-Fa-f]{1,4}:){2}(((:[0-9A-Fa-f]{1,4}){1,5})|((:[0-9A-Fa-f]{1,4}){0,3}:((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}))|:))|(([0-9A-Fa-f]{1,4}:){1}(((:[0-9A-Fa-f]{1,4}){1,6})|((:[0-9A-Fa-f]{1,4}){0,4}:((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}))|:))|(:(((:[0-9A-Fa-f]{1,4}){1,7})|((:[0-9A-Fa-f]{1,4}){0,5}:((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}))|:)))(%.+)?', content):
                prefix = 'IP-CIDR'
                if '/' not in content:
                    content += '/128'
            elif '.' not in content and len(content) > 1:
                prefix = 'DOMAIN-KEYWORD'

            ret += prefix + ',%s,%s\n' % (content, kind)

    return ret


# get head and foot
str_head = open('template/sr_head.txt', 'r', encoding='utf-8').read()
str_head_dns = open('template/sr_head_dns.txt', 'r', encoding='utf-8').read()
str_foot = open('template/sr_foot.txt', 'r', encoding='utf-8').read()


# make values
values = {}

values['build_time'] = time.strftime("%Y-%m-%d %H:%M:%S")

values['top500_direct'] = getRulesStringFromFile('resultant/top500_direct.list', 'Direct')

with open('resultant/gfw.list', encoding='utf-8') as gfw_file:
    values['gfwlist'] = gfw_file.read()

values['ad'] = getRulesStringFromFile('resultant/ad.list', 'Reject')

values['manual_direct'] = getRulesStringFromFile('manual_direct.txt', 'Direct')
values['manual_proxy']  = getRulesStringFromFile('manual_proxy.txt', 'Proxy')
values['manual_reject'] = getRulesStringFromFile('manual_reject.txt', 'Reject')
values['manual_proxy_plus'] = getRulesStringFromFile('manual_proxy_plus.txt', 'Proxy')
values['manual_ai'] = getRulesStringFromFile('manual_ai.txt', 'AI')
ai_domains = {
    rule.split(',')[1]
    for rule in values['manual_ai'].splitlines()
    if rule.startswith('DOMAIN-SUFFIX,')
}
# Only the DNS Plus variant uses AI; other Plus configurations keep their policies.
values['manual_proxy_plus_without_ai'] = getRulesStringFromFile(
    'manual_proxy_plus.txt', 'Proxy', excluded=ai_domains)

# Only domain blocks should move ahead of general proxy domains. Keep IP
# rejections behind the explicit proxy networks, as in the original template.
ad_lines = (values['manual_reject'] + values['ad']).splitlines()
values['ad_domains'] = '\n'.join(line for line in ad_lines if not line.startswith('IP-CIDR,'))
values['ad_ips'] = '\n'.join(line for line in ad_lines if line.startswith('IP-CIDR,'))

# make confs
for conf_name in CONFIG_NAMES:
    file_template = open('template/'+conf_name+'.txt', 'r', encoding='utf-8')
    template = file_template.read()

    head = str_head_dns if conf_name == 'sr_cnip_ad_plus_dns' else str_head
    template = head + template + str_foot

    marks = re.findall(r'{{(.+)}}', template)

    for mark in marks:
        template = template.replace('{{'+mark+'}}', values[mark])

    if conf_name == 'sr_cnip_ad_plus_dns':
        template = compact(template)
    with open('../'+conf_name+'.conf', 'w', encoding='utf-8') as file_output:
        file_output.write(template)
