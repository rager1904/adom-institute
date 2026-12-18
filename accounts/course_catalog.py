"""Public course content, shared by the catalogue and course detail pages.

Keep unconfirmed fees and durations empty. Proposed teaching outlines are
explicitly identified on the public page until approved by the institute.
"""
from django.utils.text import slugify


CATEGORIES = (
    ('ict', 'Computer & ICT'),
)


def course(title, category, image, summary, *, duration='', fee='', outcomes=(), outline=()):
    return {
        'slug': slugify(title), 'title': title, 'category': category,
        'category_label': dict(CATEGORIES)[category],
        'image': f'images/course-catalog/{image}.png', 'summary': summary,
        'duration': duration, 'fee': fee, 'level': 'Advanced' if title.startswith('Advanced ') else 'Beginner',
        'credential': 'Certificate course' if duration else 'Practical training',
        'outcomes': outcomes,
        'outline': outline,
        'requirements': ('Basic computer skills', 'Access to a laptop or smartphone'),
    }


FUNDAMENTALS = {
    **course('Computer Fundamentals and Digital Literacy', 'ict', 'computer',
             'Build practical computer skills for study and work through 18 lessons, six quizzes and a hands-on portfolio.',
             duration='30 hours (proposed)',
             outcomes=('Choose equipment for a task and explain how its components work together.',
                       'Create, save and reopen a document using desktop tools.',
                       'Organise files and verify that a backup can be restored.',
                       'Evaluate online sources and send a professional email with the correct attachment.',
                       'Protect accounts, devices and personal information.',
                       'Document a fault and explain when to ask for technical help.'),
             outline=(
                 ('Computer basics and hardware', 'Compare device profiles and recommend equipment for a given scenario.'),
                 ('Operating systems and desktop skills', 'Navigate windows, edit a short document and check your saved work.'),
                 ('Files, folders and storage', 'Sort a folder of mixed files and test a recovery copy.'),
                 ('Internet, search and digital communication', 'Compare sources and prepare an email with a verified attachment.'),
                 ('Digital safety and responsible use', 'Assess privacy risks and explain your safety decisions.'),
                 ('Basic troubleshooting and maintenance', 'Record symptoms, check possible causes and write an escalation note.'),
             )),
    'slug': 'basic-computer-literacy',  # Preserve existing enrolment links.
    'credential': 'Practical training',
    'requirements': ('No previous computer experience required', 'Access to a desktop or laptop for practical work'),
}

INTRODUCTION = {
    **course('Introduction to Computers', 'ict', 'computer',
             'Practise using a computer from your first mouse click to sending an email with an attachment. Follow 24 illustrated lessons with supporting videos.',
             outcomes=('Use a mouse and keyboard to navigate Windows.',
                       'Organise folders and create, edit and print documents.',
                       'Search the web, check sources and send email safely.',
                       'Care for a computer and describe a problem when asking for help.'),
             outline=(
                 ('Understanding computers', 'Identify desktop components and compare types of computers.'),
                 ('Mouse and keyboard', 'Practise clicking, dragging, scrolling and typing.'),
                 ('Starting and navigating Windows', 'Sign in, open programs and manage windows.'),
                 ('Files, folders and storage', 'Create folders and move, copy and rename practice files.'),
                 ('Word processing', 'Write, format, save and print a document.'),
                 ('Internet and information', 'Use a browser and evaluate search results.'),
                 ('Email and communication', 'Compose messages, reply and attach a document.'),
                 ('Safety, care and consolidation', 'Troubleshoot common issues and complete the final practical challenge.'),
             )),
    'requirements': ('No previous experience required', 'Access to a Windows computer for practice'),
    'video_course': True,
}

COURSES = [FUNDAMENTALS, INTRODUCTION]
COURSES_BY_SLUG = {item['slug']: item for item in COURSES}
