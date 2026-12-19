"""Mirror the original Shadowrocket ChinaMaxNoIP DOMAIN-SET without rewriting it."""
from hashlib import sha1
import re

from rule_io import FACTORY, RESULTANT
from scanner import fetch

REPO = 'blackmatrix7/ios_rule_script'
SOURCE = 'rule/Shadowrocket/ChinaMaxNoIP/ChinaMaxNoIP_Domain.list'
METADATA_URL = f'https://api.github.com/repos/{REPO}/contents/{SOURCE}?ref=master'
RAW_URL = f'https://raw.githubusercontent.com/{REPO}/master/{SOURCE}'
LIST = FACTORY.parent / 'rules' / 'china-max-no-ip.list'
BLOB = RESULTANT / 'china-max-no-ip.git-blob'
HEADER = ('# NAME: ChinaMaxNoIP', '# AUTHOR: blackmatrix7', f'# REPO: https://github.com/{REPO}')
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
HOST = re.compile(rf'(?:{LABEL}\.)+(?![0-9]+$){LABEL}', re.I | re.ASCII)


def blob_id(raw):
    # GitHub Contents names the source by its Git object ID, not a raw file digest.
    return sha1(f'blob {len(raw)}\0'.encode() + raw, usedforsecurity=False).hexdigest()


def checked_text(raw, expected):
    if blob_id(raw) != expected:
        raise ValueError('ChinaMaxNoIP: Git blob mismatch')
    return raw.decode('utf-8')


def download():
    options = dict(timeout=(5, 30), allow_redirects=False)
    meta = fetch(METADATA_URL, **options).json()
    if (meta.get('type') != 'file' or meta.get('path') != SOURCE
            or not re.fullmatch('[0-9a-f]{40}', meta.get('sha', '')) or not meta.get('size')):
        raise ValueError('ChinaMaxNoIP: wrong upstream file')
    raw = fetch(RAW_URL, **options).content
    if len(raw) != meta['size']:
        raise ValueError('ChinaMaxNoIP: response size mismatch')
    return checked_text(raw, meta['sha'])


def snapshot():
    return checked_text(LIST.read_bytes(), BLOB.read_text(encoding='ascii').strip())


def domain_count(text):
    # TOTAL also covers non-domain rules. Count only the records actually served.
    if not text.endswith('\n') or '\r' in text or '\x00' in text:
        raise ValueError('ChinaMaxNoIP: truncated or invalid text')
    rows = text.split('\n')[:-1]
    if tuple(rows[:3]) != HEADER:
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
