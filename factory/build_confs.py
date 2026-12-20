"""Render DNS Plus from local templates and rule lists."""
import argparse
import os
import re
import tempfile

import china
import mobile
from dns_rules import IPV4, compact
from publications import CHINA, DNS_NAME, MOBILE, OFFLINE, PROFILE, SPLIT, SETS, check_release, reference, sections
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
    data = {
        'build_time': build_time,
        'china': CHINA,
        'gfwlist': (RESULTANT / 'gfw.list').read_text(encoding='utf-8'),
        'manual_ai': ai,
        'manual_proxy': getRulesStringFromFile(FACTORY / 'manual_proxy.txt', 'Proxy'),
        'manual_proxy_plus_without_ai': getRulesStringFromFile(FACTORY / 'manual_proxy_plus.txt', 'Proxy', excluded),
    }
    for prefix, path in (('manual_', FACTORY / 'manual_reject.txt'), ('', RESULTANT / 'ad.list')):
        ads = getRulesStringFromFile(path, 'Reject').splitlines()
        data[prefix + 'ad_domains'] = '\n'.join(s for s in ads if not s.startswith('IP-CIDR,'))
        data[prefix + 'ad_ips'] = '\n'.join(s for s in ads if s.startswith('IP-CIDR,'))
    return data


def render_release(build_time, *, refresh_china=False):
    """Compact in original first-match order before separating downloaded rules."""
    data = values(build_time)
    parts = ('sr_head_dns', DNS_NAME, 'sr_foot')
    text = ''.join((FACTORY / 'template' / f'{part}.txt').read_text(encoding='utf-8') for part in parts)
    external = {source for source, _, _ in SETS.values()}
    for mark, value in data.items():
        if mark not in external:
            text = text.replace('{{' + mark + '}}', value)
    full, split = [], []
    files = {}
    seen = {'DOMAIN': set(), 'DOMAIN-SUFFIX': set()}
    for chunk in re.split(r'({{[a-z_]+}})', text):
        if not chunk.startswith('{{'):
            part = compact(chunk, seen)
            full.append(part)
            split.append(part.replace('# build time: UTC ' + build_time, '# DNS Plus (local profile)'))
            continue
        key = chunk[2:-2]
        part = compact(data[key], seen)
        full.append(part)
        refs = []
        for path, (source, policy, _) in SETS.items():
            if source != key:
                continue
            refs.append(reference(path))
            files[path] = ''.join(line.rsplit(',', 1)[0] + '\n' for line in part.splitlines()
                                  if not line.startswith('#') and line.endswith(',' + policy))
        split.append('\n'.join(refs))
    profile = ''.join(full)
    original, supplement = china.inputs(refresh_china)
    files[china.LIST] = original
    files[china.SUPPLEMENT] = supplement
    files[china.PLUS] = china.enhance(original, supplement, profile)
    files[MOBILE], files[OFFLINE], lists = mobile.render(profile, sections(profile)['[Rule]'], files[china.PLUS])
    files.update(lists)
    return profile, ''.join(split), files


def render(build_time):
    return render_release(build_time)[0]


def build(build_time, *, refresh_china=False):
    full, split, files = render_release(build_time, refresh_china=refresh_china)
    previous = {path: path.read_bytes().decode('utf-8')
                for path in (PROFILE, SPLIT, *files, china.BLOB, china.SUPPLEMENT_BLOB) if path.exists()}
    check_release(full, split, files, previous)
    files[china.BLOB] = china.blob_id(files[china.LIST].encode('utf-8')) + '\n'
    files[china.SUPPLEMENT_BLOB] = china.blob_id(files[china.SUPPLEMENT].encode('utf-8')) + '\n'
    for path, content in {**files, SPLIT: split, PROFILE: full}.items():
        if previous.get(path) == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile('w', dir=path.parent, encoding='utf-8', delete=False) as pending:
            pending.write(content)
        os.chmod(pending.name, 0o644)
        os.replace(pending.name, path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh-china', action='store_true', help='verify and refresh ChinaMaxNoIP from GitHub')
    build(timestamp(), refresh_china=parser.parse_args().refresh_china)
