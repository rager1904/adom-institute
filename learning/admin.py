from django.contrib import admin

from .models import Course, Lesson, Module


class PublishingAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = has_change_permission = has_delete_permission = has_view_permission


@admin.register(Course)
class CourseAdmin(PublishingAdmin):
    list_display = ('title', 'published')
    prepopulated_fields = {'slug': ('title',)}
    filter_horizontal = ('groups',)


@admin.register(Module)
class ModuleAdmin(PublishingAdmin):
    list_filter = ('course',)


@admin.register(Lesson)
class LessonAdmin(PublishingAdmin):
    list_display = ('title', 'module', 'number', 'published')
    list_filter = ('published', 'module__course')
    search_fields = ('title',)
