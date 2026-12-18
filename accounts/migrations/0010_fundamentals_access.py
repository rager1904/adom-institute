from django.db import migrations


def create_access_groups(apps, schema_editor):
    groups = apps.get_model('auth', 'Group').objects.using(schema_editor.connection.alias)
    for name in ('Fundamentals learners', 'Fundamentals instructors', 'Fundamentals exam access'):
        groups.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0009_tuition_enquiry_school_and_levels'),
        ('auth', '0001_initial'),
    ]
    operations = [migrations.RunPython(create_access_groups, migrations.RunPython.noop)]
