import os
from pathlib import Path

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.course_catalog import INTRODUCTION
from learning.introduction import package, parse_lesson
from learning.models import Course, Lesson, Module


class Command(BaseCommand):
    help = 'Register Introduction to Computers without replacing existing progress.'

    def add_arguments(self, parser):
        parser.add_argument('--pack', type=Path, help='Encrypt the 24 supplied learner PDFs for deployment.')

    def handle(self, **options):
        source = options['pack']
        if source:
            if not os.environ.get('FUNDAMENTALS_ARCHIVE_KEY'):
                raise CommandError('Configure the archive key before packaging.')
            for number in range(1, 25):
                path, = source.rglob(f'Lesson {number:02} - *.pdf')
                data = path.read_bytes()
                parse_lesson(number, data)
                if package(number, data) != data:
                    raise CommandError('Archive validation failed')
            self.stdout.write('Verified all 24 encrypted PDFs.')
            return
        if Course.objects.filter(slug=INTRODUCTION['slug']).exists():
            return
        lessons = [parse_lesson(n, package(n)) for n in range(1, 25)]
        with transaction.atomic():
            course, created = Course.objects.get_or_create(
                slug=INTRODUCTION['slug'], defaults=dict(title=INTRODUCTION['title'],
                summary=INTRODUCTION['summary'], published=True))
            if not created:
                return
            for role in ('learners', 'instructors'):
                group, _ = Group.objects.get_or_create(name=f'Introduction to Computers {role}')
                course.groups.add(group)
            for i, (title, _) in enumerate(INTRODUCTION['outline'], 1):
                module = Module.objects.create(course=course, number=i, title=title)
                for j in range(3):
                    Lesson.objects.create(module=module, number=j + 1, published=True,
                                          **lessons[(i-1)*3+j])
        self.stdout.write('Published eight modules with 24 lessons.')
