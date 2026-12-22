"""NHSA public listing diagnostic, read-only. No automatic publication."""
import json
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[0].parent
SOURCES = [
    'https://www.nhsa.gov.cn/col/col104/index.html',
    'https://www.nhsa.gov.cn/col/col109/index.html',
]
ARTICLE = re.compile(r'/art/\d{4}/\d{1,2}/\d{1,2}/art_\d+_\d+\.html$')
URL_HINT = re.compile(r'(?:/art/\d{4}/\d{1,2}/\d{1,2}/art_\d+_\d+\.html|(?:https?:)?//[^\s"\'<>]+(?:list|search|query|api)[^\s"\'<>]*)', re.I)

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current = None
        self.words = []
        self.links = []
        self.scripts = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a':
            self.current = attrs.get('href')
            self.words = []
        if tag == 'script' and attrs.get('src'):
            self.scripts.append(attrs['src'])
    def handle_data(self, text):
        if self.current is not None:
            self.words.append(text)
    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            self.links.append((self.current, ' '.join(' '.join(self.words).split())))
            self.current = None
            self.words = []

def main():
    records = json.loads((ROOT / 'policies.json').read_text(encoding='utf-8'))
    known = {str(p.get('url', '')).split('?')[0] for p in records if isinstance(p, dict)}
    report = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'existing_records': len(records), 'sources': [], 'candidates': [], 'note': 'Diagnostic only. No changes to policies.json.'}
    seen = set()
    for source in SOURCES:
        info = {'url': source, 'http_status': None, 'html_bytes': 0, 'total_links': 0, 'article_links': 0, 'known_links': 0, 'new_candidates': 0, 'sample_article_urls': [], 'script_sources': [], 'html_article_url_hints': [], 'possible_endpoint_hints': [], 'error': None}
        try:
            req = urllib.request.Request(source, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html'})
            with urllib.request.urlopen(req, timeout=25) as response:
                info['http_status'] = response.status
                raw = response.read(2_000_000)
                info['html_bytes'] = len(raw)
                charset = response.headers.get_content_charset() or 'utf-8'
            html = raw.decode(charset, errors='replace')
            parser = PageParser()
            parser.feed(html)
            info['total_links'] = len(parser.links)
            info['script_sources'] = [urljoin(source, x) for x in parser.scripts][:25]
            hints = list(dict.fromkeys(URL_HINT.findall(html)))
            info['html_article_url_hints'] = [x for x in hints if '/art/' in x][:10]
            info['possible_endpoint_hints'] = [x[:250] for x in hints if '/art/' not in x][:15]
            articles = set()
            for href, title in parser.links:
                url = urljoin(source, href).split('#')[0].split('?')[0]
                if urlparse(url).netloc != 'www.nhsa.gov.cn' or not ARTICLE.search(url):
                    continue
                articles.add(url)
                if url in known:
                    info['known_links'] += 1
                elif url not in seen and len(title) >= 8:
                    report['candidates'].append({'title': title, 'url': url, 'source_list': source, 'status': 'pending_manual_verification'})
                    info['new_candidates'] += 1
                seen.add(url)
            info['article_links'] = len(articles)
            info['sample_article_urls'] = sorted(articles)[:5]
        except Exception as exc:
            info['error'] = type(exc).__name__ + ': ' + str(exc)
        report['sources'].append(info)
    report['candidate_count'] = len(report['candidates'])
    report['diagnosis'] = 'Review script_sources and HTML hints if article_links is zero. No live API was tested.'
    (ROOT / 'discovery_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Candidate count:', report['candidate_count'])
    for item in report['sources']:
        print('Source:', item['url'], 'HTTP:', item['http_status'], 'links:', item['article_links'], 'scripts:', len(item['script_sources']), 'error:', item['error'])

if __name__ == '__main__':
    main()


