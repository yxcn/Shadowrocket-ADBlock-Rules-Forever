"""Extract whole-domain advertising blocks for Shadowrocket."""

import re
from dns_rules import IPV4, suffixes
from rule_io import RESULTANT, timestamp, write_list

EASYLIST = 'https://easylist-downloads.adblockplus.org'
rules_url = [
    f'{EASYLIST}/easylistchina.txt',
    f'{EASYLIST}/easylistchina+easylist.txt',
    'https://raw.githubusercontent.com/xinggsf/Adblock-Plus-Rule/master/rule.txt',  # 乘风
    'https://pgl.yoyo.org/adservers/serverlist.php?hostformat=adblockplus&showintro=0&mimetype=plaintext',  # Peter Lowe
]

DOMAIN = re.compile(r'[a-z0-9][-a-z0-9]{0,62}(?:\.[a-z0-9][-a-z0-9]{0,62})*\.[a-z0-9][-a-z0-9]+')


def valid_host(host):
    return host if DOMAIN.fullmatch(host) or IPV4.fullmatch(host) else None


def blocked_host(rule):
    # Preserve the host-only representations accepted by the existing blocklist.
    host = re.sub(r'^\|?https?://', '', rule.lower()).removeprefix('||')
    host = host.lstrip('.*').rstrip('/*').rstrip('^')
    return valid_host(re.sub(r':\d{2,5}$', '', host))


def exception_host(rule):
    # Paths, ports, protocols and $options never allow the entire host.
    host = rule.lower().removeprefix('||').removeprefix('*.')
    return valid_host(re.sub(r'(?:\^|/\*|/)$', '', host))


def host_suffixes(host):
    # An IP exception is exact. A domain exception never covers a whole TLD.
    return iter((host,)) if IPV4.fullmatch(host) else suffixes(host, min_labels=2)


def extract_domains(lines, ignored=()):
    blocks, exceptions = set(), set()
    for rule in map(str.strip, lines):
        if rule.startswith('@@'):
            if host := exception_host(rule[2:]):
                exceptions.add(host)
        elif rule and not rule.startswith('!') and '$' not in rule and '##' not in rule:
            if host := blocked_host(rule):
                blocks.add(host)

    # A DOMAIN-SUFFIX block for a parent would also reject an excepted child.
    # Keep independent sibling blocks and the existing exact local exclusions.
    blocked_parents = {parent for host in exceptions for parent in host_suffixes(host)}
    blocks.difference_update(blocked_parents, {host.lower() for host in ignored})
    return sorted(host for host in blocks if exceptions.isdisjoint(host_suffixes(host)))


def download_rules(url):
    from scanner import fetch

    print('loading... ' + url)
    text = fetch(url, timeout=30).text
    if not text.lstrip('\ufeff \r\n\t').startswith('[Adblock Plus'):
        raise SystemExit('Unexpected ad list format from ' + url)
    return text


def main():
    sources = [download_rules(url) for url in rules_url]
    with (RESULTANT / 'ad_ignore.list').open(encoding='utf-8') as file:
        ignored = [line.strip() for line in file if line.strip() and not line.startswith('#')]
    domains = extract_domains((line for source in sources for line in source.splitlines()), ignored)
    write_list(RESULTANT / 'ad.list', 'adblock rules refresh time', timestamp(), domains)
    print('done.')


if __name__ == '__main__':
    main()
