"""V5.2.2 conservative, section-balanced extractive NHSA drafts; review only."""
import json, re
from pathlib import Path
SRC=Path('policy_body_pilot.json')
OUT=Path('policy_summary_drafts.json')
TOPICS={
 '药品价格':['首发价格','挂网价格','价格形成','价格稳定期','定价'],
 '集采':['集中带量采购','集采','中选价格'],
 '医保编码与DRG/DIP':['疾病诊断','手术操作分类','DRG','DIP','医保代码'],
 '医保目录':['医保药品目录','国家基本医疗保险药品目录','医保目录调整'],
 '医保支付':['医保支付标准','基金支付','支付比例'],
 '医院准入':['医院准入','药事会','临时采购','双通道']}
DATE=re.compile(r'20\d{2}年\d{1,2}月\d{1,2}日')
EFFECT=re.compile(r'(?:自|从)(20\d{2}年\d{1,2}月\d{1,2}日)(?:起|开始)(?:实施|执行|试行|施行|实行)?|(?:本通知|本办法|本指引).{0,12}?(?:自|于)(20\d{2}年\d{1,2}月\d{1,2}日)(?:起)?(?:实施|试行|施行|执行)')
SECTION=re.compile(r'(?<!\S)([一二三四五六七八九十]{1,3})、')
SECTION_ORDER='一二三四五六七八九十'

def split_sentences(body):
    body=body.replace('','.')
    return [s.strip() for s in re.split(r'(?<=[。！？；])|\n',body) if s.strip()]

def section_blocks(body):
    # Works even when TXT section headings are glued to previous paragraphs.
    positions=[]
    for m in SECTION.finditer(body):
        if m.group(1) in SECTION_ORDER:
            positions.append((m.start(),m.group(1)))
    blocks=[]
    for i,(pos,label) in enumerate(positions):
        end=positions[i+1][0] if i+1<len(positions) else len(body)
        block=body[pos:end].strip()
        if len(block)>20: blocks.append((label,block))
    return blocks

def key_sentence(block):
    sentences=split_sentences(block)
    # Skip bare headings and choose substantive statement.
    choices=[s for s in sentences if len(s)>=35 and not re.fullmatch(r'[一二三四五六七八九十]+、[^。]{1,45}。?',s)]
    return (choices or sentences or [''])[0][:300]

def pick_measures(body):
    blocks=section_blocks(body)
    if blocks:
        # Balanced coverage across whole document; include beginning and later chapters.
        indices=list(dict.fromkeys([0, len(blocks)//4, len(blocks)//2, (3*len(blocks))//4, len(blocks)-1]))
        picks=[key_sentence(blocks[i][1]) for i in indices]
    else:
        sentences=split_sentences(body)
        scored=[]
        for i,s in enumerate(sentences):
            if 30<=len(s)<=500 and any(x in s for x in ('应','要求','调整','申报','挂网','自评','征集','受理','执行','试行')):
                scored.append((i,s))
        indices=list(dict.fromkeys([0,len(scored)//3,2*len(scored)//3,len(scored)-1])) if scored else []
        picks=[scored[i][1] for i in indices]
    return list(dict.fromkeys(p for p in picks if len(p)>=20))[:5]

def classify(title,body):
    scores={t:sum(5 for w in words if w in title)+sum(1 for w in words if w in body) for t,words in TOPICS.items()}
    top=max(scores.values(),default=0)
    return [t for t,v in sorted(scores.items(),key=lambda x:-x[1]) if v>0 and (v>=3 or v==top)][:3]

def build(rec):
    body=rec.get('body') or ''
    measures=pick_measures(body)
    date_matches=[m.group(1) or m.group(2) for m in EFFECT.finditer(body)]
    date_matches=list(dict.fromkeys(date_matches))
    all_dates=list(dict.fromkeys(DATE.findall(body)))
    # Extractive summary is not a finished narrative; never truncate mid-sentence.
    summary=' '.join(measures[:3])
    if len(summary)>350: summary=' '.join(measures[:2])
    return {'url':rec.get('url',''),'title':rec.get('title',''),'date':rec.get('date',''),
       'source_url':rec.get('source_url',rec.get('url','')),'source_quality':rec.get('quality','unknown'),
       'summary_draft':summary,'key_measures_draft':measures,
       'effective_date_candidates':date_matches or all_dates,
       'effective_date':date_matches[0] if len(date_matches)==1 else None,
       'market_access_tags':classify(rec.get('title',''),body),
       'evidence_quotes':measures,'review_status':'pending_manual_review',
       'warnings':['Extractive draft, not a verified narrative summary',
                   'Other attachments may contain additional requirements']+
                  (['Source extraction incomplete'] if rec.get('quality') in ('failed','incomplete') else [])}

def main():
    data=json.loads(SRC.read_text(encoding='utf-8'))
    records=data.get('records',[])
    if not isinstance(records,list): raise ValueError('records must be a list')
    OUT.write_text(json.dumps({'version':'5.2.2','drafts':[build(r) for r in records],
      'note':'Rule-based extractive drafts. Human review mandatory. No publication.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Generated',len(records),'drafts')
if __name__=='__main__': main()
