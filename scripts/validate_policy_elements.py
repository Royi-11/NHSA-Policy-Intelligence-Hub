#!/usr/bin/env python3
"""V5.5.1: validate reviewed NHSA policy elements without publishing them."""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

VALID_ELEMENT = {'needs_review', 'confirmed', 'rejected'}
VALID_RECORD = {'pending_manual_review', 'approved'}


def official_url(value):
    if not isinstance(value, str) or value != value.strip():
        return False
    parsed = urlparse(value)
    return parsed.scheme == 'https' and parsed.hostname == 'www.nhsa.gov.cn' and not parsed.username and not parsed.password and not value.startswith('[https')


def validate(doc, publish=False):
    errors, warnings = [], []
    if not isinstance(doc, dict):
        return ['Root must be an object'], warnings
    items = doc.get('items')
    if not isinstance(items, list) or not items:
        return ['items must be a nonempty array'], warnings
    if len(items) > 1000:
        errors.append('items exceeds 1000 records')
    for i, record in enumerate(items, 1):
        p = f'items[{i}]'
        if not isinstance(record, dict):
            errors.append(f'{p}: must be an object'); continue
        if not isinstance(record.get('title'), str) or not record['title'].strip():
            errors.append(f'{p}.title: required nonempty string')
        if not official_url(record.get('url')):
            errors.append(f'{p}.url: must be a clean official HTTPS NHSA URL')
        if not official_url(record.get('source_url')):
            errors.append(f'{p}.source_url: must be an official HTTPS NHSA URL')
        state = record.get('review_status')
        if state not in VALID_RECORD:
            errors.append(f'{p}.review_status: invalid state')
        elements = record.get('elements')
        if not isinstance(elements, list):
            errors.append(f'{p}.elements: must be an array'); continue
        for j, el in enumerate(elements, 1):
            ep = f'{p}.elements[{j}]'
            if not isinstance(el, dict):
                errors.append(f'{ep}: must be an object'); continue
            if not isinstance(el.get('element'), str) or not el['element'].strip():
                errors.append(f'{ep}.element: required name')
            status = el.get('status')
            if status not in VALID_ELEMENT:
                errors.append(f'{ep}.status: invalid state')
            quotes = el.get('evidence_quotes')
            if not isinstance(quotes, list) or any(not isinstance(q, str) for q in quotes):
                errors.append(f'{ep}.evidence_quotes: must be an array of strings')
                quotes = []
            conclusion = el.get('reviewed_conclusion')
            if status == 'confirmed':
                if not isinstance(conclusion, str) or not conclusion.strip():
                    errors.append(f'{ep}: confirmed requires reviewed_conclusion')
                if not any(q.strip() for q in quotes):
                    errors.append(f'{ep}: confirmed requires evidence quote')
            if publish and status != 'confirmed':
                errors.append(f'{ep}: publish mode forbids unconfirmed elements')
        for field in ('date_candidates', 'numeric_candidates'):
            if field in record and not isinstance(record[field], list):
                errors.append(f'{p}.{field}: must be an array')
        if publish and state != 'approved':
            errors.append(f'{p}: publish mode requires approved review_status')
        if state == 'approved' and any(isinstance(e, dict) and e.get('status') != 'confirmed' for e in elements):
            errors.append(f'{p}: approved record contains non-confirmed elements')
        if not publish and state == 'pending_manual_review':
            warnings.append(f'{p}: pending review (valid as draft, not publishable)')
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='Reviewed JSON file')
    parser.add_argument('--publish', action='store_true', help='Strict gate for publish-ready records')
    args = parser.parse_args()
    try:
        doc = json.loads(args.file.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f'FAIL: cannot read JSON: {exc}'); return 1
    errors, warnings = validate(doc, args.publish)
    for msg in warnings: print('WARN:', msg)
    for msg in errors: print('ERROR:', msg)
    print(f'{"FAIL" if errors else "PASS"}: {len(errors)} error(s), {len(warnings)} warning(s); mode={"publish" if args.publish else "draft"}')
    return 1 if errors else 0

if __name__ == '__main__':
    sys.exit(main())
