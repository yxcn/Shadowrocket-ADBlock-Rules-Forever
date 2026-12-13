"""Render DNS Plus from local templates and rule lists."""
import re

from dns_rules import IPV4, compact
from publications import DNS_NAME, PROFILE
from rule_io import FACTORY, RESULTANT, timestamp

# The original matcher tests prefixes, including addresses followed by a mask.
# Compressed IPv6 already matches at "::". Uncompressed addresses can end in IPv4.
HEX = r'[0-9A-Fa-f]{1,4}'
OCTET = r'(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)'
IPV6 = re.compile(rf'::|(?:{HEX}:){{1,7}}:|(?:{HEX}:){{7}}{HEX}|'
                  rf'(?:{HEX}:){{6}}{OCTET}(?:\.{OCTET}){{3}}')


def rule(text, policy):
    if text.startswith('#'):
        return text
    for pattern, mask in ((IPV4, '/32'), (IPV6, '/128')):
        if pattern.match(text):
            address = text if '/' in text else text + mask
            return f'IP-CIDR,{address},{policy}'
    kind = 'DOMAIN-KEYWORD' if '.' not in text and len(text) > 1 else 'DOMAIN-SUFFIX'
    return f'{kind},{text},{policy}'


def getRulesStringFromFile(path, kind, excluded=()):
    with open(path, encoding='utf-8') as source:
        rows = (line.rstrip('\r\n') for line in source)
        return ''.join(rule(row, kind) + '\n' for row in rows if row and row not in excluded)


def values(build_time):
    ai = getRulesStringFromFile(FACTORY / 'manual_ai.txt', 'AI')
    excluded = {line.split(',')[1] for line in ai.splitlines() if line.startswith('DOMAIN-SUFFIX,')}
    # DNS Plus rejects ad domains early, but explicit proxy networks precede ad IPs.
    ads = (getRulesStringFromFile(FACTORY / 'manual_reject.txt', 'Reject') +
           getRulesStringFromFile(RESULTANT / 'ad.list', 'Reject')).splitlines()
    return {
        'build_time': build_time,
        'gfwlist': (RESULTANT / 'gfw.list').read_text(encoding='utf-8'),
        'manual_ai': ai,
        'manual_proxy': getRulesStringFromFile(FACTORY / 'manual_proxy.txt', 'Proxy'),
        'manual_proxy_plus_without_ai': getRulesStringFromFile(FACTORY / 'manual_proxy_plus.txt', 'Proxy', excluded),
        'ad_domains': '\n'.join(s for s in ads if not s.startswith('IP-CIDR,')),
        'ad_ips': '\n'.join(s for s in ads if s.startswith('IP-CIDR,')),
    }


def render(build_time):
    data = values(build_time)
    parts = ('sr_head_dns', DNS_NAME, 'sr_foot')
    text = ''.join((FACTORY / 'template' / f'{part}.txt').read_text(encoding='utf-8') for part in parts)
    for mark in re.findall(r'{{(.+)}}', text):
        text = text.replace('{{' + mark + '}}', data[mark])
    return compact(text)


if __name__ == '__main__':
    PROFILE.write_text(render(timestamp()), encoding='utf-8')
