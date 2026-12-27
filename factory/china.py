"""Verify paired ChinaMaxNoIP sources and derive a bounded DOMAIN-SET supplement."""
from collections import Counter
from hashlib import sha1
import json
import re

from dns_rules import domains, suffixes
from rule_io import FACTORY, RESULTANT
from scanner import fetch

REPO = 'blackmatrix7/ios_rule_script'
SOURCE = 'rule/Shadowrocket/ChinaMaxNoIP/ChinaMaxNoIP_Domain.list'
COMPANION = SOURCE.replace('_Domain.list', '.list')
METADATA_URL = f'https://api.github.com/repos/{REPO}/contents/{SOURCE.rsplit("/", 1)[0]}?ref=master'
RAW_URL = f'https://raw.githubusercontent.com/{REPO}/master/{SOURCE}'
GEO_REPO = 'MetaCubeX/meta-rules-dat'
GEO_PATH = 'geo/geosite/cn.list'
GEO_METADATA = f'https://api.github.com/repos/{GEO_REPO}/contents/{GEO_PATH}?ref=meta'
MIN_GEO = 100000
LIST = FACTORY.parent / 'rules' / 'china-max-no-ip.list'
PLUS = LIST.with_name('china-max-no-ip-plus.list')
BLOB = RESULTANT / 'china-max-no-ip.git-blob'
SUPPLEMENT = RESULTANT / 'china-supplement.json'
SUPPLEMENT_BLOB = SUPPLEMENT.with_suffix('.git-blob')
HEADER = ('# NAME: ChinaMaxNoIP', '# AUTHOR: blackmatrix7', f'# REPO: https://github.com/{REPO}')
PLUS_HEADER = ('# NAME: ChinaMaxNoIP Plus', '# Original author: blackmatrix7', HEADER[2])
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
HOST = re.compile(rf'(?:{LABEL}\.)+(?![0-9]+$){LABEL}', re.I | re.ASCII)
OPTIONS = dict(timeout=(5, 30), allow_redirects=False)


def blob_id(raw):
    # GitHub Contents names the source by its Git object ID, not a raw file digest.
    return sha1(f'blob {len(raw)}\0'.encode() + raw, usedforsecurity=False).hexdigest()


def checked_text(raw, expected):
    if blob_id(raw) != expected:
        raise ValueError('ChinaMaxNoIP: Git blob mismatch')
    return raw.decode('utf-8')


def download_file(meta, repo, ref, path):
    if (not isinstance(meta, dict) or meta.get('type') != 'file' or meta.get('path') != path
            or not re.fullmatch('[0-9a-f]{40}', meta.get('sha', '')) or not meta.get('size')):
        raise ValueError('ChinaMaxNoIP: wrong upstream file')
    raw = fetch(f'https://raw.githubusercontent.com/{repo}/{ref}/{path}', **OPTIONS).content
    if len(raw) != meta['size']:
        raise ValueError('ChinaMaxNoIP: response size mismatch')
    return checked_text(raw, meta['sha'])


def download():
    # Both blob IDs come from a single directory listing. A branch change during
    # download is harmless if the bytes still match, otherwise abort the build.
    entries = fetch(METADATA_URL, **OPTIONS).json()
    if not isinstance(entries, list):
        raise ValueError('ChinaMaxNoIP: missing directory listing')
    meta = {entry['path']: entry for entry in entries}
    original = download_file(meta.get(SOURCE), REPO, 'master', SOURCE)
    companion = download_file(meta.get(COMPANION), REPO, 'master', COMPANION)
    geo_meta = fetch(GEO_METADATA, **OPTIONS).json()
    geo = download_file(geo_meta, GEO_REPO, 'meta', GEO_PATH)
    return original, make_supplement(original, companion, geo)


def snapshot():
    return checked_text(LIST.read_bytes(), BLOB.read_text(encoding='ascii').strip())


def inputs(refresh):
    if refresh:
        return download()
    return snapshot(), checked_text(SUPPLEMENT.read_bytes(), SUPPLEMENT_BLOB.read_text(encoding='ascii').strip())


