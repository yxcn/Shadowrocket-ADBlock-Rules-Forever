"""Build the nine-list profile and the self-contained emergency snapshot.

The full profile is the source of truth. Split contiguous policy blocks without
moving exceptions across the intervening local rules. Fail on layout drift.
"""
from ipaddress import ip_network
from itertools import groupby
import re

from dns_rules import compact
from rule_io import BASE_URL, FACTORY, check_size

ROOT = FACTORY.parent
DIRECTORY = ROOT / 'rules' / 'v2'
CHINA_FILE = DIRECTORY / 'china-max-no-ip-plus.list'
CHINA = f'DOMAIN-SET,{BASE_URL}rules/v2/{CHINA_FILE.name},DIRECT'

# None means the whole block stays on the device. The last DIRECT block
# includes the domain set, .cn and GEOIP. FINAL follows it.
LAYOUT = (
    ('DIRECT', None), ('PROXY', None),
    ('DIRECT', 'priority-direct'), ('AI', 'ai'), ('REJECT', 'ad-domains'),
    ('DIRECT', None), ('PROXY', 'overseas-apps'), ('DIRECT', None),
    ('PROXY', 'manual-proxy'), ('REJECT', 'ad-ip'), ('PROXY', None),
    ('DIRECT', 'gfw-direct'), ('PROXY', 'gfw-proxy'),
    ('DIRECT', None), ('PROXY', None),
)
SETS = {DIRECTORY / f'{name}.list': policy for policy, name in LAYOUT if name}
LISTS = (*SETS, CHINA_FILE)
ALLOWED = {
    'priority-direct': (15, {'DOMAIN'}),
    'ai': (11, {'DOMAIN-SUFFIX'}),
    'ad-domains': (45000, {'DOMAIN-SUFFIX'}),
    'overseas-apps': (14, {'DOMAIN', 'DOMAIN-SUFFIX'}),
    'manual-proxy': (300, {'DOMAIN-SUFFIX', 'DOMAIN', 'DOMAIN-KEYWORD', 'IP-CIDR'}),
    'ad-ip': (1, {'IP-CIDR'}),
    'gfw-direct': (1, {'DOMAIN-SUFFIX', 'DOMAIN', 'URL-REGEX'}),
    'gfw-proxy': (3000, {'DOMAIN-SUFFIX', 'DOMAIN', 'URL-REGEX'}),
}
# Pin only these core matches. Additional domains are delivered remotely.
GUARDS = {
    'priority-direct': {f'DOMAIN,t{i}.baidu.com' for i in (10, 11, 12)},
    'ai': {'DOMAIN-SUFFIX,' + host for host in (
        'openai.com', 'chatgpt.com', 'chatgpt.livekit.cloud', 'chat.com', 'sora.com',
        'oaistatic.com', 'oaiusercontent.com',
        'anthropic.com', 'claude.ai', 'claude.com', 'claudeusercontent.com')},
    'overseas-apps': {'DOMAIN-SUFFIX,' + host for host in (
        'tiktokv.com', 'tiktokv.eu', 'tiktokv.us', 'tiktok.com',
        'tiktokcdn.com', 'tiktokcdn-us.com', 'tiktokcdn-eu.com', 'tiktokrow-cdn.com')},
}
# These legacy host/mask spellings occur immediately after the same networks.
# Only drop an alias if that very network was already rejected in this block.
ALIASES = {'117.139.18.141/22', '123.125.117.0/22', '183.221.247.189/22'}


def canonical(rows):
    result = []
    for line in rows:
        line = line.partition('#')[0].strip()
        predicate, policy = line.rsplit(',', 1)
        if predicate == 'FINAL':
            result.append(line)
            continue
        row = f'{predicate},{policy.upper()}'
        kind, _, value = predicate.partition(',')
        if kind == 'IP-CIDR' and value in ALIASES:
            network = ip_network(value, strict=False)
            if policy.upper() != 'REJECT' or not result or result[-1] != f'IP-CIDR,{network},REJECT':
                raise ValueError(f'Unpaired legacy network alias: {line}')
            continue
        result.append(row)
    return result


def reference(path):
    return f'RULE-SET,{BASE_URL}rules/v2/{path.name},{SETS[path]}'


def guard_rows(path, items):
    required = GUARDS.get(path.stem, set())
    matches = [f'{item},{SETS[path]}' for item in items if item in required]
    if len(matches) != len(required):
        raise ValueError(f'{path.name}: missing or duplicate core rule')
    return matches


