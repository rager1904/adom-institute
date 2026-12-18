"""Build private course downloads from the supplied v2 teaching package."""
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def build(source, destination):
    destination.mkdir(parents=True, exist_ok=True)
    resources = source / '00_Course_Resources'
    guides = {}

    def documents(folder, *names):
        return {name + ext: folder / (name + ext)
                for name in names for ext in ('.pdf', '.docx')}

    def practice(folder):
        return {p.relative_to(folder.parent).as_posix(): p
                for p in folder.rglob('*') if p.is_file()
                and p.suffix.lower() in {'.txt', '.csv', '.png'}}

    def pack(key, files):
        target = destination / (key + '.zip')
        temp = target.with_suffix('.tmp')
        with ZipFile(temp, 'w', ZIP_DEFLATED) as archive:
            for name, path in files.items():
                archive.write(path, name)
        temp.replace(target)

    for i in range(1, 7):
        module, = source.glob(f'Module {i} *')
        learner = module / 'Learner'
        tasks = practice(learner / 'Practice_Files')
        if 'Practice_Files/START_HERE.txt' not in tasks:
            raise ValueError(f'Missing practice instructions in {module}')
        pack(f'module-{i}', {**documents(learner, 'Learner_Handout', 'Quiz', 'Worksheet'), **tasks})
        for name, path in documents(module / 'Instructor', 'Teacher_Guide_and_Answers').items():
            guides[f'Module {i}/{name}'] = path

    pack('study', documents(resources / 'Learner', 'Complete_Learner_Handbook',
                            'Portfolio_Assignment_and_Rubric'))
    instructor = resources / 'Instructor'
    pack('exam', documents(resources / 'Learner', 'Final_Examination'))
    pack('teaching', {**guides, **documents(instructor, 'Support_Plan_and_FAQ',
                      'Final_Examination_Marking_Guide'),
                      **practice(instructor / 'Examination_Practice_Files')})


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(__file__).resolve().parents[1] / 'private_courses' / 'fundamentals')


def encrypt_archives(source, destination, secret):
    from cryptography.fernet import Fernet

    cipher = Fernet(secret)
    destination.mkdir(parents=True, exist_ok=True)
    for key in ['study', 'exam', 'teaching', *(f'module-{i}' for i in range(1, 7))]:
        payload = key.encode() + b'\0' + (source / f'{key}.zip').read_bytes()
        token = cipher.encrypt(payload)
        (destination / f'{key}.enc').write_bytes(token)
