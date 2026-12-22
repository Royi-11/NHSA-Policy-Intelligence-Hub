"""NHSA policy metadata discovery; review only, never updates policies.json."""
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ['https://www.nhsa.gov.cn/col/col104/index.html', 'https://www.nhsa.gov.cn/col/col109/index.html']
ARTICLE = re.compile(r'/art/\d{4}/\d{1,2}/\d{1,2}/art_\d+_\d+\.html')
MAX_ARTICLES = 15  # small, respectful pilot; expand only after validation

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title_on = False
        self.h1_on = False
        self.title = []
        self.h1 = []
        self.meta = {}
        self.attachments = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'title': self.title_on = True
        if tag == 'h1': self.h1_on = True
        if tag == 'meta':
            key = (a.get('name') or a.get('property') or '').lower()
            if key: self.meta[key] = a.get('content', '')
        if tag == 'a' and a.get('href') and '/module/download/downfile.jsp' in a['href']:
            self.attachments.append(a['href'])
    def handle_endtag(self, tag):
        if tag == 'title': self.title_on = False
        if tag == 'h1': self.h1_on = False
    def handle_data(self, data):
        if self.title_on: self.title.append(data)
        if self.h1_on: self.h1.append(data)

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (NHSA public policy metadata review)', 'Accept': 'text/html'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(2_000_000).decode(r.headers.get_content_charset() or 'utf-8', errors='replace')

def clean(s):
    return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', s)).split())

def extract(url, html):
    p = Metadata(); p.feed(html)
    title = clean(' '.join(p.h1)) or clean(p.meta.get('og:title', '')) or clean(' '.join(p.title))
    # Publication date from the article's labeled metadata, not URL alone.
    match = re.search(r'发布日期\s*[：:]\s*(\d{4}-\d{1,2}-\d{1,2})', clean(html))
    date = match.group(1) if match else ''
    if not date:
        match = re.search(r'日期\s*[：:]\s*(\d{4}-\d{1,2}-\d{1,2})', clean(html))
        if match: date = match.group(1)
    number = re.search(r'发文字号\s*[：:]\s*([^\s]{3,35})', clean(html))
    return {'url': url, 'title': title, 'date': date, 'document_number': number.group(1) if number else '', 'agency': '', 'category': '', 'summary': '', 'attachments': list(dict.fromkeys(urljoin(url, x) for x in p.attachments))[:10], 'status': 'pending_manual_verification'}

def main():
    records = json.loads((ROOT/'policies.json').read_text(encoding='utf-8'))
    known = {str(x.get('url', '')).split('?')[0] for x in records if isinstance(x, dict)}
    paths = set(); errors = []
    for source in SOURCES:
        try:
            html = get(source)
            paths.update(ARTICLE.findall(html))
        except Exception as exc:
            errors.append({'url': source, 'error': str(exc)})
    urls = sorted((urljoin('https://www.nhsa.gov.cn', p) for p in paths), reverse=True)
    urls = [u for u in urls if u not in known]
    # newest by date encoded in URL, not lexical ordering of month/day
    urls.sort(key=lambda u: tuple(int(x) for x in re.search(r'/art/(\d{4})/(\d{1,2})/(\d{1,2})/', u).groups()), reverse=True)
    candidates = []
    for url in urls[:MAX_ARTICLES]:
        try:
            candidates.append(extract(url, get(url)))
        except Exception as exc:
            candidates.append({'url': url, 'status': 'fetch_failed', 'error': str(exc)})
        time.sleep(0.5)
    report = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'existing_records': len(records), 'discovered_unmatched_urls': len(urls), 'checked_article_count': len(candidates), 'candidates': candidates, 'errors': errors, 'note': 'Pilot checks at most 15 URLs. All extracted fields require review. Does not update policies.json.'}
    (ROOT/'discovery_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Unmatched URLs:', len(urls), 'article pages checked:', len(candidates), 'errors:', len(errors))

if __name__ == '__main__': main()
