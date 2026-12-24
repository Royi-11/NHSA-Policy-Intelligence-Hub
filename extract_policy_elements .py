"""V5.3: evidence-first policy elements, review only; no publication."""
import json, re
from pathlib import Path

INPUT=Path('policy_body_pilot.json')
OUTPUT=Path('policy_elements_draft.json')
PATTERNS={
 'self_assessment':r'自评量表|自评点数|自评分档',
 'price_stability':r'首发价格稳定期|稳定期',
 'economic_evidence':r'经济性分析|药物经济学|境外价格比较',
 'listing_process':r'预受理|公示期|挂网|省域间协同',
 'procurement':r'集中带量采购|参比制剂|中选价格',
 'coding':r'诊断代码|手术操作代码|DRG|DIP',
 'submission':r'申报材料|提交材料|邮寄|申报方式',
}
NUMBERS=re.compile(r'\d+(?:[—–至-]\d+)?\s*(?:年|天|个工作日|个百分点|点|分|%)|[≥≤]\s*\d+|\d+\s*(?:倍|家)')
DATES=re.compile(r'20\d{2}年\d{1,2}月\d{1,2}日(?:前|起)?')

def sentences(text):
    text=text.replace('','.')
    return [s.strip() for s in re.split(r'(?<=[。；！？])|\n',text) if len(s.strip())>=12]

def extract(row):
    body=row.get('body','') or ''
    ss=sentences(body)
    elements=[]
    for kind,pattern in PATTERNS.items():
        matches=[s for s in ss if re.search(pattern,s)]
        if matches:
            # Preserve evidence, do not turn evidence into an asserted policy conclusion.
            elements.append({'element':kind,'evidence_quotes':matches[:3], 'status':'needs_review'})
    dates=[]
    for s in ss:
        for m in DATES.finditer(s):
            dates.append({'value':m.group(),'context':s[:300], 'role':'unclassified'})
    nums=[]
    for s in ss:
        for m in NUMBERS.finditer(s):
            nums.append({'value':m.group().strip(),'context':s[:250]})
    def unique(items,key):
        seen=set();out=[]
        for x in items:
            k=x[key]
            if k not in seen: seen.add(k);out.append(x)
        return out
    return {'title':row.get('title',''),'url':row.get('url',''),
            'source_url':row.get('source_url',row.get('url','')),
            'source_quality':row.get('quality','unknown'),
            'elements':elements,'date_candidates':unique(dates,'value')[:15],
            'numeric_candidates':unique(nums,'value')[:30],
            'review_status':'pending_manual_review',
            'warnings':['Evidence excerpts are not verified conclusions',
                        'Review all referenced PDF/XLSX attachments separately']}

def main():
    data=json.loads(INPUT.read_text(encoding='utf-8'))
    records=data.get('records',[])
    if not isinstance(records,list):raise ValueError('records must be list')
    result={'version':'5.3-pilot','items':[extract(r) for r in records],
            'note':'Structured extraction only; no automatic publication.'}
    OUTPUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Extracted',len(records),'items')
if __name__=='__main__':main()
