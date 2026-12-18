from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from io import BytesIO

from django.http import FileResponse, Http404
from cryptography.fernet import InvalidToken
from .introduction import package
from .illustrations import blocks, illustrations, read_picture
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts.course_catalog import FUNDAMENTALS, INTRODUCTION
from accounts.course_views import fundamentals_files
from .forms import ImportForm, NotesForm
from .models import Course, Lesson, Progress


def authorized_handout(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related('module__course'),
                               pk=pk, published=True, module__course__published=True,
                               module__course__slug=INTRODUCTION['slug'],
                               introduction_pdf__range=(1, 24))
    if not lesson.module.course.allows(request.user):
        raise Http404
    return lesson.introduction_pdf


@never_cache
@require_http_methods(['GET'])
def lesson_picture(request, pk, index):
    number = authorized_handout(request, pk)
    try:
        picture = illustrations(number)['pictures'][index]
        data = read_picture(picture)
    except (IndexError, KeyError, ValueError, FileNotFoundError, InvalidToken):
        raise Http404 from None
    return FileResponse(BytesIO(data), content_type=picture['mime'])


@never_cache
@require_http_methods(['GET'])
def introduction_pdf(request, pk):
    number = authorized_handout(request, pk)
    try:
        data = package(number)
    except (KeyError, ValueError, FileNotFoundError, InvalidToken):
        raise Http404 from None
    return FileResponse(BytesIO(data), filename=f'lesson-{number:02}.pdf',
                        content_type='application/pdf', as_attachment=True)


@never_cache
@login_required(login_url='accounts:login')
@require_http_methods(['GET', 'POST'])
def upload(request):
    if not request.user.is_superuser:
        raise Http404
    form = ImportForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                lesson = form.save()
        except IntegrityError:
            form.add_error('number', 'This lesson number is already in use.')
        else:
            return redirect('admin:learning_lesson_change', lesson.pk)
    return render(request, 'learning/import.html', {'form': form})


@never_cache
@require_http_methods(['GET', 'POST'])
def reader(request, slug, pk=None):
    if not request.user.is_authenticated:
        return redirect('course_library')
    course = get_object_or_404(Course, slug=slug, published=True)
    if not course.allows(request.user):
        raise Http404
    lessons = list(Lesson.objects.filter(module__course=course, published=True)
                   .select_related('module').defer('body', 'activity'))
    ids = [item.pk for item in lessons]
    if not ids:
        raise Http404
    done = set(Progress.objects.filter(user=request.user, lesson_id__in=ids, complete=True)
               .values_list('lesson_id', flat=True))
    if pk is None:
        return redirect('lesson', slug, next((i for i in ids if i not in done), ids[0]))
    if pk not in ids:
        raise Http404
    index = ids.index(pk)
    current = get_object_or_404(Lesson, pk=pk, published=True, module__course=course)
    progress = Progress.objects.filter(user=request.user, lesson=current).first()
    form = NotesForm(request.POST if request.method == 'POST' else None, instance=progress)
    if request.method == 'POST' and form.is_valid():
        finish = request.POST.get('action') == 'complete'
        values = {'notes': form.cleaned_data['notes']}
        if finish:
            values['complete'] = True
        Progress.objects.update_or_create(user=request.user, lesson=current, defaults=values)
        if finish:
            remaining = [i for i in ids[index+1:] + ids[:index] if i not in done]
            if not remaining:
                return redirect('course_library')
            return redirect('lesson', slug, remaining[0])
        return redirect('lesson', slug, pk)
    practice = f'module-{current.module.number}'
    content = {}
    if slug == INTRODUCTION['slug'] and current.introduction_pdf:
        try:
            records = illustrations(current.introduction_pdf)
        except (KeyError, ValueError, FileNotFoundError, InvalidToken):
            # Missing media should not prevent access to the lesson text.
            records = None
        if records:
            for field in ('body', 'activity'):
                content[field] = blocks(getattr(current, field), records, field)
    return render(request, 'learning/reader.html', {
        'content': content,
        'course': course, 'lessons': lessons, 'current': current, 'form': form,
        'previous': ids[index-1] if index else None, 'done': done,
        'percent': len(done) * 100 // len(ids),
        'practice': practice if slug == FUNDAMENTALS['slug'] and practice in fundamentals_files(request.user) else None,
    })
