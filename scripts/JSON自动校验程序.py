import json
from pathlib import Path
from datetime import date

p = Path('policy_analysis.json')
try:
    data = json.loads(p.read_text(encoding='utf-8'))
    rows = data['analyses']
    if not isinstance(rows, list):
        raise ValueError('analyses 必须是数组 []')
    seen = set()
    for i, row in enumerate(rows, 1):
        for field in ('policy_url', 'title', 'status', 'summary', 'key_measures', 'market_access_implications', 'watchpoints', 'evidence', 'reviewed_at'):
            if field not in row:
                raise ValueError(f'第{i}条缺少 {field}')
        url = row['policy_url']
        if not isinstance(url, str) or not url.startswith('https://www.nhsa.gov.cn/'):
            raise ValueError(f'第{i}条官方链接无效: {url}')
        if url in seen:
            raise ValueError(f'第{i}条政策链接重复')
        seen.add(url)
        if row['status'] not in ('approved', 'pending_review'):
            raise ValueError(f'第{i}条审核状态无效')
        if not isinstance(row['key_measures'], list) or not isinstance(row['watchpoints'], list) or not isinstance(row['evidence'], list):
            raise ValueError(f'第{i}条措施/跟踪/证据字段必须是数组')
        impacts = row['market_access_implications']
        if not isinstance(impacts, dict) or any(k not in impacts for k in ('innovation_drugs','pricing','reimbursement','hospital_access')):
            raise ValueError(f'第{i}条市场准入影响字段不完整')
        if row['status'] == 'approved':
            if not isinstance(row['summary'], str) or len(row['summary'].strip()) < 30 or not row['evidence']:
                raise ValueError(f'第{i}条已审核政策缺少有效摘要或证据')
            try:
                date.fromisoformat(row['reviewed_at'])
            except (ValueError, TypeError):
                raise ValueError(f'第{i}条审核日期须为 YYYY-MM-DD')
    print(f'校验通过：{len(rows)}条政策分析，已审核 {sum(r["status"]=="approved" for r in rows)} 条。')
except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
    raise SystemExit(f'校验失败：{exc}')
