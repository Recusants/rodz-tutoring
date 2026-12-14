# Generated manually to repair broken cover_svg_name values on existing resources & courses

from django.db import migrations


VALID_COVERS = {
    'cambridge-accounting.svg',
    'cambridge-economics.svg',
    'cambridge-maths.svg',
    'cambridge-mock.svg',
    'cambridge-physics.svg',
    'cambridge-questionbank.svg',
    'caps-accounting.svg',
    'caps-economics.svg',
    'caps-exam.svg',
    'caps-g10-maths.svg',
    'caps-g11-maths.svg',
    'caps-g12-maths.svg',
    'caps-g9-maths.svg',
    'caps-physics.svg',
}

BROKEN_COVER_MAP = {
    'caps-g12-physics.svg': 'caps-physics.svg',
    'caps-g11-chem.svg': 'caps-physics.svg',
    'caps-g10-accounting.svg': 'caps-accounting.svg',
    'cambridge-puremaths.svg': 'cambridge-maths.svg',
    'caps-g12-life-sciences.svg': 'caps-exam.svg',
    'caps-pastpapers.svg': 'caps-exam.svg',
}


def fix_broken_covers(apps, schema_editor):
    for model_name in ('ContentItem', 'Course'):
        Model = apps.get_model('content_hub', model_name)
        for obj in Model.objects.all():
            cover = (obj.cover_svg_name or '').strip()
            if not cover:
                continue
            if cover in BROKEN_COVER_MAP:
                obj.cover_svg_name = BROKEN_COVER_MAP[cover]
                obj.save(update_fields=['cover_svg_name'])
            elif cover not in VALID_COVERS:
                obj.cover_svg_name = 'caps-g12-maths.svg'
                obj.save(update_fields=['cover_svg_name'])


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0012_update_contact_email_and_hours'),
    ]

    operations = [
        migrations.RunPython(fix_broken_covers, migrations.RunPython.noop),
    ]