def domain_count(text, *, enhanced=False):
    # TOTAL also covers non-domain rules. Count only the records actually served.
    if not text.endswith('\n') or '\r' in text or '\x00' in text:
        raise ValueError('ChinaMaxNoIP: truncated or invalid text')
    rows = text.split('\n')[:-1]
    if tuple(rows[:3]) != (PLUS_HEADER if enhanced else HEADER):
        raise ValueError('ChinaMaxNoIP: missing source attribution')
    domains = set()
    exact = 0
    declared_exact = None
    for row in rows[3:]:
        if not domains and row.startswith('# '):
            if row.startswith('# DOMAIN: '):
                declared_exact = row.removeprefix('# DOMAIN: ')
            continue
        name = row.removeprefix('.')
        if len(name) > 253 or not HOST.fullmatch(name) or row.lower() in domains:
            raise ValueError('ChinaMaxNoIP: invalid or duplicate domain')
        domains.add(row.lower())
        exact += not row.startswith('.')
    if not 0 < exact < len(domains):
        raise ValueError('ChinaMaxNoIP: missing exact or suffix domains')
    if declared_exact != str(exact):
        raise ValueError('ChinaMaxNoIP: exact domain count mismatch')
    return len(domains)


def selectors(original, companion):
    """Check the totals across BOTH upstream files, including the rules we skip."""
    header = original.split('\n', 9)[:9]
    if (not companion.endswith('\n') or '\r' in companion or '\x00' in companion
            or companion.split('\n', 9)[:9] != header):
        raise ValueError('ChinaMaxNoIP: mismatched source headers')
    expected = {}
    for row in header[4:]:
        kind, _, count = row.removeprefix('# ').partition(': ')
        expected[kind] = int(count)
    count = domain_count(original)
    suffix_count = original.count('\n.')
    actual = Counter({'DOMAIN': count - suffix_count, 'DOMAIN-SUFFIX': suffix_count})
    words, explicit, seen = set(), set(), set()
    for row in companion.splitlines()[9:]:
        kind, _, value = row.partition(',')
        if not value or ',' in value or row in seen or any(ch.isspace() for ch in value):
            raise ValueError('ChinaMaxNoIP: invalid companion record')
        seen.add(row)
        actual[kind] += 1
        if kind == 'DOMAIN-KEYWORD' and re.fullmatch(r'\.?[a-z0-9-]{3,}(?:\.[a-z0-9-]+)*', value):
            words.add(value)
        elif kind == 'DOMAIN-SUFFIX' and (HOST.fullmatch(value) or re.fullmatch(LABEL, value)):
            explicit.add(value)
        elif kind != 'USER-AGENT':
            raise ValueError(f'ChinaMaxNoIP: unsupported companion rule {kind}')
    if not words or not explicit or {**actual, 'TOTAL': sum(actual.values())} != expected:
        raise ValueError('ChinaMaxNoIP: paired source counts disagree')
    return words, explicit


def eligible(name, words, explicit):
    # A keyword is a search hint, never a routing policy. Ignore entire TLDs.
    return (len(name) <= 253 and HOST.fullmatch(name)
            and (name in explicit or any(word in name for word in words)))


def make_supplement(original, companion, geo):
    words, explicit = selectors(original, companion)
    names = set()
    for row in geo.splitlines():
        # Bare hosts are exact matches. Validate them, but never turn them
        # into suffixes or count them towards the minimum suffix coverage.
        if not row.startswith('+.'):
            if len(row) > 253 or not HOST.fullmatch(row):
                raise ValueError('GeoSite CN: invalid exact host')
            continue
        name = row[2:]
        if len(name) > 253 or not (HOST.fullmatch(name) or re.fullmatch(LABEL, name, re.I | re.ASCII)):
            raise ValueError('GeoSite CN: invalid domain suffix')
        names.add(name.lower())
    if len(names) < MIN_GEO:
        raise ValueError('GeoSite CN: incomplete list')
    # Keep the intersection for deterministic offline rebuilds, not a second
    # copy of the entire external GeoSite database.
    record = {
        'domain_blob': blob_id(original.encode()),
        'companion_blob': blob_id(companion.encode()),
        'geosite_blob': blob_id(geo.encode()),
        'geosite_count': len(names),
        'companion': companion.splitlines(),
        'matches': sorted(name for name in names if eligible(name, words, explicit)),
    }
    return json.dumps(record, ensure_ascii=False, indent=2) + '\n'


