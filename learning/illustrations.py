"""Only serve images listed in the authenticated lesson's encrypted index."""
import hashlib
import json
import os
import re
from functools import lru_cache

from cryptography.fernet import Fernet
from django.conf import settings


def digest(data):
    return hashlib.sha256(data).hexdigest()


def asset(name, data=None):
    path = settings.BASE_DIR / 'course_packages' / 'illustrations' / f'{name}.enc'
    cipher = Fernet(os.environ['FUNDAMENTALS_ARCHIVE_KEY'].strip().encode())
    prefix = f'introduction/illustrations/{name}\0'.encode()
    if data is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(cipher.encrypt(prefix + data))
    payload = cipher.decrypt(path.read_bytes())
    if not payload.startswith(prefix):
        raise ValueError('Invalid illustration package')
    return payload[len(prefix):]


@lru_cache(maxsize=24)
def illustrations(number):
    return json.loads(asset(f'lesson-{number:02}'))


def read_picture(record):
    key = record['key']
    if not re.fullmatch('[0-9a-f]{64}', key):
        raise ValueError('Invalid image identifier')
    data = asset(key)
    if digest(data) != key:
        raise ValueError('Image checksum mismatch')
    return data


def blocks(text, records, field):
    """Only replace PDF drawing labels if the text still matches the original."""
    cursor = 0
    result = []
    unchanged = digest(text.encode()) == records[field]
    for index, item in enumerate(records['pictures']):
        if item['field'] != field:
            continue
        start, end = (item['start'], item['end']) if unchanged else (len(text), len(text))
        if text[cursor:start].strip():
            result.append({'text': text[cursor:start].strip()})
        result.append({'index': index, 'picture': item})
        cursor = end
    if text[cursor:].strip():
        result.append({'text': text[cursor:].strip()})
    return result

_PHOTO_ID = re.compile(r'Pexels?\s*/\s*\d+', re.I)
_CREDIT = re.compile(
    r'^([^/\n]{1,60} / (?:CC BY(?:-SA)?/\d\.\d(?:/DE)?|CC0|Public domain))(?= |$)'
)
_PROMPTS = {
    'WORKED EXAMPLE': 'Worked example',
    'YOUR TURN': 'Your turn',
    'LOOK AGAIN': 'Look again',
    'AFTER CLASS': 'After class',
    'CHECK YOUR UNDERSTANDING': 'Check your understanding',
    'MY ANSWERS AND OBSERVATIONS': 'My answers and observations',
}


def lesson_sections(lesson, records):
    """Format extracted paragraphs after image placement so source offsets stay valid."""
    result = {'credits': []}
    for field in ('body', 'activity'):
        text = getattr(lesson, field)
        parts = blocks(text, records, field) if records else [{'text': text}]
        output = result[field] = []
        label = ''
        for part in parts:
            if 'picture' in part:
                label = ' '.join(part['picture']['alt'].split())
                if label in _PROMPTS or label == lesson.title:
                    label = ''
                output.append(part)
                continue
            for paragraph in part['text'].split('\n\n'):
                line = ' '.join(paragraph.split())
                if not line or _PHOTO_ID.fullmatch(line):
                    continue
                credit = _CREDIT.match(line)
                if credit:
                    attribution = credit[1]
                    if label:
                        attribution = f'{label} — {attribution}'
                    if attribution not in result['credits']:
                        result['credits'].append(attribution)
                    line = line[credit.end():].strip()
                    if not line:
                        continue
                if line in _PROMPTS:
                    output.append({'prompt': _PROMPTS[line]})
                elif line.startswith('Key words '):
                    output.append({'terms': line.removeprefix('Key words ')})
                elif label and line.startswith(label + ' '):
                    output.append({'term': label, 'text': line[len(label):].strip()})
                elif field == 'activity' and re.match(r'^\d+\. ', line):
                    if not output or 'steps' not in output[-1]:
                        output.append({'steps': []})
                    output[-1]['steps'].append(line)
                elif line == lesson.title and not output:
                    continue
                elif (line == lesson.title or re.match(r'^Activity [A-Z] ', line)
                      or (field == 'body' and not output and len(line) < 85)
                      or (len(line) < 55 and line[-1].isalpha() and not line.startswith('http'))):
                    output.append({'heading': line})
                else:
                    output.append({'text': line})
                label = ''
    return result
