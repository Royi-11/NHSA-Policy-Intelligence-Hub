"""Merge human-reviewed policy records without changing live policies.json."""
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent
ALLOWED = {'医保目录', '药品价格', '医保支付', '创新药政策', '其他'}

def normalize(url):
    p = urlsplit(url.strip())
    if p.scheme != 'https' or p.netloc != 'www.nhsa.gov.cn' or not p.path.startswith('/art/'):
        raise ValueError('URL must be an HTTPS NHSA article link: ' + url)
    return urlunsplit((p.scheme, p.netloc, p.path, '', ''))

def main():
    existing = json.loads((ROOT/'policies.json').read_text(encoding='utf-8'))
    reviewed = json.loads((ROOT/'approved_policies.json').read_text(encoding='utf-8'))
    if not isinstance(existing, list) or not isinstance(reviewed, list):
        raise ValueError('Both JSON files must contain arrays')
    by_url = {normalize(r['url']):r for r in existing}
    added = 0
    for i, r in enumerate(reviewed, 1):
        if r.get('approved') is not True:
            continue
        fields = ('title','date','agency','category','summary','url')
        if any(not isinstance(r.get(k), str) or not r[k].strip() for k in fields):
            raise ValueError(f'Approved record {i} is missing required fields')
        if r['category'] not in ALLOWED:
            raise ValueError(f'Invalid category in record {i}')
        from datetime import date
        date.fromisoformat(r['date'])
        key = normalize(r['url'])
        if key in by_url:
            continue
        by_url[key] = {k:r[k].strip() for k in fields}
        added += 1
    result = sorted(by_url.values(), key=lambda r:r['date'], reverse=True)
    (ROOT/'policies_reviewed.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Existing: {len(existing)}; approved new: {added}; output: {len(result)}. Live policies.json unchanged.')

if __name__ == '__main__': main()
