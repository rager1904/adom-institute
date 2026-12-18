from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .course_catalog import COURSES


@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
class PublicCourseTests(SimpleTestCase):
    def test_catalogue_is_paginated_with_course_links(self):
        response = self.client.get(reverse('public_courses'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['page_obj']), 2)
        self.assertContains(response, reverse('public_course_detail', args=['introduction-to-computers']))
        self.assertNotContains(response, 'More courses')

    def test_category_and_search_work_together(self):
        response = self.client.get(reverse('public_courses'), {'category': 'ict', 'q': 'computer'})
        self.assertTrue(response.context['page_obj'].paginator.count)
        for course in response.context['page_obj']:
            self.assertEqual(course['category'], 'ict')
            self.assertIn('computer', f"{course['title']} {course['category_label']} {course['summary']}".lower())

    def test_empty_state_escapes_user_search(self):
        response = self.client.get(reverse('public_courses'), {'q': '<script>alert(1)</script>'})
        self.assertContains(response, 'No courses found')
        self.assertNotContains(response, '<script>alert(1)</script>')

    def test_every_course_has_a_unique_working_detail_route(self):
        self.assertEqual(len(COURSES), len({course['slug'] for course in COURSES}))
        for course in COURSES:
            with self.subTest(slug=course['slug']):
                response = self.client.get(reverse('public_course_detail', args=[course['slug']]))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Enrol for this course')
                self.assertContains(response, 'https://wa.me/260967920605?text=')

    def test_unknown_course_returns_404(self):
        self.assertEqual(self.client.get(reverse('public_course_detail', args=['unknown-course'])).status_code, 404)

    def test_unconfirmed_prices_are_not_invented(self):
        response = self.client.get(reverse('public_course_detail', args=['introduction-to-computers']))
        self.assertContains(response, 'Enquire for details')
        self.assertNotContains(response, 'K750')

    def test_fundamentals_is_first_and_private(self):
        self.assertEqual(COURSES[0]['slug'], 'basic-computer-literacy')
        self.assertEqual(len(COURSES[0]['outline']), 6)
        response = self.client.get(reverse('fundamentals_download', args=['study']))
        self.assertEqual(response.status_code, 404)

    def test_course_access(self):
        from unittest.mock import Mock
        from django.http import Http404
        from django.test import RequestFactory
        from .course_views import fundamentals_download, fundamentals_files

        request = RequestFactory().get('/')
        request.user = Mock(is_superuser=False, is_authenticated=True, is_active=True)
        groups = request.user.groups.values_list
        groups.return_value = ['Fundamentals exam access']
        self.assertFalse(fundamentals_files(request.user))
        groups.return_value = ['Fundamentals learners']
        self.assertEqual(len(fundamentals_files(request.user)), 7)
        for key in ('exam', 'teaching', 'unknown'):
            with self.assertRaises(Http404):
                fundamentals_download(request, key)
        groups.return_value = ['Fundamentals learners', 'Fundamentals exam access']
        self.assertIn('exam', fundamentals_files(request.user))
        self.assertNotIn('teaching', fundamentals_files(request.user))
        groups.return_value = ['Fundamentals instructors']
        self.assertEqual(len(fundamentals_files(request.user)), 9)

    def test_encrypted_course_downloads(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        from cryptography.fernet import Fernet
        from django.http import Http404
        from django.test import RequestFactory
        from .course_views import fundamentals_download

        secret = Fernet.generate_key()
        request = RequestFactory().get('/')
        request.user = Mock(is_superuser=False, is_authenticated=True, is_active=True)
        request.user.groups.values_list.return_value = ['Fundamentals learners']
        with TemporaryDirectory() as tmp, self.settings(BASE_DIR=Path(tmp)), patch.dict(
            'os.environ', FUNDAMENTALS_ARCHIVE_KEY=secret.decode()
        ):
            folder = Path(tmp) / 'course_packages' / 'fundamentals'
            folder.mkdir(parents=True)
            path = folder / 'study.enc'
            path.write_bytes(Fernet(secret).encrypt(b'study\0example'))
            response = fundamentals_download(request, 'study')
            self.assertEqual(b''.join(response.streaming_content), b'example')
            self.assertIn('no-store', response['Cache-Control'])
            path.write_bytes(Fernet(secret).encrypt(b'exam\0restricted'))
            with self.assertRaises(Http404):
                fundamentals_download(request, 'study')

    def test_public_library(self):
        response = self.client.get('/learn/')
        self.assertContains(response, 'Computer Fundamentals and Digital Literacy')
        self.assertContains(response, 'class="outline-item"', count=14)
        self.assertContains(response, '?library=1')
        self.assertNotContains(response, '/files/')
        self.assertIn('no-store', response['Cache-Control'])


@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
class CourseLibraryTests(TestCase):
    def test_library_respects_roles(self):
        from django.contrib.auth.models import Group
        from .models import User

        user = User.objects.create_user(email='learner@example.com', password='test-only', user_type='student')
        user.groups.add(Group.objects.get(name='Fundamentals learners'))
        login = self.client.post(reverse('accounts:login') + '?library=1',
                                 {'email': user.email, 'password': 'test-only'})
        self.assertRedirects(login, '/learn/', fetch_redirect_response=False)
        response = self.client.get('/learn/')
        self.assertContains(response, '/files/module-', count=6)
        self.assertContains(response, '/files/study/')
        self.assertNotContains(response, '/files/exam/')
        self.assertNotContains(response, '/files/teaching/')
        user.groups.add(Group.objects.get(name='Fundamentals instructors'))
        response = self.client.get('/learn/')
        self.assertContains(response, '/files/teaching/')
        self.assertContains(response, '/files/exam/')
