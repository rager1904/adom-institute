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
