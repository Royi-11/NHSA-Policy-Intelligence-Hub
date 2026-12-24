# V5.1: NHSA policy body extraction pilot"""V5.1 pilot: extract up to 5 official NHSA article bodies, review only."""
import json, re, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit, urlunsplit
from html.parser import HTMLParser

INPUT = Path('discovery_report.json')
LIMIT = 5

class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style','nav','footer'): self.skip+=1
        if tag in ('p','div','br','li','h1','h2','h3','tr'): self.parts.append('\n')
    def handle_endtag(self, tag):
        if tag in ('script','style','nav','footer') and self.skip: self.skip-=1
    def handle_data(self, data):
        if not self.skip: self.parts.append(data)

def clean_url(s):
    s=str(s or '').strip().lstrip('[(').rstrip('])')
    p=urlsplit(s)
    if p.scheme!='https' or p.netloc.lower()!='www.nhsa.gov.cn': return ''
    return urlunsplit((p.scheme,p.netloc,p.path,p.query,''))

def get(url):
    last=None
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 (policy research; review only)'}),timeout=25) as r:
                raw=r.read(2_000_000)
                charset=r.headers.get_content_charset() or 'utf-8'
            for enc in dict.fromkeys([charset,'utf-8','gb18030']):
                try: return raw.decode(enc)
                except (UnicodeDecodeError,LookupError): pass
            return raw.decode('utf-8',errors='replace')
        except Exception as e:
            last=e; time.sleep(attempt+1)
    raise RuntimeError(str(last))

def tidy(s):
    s=s.replace('\u3000',' ').replace('\xa0',' ')
    lines=[re.sub(r'[ \t]+',' ',x).strip() for x in s.splitlines()]
    return '\n'.join(x for x in lines if x)

def extract_html(html,title):
    # Prefer content container if site has one; otherwise use conservative text fallback.
    match=re.search(r'<(?:div|article)[^>]+(?:id|class)=["\'][^"\']*(?:article-content|TRS_Editor|articleContent|content-body)[^"\']*["\'][^>]*>',html,re.I)
    if match:
        html=html[match.end():]
        html=re.split(r'</(?:article|div)>',html,maxsplit=1,flags=re.I)[0]
    parser=Text(); parser.feed(html)
    text=tidy(''.join(parser.parts))
    # Do not silently claim full text when article container is not recognized.
    return text, bool(match)

def main():
    data=json.loads(INPUT.read_text(encoding='utf-8'))
    rows=data.get('candidates',[])
    if not isinstance(rows,list): raise ValueError('candidates must be a JSON array')
    out=[]
    for row in rows[:LIMIT]:
        url=clean_url(row.get('url')); title=row.get('title','')
        result={'url':url,'title':title,'date':row.get('date',''),'source_type':'','body':'','body_chars':0,'quality':'needs_manual_review','error':None}
        try:
            if not url: raise ValueError('invalid official article URL')
            attachments=row.get('attachments',[])
            if not isinstance(attachments,list): attachments=[]
            txt=next((clean_url(x) for x in attachments if clean_url(x).lower().split('?')[0].endswith('.txt')),None)
            if txt:
                body=tidy(get(txt)); result['source_type']='official_txt_attachment'
            else:
                body,container_found=extract_html(get(url),title)
                result['source_type']='html_article_container' if container_found else 'html_fallback_unverified'
            result['body']=body[:30000]; result['body_chars']=len(body)
            if len(body)<100: result['error']='short text; inspect official source'
            if len(body)>30000: result['error']='body truncated at 30000 characters'
        except Exception as exc: result['error']=str(exc)
        out.append(result)
    Path('policy_body_pilot.json').write_text(json.dumps({'checked_at_source':data.get('checked_at_utc'),'records':out,'note':'Extracted text only; not a verified summary or analysis. Do not publish automatically.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Processed',len(out),'records; errors:',sum(bool(r['error']) for r in out))

if __name__=='__main__': main()
