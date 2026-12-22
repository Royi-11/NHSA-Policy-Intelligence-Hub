"""NHSA policy URL discovery from public listing HTML; review-only."""
import json
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ['https://www.nhsa.gov.cn/col/col104/index.html', 'https://www.nhsa.gov.cn/col/col109/index.html']
ARTICLE_PATH = re.compile(r'/art/\d{4}/\d{1,2}/\d{1,2}/art_\d+_\d+\.html')

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.href = None
        self.words = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href = dict(attrs).get('href')
            self.words = []
    def handle_data(self, text):
        if self.href is not None:
            self.words.append(text)
    def handle_endtag(self, tag):
        if tag == 'a' and self.href is not None:
            self.links.append((self.href, ' '.join(' '.join(self.words).split())))
            self.href = None
            self.words = []

def main():
    existing = json.loads((ROOT / 'policies.json').read_text(encoding='utf-8'))
    known = {str(item.get('url', '')).split('?')[0] for item in existing if isinstance(item, dict)}
    found = {}
    sources = []
    for source in SOURCES:
        info = {'url': source, 'http_status': None, 'html_bytes': 0, 'html_article_paths': 0, 'new_urls': 0, 'error': None}
        try:
            req = urllib.request.Request(source, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html'})
            with urllib.request.urlopen(req, timeout=25) as response:
                info['http_status'] = response.status
                raw = response.read(2_000_000)
                info['html_bytes'] = len(raw)
                charset = response.headers.get_content_charset() or 'utf-8'
            html = raw.decode(charset, errors='replace')
            paths = set(ARTICLE_PATH.findall(html))
            info['html_article_paths'] = len(paths)
            parser = Links()
            parser.feed(html)
            titles = {}
            for href, title in parser.links:
                url = urljoin(source, href).split('?')[0].split('#')[0]
                if ARTICLE_PATH.search(url) and title:
                    titles[url] = title
            for path in sorted(paths):
                url = urljoin('https://www.nhsa.gov.cn', path)
                if urlparse(url).netloc != 'www.nhsa.gov.cn' or url in known or url in found:
                    continue
                found[url] = {'url': url, 'title': titles.get(url, ''), 'source_list': source, 'status': 'pending_manual_verification', 'note': 'Verify title, publication date, agency, article content and relevance before adding to policies.json.'}
                info['new_urls'] += 1
        except Exception as exc:
            info['error'] = type(exc).__name__ + ': ' + str(exc)
        sources.append(info)
    report = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'existing_records': len(existing), 'sources': sources, 'candidate_count': len(found), 'candidates': list(found.values()), 'note': 'URL discovery only. No modifications to policies.json. Blank titles need manual review.'}
    (ROOT / 'discovery_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Candidate URLs:', len(found))
    for source in sources:
        print(source)

if __name__ == '__main__':
    main()



