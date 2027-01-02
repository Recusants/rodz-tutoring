# Generated manually to remove P2P transfer How-To guide and update Terms intro notice

from django.db import migrations, models

NEW_INTRO = (
    "Please review these terms and conditions carefully before using the Rodz Tutoring portal, "
    "purchasing study coins, or unlocking educational course packs. By utilizing our services, "
    "you agree to be bound by these policies."
)


def remove_p2p_content(apps, schema_editor):
    HowToGuide = apps.get_model('content_hub', 'HowToGuide')
    HowToGuide.objects.filter(slug='how-to-transfer-coins').delete()

    TermsContent = apps.get_model('content_hub', 'TermsContent')
    for terms in TermsContent.objects.all():
        if 'initiating peer coin transfers' in (terms.intro_notice or ''):
            terms.intro_notice = NEW_INTRO
            terms.save(update_fields=['intro_notice'])


def reverse_p2p_content(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0015_contactinfo_tiktok_url'),
    ]

    operations = [
        migrations.AlterField(
            model_name='termscontent',
            name='intro_notice',
            field=models.TextField(default=NEW_INTRO),
        ),
        migrations.RunPython(remove_p2p_content, reverse_p2p_content),
    ]
