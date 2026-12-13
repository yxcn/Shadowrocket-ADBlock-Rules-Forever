"""Print APNIC China IPv4 records on demand. Not part of the daily build."""
import re

from scanner import fetch_html

SOURCE = 'http://ftp.apnic.net/apnic/stats/apnic/delegated-apnic-latest'
RECORD = re.compile(r'^apnic\|CN\|ipv4\|(.+)\|(\d+)\|\d+\|\w+$')


def fetchHTML(url):
    print('Downloading... ' + url)
    return fetch_html(url).split('\n')


if __name__ == '__main__':
    for line in filter(RECORD.match, fetchHTML(SOURCE)):
        print(line)
