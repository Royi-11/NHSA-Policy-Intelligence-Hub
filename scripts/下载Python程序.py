"""Create at most five review-only templates; never overwrite approved records."""
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def canonical(value):
    if not isinstance(value, str):
        return ''
    value = value.strip().lstrip('[')
    parts = urlsplit(value)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, '', '')) if parts.scheme == 'https' else ''


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

policies = load('policies.json')
if isinstance(policies, dict):
    policies = policies.get('policies', policies.get('records', []))
if not isinstance(policies, list):
    raise ValueError('policies.json must be a list or a policies/records object')
analysis = load('policy_analysis.json')
existing = analysis.get('analyses')
if not isinstance(existing, list):
    raise ValueError('policy_analysis.json: analyses must be a list')
known = {canonical(row.get('policy_url')) for row in existing if isinstance(row, dict)}
output = list(existing)
added = []
for p in sorted((x for x in policies if isinstance(x, dict)), key=lambda x: x.get('date', ''), reverse=True):
    url = canonical(p.get('url'))
    if not url or url in known:
        continue
    if not url.startswith('https://www.nhsa.gov.cn/'):
        continue
    known.add(url)
    row = {
        'policy_url': url,
        'title': str(p.get('title') or '待核实标题'),
        'status': 'pending_review',
        'summary': '待阅读官方正文和附件后填写，经人工核验后发布。',
        'key_measures': [],
        'market_access_implications': {
            'innovation_drugs': '待评估', 'pricing': '待评估',
            'reimbursement': '待评估', 'hospital_access': '待评估'
        },
        'watchpoints': [], 'evidence': [], 'reviewed_at': None
    }
    output.append(row)
    added.append({'title': row['title'], 'url': url})
    if len(added) >= 5:
        break
Path('policy_analysis_review_candidate.json').write_text(
    json.dumps({'version': '4.5-review-candidate', 'analyses': output}, ensure_ascii=False, indent=2) + '\n',
    encoding='utf-8')
Path('analysis_template_report.json').write_text(
    json.dumps({'existing_analysis_count': len(existing), 'new_templates': added,
                'total_candidate_count': len(output),
                'note': 'Review only. No live files changed.'}, ensure_ascii=False, indent=2) + '\n',
    encoding='utf-8')
print(f'Existing analyses: {len(existing)}; new templates: {len(added)}; total: {len(output)}')
