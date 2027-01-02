from django import forms
from .models import Course, ContentItem, Subject, Curriculum


COVER_CHOICES = [
    ('caps-g12-maths.svg', 'Grade 12 Mathematics (CAPS / IEB)'),
    ('caps-g11-maths.svg', 'Grade 11 Mathematics (CAPS / IEB)'),
    ('caps-g10-maths.svg', 'Grade 10 Mathematics (CAPS / IEB)'),
    ('caps-g9-maths.svg', 'Grade 7–9 Mathematics (CAPS / IEB)'),
    ('caps-physics.svg', 'Physical Sciences / Physics (CAPS / IEB)'),
    ('caps-accounting.svg', 'Accounting & Commercial Studies (CAPS / IEB)'),
    ('caps-economics.svg', 'Economics & Business Studies (CAPS / IEB)'),
    ('caps-exam.svg', 'Past Examination Papers & Memos (CAPS / IEB)'),
    ('cambridge-maths.svg', 'Cambridge Mathematics'),
    ('cambridge-physics.svg', 'Cambridge Physics'),
    ('cambridge-accounting.svg', 'Cambridge Accounting'),
    ('cambridge-economics.svg', 'Cambridge Economics'),
    ('cambridge-mock.svg', 'Cambridge Mock Exams'),
    ('cambridge-questionbank.svg', 'Cambridge Question Bank'),
]


class CurriculumChoiceField(forms.ChoiceField):
    def to_python(self, value):
        val = super().to_python(value)
        if val:
            mapping = {
                'caps': 'Caps',
                'caps & ieb': 'Caps',
                'ieb': 'IEB',
                'cambridge as': 'CAMBRIDGE AS',
                'cambridge a': 'CAMBRIDGE A',
                'cambridge gcse': 'CAMBRIDGE GCSE',
                'cambridge igcse': 'CAMBRIDGE GCSE',
                'cambridge o': 'CAMBRIDGE O',
                'cambridge': 'CAMBRIDGE GCSE',
            }
            return mapping.get(str(val).strip().lower(), val)
        return val


class TutorCourseCreateForm(forms.ModelForm):
    curriculum = CurriculumChoiceField(
        choices=ContentItem.CURRICULUM_CHOICES,
        initial='Caps',
        widget=forms.Select(attrs={'class': 'form-input'})
    )
    cover_svg_name = forms.ChoiceField(
        choices=COVER_CHOICES,
        initial='caps-g12-maths.svg',
        widget=forms.Select(attrs={'class': 'form-input'})
    )
    items = forms.ModelMultipleChoiceField(
        queryset=ContentItem.objects.all().order_by('subject__name', 'grade', 'title'),
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'item-checkbox'}),
        required=True,
        help_text="Select all video lessons, study packs, and worksheets to include in this course bundle."
    )

    class Meta:
        model = Course
        fields = [
            'title',
            'subject',
            'grade',
            'curriculum',
            'bundle_price',
            'cover_svg_name',
            'description',
            'items',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Master Grade 12 Calculus & Trigonometry'}),
            'subject': forms.Select(attrs={'class': 'form-input'}),
            'grade': forms.Select(attrs={'class': 'form-input'}),
            'curriculum': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. CAPS & IEB'}),
            'bundle_price': forms.NumberInput(attrs={'class': 'form-input', 'min': 10, 'placeholder': '120'}),
            'description': forms.Textarea(attrs={'class': 'form-input', 'rows': 4, 'placeholder': 'Provide a detailed syllabus description for students...'}),
        }
        help_texts = {
            'bundle_price': 'Set the total price in coins for this complete bundle. Students who already bought individual items will have those costs automatically deducted!',
        }

    def clean_bundle_price(self):
        price = self.cleaned_data.get('bundle_price')
        if price is not None and price < 5:
            raise forms.ValidationError("Bundle price must be at least 5 coins.")
        return price


