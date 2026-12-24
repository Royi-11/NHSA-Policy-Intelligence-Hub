"""V5.2.1: conservative extractive policy summary drafts; no publishing."""
import json, re
from pathlib import Path

SRC=Path('policy_body_pilot.json')
OUT=Path('policy_summary_drafts.json')
TAGS={'医保目录':['医保目录','药品目录','谈判药品'],'药品价格':['首发价格','挂网价格','定价','价格稳定期'],'医保支付':['支付标准','医保支付','DRG','DIP'],'医院准入':['医疗机构','临床意见书','医院采购'],'集采':['集中带量采购','集采','中选价格']}
DATE_RE=re.compile(r'20\d{2}年\d{1,2}月\d{1,2}日(?:起|前|至)?')
HEAD_RE=re.compile(r'^(?:[一二三四五六七八九十]+、|\d+(?:[.．]\d+)*[.．])')

def fragments(text):
    lines=[re.sub(r'\s+',' ',x).strip() for x in text.splitlines() if x.strip()]
    parts=[]
    for line in lines:
        parts.extend(x.strip() for x in re.split(r'(?<=[。！？；])',line) if x.strip())
    return parts

def build(rec):
    body=rec.get('body') or ''
    parts=fragments(body)
    tags=[tag for tag,words in TAGS.items() if any(w in body for w in words)]
    dates=list(dict.fromkeys(DATE_RE.findall(body)))
    measures=[p for p in parts if HEAD_RE.match(p) and len(p)>=16][:5]
    if len(measures)<3:
        for p in parts:
            if len(p)>=25 and p not in measures and any(w in p for w in ('要求','应当','实行','申报','挂网','调整','征集','自评')):
                measures.append(p)
                if len(measures)>=5: break
    evidence=measures[:5]
    summary=''.join(measures[:3])[:200] if measures else ''
    return {'url':rec.get('url',''),'title':rec.get('title',''),'date':rec.get('date',''),
            'source_url':rec.get('source_url',rec.get('url','')),
            'source_quality':rec.get('quality','unknown'),
            'summary_draft':summary,'key_measures_draft':measures,
            'effective_date_candidates':dates,'effective_date':None,
            'market_access_tags':tags,'evidence_quotes':evidence,
            'review_status':'pending_manual_review',
            'warnings':(['Source text is incomplete or failed'] if rec.get('quality') in ('incomplete','failed') else []) +
                       ['Attachments beyond extracted TXT/HTML have not been reviewed']}

def main():
    data=json.loads(SRC.read_text(encoding='utf-8'))
    records=data.get('records',[])
    if not isinstance(records,list): raise ValueError('records must be an array')
    OUT.write_text(json.dumps({'version':'5.2.1','drafts':[build(r) for r in records],
       'note':'Extractive rule-based drafts only. Not verified analysis; manual review required.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Created',len(records),'drafts')
if __name__=='__main__': main()
