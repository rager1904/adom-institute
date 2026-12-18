from io import BytesIO
from zipfile import ZipFile

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from .models import Course, Lesson, Module, Progress


def document(kind):
    data = BytesIO()
    with ZipFile(data, 'w') as archive:
        word = kind == 'docx'
        prefix = 'wordprocessingml.document' if word else 'presentationml.presentation'
        archive.writestr('[Content_Types].xml', f'<Types><Override ContentType="application/vnd.openxmlformats-officedocument.{prefix}.main+xml"/></Types>')
        if not word:
            archive.writestr('ppt/presentation.xml', '<deck xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sldIdLst><sldId r:id="s"/></sldIdLst></deck>')
            archive.writestr('ppt/_rels/presentation.xml.rels', '<rels><rel Id="s" Target="slides/slide2.xml"/></rels>')
        ns = 'wordprocessingml/2006/main' if word else 'drawingml/2006/main'
        archive.writestr('word/document.xml' if word else 'ppt/slides/slide2.xml',
                         f'<p xmlns="http://schemas.openxmlformats.org/{ns}"><t>Study material</t></p>')
    return data.getvalue()


@override_settings(STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage')
class LearningTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email='student@example.com', user_type='student')
        self.client.force_login(self.user)
        group = Group.objects.create(name='Readers')
        self.user.groups.add(group)
        self.course = Course.objects.create(title='Test', slug='test', published=True)
        self.course.groups.add(group)
        self.module = Module.objects.create(course=self.course, title='Basics', number=1)
        self.lesson = Lesson.objects.create(module=self.module, number=1, title='Start', body='<script>test</script>', published=True)
        self.url = reverse('lesson', args=['test', self.lesson.pk])

    def test_reader(self):
        self.assertContains(self.client.get('/learn/'), 'Start learning')
        self.assertContains(self.client.get(self.url), '&lt;script&gt;')
        self.client.post(self.url, {'notes': 'private', 'action': 'save'})
        self.assertContains(self.client.get(self.url), 'private')
        self.client.post(self.url, {'notes': 'private', 'action': 'complete'})
        self.assertTrue(Progress.objects.get().complete)
        self.assertContains(self.client.get('/learn/'), 'Review course')
        self.user.groups.clear()
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, {'notes': 'no'}).status_code, 404)

    def test_course_detail_progress_and_resume(self):
        self.course.slug = 'basic-computer-literacy'
        self.course.save()
        second = Lesson.objects.create(module=self.module, number=2, title='Next', body='Read', published=True)
        url = reverse('public_course_detail', args=[self.course.slug])
        self.assertContains(self.client.get(url), 'Start learning')
        Progress.objects.create(user=self.user, lesson=self.lesson, complete=True)
        response = self.client.get(url)
        self.assertContains(response, '50% complete')
        self.assertContains(response, 'Continue learning')
        self.assertRedirects(self.client.get(reverse('course_reader', args=[self.course.slug])),
                             reverse('lesson', args=[self.course.slug, second.pk]))
        self.user.groups.clear()
        self.assertNotContains(self.client.get(url), 'Continue learning')

    def test_pdf_text(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        from .extract import extract

        writer = PdfWriter()
        page = writer.add_blank_page(width=200, height=200)
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                                 NameObject('/Subtype'): NameObject('/Type1'),
                                 NameObject('/BaseFont'): NameObject('/Helvetica')})
        page['/Resources'][NameObject('/Font')] = DictionaryObject({NameObject('/F1'): font})
        stream = DecodedStreamObject()
        stream.set_data(b'BT /F1 12 Tf 20 40 Td (Sample lesson) Tj ET')
        page.replace_contents(stream)
        output = BytesIO()
        writer.write(output)
        self.assertEqual(extract(output.getvalue(), 'pdf'), 'Sample lesson')

    def test_import(self):
        url = reverse('lesson_import')
        self.assertEqual(self.client.get(url).status_code, 404)
        self.user.is_superuser = self.user.is_staff = True
        self.user.save()
        self.assertContains(self.client.get(url), 'Save draft')
        for number, kind in enumerate(('docx', 'pptx'), 2):
            response = self.client.post(url, {'module': self.module.pk, 'number': number, 'title': kind,
                'document': SimpleUploadedFile('test.' + kind, document(kind))})
            self.assertEqual(response.status_code, 302)
            lesson = Lesson.objects.get(number=number)
            self.assertIn('Study material', lesson.body)
            self.assertFalse(lesson.published)
            self.assertEqual(self.client.get(reverse('lesson', args=['test', lesson.pk])).status_code, 404)
        response = self.client.post(url, {'module': self.module.pk, 'number': 4, 'title': 'Bad',
            'document': SimpleUploadedFile('test.pdf', b'invalid')})
        self.assertContains(response, 'Could not read')
        self.assertEqual(Lesson.objects.count(), 3)

    def test_video_and_pdf_access(self):
        from unittest.mock import patch
        from .introduction import youtube_id

        self.assertEqual(youtube_id('https://youtu.be/BY1y_RQxIdg'), 'BY1y_RQxIdg')
        self.assertEqual(youtube_id('https://www.youtube.com/watch?v=GtGVItw89NM'), 'GtGVItw89NM')
        self.assertIsNone(youtube_id('https://www.youtube.com/results?search_query=test'))
        self.assertIsNone(youtube_id('https://evil.example/watch?v=GtGVItw89NM'))
        self.course.slug = 'introduction-to-computers'
        self.course.save()
        self.lesson.youtube_id = 'BY1y_RQxIdg'
        self.lesson.introduction_pdf = 1
        self.lesson.save()
        url = reverse('lesson', args=[self.course.slug, self.lesson.pk])
        pdf = reverse('introduction_pdf', args=[self.lesson.pk])
        response = self.client.get(url)
        self.assertContains(response, 'id="siteNav"', count=1)
        self.assertContains(response, 'aria-controls="course-navigation"')
        self.assertContains(response, 'id="course-navigation"', count=1)
        self.assertContains(response, 'https://www.youtube-nocookie.com/embed/BY1y_RQxIdg')
        self.assertContains(response, pdf)
        with patch('learning.views.package', return_value=b'%PDF-test'):
            response = self.client.get(pdf)
            self.assertEqual(response['Content-Type'], 'application/pdf')
            self.assertIn('no-store', response['Cache-Control'])
            self.assertEqual(b''.join(response.streaming_content), b'%PDF-test')
        self.user.groups.clear()
        self.assertEqual(self.client.get(pdf).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_illustrations_preserve_edits_and_check_access(self):
        from unittest.mock import patch
        from .illustrations import blocks, digest

        self.course.slug = 'introduction-to-computers'
        self.course.save()
        self.lesson.introduction_pdf = 1
        self.lesson.body = 'Before LABELS After'
        self.lesson.save()
        record = {'body': digest(self.lesson.body.encode()), 'activity': digest(b''),
                  'pictures': [{'field': 'body', 'start': 6, 'end': 14, 'mime': 'image/png',
                                'width': 800, 'height': 400, 'alt': 'Mouse'}]}
        self.assertEqual(blocks('Revised lesson', record, 'body')[0]['text'], 'Revised lesson')
        url = reverse('lesson_picture', args=[self.lesson.pk, 0])
        with patch('learning.views.illustrations', return_value=record), patch(
                'learning.views.read_picture', return_value=b'picture') as read:
            page = self.client.get(reverse('lesson', args=[self.course.slug, self.lesson.pk]))
            self.assertContains(page, url)
            self.assertNotContains(page, 'LABELS')
            image = self.client.get(url)
            self.assertEqual(image['Content-Type'], 'image/png')
            self.assertIn('no-store', image['Cache-Control'])
            self.assertEqual(b''.join(image.streaming_content), b'picture')
            self.assertEqual(self.client.get(reverse('lesson_picture', args=[self.lesson.pk, 1])).status_code, 404)
            self.user.groups.clear()
            self.assertEqual(self.client.get(url).status_code, 404)
            read.assert_called_once()

    def test_photo_ids_removed_without_losing_lesson_numbers(self):
        from .illustrations import lesson_sections

        self.lesson.body = ('Pexels  /  2115217\n\nWORKED EXAMPLE\n\n3 x K12 = K36.\n\n'
                            'Darkone  /  CC BY-SA/2.5 Mouse controls the pointer.\n\n'
                            'Key words mouse, keyboard')
        self.lesson.activity = '1. Choose a device.\n\n2. Name its inputs.\n\nYOUR TURN'
        result = lesson_sections(self.lesson, None)
        self.assertNotIn('2115217', str(result))
        self.assertEqual(result['credits'], ['Darkone / CC BY-SA/2.5'])
        self.assertIn({'text': '3 x K12 = K36.'}, result['body'])
        self.assertIn({'terms': 'mouse, keyboard'}, result['body'])
        self.assertEqual(len(result['activity'][0]['steps']), 2)
        self.assertEqual(result['activity'][1]['prompt'], 'Your turn')
