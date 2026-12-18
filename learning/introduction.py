"""Read ADOM's numbered introductory handouts and their direct video links."""
import os
import re
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

from cryptography.fernet import Fernet
from django.conf import settings
from pypdf import PdfReader


def youtube_id(url):
    parts = urlsplit(url)
    if parts.scheme != 'https':
        return None
    if parts.netloc == 'youtu.be':
        value = parts.path[1:]
    elif parts.netloc in {'www.youtube.com', 'youtube.com'} and parts.path == '/watch':
        value = parse_qs(parts.query).get('v', [''])[0]
    else:
        return None
    return value if re.fullmatch(r'[a-zA-Z0-9_-]{11}', value) else None


def package(number, data=None):
    folder = settings.BASE_DIR / 'course_packages' / 'introduction'
    filename = folder / f'lesson-{number:02}.enc'
    label = f'introduction-to-computers/{number}\0'.encode()
    cipher = Fernet(os.environ['FUNDAMENTALS_ARCHIVE_KEY'].strip().encode())
    if data is not None:
        folder.mkdir(parents=True, exist_ok=True)
        filename.write_bytes(cipher.encrypt(label + data))
    payload = cipher.decrypt(filename.read_bytes())
    if not payload.startswith(label + b'%PDF-'):
        raise ValueError('Unexpected PDF package')
    return payload[len(label):]


def parse_lesson(number, data):
    pdf = PdfReader(BytesIO(data))
    videos = set()
    blocks = []
    lesson_title = None
    for page in pdf.pages:
        for ref in page.get('/Annots', []):
            action = ref.get_object().get('/A')
            if action:
                video = youtube_id(str(action.get_object().get('/URI', '')))
                if video:
                    videos.add(video)
        lines = page.extract_text().splitlines()
        module = (number - 1) // 3 + 1
        if not re.match(rf'MODULE\s+{module:02}\s*/\s*LESSON\s+{number:02}\b', lines[2]):
            raise ValueError(f'Mismatched lesson header for {number}')
        end = next(i for i, line in enumerate(lines[3:], 3) if line.startswith('MODULE '))
        title = ' '.join(lines[3:end])
        if not title.startswith('Activity '):
            lesson_title = title
        blocks.append(title)
        for line in lines[end + 2:]:
            line = line.strip().replace('\x7f', '•')
            if not line or line.startswith(('https://', 'Watch the supporting video', 'Watch a Gmail',
                                            'More videos from the course search')):
                continue
            if (blocks[-1] == title or line.isupper() or blocks[-1].isupper()
                    or blocks[-1].endswith(('.', '?', '!', ':')) or re.match(r'^\d+\. ', line)
                    or line.startswith(('Pexels', 'Key words')) or blocks[-1].startswith('Pexels')):
                blocks.append(line)
            else:
                blocks[-1] += ' ' + line
    if len(videos) != 1:
        raise ValueError(f'Expected one video for lesson {number}')
    body, _, activity = '\n\n'.join(blocks).partition('PRACTICAL ACTIVITY')
    if not lesson_title or not activity:
        raise ValueError(f'Missing title or practice for lesson {number}')
    video = videos.pop()
    # The original Word tutorial returned 404 from YouTube oEmbed.
    if video == '2MCmnr2L5oo':
        video = '5Im87VPQZ_0'
    return dict(title=lesson_title, body=body.strip(), activity=activity.strip(), youtube_id=video,
                introduction_pdf=number)
