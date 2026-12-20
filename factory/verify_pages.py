"""Check the same canonical Pages URLs used by clients, allowing for CDN propagation."""
import argparse
from hashlib import sha256
import time

import requests

from publications import BASE_URL, PROFILE, PUBLISHED_LISTS, QRS, ROOT, SPLIT, verify

PUBLIC_FILES = (PROFILE, SPLIT, *PUBLISHED_LISTS, *QRS)


def check_url(path):
    name = path.relative_to(ROOT).as_posix()
    expected = sha256(path.read_bytes()).hexdigest()
    response = requests.get(BASE_URL + name, headers={'Cache-Control': 'no-cache'},
                            timeout=(5, 20), allow_redirects=False)
    if response.status_code != 200:
        raise ValueError(f'{name}: HTTP {response.status_code}')
    actual = sha256(response.content).hexdigest()
    if actual != expected:
        raise ValueError(f'{name}: expected {expected}, got {actual}')
    print(f'{name}: HTTP 200, {len(response.content)} bytes, SHA256 {actual}', flush=True)


def verify_pages(wait=0):
    verify()
    deadline = time.monotonic() + wait
    while True:
        try:
            for path in PUBLIC_FILES:
                check_url(path)
            return
        except (ValueError, requests.RequestException) as error:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise
            print(f'{error}. Waiting for Pages ({remaining:.0f}s left)', flush=True)
            time.sleep(min(30, remaining))


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--wait', type=int, default=0, help='retry window in seconds')
    verify_pages(args.parse_args().wait)
