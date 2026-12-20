"""DNS Plus release manifest and checks shared by local and scheduled builds."""
from ipaddress import ip_network
import json
import re

from PIL import Image

import china
import mobile
from dns_rules import compact, verify_dns
from rule_io import BASE_URL, FACTORY, RESULTANT, check_size

ROOT = FACTORY.parent
# Release tooling reads the literal manifest without importing this module.
CONFIG_NAMES = ('sr_cnip_ad_plus_dns', 'sr_cnip_ad_plus_dns_split',
                'sr_cnip_ad_plus_dns_mobile', 'sr_cnip_ad_plus_dns_offline')
DNS_NAME = CONFIG_NAMES[0]
PROFILES = tuple(ROOT / f'{name}.conf' for name in CONFIG_NAMES)
PROFILE, SPLIT, MOBILE, OFFLINE = PROFILES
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
RULE_FILES = (*SETS, china.PLUS)
PUBLISHED_LISTS = (*RULE_FILES, china.LIST, *mobile.LISTS)
BUILD_FILES = (*PUBLISHED_LISTS, china.SUPPLEMENT, MOBILE, OFFLINE)
GFW_HEADER = '# Official GFWList (exceptions first)'
CHINA = f'DOMAIN-SET,{BASE_URL}{china.PLUS.relative_to(ROOT).as_posix()},DIRECT'
LEGACY_CHINA = CHINA.replace(china.PLUS.name, china.LIST.name)


def reference(path):
    return f'RULE-SET,{BASE_URL}{path.relative_to(ROOT).as_posix()},{SETS[path][1].upper()}'


def check_files(actual, expected):
    if actual != expected:
        raise ValueError(f'Missing: {sorted(expected - actual)}, unexpected: {sorted(actual - expected)}')


def sections(text, *, china_ref=CHINA):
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
    tail = ([china_ref] if china_ref else []) + ['DOMAIN-SUFFIX,cn,DIRECT', 'GEOIP,CN,DIRECT', 'FINAL,proxy']
    if rows[-len(tail):] != tail or any(
            line.upper().startswith(('FINAL,', 'DOMAIN-SET,')) for line in rows[:-len(tail)]):
        raise ValueError('Invalid direct/proxy fallback order')
    if china_ref is None and any(row.upper().startswith('RULE-SET,') for row in rows):
        raise ValueError('Offline configuration references a rule set')
    return parts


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
    check_files(set(files), set(BUILD_FILES))
    original, local = sections(full), sections(split)
    old_china = china.domain_count(previous[china.LIST]) if china.LIST in previous else 0
    china_count = china.domain_count(files[china.LIST])
    check_size(china.LIST.name, china_count, 100000, old_china)
    old_plus = china.domain_count(previous[china.PLUS], enhanced=True) if china.PLUS in previous else 0
    plus_count = china.domain_count(files[china.PLUS], enhanced=True)
    check_size(china.PLUS.name, plus_count, 100000, old_plus)
    audit = json.loads(files[china.SUPPLEMENT])
    old_audit = json.loads(previous.get(china.SUPPLEMENT, '{}'))
    check_size('GeoSite CN', audit['geosite_count'], china.MIN_GEO, old_audit.get('geosite_count', 0))
    old_matches = len(old_audit.get('matches', []))
    check_size('GeoSite intersection', len(audit['matches']), 1, old_matches)
    if old_matches and len(audit['matches']) > old_matches * 2:
        raise ValueError('GeoSite intersection more than doubled')
    if files[china.PLUS] != china.enhance(files[china.LIST], files[china.SUPPLEMENT], full):
        raise ValueError('Enhanced domain set does not match its sources')
    for path, parts, floor in ((PROFILE, original, 50000), (SPLIT, local, 500)):
        old = len(sections(previous[path].replace(LEGACY_CHINA, CHINA))['[Rule]']) if path in previous else 0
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
    china.verify_routes(full, files[china.PLUS])
    current = sections(files[MOBILE], china_ref=mobile.CHINA)
    backup = sections(files[OFFLINE], china_ref=None)
    mobile.check(original, current, backup, files, files[china.PLUS], previous)
    if OFFLINE in previous:
        before = sections(previous[OFFLINE], china_ref=None)
        check_size(OFFLINE.name, len(backup['[Rule]']), 150000, len(before['[Rule]']))
    return china_count, plus_count


def verify():
    check_files(set(ROOT.rglob('*.conf')), set(PROFILES))
    check_files(set((ROOT / 'figure').glob('*.png')), set(QRS))
    check_files(set(RULES.rglob('*.list')), set(PUBLISHED_LISTS))
    full, split = (path.read_text(encoding='utf-8') for path in (PROFILE, SPLIT))
    files = {path: path.read_bytes().decode('utf-8') for path in (*RULE_FILES, *mobile.LISTS, MOBILE, OFFLINE)}
    files[china.LIST], files[china.SUPPLEMENT] = china.inputs(False)
    china_count, plus_count = check_release(full, split, files)
    for path in QRS:
        with Image.open(path, formats=['PNG']) as image:
            image.verify()
    counts = {PROFILE: len(sections(full)['[Rule]']), SPLIT: len(sections(split)['[Rule]'])}
    counts.update({path: len(files[path].splitlines()) for path in SETS})
    counts[china.LIST] = china_count
    counts[china.PLUS] = plus_count
    counts[MOBILE] = len(sections(files[MOBILE], china_ref=mobile.CHINA)['[Rule]'])
    counts[OFFLINE] = len(sections(files[OFFLINE], china_ref=None)['[Rule]'])
    counts.update({path: len(files[path].splitlines()) for path in mobile.SETS})
    counts[mobile.CHINA_FILE] = plus_count
    for path, count in counts.items():
        print(f'{path.relative_to(ROOT)}: {count} rules')


if __name__ == '__main__':
    verify()
