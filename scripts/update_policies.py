"""Conservative NHSA policy discovery. Never auto-publishes unverified records."""
import json
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://www.nhsa.gov.cn/'
LIST_PAGES = [
    'https://www.nhsa.gov.cn/col/col104/index.html',
    'https://www.nhsa.gov.cn/col/col109/index.html',
]
class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.href = None; self.parts = []; self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.href = dict(attrs).get('href'); self.parts = []
    def handle_data(self, data):
        if self.href is not None: self.parts.append(data)
    def handle_endtag(self, tag):
        if tag == 'a' and self.href is not None:
            self.links.append((self.href, ' '.join(' '.join(self.parts).split())))
            self.href = None; self.parts = []

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'PolicyMonitor/0.1 (public policy discovery; manual review)', 'Accept': 'text/html'})
    with urllib.request.urlopen(req, timeout=20) as resp:
        charset = resp.headers.get_content_charset() or 'utf-8'
        return resp.read(2_000_000).decode(charset, errors='replace')

def main():
    existing_path = ROOT / 'policies.json'
    existing = json.loads(existing_path.read_text(encoding='utf-8')) if existing_path.exists() else []
    known = {p.get('url', '').split('?')[0] for p in existing if isinstance(p, dict)}
    candidates = {}
    errors = []
    for page in LIST_PAGES:
        try:
            parser = LinkParser(); parser.feed(fetch(page))
            for href, title in parser.links:
                url = urljoin(page, href).split('#')[0].split('?')[0]
                if urlparse(url).netloc != 'www.nhsa.gov.cn' or not re.search(r'/art/\d{4}/\d{1,2}/\d{1,2}/art_\d+_\d+\.html$', url): continue
                if url in known or len(title) < 8: continue
                candidates[url] = {'title': title, 'url': url, 'status': 'pending_manual_verification', 'source_list': page}
        except Exception as exc:
            errors.append({'source': page, 'error': str(exc)})
    report = {'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'existing_records': len(existing), 'candidate_count': len(candidates), 'candidates': list(candidates.values()), 'errors': errors, 'note': 'No records automatically added to policies.json. Verify title, date, publisher, summary and URL before publication.'}
    (ROOT / 'discovery_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f"Found {len(candidates)} candidates; {len(errors)} fetch errors. See discovery_report.json")
    if errors: print('Some sources failed; review report. No policy data was changed.')

if __name__ == '__main__': main()
