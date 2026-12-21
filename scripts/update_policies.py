"""NHSA discovery diagnostics: read-only; does not alter policies.json."""
import json, re, urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ["https://www.nhsa.gov.cn/col/col104/index.html", "https://www.nhsa.gov.cn/col/col109/index.html"]
ARTICLE = re.compile(r"/art/\d{4}/\d{1,2}/\d{1,2}/art_\d+_\d+\.html$")

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.current = None; self.words = []; self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.current = dict(attrs).get('href'); self.words = []
    def handle_data(self, text):
        if self.current is not None: self.words.append(text)
    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            self.links.append((self.current, ' '.join(' '.join(self.words).split())))
            self.current = None; self.words = []

def main():
    existing = json.loads((ROOT / 'policies.json').read_text(encoding='utf-8'))
    known = {str(x.get('url','')).split('?')[0] for x in existing if isinstance(x,dict)}
    report = {'checked_at_utc':datetime.now(timezone.utc).isoformat(), 'existing_records':len(existing), 'sources':[], 'candidates':[], 'note':'Read-only discovery. Zero candidates does not prove no new policies.'}
    seen = set()
    for source in SOURCES:
        info = {'url':source, 'http_status':None, 'html_bytes':0, 'total_links':0, 'article_links':0, 'known_links':0, 'new_candidates':0, 'sample_article_urls':[], 'error':None}
        try:
            req = urllib.request.Request(source, headers={'User-Agent':'Mozilla/5.0 (compatible; NHSA-policy-monitor/0.2)','Accept':'text/html'})
            with urllib.request.urlopen(req, timeout=25) as response:
                info['http_status'] = response.status
                raw = response.read(2_000_000)
                info['html_bytes'] = len(raw)
                charset = response.headers.get_content_charset() or 'utf-8'
            parser = Links(); parser.feed(raw.decode(charset,errors='replace'))
            info['total_links'] = len(parser.links)
            article_urls = set()
            for href,title in parser.links:
                url = urljoin(source,href).split('#')[0].split('?')[0]
                if urlparse(url).netloc != 'www.nhsa.gov.cn' or not ARTICLE.search(url): continue
                article_urls.add(url)
                if url in known: info['known_links'] += 1
                elif url not in seen and len(title)>=8:
                    report['candidates'].append({'title':title,'url':url,'source_list':source,'status':'pending_manual_verification'})
                    info['new_candidates'] += 1
                seen.add(url)
            info['article_links'] = len(article_urls)
            info['sample_article_urls'] = sorted(article_urls)[:5]
        except Exception as exc: info['error'] = f'{type(exc).__name__}: {exc}'
        report['sources'].append(info)
    report['candidate_count'] = len(report['candidates'])
    report['diagnosis'] = 'At least one listing returned no article links; inspect official page structure or dynamic API before enabling automatic publishing.' if any(x['article_links']==0 for x in report['sources']) else 'Article links were extracted; manually verify candidates before publication.'
    (ROOT/'discovery_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'candidate_count':report['candidate_count'],'sources':report['sources'],'diagnosis':report['diagnosis']},ensure_ascii=False,indent=2))

if __name__ == '__main__': main()

