# Generated manually for ContactInfo email & operating hours update

from django.db import migrations, models


def update_contact_defaults(apps, schema_editor):
    ContactInfo = apps.get_model('content_hub', 'ContactInfo')
    for contact in ContactInfo.objects.all():
        updated_fields = []
        if contact.email_address == 'info@rodztutoring.co.za':
            contact.email_address = ''
            updated_fields.append('email_address')
        if contact.operating_hours in ('Mon – Sun: 07:00 – 21:00', 'Mon - Sun: 07:00 - 21:00'):
            contact.operating_hours = 'Monday to Saturday: 07:00 – 21:00'
            updated_fields.append('operating_hours')
        if updated_fields:
            contact.save(update_fields=updated_fields)


def reverse_contact_defaults(apps, schema_editor):
    ContactInfo = apps.get_model('content_hub', 'ContactInfo')
    for contact in ContactInfo.objects.all():
        updated_fields = []
        if contact.email_address == '':
            contact.email_address = 'info@rodztutoring.co.za'
            updated_fields.append('email_address')
        if contact.operating_hours == 'Monday to Saturday: 07:00 – 21:00':
            contact.operating_hours = 'Mon – Sun: 07:00 – 21:00'
            updated_fields.append('operating_hours')
        if updated_fields:
            contact.save(update_fields=updated_fields)


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0011_subject_grade_range'),
    ]

    operations = [
        migrations.AlterField(
            model_name='contactinfo',
            name='email_address',
            field=models.EmailField(
                blank=True,
                default='',
                help_text='Primary public inquiry email (leave blank to hide)',
                max_length=254,
            ),
        ),
        migrations.AlterField(
            model_name='contactinfo',
            name='operating_hours',
            field=models.CharField(
                default='Monday to Saturday: 07:00 – 21:00',
                max_length=120,
            ),
        ),
        migrations.RunPython(update_contact_defaults, reverse_contact_defaults),
    ]
