import subprocess
import sys
from pathlib import Path

from django import forms
from django.core.validators import FileExtensionValidator

from .extract import MAX_BYTES
from .models import Lesson, Progress


class ImportForm(forms.ModelForm):
    document = forms.FileField(
        validators=[FileExtensionValidator(['pdf', 'docx', 'pptx'])],
        widget=forms.FileInput(attrs={'accept': '.pdf,.docx,.pptx'}),
        help_text='PDF, DOCX or PPTX up to 10 MB. Use a file with selectable text.',
    )

    class Meta:
        model = Lesson
        fields = ('module', 'number', 'title')
        labels = {'number': 'Lesson number'}

    def clean_document(self):
        file = self.cleaned_data['document']
        if file.size > MAX_BYTES:
            raise forms.ValidationError('Choose a file under 10 MB.')
        try:
            result = subprocess.run(
                [sys.executable, '-I', str(Path(__file__).with_name('extract.py')),
                 Path(file.name).suffix.lower()[1:]],
                input=file.read(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=12, check=True,
            )
        except subprocess.SubprocessError:
            raise forms.ValidationError('Could not read this document. Try an unlocked, text-based file.')
        self.instance.body = result.stdout.decode()
        return file


class NotesForm(forms.ModelForm):
    class Meta:
        model = Progress
        fields = ('notes',)
        labels = {'notes': 'Private notes and written answers'}
        widgets = {'notes': forms.Textarea(attrs={'rows': 5})}