def inline_china(rows, plus):
    # Keep exact hosts exact. Remove only domains already fully covered by
    # earlier rules, so a direct entry can never replace an earlier exception.
    seen = {'DOMAIN': set(), 'DOMAIN-SUFFIX': set()}
    compact('\n'.join(rows[:-4]), seen)
    direct = ''.join(('DOMAIN-SUFFIX,' + host[1:] if host.startswith('.') else 'DOMAIN,' + host)
                     + ',DIRECT\n' for host in plus.splitlines() if not host.startswith('#'))
    return compact(direct, seen).splitlines()


def render(full, rules, plus):
    rows = canonical(rules)
    blocks = [(policy, list(group)) for policy, group in groupby(rows, lambda row: row.rsplit(',', 1)[1].upper())]
    if [policy for policy, _ in blocks] != [policy for policy, _ in LAYOUT]:
        raise ValueError('Unexpected first-match policy blocks')
    files = {CHINA_FILE: plus}
    local = []
    for (_, name), (_, block) in zip(LAYOUT, blocks):
        if not name:
            local.extend(CHINA if line == rows[-4] else line for line in block)
            continue
        path = DIRECTORY / f'{name}.list'
        items = [line.rsplit(',', 1)[0] for line in block]
        files[path] = '\n'.join(items) + '\n'
        local.append(reference(path))
        local.extend(guard_rows(path, items))

    prefix, body = full.split('[Rule]\n', 1)
    _, suffix = body.split('[URL Rewrite]\n', 1)

    def profile(title, lines):
        head = re.sub(r'^# build time: UTC .*$', '# DNS Plus (' + title + ')', prefix, flags=re.M)
        return head + '[Rule]\n' + '\n'.join(lines) + '\n\n[URL Rewrite]\n' + suffix

    offline = rows[:-4] + [line for line in plus.splitlines() if line.startswith('#')]
    offline.extend(inline_china(rows, plus))
    offline.extend(rows[-3:])
    return profile('local, nine lists', local), profile('offline rules', offline), files


def set_items(path, text, previous=''):
    minimum, allowed = ALLOWED[path.stem]
    items = text.splitlines()
    check_size(path.name, len(items), minimum, len(previous.splitlines()))
    if not text.endswith('\n') or '\r' in text or len(items) != len(set(items)):
        raise ValueError(f'{path.name}: truncated or duplicate rules')
    for row in items:
        kind, _, value = row.partition(',')
        if kind not in allowed or not value or any(ch in value for ch in (',', '#', '\0')):
            raise ValueError(f'{path.name}: invalid rule or embedded policy')
        if kind == 'IP-CIDR':
            if '/' not in value:
                raise ValueError(f'{path.name}: missing prefix')
            ip_network(value)
        elif kind == 'URL-REGEX':
            re.compile(value)
        elif kind == 'DOMAIN-KEYWORD':
            if not re.fullmatch(r'[a-zA-Z0-9-]+', value):
                raise ValueError(f'{path.name}: invalid keyword')
        elif path.stem.startswith('gfw-') and re.fullmatch(r'[a-zA-Z]+', value):
            continue  # GFWList includes TLDs such as .google.
        elif not re.fullmatch(r'[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+', value):
            raise ValueError(f'{path.name}: invalid domain')
    return items


def check(original, local, offline, files, plus, previous):
    """Expand using only the published payloads and compare in first-match order."""
    for section, lines in original.items():
        if section != '[Rule]' and (local[section] != lines or offline[section] != lines):
            raise ValueError(f'Modified {section} in mobile or offline profile')
    rows = canonical(original['[Rule]'])
    data = local['[Rule]']
    if len(data) != 69:
        raise ValueError('Expected 69 mobile rules including references and guards')
    references = {reference(path): path for path in SETS}
    if [row for row in data if row.startswith('RULE-SET,')] != list(references):
        raise ValueError('Unexpected mobile reference, policy or order')
    if files[CHINA_FILE] != plus:
        raise ValueError('Mobile ChinaMaxNoIP Plus differs from verified source')
    expanded = []
    index = 0
    while index < len(data):
        line = data[index]
        index += 1
        if line not in references:
            expanded.append(rows[-4] if line == CHINA else line)
            continue
        path = references[line]
        items = set_items(path, files[path], previous.get(path, ''))
        guards = guard_rows(path, items)
        if data[index:index + len(guards)] != guards:
            raise ValueError(f'{path.name}: missing, moved or changed local guards')
        index += len(guards)
        expanded.extend(f'{item},{SETS[path]}' for item in items)
    if expanded != rows:
        raise ValueError('Mobile expansion differs from full first-match order')
    expected = rows[:-4] + inline_china(rows, plus) + rows[-3:]
    if offline['[Rule]'] != expected or len(expected) < 150000:
        raise ValueError('Missing or modified offline rules')
