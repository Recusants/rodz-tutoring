# Generated manually to update ContactInfo social & WhatsApp links

from django.db import migrations, models

FACEBOOK_URL = 'https://web.facebook.com/profile.php?id=61559721685633'
INSTAGRAM_URL = 'https://www.instagram.com/rodztutoring/'
YOUTUBE_URL = 'https://www.youtube.com/@RODZTUTORING'
WHATSAPP_COMMUNITY_URL = 'https://whatsapp.com/channel/0029Vb9CGJCIN9iuZUiiUT3g'
WHATSAPP_NUMBER = '27745685212'


def update_social_links(apps, schema_editor):
    ContactInfo = apps.get_model('content_hub', 'ContactInfo')
    for contact in ContactInfo.objects.all():
        contact.facebook_url = FACEBOOK_URL
        contact.instagram_url = INSTAGRAM_URL
        contact.youtube_url = YOUTUBE_URL
        contact.whatsapp_community_url = WHATSAPP_COMMUNITY_URL
        if not contact.whatsapp_number:
            contact.whatsapp_number = WHATSAPP_NUMBER
        contact.save(update_fields=[
            'facebook_url',
            'instagram_url',
            'youtube_url',
            'whatsapp_community_url',
            'whatsapp_number',
        ])


def reverse_social_links(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0013_fix_broken_cover_svg_names'),
    ]

    operations = [
        migrations.AlterField(
            model_name='contactinfo',
            name='facebook_url',
            field=models.URLField(blank=True, default=FACEBOOK_URL),
        ),
        migrations.AlterField(
            model_name='contactinfo',
            name='instagram_url',
            field=models.URLField(blank=True, default=INSTAGRAM_URL),
        ),
        migrations.RunPython(update_social_links, reverse_social_links),
    ]