class ContentItemUploadForm(forms.ModelForm):
    curriculum = CurriculumChoiceField(
        choices=ContentItem.CURRICULUM_CHOICES,
        initial='Caps',
        widget=forms.Select(attrs={'class': 'form-input'})
    )
    cover_svg_name = forms.ChoiceField(
        choices=COVER_CHOICES,
        initial='caps-g12-maths.svg',
        widget=forms.Select(attrs={'class': 'form-input'}),
        help_text="Visual cover style for catalog cards"
    )

    class Meta:
        model = ContentItem
        fields = [
            'title',
            'subject',
            'grade',
            'curriculum',
            'content_type',
            'category',
            'is_visible',
            'is_free',
            'allow_download',
            'coin_price',
            'pdf_file',
            'video_file',
            'youtube_url',
            'cover_svg_name',
            'description',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Grade 12 Calculus Past Paper 1 Solutions'}),
            'subject': forms.Select(attrs={'class': 'form-input'}),
            'grade': forms.Select(attrs={'class': 'form-input'}),
            'curriculum': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. CAPS & IEB'}),
            'content_type': forms.Select(attrs={'class': 'form-input'}),
            'category': forms.Select(attrs={'class': 'form-input'}),
            'is_visible': forms.CheckboxInput(attrs={'class': 'form-checkbox', 'id': 'id_is_visible'}),
            'is_free': forms.CheckboxInput(attrs={'class': 'form-checkbox', 'id': 'id_is_free'}),
            'allow_download': forms.CheckboxInput(attrs={'class': 'form-checkbox', 'id': 'id_allow_download'}),
            'coin_price': forms.NumberInput(attrs={'class': 'form-input', 'min': 0, 'placeholder': '50'}),
            'pdf_file': forms.FileInput(attrs={'class': 'form-input', 'accept': '.pdf'}),
            'video_file': forms.FileInput(attrs={'class': 'form-input', 'accept': 'video/mp4,video/webm'}),
            'youtube_url': forms.URLInput(attrs={'class': 'form-input', 'placeholder': 'https://youtube.com/watch?v=... or Vimeo URL'}),
            'description': forms.Textarea(attrs={'class': 'form-input', 'rows': 4, 'placeholder': 'Detailed syllabus summary and study guidelines...'}),
        }
        help_texts = {
            'is_free': 'If checked, all learners can view this material without spending coins.',
            'allow_download': 'Allow learners to download this file directly (Only applies to free resources).',
            'coin_price': 'Coins required to unlock if not free (ignored when free is checked).',
        }

    def clean(self):
        cleaned_data = super().clean()
        is_free = cleaned_data.get('is_free')
        allow_download = cleaned_data.get('allow_download')
        content_type = cleaned_data.get('content_type')
        pdf_file = cleaned_data.get('pdf_file')
        video_file = cleaned_data.get('video_file')
        youtube_url = cleaned_data.get('youtube_url')

        if not is_free and allow_download:
            # Enforce that only free items can be downloadable
            cleaned_data['allow_download'] = False

        if content_type == 'PDF' and not pdf_file and not self.instance.pdf_file:
            self.add_error('pdf_file', 'Please select a PDF document to upload.')

        if content_type == 'VIDEO' and not video_file and not youtube_url and not self.instance.video_file and not self.instance.youtube_url:
            self.add_error('youtube_url', 'Please provide a video file or streaming link (YouTube/Vimeo).')

        return cleaned_data


from .models import AboutContent, ContactInfo, HowToGuide, HowToStep


class AboutContentForm(forms.ModelForm):
    class Meta:
        model = AboutContent
        fields = [
            'body_html',
            'stat_students',
            'stat_pass_rate',
            'stat_papers',
            'stat_hours',
        ]
        widgets = {
            'body_html': forms.Textarea(attrs={'class': 'form-input', 'rows': 12}),
            'stat_students': forms.TextInput(attrs={'class': 'form-input'}),
            'stat_pass_rate': forms.TextInput(attrs={'class': 'form-input'}),
            'stat_papers': forms.TextInput(attrs={'class': 'form-input'}),
            'stat_hours': forms.TextInput(attrs={'class': 'form-input'}),
        }

    def clean_body_html(self):
        import re
        html = (self.cleaned_data.get('body_html') or '').strip()
        # Strip script/iframe/object/embed tags and inline event handlers
        html = re.sub(r'<\s*(script|iframe|object|embed|style)[^>]*>.*?<\s*/\s*\1\s*>', '', html, flags=re.I | re.S)
        html = re.sub(r'<\s*(script|iframe|object|embed)[^>]*/?\s*>', '', html, flags=re.I)
        html = re.sub(r'\son[a-z]+\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+)', '', html, flags=re.I)
        html = re.sub(r'javascript\s*:', '', html, flags=re.I)
        return html


