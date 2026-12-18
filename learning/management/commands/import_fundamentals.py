import re
from zipfile import ZipFile

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.course_catalog import FUNDAMENTALS
from accounts.course_views import archive_stream
from learning.extract import extract
from learning.models import Course, Lesson, Module


def paragraphs(archive, name):
    return extract(archive.read(name + '.docx'), 'docx').split('\n\n')


def exercise(lines):
    return '\n\n'.join(line for line in lines if not line.startswith(('_', 'Learner ID')))


class Command(BaseCommand):
    help = 'Register the supplied course once, keeping subsequent edits intact.'

    @transaction.atomic
    def handle(self, **options):
        course, created = Course.objects.get_or_create(
            slug=FUNDAMENTALS['slug'],
            defaults=dict(title=FUNDAMENTALS['title'], summary=FUNDAMENTALS['summary'], published=True),
        )
        if not created:
            return
        for role in ('learners', 'instructors'):
            course.groups.add(Group.objects.get(name=f'Fundamentals {role}'))
        for i, (title, _) in enumerate(FUNDAMENTALS['outline'], 1):
            module = Module.objects.create(course=course, number=i, title=title)
            with archive_stream(f'module-{i}') as stream, ZipFile(stream) as archive:
                lines = paragraphs(archive, 'Learner_Handout')
                starts = [j for j, line in enumerate(lines) if re.match(rf'^{i}\.[123] ', line)]
                if len(starts) != 3:
                    raise CommandError('Unexpected handout structure')
                starts.append(lines.index('Guided practical walkthrough'))
                for n, start in enumerate(starts[:-1], 1):
                    body = lines[start+1:starts[n]]
                    activity = [x for x in body if x.startswith('Learning activity:')]
                    Lesson.objects.create(
                        module=module, number=n, title=lines[start].split(' ', 1)[1],
                        body='\n\n'.join(x for x in body if x not in activity),
                        activity='\n'.join(x.partition(':')[2].strip() for x in activity), published=True,
                    )
                Lesson.objects.create(module=module, number=4, title='Guided practical and worksheet',
                                      body=exercise(lines[starts[-1]:]),
                                      activity=exercise(paragraphs(archive, 'Worksheet')[3:]), published=True)
                Lesson.objects.create(module=module, number=5, title='Written quiz',
                                      body=exercise(paragraphs(archive, 'Quiz')[3:]), published=True)
        with archive_stream('study') as stream, ZipFile(stream) as archive:
            Lesson.objects.create(module=module, number=6, title='Portfolio assignment and rubric',
                                  body=exercise(paragraphs(archive, 'Portfolio_Assignment_and_Rubric')[2:]),
                                  published=True)
        self.stdout.write('Registered 6 modules and 31 learning activities.')
