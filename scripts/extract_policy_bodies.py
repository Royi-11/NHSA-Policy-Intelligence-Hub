"""V5.1.1 NHSA body extraction pilot; never publishes results."""
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen
from html.parser import HTMLParser

INPUT = Path('discovery_report.json')
LIMIT = 5

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'nav', 'footer'):
            self.hidden += 1
        if not self.hidden and tag in ('p', 'div', 'br', 'li', 'h1', 'h2', 'h3', 'tr'):
            self.parts.append('\n')
    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'nav', 'footer') and self.hidden:
            self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def official_url(value):
    value = str(value or '').strip().lstrip('[(').rstrip('])')
    parts = urlsplit(value)
    if parts.scheme != 'https' or parts.hostname != 'www.nhsa.gov.cn':
        return ''
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ''))

def fetch(url):
    error = None
    for attempt in range(3):
        try:
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html,text/plain,*/*'})
            with urlopen(req, timeout=30) as response:
                raw = response.read(3_000_000)
                charset = response.headers.get_content_charset() or 'utf-8'
            for encoding in dict.fromkeys((charset, 'utf-8-sig', 'gb18030')):
                try:
                    return raw.decode(encoding)
                except (UnicodeDecodeError, LookupError):
                    continue
            return raw.decode('utf-8', errors='replace')
        except Exception as exc:
            error = exc
            time.sleep(attempt + 1)
    raise RuntimeError(str(error))

def tidy(text):
    text = text.replace('\u3000', ' ').replace('\xa0', ' ')
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in text.splitlines()]
    return '\n'.join(line for line in lines if line)

def html_text(html):
    parser = VisibleText()
    parser.feed(html)
    text = tidy(''.join(parser.parts))
    # Remove header and footer without deleting substantive article text.
    starts = [text.find(s) for s in ('各相关企业：', '近日，', '各省、自治区', '各有关单位：') if s in text]
    if starts:
        text = text[min(starts):]
    for marker in ('中国医保，一生守护！', '\n分享到:', '\n【打印】'):
        if marker in text:
            text = text.split(marker, 1)[0]
    return text.strip()

def txt_links(attachments):
    links = []
    for value in attachments if isinstance(attachments, list) else []:
        url = official_url(value)
        # NHSA download endpoints end with downfile.jsp, with filename=*.txt in query.
        if url and re.search(r'(?:filename=)[^&]*\.txt(?:&|$)', url, flags=re.I):
            links.append(url)
    return links

def main():
    report = json.loads(INPUT.read_text(encoding='utf-8'))
    candidates = report.get('candidates', [])
    if not isinstance(candidates, list):
        raise ValueError('candidates must be a list')
    records = []
    for item in candidates[:LIMIT]:
        url = official_url(item.get('url'))
        record = {'url': url, 'title': item.get('title', ''), 'date': item.get('date', ''),
                  'source_type': '', 'source_url': url, 'body': '', 'body_chars': 0,
                  'quality': 'failed', 'error': None}
        try:
            if not url:
                raise ValueError('Invalid NHSA article URL')
            links = txt_links(item.get('attachments', []))
            errors = []
            body = ''
            for link in links:
                try:
                    candidate = tidy(fetch(link))
                    if len(candidate) >= 100 and '<html' not in candidate[:300].lower():
                        body = candidate
                        record['source_type'] = 'official_txt_attachment'
                        record['source_url'] = link
                        break
                    errors.append('TXT attachment too short or HTML response')
                except Exception as exc:
                    errors.append('TXT retrieval: ' + str(exc))
            if not body:
                body = html_text(fetch(url))
                record['source_type'] = 'html_fallback_unverified'
            record['body_chars'] = len(body)
            record['body'] = body[:30000]
            if len(body) > 30000:
                errors.append('Text truncated to 30000 characters')
            if len(body) < 100 or '文件下载链接：' in body and len(body) < 900:
                record['quality'] = 'incomplete'
            elif record['source_type'] == 'official_txt_attachment':
                record['quality'] = 'extracted_needs_review'
            else:
                record['quality'] = 'extracted_needs_review'
            record['error'] = '; '.join(errors) or None
        except Exception as exc:
            record['error'] = str(exc)
        records.append(record)
    Path('policy_body_pilot.json').write_text(json.dumps({
        'checked_at_source': report.get('checked_at_utc'), 'records': records,
        'note': 'Pilot text extraction; all records require manual source review; no auto-publication.'
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Processed:', len(records), 'Quality:', [r['quality'] for r in records])

if __name__ == '__main__':
    main()

