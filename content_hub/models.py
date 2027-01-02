from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.text import slugify
import re


class Curriculum(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=50, unique=True, blank=True)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name_plural = 'Curricula'

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = slugify(self.name).upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Subject(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    icon_symbol = models.CharField(max_length=20, default='▤', help_text="Symbol or icon e.g. √x, ⚛, ▣")
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    grade_range = models.CharField(
        max_length=40, 
        default='Grades 10–12', 
        help_text="Target grades e.g. 'Grades 10–12', 'Grades 7–9'"
    )

    class Meta:
        ordering = ['order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ContentItem(models.Model):
    TYPE_CHOICES = [
        ('PDF', 'Protected PDF Study Pack'),
        ('VIDEO', 'In-App YouTube Stream'),
        ('QUIZ', 'Interactive Assessment Quiz'),
    ]

    CATEGORY_CHOICES = [
        ('Notes', 'Notes & Theory'),
        ('Past Papers', 'Past Examination Papers'),
        ('Worksheets', 'Topic Worksheets & Solutions'),
        ('Study Guides', 'Comprehensive Study Guides'),
        ('Video Lessons', 'Video Lessons'),
        ('Exam Prep', 'Intensive Exam Preparation'),
        ('Quiz', 'Interactive Quiz'),
    ]

    GRADE_CHOICES = [
        ('Grade 7', 'Grade 7'),
        ('Grade 8', 'Grade 8'),
        ('Grade 9', 'Grade 9'),
        ('Grade 10', 'Grade 10'),
        ('Grade 11', 'Grade 11'),
        ('Grade 12', 'Grade 12'),
        ('All Grades', 'All Grades (General)'),
    ]

    CURRICULUM_CHOICES = [
        ('Caps', 'Caps'),
        ('IEB', 'IEB'),
        ('CAMBRIDGE AS', 'CAMBRIDGE AS'),
        ('CAMBRIDGE A', 'CAMBRIDGE A'),
        ('CAMBRIDGE GCSE', 'CAMBRIDGE GCSE'),
        ('CAMBRIDGE O', 'CAMBRIDGE O'),
    ]

    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=270, unique=True, blank=True)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='content_items')
    curriculum = models.CharField(max_length=80, choices=CURRICULUM_CHOICES, default='Caps', help_text="Curriculum programme e.g. Caps, IEB, CAMBRIDGE AS, etc.")
    curriculum_ref = models.ForeignKey(Curriculum, on_delete=models.SET_NULL, null=True, blank=True, related_name='content_items')
    grade = models.CharField(max_length=30, choices=GRADE_CHOICES, default='Grade 12')
    content_type = models.CharField(max_length=15, choices=TYPE_CHOICES, default='PDF')
    category = models.CharField(max_length=40, choices=CATEGORY_CHOICES, default='Notes')
    description = models.TextField(blank=True)
    
    # Visual Cover
    cover_svg_name = models.CharField(
        max_length=100, 
        blank=True, 
        help_text="Name of SVG cover in static/assets/resource-covers/ (e.g. 'caps-g12-maths.svg')"
    )

    # Monetization / Coins & Visibility
    is_visible = models.BooleanField(default=True, help_text="Uncheck to hide this resource from the public Resource Hub")
    deletion_requested = models.BooleanField(default=False, help_text="True when a tutor requested deletion awaiting admin approval")
    deletion_requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='requested_content_deletions',
    )
    deletion_requested_at = models.DateTimeField(null=True, blank=True)
    deletion_reason = models.CharField(max_length=255, blank=True, default='')
    is_free = models.BooleanField(default=False, help_text="If True, any student can view without spending coins")
    allow_download = models.BooleanField(default=False, help_text="Allow learners to download this file directly if the item is free.")
    coin_price = models.PositiveIntegerField(
        default=50, 
        help_text="Amount of coins required to permanently unlock this resource"
    )

    # Content files / links
    pdf_file = models.FileField(
        upload_to='protected_pdfs/', 
        blank=True, 
        null=True, 
        help_text="Protected PDF stored securely away from public direct download"
    )
    video_file = models.FileField(
        upload_to='protected_videos/', 
        blank=True, 
        null=True, 
        help_text="Optional direct MP4/WebM video file upload for in-app streaming"
    )
    youtube_url = models.URLField(
        blank=True, 
        null=True, 
        help_text="Video stream link (YouTube, Vimeo, or direct MP4/WebM URL)"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.curriculum:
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
            self.curriculum = mapping.get(self.curriculum.strip().lower(), self.curriculum)
        if not self.slug:
            base_slug = slugify(f"{self.grade}-{self.subject.name}-{self.title}")[:250]
            self.slug = base_slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.grade} - {self.subject.name}] {self.title} ({self.content_type})"

    @property
    def can_download(self):
        """Returns True if the resource is free, marked downloadable by uploader, and has a downloadable file."""
        return bool(self.is_free and self.allow_download and (self.pdf_file or self.video_file))

    @property
    def downloadable_file(self):
        if not self.can_download:
            return None
        return self.pdf_file or self.video_file

    @property
    def youtube_embed_id(self):
        if not self.youtube_url:
            return ""
        url = self.youtube_url.strip()
        # Direct 11-char ID
        if re.fullmatch(r'[0-9A-Za-z_-]{11}', url):
            return url
        # Standard youtube watch, embed, shorts, live, or youtu.be
        match = re.search(r'(?:youtube\.com\/(?:watch\?.*v=|embed\/|v\/|shorts\/|live\/)|youtu\.be\/)([0-9A-Za-z_-]{11})', url)
        if match:
            return match.group(1)
        # Fallback to broader 11-char regex
        match_fallback = re.search(r'(?:v=|\/)([0-9A-Za-z_-]{11})', url)
        return match_fallback.group(1) if match_fallback else ""

    @property
    def vimeo_id(self):
        if not self.youtube_url:
            return ""
        match = re.search(r'vimeo\.com/(?:video/)?([0-9]+)', self.youtube_url)
        return match.group(1) if match else ""

    @property
    def is_direct_video_url(self):
        if not self.youtube_url:
            return False
        return bool(re.search(r'\.(mp4|webm|ogg)($|\?)', self.youtube_url, re.I))

    @property
    def video_stream_source(self):
        """
        Returns structured playback metadata:
        {'type': 'file'|'youtube'|'vimeo'|'direct'|'external'|'none', 'id': ..., 'url': ...}
        """
        if self.video_file:
            return {'type': 'file', 'url': self.video_file.url, 'id': ''}
        yt_id = self.youtube_embed_id
        if yt_id:
            return {
                'type': 'youtube', 
                'id': yt_id, 
                'url': f"https://www.youtube.com/watch?v={yt_id}",
                'embed_url': f"https://www.youtube.com/embed/{yt_id}"
            }
        vm_id = self.vimeo_id
        if vm_id:
            return {
                'type': 'vimeo', 
                'id': vm_id, 
                'url': f"https://vimeo.com/{vm_id}",
                'embed_url': f"https://player.vimeo.com/video/{vm_id}"
            }
        if self.is_direct_video_url:
            return {'type': 'direct', 'url': self.youtube_url, 'id': ''}
        if self.youtube_url:
            return {'type': 'external', 'url': self.youtube_url, 'id': ''}
        return {'type': 'none', 'url': '', 'id': ''}

    @property
    def is_locked_by_default(self):
        return not self.is_free and self.coin_price > 0


