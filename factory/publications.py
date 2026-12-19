"""DNS Plus release manifest and checks shared by local and scheduled builds."""
from ipaddress import ip_network
import re

from PIL import Image

import china
from dns_rules import compact, verify_dns
from rule_io import FACTORY, RESULTANT

ROOT = FACTORY.parent
BASE_URL = 'https://yxcn.github.io/Shadowrocket-ADBlock-Rules-Forever/'
# Release tooling reads the literal manifest without importing this module.
CONFIG_NAMES = ('sr_cnip_ad_plus_dns', 'sr_cnip_ad_plus_dns_split')
DNS_NAME, SPLIT_NAME = CONFIG_NAMES
PROFILE = ROOT / f'{DNS_NAME}.conf'
SPLIT = ROOT / f'{SPLIT_NAME}.conf'
QRS = {ROOT / 'figure' / f'{name}.png': ROOT / f'{name}.conf' for name in CONFIG_NAMES}
RULES = ROOT / 'rules'
# Source placeholder, original policy spelling, minimum number of rules.
SETS = {
    RULES / 'ad-domains.list': ('ad_domains', 'Reject', 45000),
    RULES / 'ad-ip.list': ('ad_ips', 'Reject', 1),
    RULES / 'gfw-direct.list': ('gfwlist', 'DIRECT', 1),
    RULES / 'gfw-proxy.list': ('gfwlist', 'PROXY', 3000),
}
# Only the four RULE-SETs expand in the full profile. Both profiles share the DOMAIN-SET.
RULE_FILES = (*SETS, china.LIST)
GFW_HEADER = '# Official GFWList (exceptions first)'
CHINA = f'DOMAIN-SET,{BASE_URL}{china.LIST.relative_to(ROOT).as_posix()},DIRECT'


def reference(path):
    return f'RULE-SET,{BASE_URL}{path.relative_to(ROOT).as_posix()},{SETS[path][1].upper()}'


def check_files(actual, expected):
    if actual != expected:
        raise ValueError(f'Missing: {sorted(expected - actual)}, unexpected: {sorted(actual - expected)}')


def sections(text):
    if '{{' in text or '\x00' in text:
        raise ValueError('Unresolved placeholder or invalid configuration')
    parts = {}
    current = None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(('#', ';', '//')):
            continue
        if line.startswith('[') and line.endswith(']'):
            if line in parts:
                raise ValueError('Duplicate section ' + line)
            current = parts[line] = []
        elif current is None:
            raise ValueError('Unexpected data before [General]')
        else:
            current.append(line)
    if list(parts) != ['[General]', '[Proxy Group]', '[Rule]', '[URL Rewrite]', '[MITM]'] or not all(parts.values()):
        raise ValueError('Missing, empty or out-of-order section')
    general = {}
    for line in parts['[General]']:
        key, _, value = line.partition('=')
        key = key.strip().lower()
        if not value.strip() or key in general:
            raise ValueError(f'Invalid or duplicate general option: {key}')
        general[key] = value.strip()
    if ('update-url' in general or general.get('dns-direct-system') != 'false'
            or not {'dns-server', 'fallback-dns-server', 'direct-dns-server'} <= general.keys()):
        raise ValueError('Unexpected update URL or missing DNS settings')
    if parts['[Proxy Group]'] != ['AI = select,policy-regex-filter=^(residen-|Band|US-Band)']:
        raise ValueError('Missing or modified public AI group')
    rows = parts['[Rule]']
    if rows[-4:] != [CHINA, 'DOMAIN-SUFFIX,cn,DIRECT', 'GEOIP,CN,DIRECT', 'FINAL,proxy'] or any(
            line.upper().startswith(('FINAL,', 'DOMAIN-SET,')) for line in rows[:-4]):
        raise ValueError('Invalid direct/proxy fallback order')
    return parts


def check_size(name, size, floor, previous=0):
    if size < floor or size * 5 < previous * 4:
        raise ValueError(f'{name}: {size} rules, minimum {floor}, previous {previous}')


