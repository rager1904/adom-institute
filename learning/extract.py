"""Bounded text-only import. Never extract ZIP members onto disk or follow links."""
import re
from io import BytesIO
from zipfile import ZipFile

from defusedxml.ElementTree import fromstring

MAX_BYTES = 10 * 1024 * 1024


def office(data, kind):
    with ZipFile(BytesIO(data)) as archive:
        names = archive.namelist()
        if (len(names) > 2000 or len(set(names)) != len(names)
                or sum(x.file_size for x in archive.infolist()) > 40 * 1024 * 1024
                or any(n.lower().endswith('vbaproject.bin') for n in names)):
            raise ValueError
        types = fromstring(archive.read('[Content_Types].xml'))
        if kind == 'docx':
            parts = ['word/document.xml']
            prefix = 'wordprocessingml.document'
            ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
        else:
            ns = 'http://schemas.openxmlformats.org/drawingml/2006/main'
            prefix = 'presentationml.presentation'
            deck = fromstring(archive.read('ppt/presentation.xml'))
            rels = fromstring(archive.read('ppt/_rels/presentation.xml.rels'))
            targets = {r.get('Id'): r.get('Target') for r in rels if r.get('TargetMode') != 'External'}
            parts = []
            for slide in deck.findall('./{*}sldIdLst/{*}sldId'):
                target = targets[slide.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')]
                if not re.fullmatch(r'slides/slide[0-9]+\.xml', target):
                    raise ValueError
                parts.append('ppt/' + target)
            if len(parts) > 250 or len(set(parts)) != len(parts):
                raise ValueError
        if not any(x.get('ContentType') == f'application/vnd.openxmlformats-officedocument.{prefix}.main+xml'
                   for x in types):
            raise ValueError
        for index, part in enumerate(parts, 1):
            root = fromstring(archive.read(part))
            lines = [''.join(t.text or '' for t in p.iter(f'{{{ns}}}t')).strip()
                     for p in root.iter(f'{{{ns}}}p')]
            text = '\n\n'.join(line for line in lines if line)
            if not text:
                raise ValueError
            yield f'Slide {index}\n{text}' if kind == 'pptx' else text


def extract(data, kind):
    if len(data) > MAX_BYTES:
        raise ValueError
    if kind == 'pdf' and data.startswith(b'%PDF-'):
        from pypdf import PdfReader
        doc = PdfReader(BytesIO(data))
        if doc.is_encrypted or len(doc.pages) > 150:
            raise ValueError
        sections = (page.extract_text().strip() for page in doc.pages)
    elif kind in ('docx', 'pptx') and data.startswith(b'PK'):
        sections = office(data, kind)
    else:
        raise ValueError
    text = '\n\n'.join(sections).strip()
    if not text or len(text) > 200000 or '\x00' in text:
        raise ValueError
    return text


if __name__ == '__main__':
    import sys
    if sys.platform.startswith('linux'):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    sys.stdout.buffer.write(extract(sys.stdin.buffer.read(MAX_BYTES + 1), sys.argv[1]).encode())