class Course(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending Admin Approval'),
        ('APPROVED', 'Approved & Published'),
        ('REJECTED', 'Rejected'),
    ]

    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_courses',
        help_text="Tutor or Admin who organized this course bundle"
    )
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=270, unique=True, blank=True)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='courses')
    curriculum = models.CharField(max_length=80, choices=ContentItem.CURRICULUM_CHOICES, default='Caps', help_text="Curriculum programme e.g. Caps, IEB, CAMBRIDGE AS, etc.")
    curriculum_ref = models.ForeignKey(Curriculum, on_delete=models.SET_NULL, null=True, blank=True, related_name='courses')
    grade = models.CharField(max_length=30, choices=ContentItem.GRADE_CHOICES, default='Grade 12')
    description = models.TextField(blank=True, help_text="What will students master in this course bundle?")
    cover_svg_name = models.CharField(
        max_length=100, 
        blank=True, 
        default='caps-g12-maths.svg',
        help_text="Name of SVG cover in static/assets/resource-covers/"
    )

    # Bundled resources (Videos, PDFs, Quizzes)
    items = models.ManyToManyField(
        ContentItem, 
        related_name='courses', 
        blank=True,
        help_text="Single items included in this bundle (can also be bought individually)"
    )

    # Monetization
    bundle_price = models.PositiveIntegerField(
        default=120,
        help_text="Selling price in coins set by the tutor for this complete bundle"
    )
    creation_fee_coins = models.PositiveIntegerField(
        default=50,
        help_text="Coins required from tutor wallet to submit course for approval"
    )

    # Admin Review Workflow
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    admin_notes = models.TextField(blank=True, help_text="Admin review feedback or reason if rejected")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='reviewed_courses'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.curriculum:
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
            self.curriculum = mapping.get(self.curriculum.strip().lower(), self.curriculum)
        if not self.slug:
            base_slug = slugify(f"course-{self.grade}-{self.subject.name}-{self.title}")[:250]
            self.slug = base_slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.grade} - {self.subject.name}] {self.title} ({self.bundle_price} coins) [{self.status}]"

    def get_pricing_for_user(self, user=None):
        """
        Dynamic bundle pricing:
        If items in the bundle have already been unlocked by the student (or are free),
        their individual values are subtracted from the course bundle price!
        Formula: max(0, bundle_price - sum(value_of_already_owned_items))
        """
        total_items = self.items.count()
        if not user or not user.is_authenticated:
            return {
                'original_bundle_price': self.bundle_price,
                'owned_items_count': 0,
                'total_items_count': total_items,
                'owned_items_value': 0,
                'final_price': self.bundle_price,
                'is_fully_owned': False,
                'owned_item_ids': set(),
            }

        # Check if user already unlocked the course itself
        from wallet.models import CourseUnlock, ContentUnlock
        now = timezone.now()
        course_unlock = CourseUnlock.objects.filter(
            user=user, 
            course=self
        ).filter(models.Q(expires_at__isnull=True) | models.Q(expires_at__gte=now)).first()

        if course_unlock:
            return {
                'original_bundle_price': self.bundle_price,
                'owned_items_count': total_items,
                'total_items_count': total_items,
                'owned_items_value': self.bundle_price,
                'final_price': 0,
                'is_fully_owned': True,
                'owned_item_ids': set(self.items.values_list('id', flat=True)),
            }

        # Check individual item unlocks
        bundle_item_ids = list(self.items.values_list('id', flat=True))
        active_item_unlocks = ContentUnlock.objects.filter(
            user=user,
            content_item_id__in=bundle_item_ids
        ).filter(models.Q(expires_at__isnull=True) | models.Q(expires_at__gte=now)).values_list('content_item_id', flat=True)

        owned_item_ids = set(active_item_unlocks)
        free_item_ids = set(self.items.filter(is_free=True).values_list('id', flat=True))
        owned_item_ids.update(free_item_ids)

        owned_items = self.items.filter(id__in=owned_item_ids)
        owned_items_value = sum(item.coin_price for item in owned_items if not item.is_free)

        # Dynamic Discount calculation:
        final_price = max(0, self.bundle_price - owned_items_value)
        is_fully_owned = (len(owned_item_ids) >= total_items) if total_items > 0 else False

        return {
            'original_bundle_price': self.bundle_price,
            'owned_items_count': len(owned_item_ids),
            'total_items_count': total_items,
            'owned_items_value': owned_items_value,
            'final_price': final_price,
            'is_fully_owned': is_fully_owned,
            'owned_item_ids': owned_item_ids,
        }

    @property
    def bundle_counts(self):
        """
        Calculates granular breakdown counts of items contained in this bundle:
        - videos: content_type == 'VIDEO' or category == 'Video Lessons'
        - question_papers: category in ['Past Papers', 'Exam Prep'] or has 'paper'/'exam' in category
        - quizzes: content_type == 'QUIZ' or category == 'Quiz'
        - reading_pdfs: content_type == 'PDF' and category not in ['Past Papers', 'Exam Prep']
        - other: any other unclassified resource
        """
        counts = {
            'videos': 0,
            'question_papers': 0,
            'quizzes': 0,
            'reading_pdfs': 0,
            'other': 0,
        }
        for item in self.items.all():
            cat_lower = (item.category or '').lower()
            ctype_upper = (item.content_type or '').upper()

            if ctype_upper == 'VIDEO' or 'video' in cat_lower:
                counts['videos'] += 1
            elif ctype_upper == 'QUIZ' or 'quiz' in cat_lower:
                counts['quizzes'] += 1
            elif any(k in cat_lower for k in ['past paper', 'past_paper', 'exam prep', 'exam', 'question paper']) or item.category in ['Past Papers', 'Exam Prep']:
                counts['question_papers'] += 1
            elif ctype_upper == 'PDF':
                counts['reading_pdfs'] += 1
            else:
                counts['other'] += 1
        return counts

    @property
    def video_count(self):
        return self.bundle_counts['videos']

    @property
    def question_paper_count(self):
        return self.bundle_counts['question_papers']

    @property
    def quiz_count(self):
        return self.bundle_counts['quizzes']

    @property
    def reading_pdf_count(self):
        return self.bundle_counts['reading_pdfs']

    @property
    def bundle_breakdown(self):
        """
        Returns an ordered list of non-zero categorized bundle items with label, count, icon, and styling.
        E.g. "10 Videos", "3 Question Papers", "5 Quizzes", "3 Reading PDFs"
        """
        counts = self.bundle_counts
        breakdown = []
        if counts['videos'] > 0:
            c = counts['videos']
            breakdown.append({
                'type': 'video',
                'count': c,
                'label': f"{c} Video" if c == 1 else f"{c} Videos",
                'icon': 'fa-solid fa-circle-play',
                'bg': '#eff6ff',
                'color': '#1d4ed8',
                'border': '#bfdbfe',
            })
        if counts['question_papers'] > 0:
            c = counts['question_papers']
            breakdown.append({
                'type': 'question_paper',
                'count': c,
                'label': f"{c} Question Paper" if c == 1 else f"{c} Question Papers",
                'icon': 'fa-solid fa-file-circle-question',
                'bg': '#fef3c7',
                'color': '#b45309',
                'border': '#fde68a',
            })
        if counts['quizzes'] > 0:
            c = counts['quizzes']
            breakdown.append({
                'type': 'quiz',
                'count': c,
                'label': f"{c} Quiz" if c == 1 else f"{c} Quizzes",
                'icon': 'fa-solid fa-list-check',
                'bg': '#f5f3ff',
                'color': '#6d28d9',
                'border': '#ddd6fe',
            })
        if counts['reading_pdfs'] > 0:
            c = counts['reading_pdfs']
            breakdown.append({
                'type': 'reading_pdf',
                'count': c,
                'label': f"{c} Reading PDF" if c == 1 else f"{c} Reading PDFs",
                'icon': 'fa-solid fa-file-pdf',
                'bg': '#fef2f2',
                'color': '#b91c1c',
                'border': '#fecaca',
            })
        if counts['other'] > 0:
            c = counts['other']
            breakdown.append({
                'type': 'other',
                'count': c,
                'label': f"{c} Resource" if c == 1 else f"{c} Resources",
                'icon': 'fa-solid fa-folder-open',
                'bg': '#f3f4f6',
                'color': '#374151',
                'border': '#e5e7eb',
            })
        return breakdown

    @property
    def bundle_summary_text(self):
        """
        Concise comma-separated summary string e.g.:
        "10 Videos, 3 Question Papers, 5 Quizzes, 3 Reading PDFs"
        """
        parts = [item['label'] for item in self.bundle_breakdown]
        return ", ".join(parts) if parts else "0 Resources"