def enhance(original, supplement, profile):
    record = json.loads(supplement)
    checked_text(original.encode(), record['domain_blob'])
    companion = checked_text(('\n'.join(record['companion']) + '\n').encode(), record['companion_blob'])
    words, explicit = selectors(original, companion)
    candidates = record['matches']
    if (record['geosite_count'] < MIN_GEO or not re.fullmatch('[0-9a-f]{40}', record['geosite_blob'])
            or not candidates or candidates != sorted(set(candidates))
            or not all(eligible(name, words, explicit) for name in candidates)):
        raise ValueError('GeoSite CN: invalid supplement')

    # Do not duplicate a broader rule or override an earlier proxy, ad or AI rule.
    before = profile.partition('DOMAIN-SET,')[0]
    earlier_words = [line.split(',')[1].lower() for line in before.splitlines()
                     if line.startswith('DOMAIN-KEYWORD,')]
    exact, covered = set(), set()
    for kind, name, _ in domains(before):
        (exact if kind == 'DOMAIN' else covered).add(name)
    rows = [line for line in original.splitlines() if not line.startswith('#')]
    covered.update(row[1:].lower() for row in rows if row.startswith('.'))
    additions = []
    for name in sorted(candidates, key=lambda item: (item.count('.'), item)):
        if (name not in exact and covered.isdisjoint(suffixes(name))
                and not any(word in name for word in earlier_words)):
            additions.append('.' + name)
            covered.add(name)
    exact_count = sum(not row.startswith('.') for row in rows)
    total = len(rows) + len(additions)
    return '\n'.join((*PLUS_HEADER, '# Modified by DNS Plus: append verified domain suffixes only.',
                      f'# Cross-check: https://github.com/{GEO_REPO}/blob/meta/{GEO_PATH}',
                      f'# Supplement: {blob_id(supplement.encode())}',
                      f'# DOMAIN: {exact_count}', f'# DOMAIN-SUFFIX: {total - exact_count}',
                      f'# ADDED: {len(additions)}', f'# TOTAL: {total}', *rows, *sorted(additions), ''))


def verify_routes(profile, enhanced):
    """Check domain decisions before any IP fallback. No DNS or network is used."""
    records = set(enhanced.lower().splitlines())
    early = []
    for row in profile.partition('DOMAIN-SET,')[0].splitlines():
        if row.startswith(('DOMAIN,', 'DOMAIN-SUFFIX,', 'DOMAIN-KEYWORD,', 'URL-REGEX,')):
            kind, tail = row.split(',', 1)
            name, policy = tail.rsplit(',', 1)
            early.append((kind, re.compile(name) if kind == 'URL-REGEX' else name.lower(),
                          policy.partition('#')[0].strip().upper()))

    def first(host):
        parents = set(suffixes(host))
        for kind, name, target in early:
            if (kind == 'DOMAIN' and host == name or kind == 'DOMAIN-SUFFIX' and name in parents
                    or kind == 'DOMAIN-KEYWORD' and name in host
                    or kind == 'URL-REGEX' and name.search('https://' + host + '/')):
                return target
        if host in records or any('.' + part in records for part in parents):
            return 'DIRECT'
        return 'FALLBACK'

    cases = {
        'DIRECT': ('baidu.com www.baidu.com m.baidu.com pan.baidu.com map.baidu.com baidupcs.com '
                   't10.baidu.com t11.baidu.com t12.baidu.com '
                   'baidubce.com s.bdstatic.com www.qq.com www.taobao.com www.tmall.com '
                   'g.alicdn.com www.alipay.com www.aliyun.com www.bilibili.com '
                   'www.iqiyi.com weibo.com www.hnagroup.com www.edrawsoft.com www.pkulaws.com'),
        'PROXY': ('www.baidu.jp www.bilibili.tv officecdn.microsoft.com www.tiktok.com '
                  'api-h2.tiktokv.com v45.tiktokcdn-us.com v16.tiktokrow-cdn.com aws.amazon.com'),
        'AI': 'chatgpt.com api.openai.com openai.com chatgpt.livekit.cloud chat.com sora.com',
        'REJECT': ('mobads.baidu.com hm.baidu.com ads.tiktok.com '
                   'sub.t10.baidu.com sub.t11.baidu.com sub.t12.baidu.com'),
        'FALLBACK': 'stripe.com js.stripe.com checkout.stripe.com baidu.example.org baidu.com.example.org',
    }
    for expected, hosts in cases.items():
        for host in hosts.split():
            if (actual := first(host)) != expected:
                raise ValueError(f'{host}: expected {expected}, got {actual}')
