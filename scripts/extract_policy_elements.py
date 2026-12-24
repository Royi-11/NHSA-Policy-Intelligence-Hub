"""V5.3.1 evidence-linked extraction with typed dates/numbers; never publishes."""
import json
import re
from pathlib import Path

INPUT = Path('policy_body_pilot.json')
OUTPUT = Path('policy_elements_draft.json')
PATTERNS = {
    'self_assessment': r'自评量表|自评点数|自评分档',
    'price_stability': r'首发价格稳定期|稳定期',
    'economic_evidence': r'经济性分析|药物经济学|境外价格比较',
    'listing_process': r'预受理|公示期|正式挂网|省域间协同|首发受理单位',
    'procurement': r'集中带量采购|参比制剂|中选价格',
    'coding': r'诊断代码|手术操作代码|DRG|DIP',
    'submission': r'申报材料|提交材料|邮寄|申报方式',
}
DATE = re.compile(r'20\d{2}年\d{1,2}月\d{1,2}日(?:前|起)?')
NUM = re.compile(r'(?<![\d.])\d+(?:\s*[—–至-]\s*\d+)?\s*(?:个百分点|个工作日|自然日|工作日|点|分|年|倍|家|%)')


def sentences(body):
    body = (body or '').replace('', '.')
    return [s.strip() for s in re.split(r'(?<=[。；！？])|\n', body) if len(s.strip()) >= 12]


def evidence_score(sentence):
    score = 0
    for term in ('应', '须', '不得', '可', '实行', '按照', '提交', '申报', '办理', '调整', '给予', '自', '前'):
        if term in sentence:
            score += 2
    if re.search(r'\d+\s*(?:点|分|年|%|个工作日|倍)', sentence):
        score += 2
    if len(sentence) < 28 or sentence.startswith(('附件：', '文件下载链接：')):
        score -= 8
    if '通知各省' in sentence or '（主动公开）' in sentence:
        score -= 8
    if len(sentence) > 600:
        score -= 3
    return score


def date_role(context, value):
    if any(k in context for k in ('邮寄', '提交', '截止', '申报期限', '逾期')) and ('前' in value or '截止' in context):
        return 'submission_deadline_candidate'
    if re.search(r'(?:自|从)' + re.escape(value.rstrip('前起')) + r'(?:起|开始)', context) or any(k in context for k in ('起试行', '起实施', '起执行', '本通知自')):
        return 'effective_date_candidate'
    if re.search(r'(?:国家医疗保障局|国家医保局|办公室)\s*' + re.escape(value.rstrip('前起')), context):
        return 'document_signature_date_candidate'
    return 'unclassified'


def number_type(value, context):
    if '%' in value and ('×100%' in context or '*100%' in context):
        return 'formula_component' if value.replace(' ', '') == '100%' else 'percentage_threshold_candidate'
    if '个百分点' in value or '%' in value:
        return 'percentage_threshold_candidate'
    if '工作日' in value or '自然日' in value:
        return 'procedure_duration_candidate'
    if '点' in value or '分' in value:
        return 'score_candidate'
    if '年' in value:
        return 'duration_candidate'
    if '倍' in value:
        return 'ratio_candidate'
    if '家' in value:
        return 'count_candidate'
    return 'unclassified'


def unique(items, keys):
    seen = set()
    output = []
    for item in items:
        key = tuple(item[k] for k in keys)
        if key not in seen:
            seen.add(key)
            output.append(item)
    return output


def extract(row):
    ss = sentences(row.get('body', ''))
    elements = []
    for element, pattern in PATTERNS.items():
        hits = [s for s in ss if re.search(pattern, s)]
        hits.sort(key=evidence_score, reverse=True)
        if hits:
            elements.append({'element': element, 'evidence_quotes': hits[:4], 'status': 'needs_review'})
    dates = []
    nums = []
    for s in ss:
        for m in DATE.finditer(s):
            value = m.group()
            dates.append({'value': value, 'context': s[:400], 'role': date_role(s, value)})
        # Remove full dates before scanning numbers, preventing year noise.
        without_dates = DATE.sub(lambda m: ' ' * len(m.group()), s)
        for m in NUM.finditer(without_dates):
            value = m.group().strip()
            nums.append({'value': value, 'type': number_type(value, s), 'context': s[:400]})
    return {
        'title': row.get('title', ''), 'url': row.get('url', ''),
        'source_url': row.get('source_url', row.get('url', '')),
        'source_quality': row.get('quality', 'unknown'),
        'elements': elements,
        'date_candidates': unique(dates, ('value', 'role'))[:20],
        'numeric_candidates': unique(nums, ('value', 'type'))[:40],
        'review_status': 'pending_manual_review',
        'warnings': ['All roles and thresholds are rule-based candidates requiring source review',
                     'Review unparsed PDF/XLSX attachments separately'],
    }


def main():
    data = json.loads(INPUT.read_text(encoding='utf-8'))
    records = data.get('records', [])
    if not isinstance(records, list):
        raise ValueError('records must be a list')
    OUTPUT.write_text(json.dumps({
        'version': '5.3.1', 'items': [extract(r) for r in records],
        'note': 'Review-only extraction. No automatic publication.'
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Extracted', len(records), 'policy records')


if __name__ == '__main__':
    main()
