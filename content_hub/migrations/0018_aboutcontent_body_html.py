# Generated manually for AboutContent.body_html rich text field

from django.db import migrations, models
from django.utils.html import escape
from content_hub.models import DEFAULT_ABOUT_BODY_HTML


def populate_about_body_html(apps, schema_editor):
    AboutContent = apps.get_model('content_hub', 'AboutContent')
    for about in AboutContent.objects.all():
        parts = []
        if about.heading:
            parts.append(f"<h2>{escape(about.heading)}</h2>")
        if about.subheading:
            parts.append(f"<p>{escape(about.subheading)}</p>")
        if about.story_title:
            parts.append(f"<h3>{escape(about.story_title)}</h3>")
        if about.story_paragraph_1:
            parts.append(f"<p>{escape(about.story_paragraph_1)}</p>")
        if about.story_paragraph_2:
            parts.append(f"<p>{escape(about.story_paragraph_2)}</p>")
        if about.pillars_title:
            parts.append(f"<h3>{escape(about.pillars_title)}</h3>")
        if about.pillars_content:
            items = []
            for line in about.pillars_content.splitlines():
                line = line.strip()
                if not line:
                    continue
                if ':' in line:
                    title, desc = line.split(':', 1)
                    items.append(f"<li><strong>{escape(title.strip())}:</strong> {escape(desc.strip())}</li>")
                else:
                    items.append(f"<li>{escape(line)}</li>")
            if items:
                parts.append("<ul>" + "".join(items) + "</ul>")
        if parts:
            about.body_html = "".join(parts)
            about.save(update_fields=['body_html'])


def reverse_populate(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0017_testimonial'),
    ]

    operations = [
        migrations.AddField(
            model_name='aboutcontent',
            name='body_html',
            field=models.TextField(
                blank=True,
                default=DEFAULT_ABOUT_BODY_HTML,
                help_text='Rich text HTML content displayed on the About Us page',
            ),
        ),
        migrations.RunPython(populate_about_body_html, reverse_populate),
    ]
