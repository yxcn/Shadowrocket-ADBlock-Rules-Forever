"""First-match checks for the DNS Plus configuration."""
import re

IPV4 = re.compile(r'\d{1,3}(?:\.\d{1,3}){3}')


def suffixes(host, min_labels=1):
    """Include the host itself, then each parent down to the requested depth."""
    yield host
    labels = host.split('.')
    for start in range(1, len(labels) - min_labels + 1):
        yield '.'.join(labels[start:])


def parse_domain(line):
    if line.startswith(('DOMAIN,', 'DOMAIN-SUFFIX,')):
        kind, host, policy = line.partition('#')[0].strip().split(',')
        return kind, host.lower(), policy.upper()


def domains(text):
    return filter(None, map(parse_domain, text.splitlines()))


def compact(text, seen=None):
    """Remove only fully covered domain rules. Exact exceptions keep their subtree."""
    if seen is None:
        seen = {'DOMAIN': set(), 'DOMAIN-SUFFIX': set()}
    output = []
    for line in text.splitlines(keepends=True):
        if parsed := parse_domain(line):
            kind, host, _ = parsed
            if host in seen[kind] or not seen['DOMAIN-SUFFIX'].isdisjoint(suffixes(host)):
                continue
            seen[kind].add(host)
        output.append(line)
    return ''.join(output)


def verify_dns(content):
    # Check placement even if a future template edit would cause compact()
    # to discard the more specific blocks.
    start = content.index('DOMAIN-SUFFIX,doubleclick.net,Reject')
    for entry in ('google.com', 'cloudfront.net', 'amazonaws.com', 'microsoft.com'):
        if content.index(f'DOMAIN-SUFFIX,{entry},Proxy') < start:
            raise ValueError('Broad proxy above ad rules: ' + entry)
    if compact(content) != content:
        raise ValueError('Unreachable domain rule')
    expected = {
        'DIRECT': ('c.pki.goog cdn-china.ampproject.org checkin.gstatic.com '
                   'clientservices.googleapis.com connectivitycheck.gstatic.com '
                   'csi.gstatic.com dl.google.com firebase-settings.crashlytics.com '
                   'fonts.googleapis.com fonts.gstatic.com g0.gstatic.com g1.gstatic.com '
                   'i.pki.goog o.pki.goog ocsp.pki.goog redirector.gvt1.com '
                   'safebrowsing.googleapis.com ssl.gstatic.com tools.google.com '
                   'update.googleapis.com www.apple.com.cn apple.cn www.icloud.com.cn '
                   'dns.alidns.com doh.pub tongyi.aliyun.com'),
        'AI': ('api.openai.com chatgpt.com cdn.oaistatic.com files.oaiusercontent.com '
               'api.anthropic.com claude.ai claude.com claudeusercontent.com '
               'chat.com sora.com chatgpt.livekit.cloud'),
        'REJECT': 'ad.doubleclick.net www.google-analytics.com pagead2.googlesyndication.com',
        'PROXY': ('www.gstatic.com cdn.ampproject.org imasdk.googleapis.com accounts.google.com '
                  'www.google.com www.apple.com www.icloud.com login.microsoftonline.com '
                  'www.youtube.com www.capcut.com capcutcdn.com capcutapi.com chat.qwen.ai '
                  'lv-api.ulikecam.com lv-pc-api.ulikecam.com example.cloudfront.net '
                  'example.amazonaws.com challenges.cloudflare.com api-h2.tiktokv.com '
                  'www.tiktok.com api.tiktokv.eu api.tiktokv.us v45.tiktokcdn.com '
                  'v16.tiktokcdn-us.com v16.tiktokcdn-eu.com v16.tiktokrow-cdn.com'),
    }
    # Check the first domain match, including the order of exact and suffix entries.
    rules = list(domains(content.split('DOMAIN-SET,', 1)[0]))
    if sum(policy == 'REJECT' for _, _, policy in rules) < 30000:
        raise ValueError('Advertising list unexpectedly small')
    for policy, hosts in expected.items():
        for host in hosts.split():
            actual = next((target for kind, name, target in rules
                           if name == host or kind == 'DOMAIN-SUFFIX' and host.endswith('.' + name)), None)
            if actual != policy:
                raise ValueError(f'{host}: expected {policy}, got {actual}')