class ContactInfoForm(forms.ModelForm):
    class Meta:
        model = ContactInfo
        fields = [
            'phone_number',
            'whatsapp_number',
            'email_address',
            'support_email',
            'physical_address',
            'operating_hours',
            'whatsapp_community_url',
            'contact_notice',
            'facebook_url',
            'instagram_url',
            'linkedin_url',
            'youtube_url',
            'tiktok_url',
        ]
        widgets = {
            'phone_number': forms.TextInput(attrs={'class': 'form-input'}),
            'whatsapp_number': forms.TextInput(attrs={'class': 'form-input'}),
            'email_address': forms.EmailInput(attrs={'class': 'form-input'}),
            'support_email': forms.EmailInput(attrs={'class': 'form-input'}),
            'physical_address': forms.TextInput(attrs={'class': 'form-input'}),
            'operating_hours': forms.TextInput(attrs={'class': 'form-input'}),
            'whatsapp_community_url': forms.URLInput(attrs={'class': 'form-input', 'placeholder': 'https://whatsapp.com/channel/0029Vb9CGJCIN9iuZUiiUT3g'}),
            'contact_notice': forms.Textarea(attrs={'class': 'form-input', 'rows': 3}),
            'facebook_url': forms.URLInput(attrs={'class': 'form-input', 'placeholder': 'https://web.facebook.com/profile.php?id=61559721685633'}),
            'instagram_url': forms.URLInput(attrs={'class': 'form-input', 'placeholder': 'https://www.instagram.com/rodztutoring/'}),
            'linkedin_url': forms.URLInput(attrs={'class': 'form-input'}),
            'youtube_url': forms.URLInput(attrs={'class': 'form-input', 'placeholder': 'https://www.youtube.com/@RODZTUTORING'}),
            'tiktok_url': forms.URLInput(attrs={'class': 'form-input', 'placeholder': 'https://www.tiktok.com/@rodztutoring'}),
        }


class HowToStepForm(forms.ModelForm):
    class Meta:
        model = HowToStep
        fields = [
            'guide',
            'step_number',
            'badge',
            'title',
            'icon_class',
            'description',
            'call_to_action_text',
            'call_to_action_url',
            'order',
        ]
        widgets = {
            'guide': forms.Select(attrs={'class': 'form-input'}),
            'step_number': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
            'badge': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'STEP 1'}),
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Step Title'}),
            'icon_class': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'fa-solid fa-user-plus'}),
            'description': forms.Textarea(attrs={'class': 'form-input', 'rows': 3}),
            'call_to_action_text': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Enrol Now'}),
            'call_to_action_url': forms.TextInput(attrs={'class': 'form-input', 'placeholder': '/accounts/register/'}),
            'order': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
        }


from .models import Testimonial


class TestimonialForm(forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ['quote', 'author_name', 'author_role', 'order', 'is_visible']
        widgets = {
            'quote': forms.Textarea(attrs={'class': 'form-input', 'rows': 3, 'placeholder': 'Write the parent or student testimonial...'}),
            'author_name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Optional e.g. Mrs. Mokoena'}),
            'author_role': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Optional e.g. Grade 12 CAPS Parent'}),
            'order': forms.NumberInput(attrs={'class': 'form-input', 'min': 0}),
            'is_visible': forms.CheckboxInput(attrs={'style': 'width: 16px; height: 16px;'}),
        }

