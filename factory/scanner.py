"""Shared HTTP downloads and optional domain reachability checks."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

import requests

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36',
    'Cache-Control': 'max-age=0',
    'Accept-Language': 'zh-CN,zh;q=0.8,zh-HK;q=0.6,zh-TW;q=0.4,en;q=0.2',
    'Connection': 'keep-alive'
}


def fetch(url, *, wait_after_last=False, **options):
    for attempt in range(5):
        response = requests.get(url, **options)
        if response.status_code == 200:
            return response
        if attempt < 4 or wait_after_last:
            time.sleep(1)
    raise SystemExit(f'error in request {url}\n\treturn code: {response.status_code}')


def fetch_html(url):
    response = fetch(url, wait_after_last=True)
    response.encoding = 'utf-8'
    return response.text


def needs_proxy(domain):
    # Any HTTP response counts as reachable. Try the bare domain only on failure.
    for prefix in ('http://www.', 'http://'):
        try:
            requests.get(prefix + domain, timeout=10, headers=HEADERS)
            return False
        except Exception:  # Preserve fallback for all request failures.
            continue
    return True


def scan(domains, workers):
    proxy, direct = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(needs_proxy, host): host for host in domains}
        for future in as_completed(pending):
            host = pending.pop(future)
            blocked = future.result()
            (proxy if blocked else direct).append(host)
            print(f'[Doamins Remain: {len(pending)}]\tProxy {blocked}：{host}')
    return proxy, direct


if __name__ == '__main__':
    domains = []  # Fill in the domains to check manually.
    proxy, direct = scan(domains, 5)
    print('domains_proxy:\t', proxy)
    print('domains_direct:\t', direct)