DEFAULT_ABOUT_BODY_HTML = (
    "<h2>Empowering Academic Excellence</h2>"
    "<p>Providing high-impact, curriculum-aligned academic support for Grades 7 to 12 across CAPS, IEB, and Cambridge.</p>"
    "<h3>Dedicated to building confidence, mastery, and top marks.</h3>"
    "<p>At Rodz Tutoring, we believe that every student has the capacity to grasp difficult subjects when taught with patience, clarity, and systematic problem-solving methods.</p>"
    "<p>Whether a learner is struggling with foundational algebra, technical physical sciences, or advanced accounting principles, our curriculum-specialized tutors provide the exact scaffolding needed to transform marks from 40% to 80%+.</p>"
    "<h3>The Rodz Standard</h3>"
    "<ul>"
    "<li><strong>Qualified &amp; Vetted Tutors:</strong> Specialists in CAPS, IEB, and Cambridge curricula.</li>"
    "<li><strong>Exam-Oriented Pedagogy:</strong> Real past-paper dissecting and examiner guidance.</li>"
    "<li><strong>Non-Downloadable Secure Portal:</strong> Premium study notes, worked video solutions, and quizzes.</li>"
    "<li><strong>Flexible Online Delivery:</strong> Safe, live interactive classes right from your home.</li>"
    "</ul>"
)


