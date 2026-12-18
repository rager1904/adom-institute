from urllib.parse import urlencode

import os
from io import BytesIO

from django.conf import settings
from cryptography.fernet import Fernet, InvalidToken
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator
from django.http import FileResponse, Http404
from django.core.paginator import Paginator
from django.views.generic import TemplateView

from .course_catalog import CATEGORIES, COURSES, COURSES_BY_SLUG, FUNDAMENTALS


class PublicCourseListView(TemplateView):
    template_name = 'public/courses.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get('q', '').strip()[:100]
        category = self.request.GET.get('category', '')
        if category not in dict(CATEGORIES):
            category = ''
        courses = [item for item in COURSES if (
            (not category or item['category'] == category)
            and (not query or query.casefold() in f"{item['title']} {item['summary']}".casefold())
        )]
        context.update(
            categories=CATEGORIES, selected_category=category, query=query,
            page_obj=Paginator(courses, 6).get_page(self.request.GET.get('page')),
            filter_query=urlencode({'q': query, 'category': category}),
        )
        return context


def accessible_courses(user, slug=None):
    from django.db.models import Count, Q
    from learning.models import Course

    if not user.is_authenticated or not user.is_active:
        return []
    courses = Course.objects.filter(published=True, modules__lessons__published=True)
    if slug:
        courses = courses.filter(slug=slug)
    if not user.is_superuser:
        courses = courses.filter(groups__in=user.groups.all())
    courses = courses.annotate(
        total=Count('modules__lessons', distinct=True),
        completed=Count('modules__lessons', distinct=True, filter=Q(
            modules__lessons__progress__user=user,
            modules__lessons__progress__complete=True,
        )),
    ).order_by('title')
    for course in courses:
        course.percent = course.completed * 100 // course.total
    return courses


STUDY_FILES = {
    'study': 'Learner handbook and portfolio rubric',
    **{f'module-{i}': f'Module {i} - {title}'
       for i, (title, _) in enumerate(FUNDAMENTALS['outline'], 1)},
}


def fundamentals_files(user):
    if not user.is_authenticated or not user.is_active:
        return {}
    groups = set(user.groups.values_list('name', flat=True))
    instructor = user.is_superuser or 'Fundamentals instructors' in groups
    if not instructor and 'Fundamentals learners' not in groups:
        return {}
    files = STUDY_FILES.copy()
    if instructor or 'Fundamentals exam access' in groups:
        files['exam'] = 'Final examination'
    if instructor:
        files['teaching'] = 'Instructor guides, answers and invigilation materials'
    return files


@never_cache
def fundamentals_download(request, key):
    if key not in fundamentals_files(request.user):
        raise Http404
    return FileResponse(archive_stream(key), as_attachment=True, filename=f'fundamentals-{key}.zip')


def archive_stream(key):
    path = settings.BASE_DIR / 'private_courses' / 'fundamentals' / f'{key}.zip'
    try:
        stream = path.open('rb')
    except FileNotFoundError:
        secret = os.environ.get('FUNDAMENTALS_ARCHIVE_KEY', '').strip()
        encrypted = settings.BASE_DIR / 'course_packages' / 'fundamentals' / f'{key}.enc'
        if not secret:
            raise Http404
        try:
            payload = Fernet(secret.encode()).decrypt(encrypted.read_bytes())
        except (FileNotFoundError, InvalidToken, ValueError):
            raise Http404 from None
        label, _, data = payload.partition(b'\0')
        if label != key.encode():
            raise Http404
        stream = BytesIO(data)
    return stream


@method_decorator(never_cache, name='dispatch')
class PublicCourseDetailView(TemplateView):
    template_name = 'public/course_detail.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        course = COURSES_BY_SLUG.get(self.kwargs['slug'])
        if course is None:
            raise Http404('Course not found')
        context['course'] = course
        context['reader'] = next(iter(accessible_courses(self.request.user, course['slug'])), None)
        if course is FUNDAMENTALS:
            context['fundamentals'] = True
            context['downloads'] = fundamentals_files(self.request.user)
        context['enrol_url'] = 'https://wa.me/260967920605?' + urlencode({
            'text': f"Hello ADOM Institute, I would like to enrol for {course['title']}. Please confirm the next intake, schedule and fees."
        })
        context['question_url'] = 'https://wa.me/260967920605?' + urlencode({
            'text': f"Hello ADOM Institute, I have a question about {course['title']}."
        })
        return context


@method_decorator(never_cache, name='dispatch')
class CourseLibraryView(TemplateView):
    template_name = 'public/course_library.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        library = []
        for course in COURSES:
            files = fundamentals_files(self.request.user) if course is FUNDAMENTALS else {}
            modules = []
            for number, (title, summary) in enumerate(course['outline'], 1):
                key = f'module-{number}'
                modules.append((title, summary, key if key in files else None))
            library.append({'course': course, 'files': files, 'modules': modules})
        context['readers'] = accessible_courses(self.request.user)
        authorized = {reader.slug for reader in context['readers']}
        for entry in library:
            entry['can_read'] = entry['course']['slug'] in authorized
        context['library'] = library
        return context
