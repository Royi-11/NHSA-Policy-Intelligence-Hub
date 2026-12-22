"""NHSA public policy discovery V3.5: metadata, rules, review only."""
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
MAX_ARTICLES = 15

class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.in_title = False; self.in_h1 = False
        self.title = []; self.h1 = []; self.attachments = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'title': self.in_title = True
        if tag == 'h1': self.in_h1 = True
        if tag == 'a' and '/module/download/downfile.jsp' in a.get('href',''):
            self.attachments.append(a['href'])
    def handle_endtag(self, tag):
        if tag == 'title': self.in_title = False
        if tag == 'h1': self.in_h1 = False
    def handle_data(self, text):
        if self.in_title: self.title.append(text)
        if self.in_h1: self.h1.append(text)

def fetch(url):
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0','Accept':'text/html'})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read(2_000_000)
                charset = r.headers.get_content_charset() or 'utf-8'
            return raw.decode(charset, errors='replace')
        except Exception as exc:
            last = exc
            if attempt < 2: time.sleep(2 * (attempt + 1))
    raise last

def clean(value):
    return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', value)).split())

def classify(title):
    if re.search(r'比赛|大赛|获奖|宣传短视频|征文', title): return '其他', '低'
    if re.search(r'医保药品目录|药品目录调整|谈判药品|商保创新药目录|参照药预沟通', title): return '医保目录', '高'
    if re.search(r'创新药|新上市药品', title): return '创新药政策', '高'
    if re.search(r'药品价格|首发价格|挂网|招采|集采|价格形成', title): return '药品价格', '高'
    if re.search(r'医保支付|按病种付费|DRG|DIP|特例单议|CAR-T', title, re.I): return '医保支付', '高'
    if re.search(r'医疗机构|医用耗材|智能监管|基金监管', title): return '其他', '中'
    return '其他', '待评估'

def extract(url, html):
    p = Page(); p.feed(html)
    title = clean(' '.join(p.h1)) or clean(' '.join(p.title))
    title = re.sub(r'^国家医疗保障局\s*(政策法规|通知公告|医保动态|政策解读)\s*', '', title).strip()
    text = clean(html)
    m = re.search(r'发布日期\s*[：:]\s*(\d{4}-\d{1,2}-\d{1,2})', text)
    if not m: m = re.search(r'日期\s*[：:]\s*(\d{4}-\d{1,2}-\d{1,2})', text)
    date = m.group(1) if m else ''
    m = re.search(r'发文字号\s*[：:]\s*(?:begin\s*--\s*>\s*)?([^\s<]{1,40})', text)
    number = m.group(1).strip() if m else ''
    if number in ('-', '--', '—'): number = ''
    category, relevance = classify(title)
    return {'url':url,'title':title,'date':date,'document_number':number,'agency':'','category':category,'relevance':relevance,'summary':'','attachments':list(dict.fromkeys(urljoin(url,x) for x in p.attachments))[:10], 'status':'pending_manual_verification'}

def main():
    existing = json.loads((ROOT/'policies.json').read_text(encoding='utf-8'))
    known = {str(p.get('url','')).split('?')[0] for p in existing if isinstance(p,dict)}
    paths = set(); errors = []; source_results = []
    for source in SOURCES:
        try:
            html = fetch(source)
            matches = set(ARTICLE.findall(html)); paths.update(matches)
            source_results.append({'url':source,'article_paths':len(matches),'error':None})
        except Exception as exc:
            errors.append({'url':source,'error':str(exc)})
            source_results.append({'url':source,'article_paths':0,'error':str(exc)})
    urls = [urljoin('https://www.nhsa.gov.cn', p) for p in paths]
    urls = [u for u in urls if u not in known]
    urls.sort(key=lambda u:tuple(map(int,re.search(r'/art/(\d{4})/(\d{1,2})/(\d{1,2})/',u).groups())),reverse=True)
    candidates = []
    for url in urls[:MAX_ARTICLES]:
        try: candidates.append(extract(url,fetch(url)))
        except Exception as exc: candidates.append({'url':url,'status':'fetch_failed','error':str(exc)})
        time.sleep(0.5)
    report = {'checked_at_utc':datetime.now(timezone.utc).isoformat(),'existing_records':len(existing),'source_results':source_results,'discovered_unmatched_urls':len(urls),'checked_article_count':len(candidates),'candidates':candidates,'errors':errors,'note':'Rule classifications are provisional. Review all titles, dates, numbers, categories and attachments. Does not update policies.json.'}
    (ROOT/'discovery_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Candidates checked:',len(candidates),'source errors:',len(errors))

if __name__ == '__main__': main()
