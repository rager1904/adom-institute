"""Pair the supplied Word drawings with the corresponding PDF text positions."""
import json
import re
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from defusedxml.ElementTree import fromstring
from django.core.management.base import BaseCommand, CommandError
from PIL import Image

from learning.illustrations import asset, digest
from learning.introduction import package, parse_lesson


def word_parts(path):
    with ZipFile(path) as source:
        if sum(info.file_size for info in source.infolist()) > 40 * 1024**2:
            raise CommandError('Oversized document')
        root = fromstring(source.read('word/document.xml'))
        targets = {rel.get('Id'): rel.get('Target') for rel in
                   fromstring(source.read('word/_rels/document.xml.rels'))
                   if rel.get('TargetMode') != 'External'}
        for paragraph in root.findall('.//{*}p'):
            text = ''.join(t.text or '' for t in paragraph.findall('.//{*}t')).strip()
            if text:
                yield text
            for image in paragraph.findall('.//{*}blip'):
                target = targets[image.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')]
                if not re.fullmatch(r'media/image\d+\.(jpg|png)', target):
                    raise CommandError('Unexpected Word image target')
                yield source.read('word/' + target)


def normalize(text):
    return ''.join(c.lower() for c in text if c.isalnum())


def locate(text, before, after, cursor):
    positions = [i for i, c in enumerate(text) if c.isalnum()]
    clean = normalize(text)
    left, right = normalize(before)[-24:], normalize(after)[:24]
    first = clean.index(left, cursor) + len(left)
    last = clean.index(right, first)
    start = positions[first - 1] + 1
    while start < len(text) and text[start] in '.!?:;':
        start += 1
    return start, positions[last], last


def build_index(path, number, seen):
    parts = list(word_parts(path))
    lesson = parse_lesson(number, package(number))
    index = {field: digest(lesson[field].encode()) for field in ('body', 'activity')}
    pictures = index['pictures'] = []
    field, cursor = 'body', 0
    for i, part in enumerate(parts):
        if part == 'PRACTICAL ACTIVITY':
            field, cursor = 'activity', 0
        if not isinstance(part, bytes):
            continue
        start, end, cursor = locate(lesson[field], parts[i-1], parts[i+1], cursor)
        with Image.open(BytesIO(part), formats=['JPEG', 'PNG']) as im:
            width, height = im.size
            kind = im.format
            im.verify()
        key = digest(part)
        if key not in seen:
            if asset(key, part) != part:
                raise CommandError('Image verification failed')
            seen.add(key)
        alt = lesson['title']
        if kind == 'JPEG' and number in (1, 2, 3) and len(parts[i+2]) < 55:
            alt = parts[i+2]
        pictures.append(dict(key=key, width=width, height=height, alt=alt, field=field,
                             start=start, end=end, mime='image/' + kind.lower()))
    if not pictures:
        raise CommandError(f'Lesson {number} has no illustrations')
    asset(f'lesson-{number:02}', json.dumps(index).encode())
    return len(pictures)


class Command(BaseCommand):
    help = 'Encrypt Introduction to Computers images from the 24 Word originals.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path)

    def handle(self, **options):
        count, seen = 0, set()
        for number in range(1, 25):
            path, = options['source'].rglob(f'Lesson {number:02} - *.docx')
            count += build_index(path, number, seen)
        self.stdout.write(f'{count} placements, {len(seen)} distinct assets')
