# Generated manually for Testimonial model with initial sample testimonials

from django.db import migrations, models


def seed_initial_testimonials(apps, schema_editor):
    Testimonial = apps.get_model('content_hub', 'Testimonial')
    if Testimonial.objects.exists():
        return
    samples = [
        (
            1,
            "My child struggled in mainstream classes and wasn't getting the individual attention needed. With Rodz Tutoring's structured notes and patient tutors, their Mathematics marks jumped by over 20% in one term.",
            "",
            "",
        ),
        (
            2,
            "The past paper walkthroughs and timed quizzes completely transformed how my daughter prepares for Matric exams. She now approaches Physical Sciences with real confidence.",
            "",
            "",
        ),
        (
            3,
            "Having CAPS, IEB, and Cambridge resources organized in one place with responsive tutor support on WhatsApp has been a blessing for our family. Highly recommended!",
            "",
            "",
        ),
        (
            4,
            "Rodz Tutoring doesn't just teach formulas — they explain concepts step by step until everything clicks. Our son went from dreading Accounting to aiming for a distinction.",
            "",
            "",
        ),
    ]
    for order, quote, author_name, author_role in samples:
        Testimonial.objects.create(
            quote=quote,
            author_name=author_name,
            author_role=author_role,
            is_visible=True,
            order=order,
        )


def reverse_seed(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0016_remove_p2p_transfer_guide'),
    ]

    operations = [
        migrations.CreateModel(
            name='Testimonial',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('quote', models.TextField(help_text='Testimonial quote displayed in the sliding banner')),
                ('author_name', models.CharField(blank=True, default='', help_text='Optional parent or student name', max_length=120)),
                ('author_role', models.CharField(blank=True, default='', help_text='Optional label e.g. Grade 12 Parent, CAPS Learner', max_length=120)),
                ('is_visible', models.BooleanField(default=True, help_text='Show or hide this testimonial on the public website')),
                ('order', models.PositiveIntegerField(default=0, help_text='Display order (lower numbers appear first)')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Testimonial',
                'verbose_name_plural': 'Testimonials',
                'ordering': ['order', '-created_at'],
            },
        ),
        migrations.RunPython(seed_initial_testimonials, reverse_seed),
    ]