class AboutContent(models.Model):
    body_html = models.TextField(
        blank=True,
        default=DEFAULT_ABOUT_BODY_HTML,
        help_text="Rich text HTML content displayed on the About Us page"
    )
    eyebrow = models.CharField(max_length=120, default='OUR HERITAGE & MISSION')
    heading = models.CharField(max_length=255, default='EMPOWERING ACADEMIC EXCELLENCE')
    subheading = models.CharField(max_length=255, default='Providing high-impact, curriculum-aligned academic support for Grades 7 to 12.')
    story_title = models.CharField(max_length=255, default='Dedicated to building confidence, mastery, and top marks.')
    story_paragraph_1 = models.TextField(
        default="At Rodz Tutoring, we believe that every student has the capacity to grasp difficult subjects when taught with patience, clarity, and systematic problem-solving methods."
    )
    story_paragraph_2 = models.TextField(
        default="Whether a learner is struggling with foundational algebra, technical physical sciences, or advanced accounting principles, our curriculum-specialized tutors provide the exact scaffolding needed to transform marks from 40% to 80%+."
    )
    pillars_title = models.CharField(max_length=255, default='The Rodz Standard')
    pillars_content = models.TextField(
        default="Qualified & Vetted Tutors: Specialists in CAPS, IEB, and Cambridge curricula.\nExam-Oriented Pedagogy: Real past-paper dissecting and examiner guidance.\nNon-Downloadable Secure Portal: Premium study notes, worked video solutions, and quizzes.\nFlexible Online Delivery: Safe, live interactive classes right from your home.",
        help_text="One bullet point per line or colon-separated bold prefix."
    )
    stat_students = models.CharField(max_length=50, default='500+', help_text="e.g. 500+")
    stat_pass_rate = models.CharField(max_length=50, default='95%', help_text="e.g. 95%")
    stat_papers = models.CharField(max_length=50, default='1000+', help_text="e.g. 1000+")
    stat_hours = models.CharField(max_length=50, default='2000+', help_text="e.g. 2000+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'About Page Content'
        verbose_name_plural = 'About Page Content'

    def __str__(self):
        return f"About Content (Updated: {self.updated_at.strftime('%Y-%m-%d') if self.updated_at else 'Initial'})"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj


class ContactInfo(models.Model):
    phone_number = models.CharField(max_length=60, default='+27 74 568 5212', help_text="Display phone e.g. +27 74 568 5212")
    whatsapp_number = models.CharField(max_length=30, default='27745685212', help_text="Numeric country code format for wa.me links, e.g. 27745685212")
    email_address = models.EmailField(blank=True, default='', help_text="Primary public inquiry email (leave blank to hide)")
    support_email = models.EmailField(default='support@rodztutoring.co.za', help_text="Technical & student support email")
    physical_address = models.CharField(max_length=255, default='Johannesburg, South Africa & Worldwide Online')
    operating_hours = models.CharField(max_length=120, default='Monday to Saturday: 07:00 – 21:00')
    whatsapp_community_url = models.URLField(
        blank=True, 
        default='https://whatsapp.com/channel/0029Vb9CGJCIN9iuZUiiUT3g', 
        help_text="Invite link to free student WhatsApp community"
    )
    contact_notice = models.TextField(
        default="Our academic advisory team responds within 15 minutes during operating hours. WhatsApp inquiries receive priority same-day response.",
        blank=True
    )
    facebook_url = models.URLField(
        blank=True,
        default='https://web.facebook.com/profile.php?id=61559721685633'
    )
    instagram_url = models.URLField(
        blank=True, 
        default='https://www.instagram.com/rodztutoring/'
    )
    linkedin_url = models.URLField(blank=True, default='https://linkedin.com')
    youtube_url = models.URLField(blank=True, default='https://www.youtube.com/@RODZTUTORING')
    tiktok_url = models.URLField(blank=True, default='https://www.tiktok.com/@rodztutoring')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Contact & Support Info'
        verbose_name_plural = 'Contact & Support Info'

    def __str__(self):
        return f"Contact Info ({self.phone_number})"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj


class HowToGuide(models.Model):
    title = models.CharField(max_length=200, default='How Rodz Tutoring Works')
    slug = models.SlugField(max_length=220, unique=True, default='how-it-works')
    badge_text = models.CharField(max_length=60, default='STUDENT ONBOARDING GUIDE')
    subtitle = models.TextField(default='Follow this simple step-by-step guide to get enrolled, acquire study coins, unlock non-downloadable materials, and excel in exams.')
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'title']

    def __str__(self):
        return self.title


