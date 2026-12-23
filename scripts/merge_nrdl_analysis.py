import json
from pathlib import Path
from urllib.parse import urlsplit

source = Path('policy_analysis.json')
data = json.loads(source.read_text(encoding='utf-8'))
rows = data.get('analyses')
if not isinstance(rows, list):
    raise ValueError('analyses must be a list')

url = 'https://www.nhsa.gov.cn/art/2026/11/14/art_53_23387.html'
def norm(v):
    return urlsplit(str(v or '').lstrip('[')).path

target_path = norm(url)
record = {
 'policy_url': url,
 'title': '关于印发2026年国家基本医保药品目录及商业健康保险创新药品目录的通知',
 'status': 'pending_review',
 'summary': '2026年新版国家医保药品目录及商保创新药目录均自2027年1月1日起执行。通知明确谈判药品全国统一医保支付标准、支付范围管理及新增药品挂网要求，推动医疗机构及时配备目录药品，完善“双通道”和单独支付管理。商保创新药目录药品原则上参照谈判药品开展挂网和配备，但基本医保统筹基金及工伤保险基金不予支付，明确了基本医保与商业健康保险的支付边界。',
 'key_measures': [
  '目录切换：新版基本医保药品目录和商保创新药目录均自2027年1月1日起执行，各地不得自行调整基本医保目录品种、备注或甲乙分类。',
  '支付管理：协议期内谈判药品及竞价药品执行全国统一医保支付标准；实际报销仍须符合药品说明书及医保限定支付范围。',
  '挂网落地：各省指导新增目录药品于2026年12月底前完成挂网；谈判药品挂网价格不得高于目录确定的医保支付标准。',
  '医院准入：定点医疗机构原则上于2027年2月底前召开药事会，按需调整配备或开通临时采购绿色通道；完善“双通道”与单独支付。',
  '商保衔接：商保创新药目录药品原则上参照谈判药品开展挂网配备，但医保统筹基金和工伤保险基金不予支付。'
 ],
 'market_access_implications': {
  'innovation_drugs': '分析判断：新版目录实施后的准入工作应区分基本医保目录、商保创新药目录和药品法定适应症；商保目录收录不等于基本医保基金支付。',
  'pricing': '谈判药品挂网价格不得高于目录医保支付标准；应持续跟踪竞价药品、同通用名竞品和新增规格的支付标准管理。',
  'reimbursement': '谈判和竞价药品执行全国统一医保支付标准，但基金与患者分担比例由地方确定；支付须符合医保限定支付范围。',
  'hospital_access': '分析判断：2027年2月底前药事会、临时采购绿色通道、特例单议及“双通道”管理是目录药品落地的重要执行环节。'
 },
 'watchpoints': [
  '2027年1月1日各省目录切换、支付范围与双通道政策同步情况。',
  '2026年12月底前新增目录药品挂网进度及价格合规性。',
  '2027年2月底前定点医疗机构药事会、临时采购与目录药品配备。',
  '商保创新药目录产品在商业保险产品中的实际保障范围及理赔规则。',
  '原商保目录药品转入基本医保目录后的两个协议期政策衔接。'
 ],
 'evidence': [
  '通知第一部分（一）至（三）：2027年1月1日执行、全国统一支付标准和医保支付范围。',
  '通知第二部分（一）至（三）：新增药品挂网、药事会、双通道和单独支付。',
  '通知第三部分（一）至（二）：商保创新药目录执行、基金不予支付及商业保险衔接。',
  '原文链接：https://www.nhsa.gov.cn/art/2026/11/14/art_53_23387.html'
 ],
 'reviewed_at': None
}
matched = [i for i,r in enumerate(rows) if norm(r.get('policy_url')) == target_path]
if len(matched) > 1:
    raise ValueError('Duplicate target policy records; manual review required')
if matched:
    idx = matched[0]
    if rows[idx].get('status') == 'approved':
        print('Target already approved; preserving original record')
    else:
        rows[idx] = record
        print('Updated existing pending template')
else:
    rows.append(record)
    print('Added third pending analysis')

out = Path('policy_analysis_reviewed_candidate.json')
out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
assert json.loads(out.read_text(encoding='utf-8'))['analyses']
print('Total records:', len(rows), 'Approved:', sum(r.get('status') == 'approved' for r in rows))
print('Live policy_analysis.json unchanged')