def set_rows(path, text, previous=0):
    source, policy, minimum = SETS[path]
    rows = text.splitlines()
    check_size(path.name, len(rows), minimum, previous)
    if not text.endswith('\n') or len(rows) != len(set(rows)):
        raise ValueError(f'{path.name}: truncated or duplicate rules')
    for row in rows:
        kind, _, value = row.partition(',')
        if not value or ',' in value or '#' in value:
            raise ValueError(f'{path.name}: missing value or unexpected policy')
        if source == 'ad_ips' and kind == 'IP-CIDR':
            ip_network(value)
        elif source == 'gfwlist' and kind == 'URL-REGEX':
            re.compile(value)
        elif (source != 'ad_ips' and (kind == 'DOMAIN-SUFFIX' or (source == 'gfwlist' and kind == 'DOMAIN'))
              and re.fullmatch(r'[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*', value)):
            continue
        else:
            raise ValueError(f'{path.name}: invalid {kind} rule')
    return [f'{row},{policy}' for row in rows]


def check_config(content, rules):
    verify_dns(content)
    if not rules.strip():
        raise ValueError('Empty GFWList')
    prefix = content.partition(GFW_HEADER)[0]
    block = compact(f'{prefix}{GFW_HEADER}\n{rules}\n# End of GFWList')[len(prefix):]
    before, found, after = content.partition(block)
    if not found or block in after:
        raise ValueError('Missing or inconsistent GFWList')
    if 'DOMAIN-SET,' not in after or 'DOMAIN-SUFFIX,openai.com,AI' not in before:
        raise ValueError('Incorrect GFWList priority')


def check_release(full, split, files, previous=None):
    previous = previous or {}
    check_files(set(files), set(RULE_FILES))
    original, local = sections(full), sections(split)
    old_china = china.domain_count(previous[china.LIST]) if china.LIST in previous else 0
    china_count = china.domain_count(files[china.LIST])
    check_size(china.LIST.name, china_count, 100000, old_china)
    for path, parts, floor in ((PROFILE, original, 50000), (SPLIT, local, 500)):
        old = len(sections(previous[path])['[Rule]']) if path in previous else 0
        check_size(path.name, len(parts['[Rule]']), floor, old)
    if any(line.startswith('RULE-SET,') for line in original['[Rule]']):
        raise ValueError('Unexpected RULE-SET in full profile')
    references = {reference(path): path for path in SETS}
    if [line for line in local['[Rule]'] if line.startswith('RULE-SET,')] != list(references):
        raise ValueError('Missing, reordered or modified RULE-SET references')
    expanded = []
    for line in local['[Rule]']:
        if line in references:
            path = references[line]
            expanded.extend(set_rows(path, files[path], len(previous.get(path, '').splitlines())))
        else:
            expanded.append(line)
    local['[Rule]'] = expanded
    if local != original:
        raise ValueError('Split profile does not reproduce full configuration in first-match order')
    check_config(full, (RESULTANT / 'gfw.list').read_text(encoding='utf-8'))
    return china_count


def verify():
    check_files(set(ROOT.rglob('*.conf')), {PROFILE, SPLIT})
    check_files(set((ROOT / 'figure').glob('*.png')), set(QRS))
    check_files(set(RULES.glob('*.list')), set(RULE_FILES))
    full, split = (path.read_text(encoding='utf-8') for path in (PROFILE, SPLIT))
    files = {path: path.read_text(encoding='utf-8') for path in SETS}
    files[china.LIST] = china.snapshot()
    china_count = check_release(full, split, files)
    for path in QRS:
        with Image.open(path, formats=['PNG']) as image:
            image.verify()
    counts = {PROFILE: len(sections(full)['[Rule]']), SPLIT: len(sections(split)['[Rule]'])}
    counts.update({path: len(files[path].splitlines()) for path in SETS})
    counts[china.LIST] = china_count
    for path, count in counts.items():
        print(f'{path.name}: {count} rules')


if __name__ == '__main__':
    verify()