class HowToStep(models.Model):
    guide = models.ForeignKey(HowToGuide, on_delete=models.CASCADE, related_name='steps')
    step_number = models.PositiveIntegerField(default=1)
    badge = models.CharField(max_length=40, default='STEP 1')
    title = models.CharField(max_length=200)
    icon_class = models.CharField(max_length=80, default='fa-solid fa-user-plus', help_text="FontAwesome icon class e.g. fa-solid fa-coins, fa-solid fa-book-open")
    description = models.TextField()
    call_to_action_text = models.CharField(max_length=100, blank=True, help_text="e.g. Enrol Free, Buy Coins, View Packs")
    call_to_action_url = models.CharField(max_length=255, blank=True, help_text="Relative or absolute URL e.g. /accounts/register/ or /wallet/buy-coins/")
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'step_number']

    def __str__(self):
        return f"Step {self.step_number}: {self.title}"


class TermsContent(models.Model):
    title = models.CharField(max_length=255, default="Terms of Service & Coin Economy Policies")
    last_updated = models.CharField(max_length=100, default="September 2026")
    intro_notice = models.TextField(
        default="Please review these terms and conditions carefully before using the Rodz Tutoring portal, purchasing study coins, or unlocking educational course packs. By utilizing our services, you agree to be bound by these policies."
    )
    coin_policy = models.TextField(
        default="1. NATURE OF STUDY COINS: Rodz Study Coins are non-fiat, educational utility tokens designated exclusively for unlocking curated study packs, exam revision notes, videos, and quizzes on the Rodz Tutoring portal. Coins have no direct cash redemption rights for learners unless specifically sold back through verified tutor/student cash-out programs.",
        help_text="Nature of coins and educational utility"
    )
    pricing_policy = models.TextField(
        default="2. DYNAMIC PRICING & PRICE ADJUSTMENTS: All coin bundle purchase prices, base rates, and cash-out redemption rates are established by platform administration and are subject to periodic review and adjustment based on academic curricula, server infrastructure, and operating conditions. All coin purchases permanently lock in the rate per coin snapshot active at the exact timestamp of deposit verification. Any future price increases or decreases do not alter previously confirmed purchases or unlocks.",
        help_text="Dynamic pricing changes and rate snapshot preservation"
    )
    transfer_charges_policy = models.TextField(
        default="3. PEER-TO-PEER TRANSFERS & SERVICE CHARGES: Users may transfer coins directly to any registered student or educator on Rodz Tutoring without requiring administrative approval. All peer transfers are subject to a platform transfer fee (standard: 2 coins or configured percentage) which is automatically deducted from the sender and credited to the Rodz Central System Treasury to maintain infrastructure integrity and prevent spam.",
        help_text="Peer transfer fee policy and routing to System Treasury"
    )
    creator_earnings_policy = models.TextField(
        default="4. COURSE CREATOR REVENUE & EARNINGS: When a learner unlocks a published course bundle, the complete coin amount paid is immediately credited to the registered creator's (tutor's) wallet. Qualified tutors may accumulate study coins and request cash-out redemption at the prevailing cash-out rate set by administration, subject to minimum thresholds and account verification.",
        help_text="Creator course unlock earnings and redemption terms"
    )
    content_licensing_policy = models.TextField(
        default="5. INTELLECTUAL PROPERTY & SECURITY: All learning materials, protected PDF documents, question papers, and streaming video walkthroughs remain the exclusive proprietary property of Rodz Tutoring and its vetted educators. Content is provided strictly for in-app educational viewing. Downloading, screen recording, republishing, or redistributing content without express written consent constitutes a material breach resulting in immediate account termination.",
        help_text="Anti-piracy and content protection"
    )
    refund_policy = models.TextField(
        default="6. PAYMENTS & REFUND POLICY: Once coin purchases or course bundle unlocks are verified and credited, transactions are final and non-refundable. In cases of billing discrepancies or technical access failures, support inquiries must be lodged with official payment receipts within 14 days of the transaction.",
        help_text="Refunds and dispute policy"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Terms & Conditions'
        verbose_name_plural = 'Terms & Conditions'

    def __str__(self):
        return f"{self.title} (Updated: {self.last_updated})"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj


class Testimonial(models.Model):
    quote = models.TextField(help_text="Testimonial quote displayed in the sliding banner")
    author_name = models.CharField(max_length=120, blank=True, default='', help_text="Optional parent or student name")
    author_role = models.CharField(max_length=120, blank=True, default='', help_text="Optional label e.g. Grade 12 Parent, CAPS Learner")
    is_visible = models.BooleanField(default=True, help_text="Show or hide this testimonial on the public website")
    order = models.PositiveIntegerField(default=0, help_text="Display order (lower numbers appear first)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', '-created_at']
        verbose_name = 'Testimonial'
        verbose_name_plural = 'Testimonials'

    def __str__(self):
        label = self.author_name or f"Testimonial #{self.pk}"
        return f"{label} ({'Visible' if self.is_visible else 'Hidden'})"



