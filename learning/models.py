from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models


class Course(models.Model):
    slug = models.SlugField(unique=True, max_length=100)
    title = models.CharField(max_length=200)
    summary = models.TextField()
    published = models.BooleanField(default=False)
    groups = models.ManyToManyField('auth.Group', blank=True, help_text='Groups allowed to study this course.')

    def __str__(self):
        return self.title

    def allows(self, user):
        return user.is_authenticated and user.is_active and (
            user.is_superuser or self.groups.filter(user=user).exists()
        )


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='modules')
    number = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=200)

    class Meta:
        ordering = ('number',)
        unique_together = [('course', 'number')]

    def __str__(self):
        return f'{self.course} / {self.number}. {self.title}'


class Lesson(models.Model):
    module = models.ForeignKey(Module, related_name='lessons', on_delete=models.CASCADE)
    number = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=200)
    body = models.TextField()
    activity = models.TextField(blank=True)
    youtube_id = models.CharField(max_length=11, blank=True, validators=[
        RegexValidator(r'\A[A-Za-z0-9_-]{11}\Z', 'Enter the 11-character YouTube video ID.')
    ])
    introduction_pdf = models.PositiveSmallIntegerField(null=True, editable=False)
    published = models.BooleanField(default=False)

    class Meta:
        ordering = ('module__number', 'number')
        unique_together = [('module', 'number')]

    def __str__(self):
        return self.title


class Progress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE)
    notes = models.TextField(blank=True, max_length=12000)
    complete = models.BooleanField(default=False)

    class Meta:
        unique_together = [('user', 'lesson')]
