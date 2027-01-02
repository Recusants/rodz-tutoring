from django.conf import settings
from django.core.mail import EmailMessage
from accounts.emails import send_course_submitted_emails, send_course_decision_email
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import HttpResponse, HttpResponseForbidden, Http404, JsonResponse, FileResponse
from django.contrib import messages
from django.db.models import Q, Case, When, Value, IntegerField
from django.utils import timezone
from .models import (
    Subject, ContentItem, Curriculum, Course, 
    AboutContent, ContactInfo, HowToGuide, HowToStep, TermsContent, Testimonial
)
from .forms import (
    TutorCourseCreateForm, ContentItemUploadForm, AboutContentForm, ContactInfoForm, HowToStepForm, TestimonialForm
)
from wallet.models import ContentUnlock, StudentWallet, CourseUnlock
import logging
import os

logger = logging.getLogger(__name__)


def home_view(request):
    subjects = Subject.objects.all()[:8]
    featured_resources = ContentItem.objects.filter(is_visible=True).select_related('subject')[:8]
    
    my_unlocked_items = []
    user_unlocked_ids = set()
    if request.user.is_authenticated:
        active_unlocks = ContentUnlock.objects.filter(user=request.user).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=timezone.now())
        ).select_related('content_item', 'content_item__subject')
        user_unlocked_ids = {u.content_item_id for u in active_unlocks}
        my_unlocked_items = [u.content_item for u in active_unlocks]

    testimonials = Testimonial.objects.filter(is_visible=True)

    return render(request, 'content_hub/home.html', {
        'subjects': subjects,
        'featured_resources': featured_resources,
        'my_unlocked_items': my_unlocked_items,
        'user_unlocked_ids': user_unlocked_ids,
        'testimonials': testimonials,
    })


def about_view(request):
    about = AboutContent.get_solo()
    raw_pillars = [p.strip() for p in about.pillars_content.splitlines() if p.strip()]
    parsed_pillars = []
    for line in raw_pillars:
        if ':' in line:
            title, desc = line.split(':', 1)
            parsed_pillars.append({'title': title.strip(), 'desc': desc.strip()})
        else:
            parsed_pillars.append({'title': '', 'desc': line.strip()})

    testimonials = Testimonial.objects.filter(is_visible=True)

    return render(request, 'content_hub/about.html', {
        'about': about,
        'pillars': parsed_pillars,
        'testimonials': testimonials,
    })


def contact_view(request):
    contact = ContactInfo.get_solo()
    submitted = False

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'

        if not name or not email or not message:
            if is_ajax:
                return JsonResponse({'status': 'error', 'message': 'Please provide your name, email, and message.'}, status=400)
            messages.error(request, "Please fill in all required fields.")
        else:
            recipient_email = getattr(settings, 'CONTACT_FORM_RECIPIENT_EMAIL', 'rodstutoring@gmail.com')
            email_subject = f"Rodz Tutoring Contact — {subject or 'General Inquiry'} ({name})"
            email_body = (
                f"New online message submitted via Rodz Tutoring Contact Page:\n\n"
                f"Name: {name}\n"
                f"Email: {email}\n"
                f"Subject: {subject or 'General Inquiry'}\n\n"
                f"Message:\n{message}\n"
            )
            try:
                mail = EmailMessage(
                    subject=email_subject,
                    body=email_body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[recipient_email],
                    reply_to=[email],
                )
                mail.send(fail_silently=False)
            except Exception:
                logger.exception("Failed to send contact inquiry email to %s", recipient_email)
                if is_ajax:
                    return JsonResponse(
                        {'status': 'error', 'message': 'Unable to send your message right now. Please try again later or reach us on WhatsApp.'},
                        status=500,
                    )
                messages.error(request, "Unable to send your message right now. Please try again later or reach us on WhatsApp.")
            else:
                if is_ajax:
                    return JsonResponse({
                        'status': 'success',
                        'message': f'Thank you {name}! Your message has been received. Our advisory team will respond to {email} shortly.'
                    })
                messages.success(request, f"Thank you {name}! Your inquiry has been sent successfully.")
                submitted = True

    return render(request, 'content_hub/contact.html', {
        'contact': contact,
        'submitted': submitted,
    })


def how_to_view(request):
    guides = HowToGuide.objects.filter(is_active=True).prefetch_related('steps').order_by('order', 'title')
    primary_guide = guides.first()
    return render(request, 'content_hub/how_to.html', {
        'guides': guides,
        'primary_guide': primary_guide,
    })


@login_required
def admin_site_content_view(request):
    user = request.user
    if not (user.is_admin_role or user.is_staff or user.is_superuser):
        return HttpResponseForbidden("Access Denied: Admin authorization required.")

    about_obj = AboutContent.get_solo()
    contact_obj = ContactInfo.get_solo()
    guide_obj, _ = HowToGuide.objects.get_or_create(slug='how-it-works', defaults={'title': 'How Rodz Tutoring Works'})
    steps = guide_obj.steps.all().order_by('order', 'step_number')

    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'save_about':
            form = AboutContentForm(request.POST, instance=about_obj)
            if form.is_valid():
                form.save()
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': 'About Us content updated successfully in database!'})
                messages.success(request, 'About Us content updated successfully!')
                return redirect('content_hub:admin_site_content')
            else:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': 'Please correct the form errors.', 'errors': form.errors}, status=400)
                messages.error(request, 'Please correct the errors in the About form.')

        elif action == 'save_contact':
            form = ContactInfoForm(request.POST, instance=contact_obj)
            if form.is_valid():
                form.save()
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': 'Contact information and operating hours updated!'})
                messages.success(request, 'Contact details updated successfully!')
                return redirect('content_hub:admin_site_content')
            else:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': 'Please correct the form errors.', 'errors': form.errors}, status=400)
                messages.error(request, 'Please correct the errors in the Contact form.')

        elif action == 'save_step':
            step_id = request.POST.get('step_id')
            step_instance = get_object_or_404(HowToStep, id=step_id) if step_id else None
            form = HowToStepForm(request.POST, instance=step_instance)
            if form.is_valid():
                saved_step = form.save(commit=False)
                saved_step.guide = guide_obj
                saved_step.save()
                if is_ajax:
                    return JsonResponse({
                        'status': 'success', 
                        'message': f"Step '{saved_step.title}' saved successfully!",
                        'step': {
                            'id': saved_step.id,
                            'step_number': saved_step.step_number,
                            'badge': saved_step.badge,
                            'title': saved_step.title,
                            'icon_class': saved_step.icon_class,
                            'description': saved_step.description,
                            'order': saved_step.order,
                            'call_to_action_text': saved_step.call_to_action_text,
                            'call_to_action_url': saved_step.call_to_action_url,
                        }
                    })
                messages.success(request, f"Step '{saved_step.title}' saved!")
                return redirect('content_hub:admin_site_content')
            else:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': 'Step form errors.', 'errors': form.errors}, status=400)
                messages.error(request, 'Error saving step.')

        elif action == 'delete_step':
            step_id = request.POST.get('step_id')
            step = get_object_or_404(HowToStep, id=step_id)
            step_title = step.title
            step.delete()
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': f"Step '{step_title}' removed successfully."})
            messages.info(request, f"Step '{step_title}' deleted.")
            return redirect('content_hub:admin_site_content')

        elif action == 'save_guide':
            guide_title = request.POST.get('title', '').strip()
            subtitle = request.POST.get('subtitle', '').strip()
            badge_text = request.POST.get('badge_text', '').strip()
            if guide_title:
                guide_obj.title = guide_title
                guide_obj.subtitle = subtitle
                guide_obj.badge_text = badge_text
                guide_obj.save()
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': 'Guide header details saved successfully!'})
                messages.success(request, 'Guide details updated.')
                return redirect('content_hub:admin_site_content')

        elif action == 'save_terms':
            terms_obj = TermsContent.get_solo()
            terms_obj.title = request.POST.get('title', terms_obj.title).strip()
            terms_obj.last_updated = request.POST.get('last_updated', terms_obj.last_updated).strip()
            terms_obj.intro_notice = request.POST.get('intro_notice', terms_obj.intro_notice).strip()
            terms_obj.coin_policy = request.POST.get('coin_policy', terms_obj.coin_policy).strip()
            terms_obj.pricing_policy = request.POST.get('pricing_policy', terms_obj.pricing_policy).strip()
            terms_obj.creator_earnings_policy = request.POST.get('creator_earnings_policy', terms_obj.creator_earnings_policy).strip()
            terms_obj.content_licensing_policy = request.POST.get('content_licensing_policy', terms_obj.content_licensing_policy).strip()
            terms_obj.refund_policy = request.POST.get('refund_policy', terms_obj.refund_policy).strip()
            terms_obj.save()
            msg = "Terms & Conditions and Coin Policies updated successfully!"
            if is_ajax:
                return JsonResponse({'status': 'success', 'success': True, 'message': msg})
            messages.success(request, msg)
            return redirect('content_hub:admin_site_content')

        elif action == 'save_testimonial':
            t_id = request.POST.get('testimonial_id', '').strip()
            t_instance = get_object_or_404(Testimonial, id=t_id) if t_id else None
            quote = request.POST.get('quote', '').strip()
            author_name = request.POST.get('author_name', '').strip()
            author_role = request.POST.get('author_role', '').strip()
            is_visible = request.POST.get('is_visible') in ('on', 'true', '1', 'True')
            try:
                order = max(0, int(request.POST.get('order', '0').strip() or '0'))
            except ValueError:
                order = 0

            if not quote:
                msg = "Please enter a testimonial quote."
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': msg}, status=400)
                messages.error(request, msg)
                return redirect('content_hub:admin_site_content')

            if t_instance is None:
                t_instance = Testimonial.objects.create(
                    quote=quote,
                    author_name=author_name,
                    author_role=author_role,
                    order=order,
                    is_visible=is_visible,
                )
                msg = "Testimonial added successfully!"
            else:
                t_instance.quote = quote
                t_instance.author_name = author_name
                t_instance.author_role = author_role
                t_instance.order = order
                t_instance.is_visible = is_visible
                t_instance.save()
                msg = "Testimonial updated successfully!"

            if is_ajax:
                return JsonResponse({
                    'status': 'success',
                    'message': msg,
                    'testimonial': {
                        'id': t_instance.id,
                        'quote': t_instance.quote,
                        'author_name': t_instance.author_name,
                        'author_role': t_instance.author_role,
                        'order': t_instance.order,
                        'is_visible': t_instance.is_visible,
                    },
                })
            messages.success(request, msg)
            return redirect('content_hub:admin_site_content')

        elif action == 'toggle_testimonial':
            t_id = request.POST.get('testimonial_id', '').strip()
            t_obj = get_object_or_404(Testimonial, id=t_id)
            t_obj.is_visible = not t_obj.is_visible
            t_obj.save(update_fields=['is_visible', 'updated_at'])
            state_label = 'visible' if t_obj.is_visible else 'hidden'
            msg = f"Testimonial is now {state_label}."
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg, 'is_visible': t_obj.is_visible})
            messages.info(request, msg)
            return redirect('content_hub:admin_site_content')

        elif action == 'delete_testimonial':
            t_id = request.POST.get('testimonial_id', '').strip()
            t_obj = get_object_or_404(Testimonial, id=t_id)
            t_obj.delete()
            msg = "Testimonial deleted successfully."
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.info(request, msg)
            return redirect('content_hub:admin_site_content')

    about_form = AboutContentForm(instance=about_obj)
    contact_form = ContactInfoForm(instance=contact_obj)
    step_form = HowToStepForm(initial={'guide': guide_obj, 'step_number': steps.count() + 1, 'order': steps.count() + 1})
    terms_obj = TermsContent.get_solo()
    testimonials = Testimonial.objects.all()

    return render(request, 'accounts/admin_site_content.html', {
        'about_obj': about_obj,
        'contact_obj': contact_obj,
        'guide_obj': guide_obj,
        'steps': steps,
        'terms_obj': terms_obj,
        'testimonials': testimonials,
        'about_form': about_form,
        'contact_form': contact_form,
        'step_form': step_form,
    })


def terms_view(request):
    """Public display of platform Terms & Conditions, dynamic pricing, and transfer policies."""
    terms_obj = TermsContent.get_solo()
    return render(request, 'content_hub/terms.html', {
        'terms': terms_obj,
    })


def tutoring_view(request):
    subjects = Subject.objects.all()
    return render(request, 'content_hub/tutoring.html', {'subjects': subjects})


def catalog_view(request):
    query = request.GET.get('q', '').strip()
    curriculum = request.GET.get('curriculum', '')
    grade = request.GET.get('grade', '')
    subject_slug = request.GET.get('subject', '')
    content_type = request.GET.get('type', '')
    pricing = request.GET.get('pricing', '')

    items = ContentItem.objects.filter(is_visible=True).select_related('subject', 'curriculum_ref')

    if query:
        items = items.filter(Q(title__icontains=query) | Q(description__icontains=query) | Q(subject__name__icontains=query))
    if curriculum:
        c_clean = curriculum.strip()
        curr_q = (
            Q(curriculum__icontains=c_clean) | 
            Q(curriculum_ref__code__iexact=c_clean) | 
            Q(curriculum_ref__name__icontains=c_clean)
        )
        c_lower = c_clean.lower()
        if 'gcse' in c_lower or 'igcse' in c_lower:
            curr_q |= (
                Q(curriculum__icontains='igcse') |
                Q(curriculum__icontains='gcse') |
                Q(curriculum_ref__code__iexact='CAMBRIDGE-IGCSE') |
                Q(curriculum_ref__code__iexact='CAMBRIDGE-GCSE') |
                Q(curriculum_ref__name__icontains='IGCSE')
            )
        elif 'as' in c_lower.split():
            curr_q |= (
                Q(curriculum_ref__code__iexact='CAMBRIDGE-AS') |
                Q(curriculum_ref__name__icontains='AS-Level') |
                Q(curriculum_ref__name__icontains='AS Level')
            )
        elif 'a' in c_lower.split():
            curr_q |= (
                Q(curriculum_ref__code__iexact='CAMBRIDGE-A') |
                Q(curriculum_ref__name__icontains='A-Level') |
                Q(curriculum_ref__name__icontains='A Level')
            )
        elif 'o' in c_lower.split():
            curr_q |= (
                Q(curriculum_ref__code__iexact='CAMBRIDGE-O') |
                Q(curriculum_ref__name__icontains='O-Level') |
                Q(curriculum_ref__name__icontains='O Level')
            )
        items = items.filter(curr_q)
    if grade:
        items = items.filter(grade=grade)
    if subject_slug:
        items = items.filter(subject__slug=subject_slug)
    if content_type:
        items = items.filter(content_type=content_type)
    if pricing == 'free':
        items = items.filter(is_free=True)
    elif pricing == 'premium':
        items = items.filter(is_free=False)

    # Student Grade Prioritization & Unlocked Items Tracking
    user_unlocked_ids = set()
    my_unlocked_items = []
    student_grade = None

    if request.user.is_authenticated:
        active_unlocks = ContentUnlock.objects.filter(user=request.user).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=timezone.now())
        ).select_related('content_item', 'content_item__subject')
        user_unlocked_ids = {u.content_item_id for u in active_unlocks}
        my_unlocked_items = [u.content_item for u in active_unlocks]

        student_grade = request.user.grade

        # If student has a grade and no specific grade filter was clicked, prioritize their grade!
        if student_grade and not grade:
            items = items.annotate(
                is_student_grade=Case(
                    When(grade=student_grade, then=Value(0)),
                    default=Value(1),
                    output_field=IntegerField()
                )
            ).order_by('is_student_grade', '-id')
        else:
            items = items.order_by('-id')
    else:
        items = items.order_by('-id')

    # Also load approved courses for bundle shopping
    courses = Course.objects.filter(status='APPROVED').select_related('creator', 'subject').prefetch_related('items')
    if query:
        courses = courses.filter(Q(title__icontains=query) | Q(description__icontains=query) | Q(subject__name__icontains=query))
    if curriculum:
        courses = courses.filter(curr_q)
    if grade:
        courses = courses.filter(grade=grade)
    if subject_slug:
        courses = courses.filter(subject__slug=subject_slug)

    subjects = Subject.objects.all()
    curricula = Curriculum.objects.filter(is_active=True).order_by('order', 'name')

    return render(request, 'content_hub/catalog.html', {
        'items': items,
        'courses': courses,
        'subjects': subjects,
        'curricula': curricula,
        'selected_query': query,
        'selected_curriculum': curriculum,
        'selected_grade': grade,
        'selected_subject': subject_slug,
        'selected_type': content_type,
        'selected_pricing': pricing,
        'user_unlocked_ids': user_unlocked_ids,
        'my_unlocked_items': my_unlocked_items,
        'student_grade': student_grade,
    })


def course_detail_view(request, slug):
    course = get_object_or_404(Course.objects.select_related('creator', 'subject').prefetch_related('items'), slug=slug)
    
    # Check permissions if not approved yet
    if course.status != 'APPROVED':
        is_creator = request.user.is_authenticated and course.creator == request.user
        is_admin = request.user.is_authenticated and (request.user.is_admin_role or request.user.is_staff or request.user.is_superuser)
        if not (is_creator or is_admin):
            raise Http404("This course is currently pending admin review.")

    pricing = course.get_pricing_for_user(request.user)
    is_manager = request.user.is_authenticated and (course.creator == request.user or request.user.is_admin_role or request.user.is_staff)

    return render(request, 'content_hub/course_detail.html', {
        'course': course,
        'pricing': pricing,
        'is_manager': is_manager,
    })


@login_required
def tutor_course_create_view(request):
    user = request.user
    if not (user.is_tutor or user.is_admin_role or user.is_staff or user.is_superuser):
        messages.error(request, "Only registered Tutors can create and publish course bundles.")
        return redirect('accounts:dashboard')

    wallet, _ = StudentWallet.objects.get_or_create(user=user)
    tutor_coins = wallet.coins
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

    if request.method == 'POST':
        form = TutorCourseCreateForm(request.POST)
        if form.is_valid():
            if not wallet.can_afford(50):
                msg = f"Insufficient coins! You need 50 coins to publish a course for admin review, but only have {wallet.coins} coins."
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': msg}, status=400)
                messages.error(request, msg)
                return redirect('wallet:buy_coins')

            course = form.save(commit=False)
            course.creator = user
            course.status = 'PENDING'
            course.creation_fee_coins = 50
            course.save()
            form.save_m2m()

            # Debit publishing fee
            wallet.debit_coins(50, description=f"Course Publishing Submission: {course.title}", transaction_type='COURSE_FEE')
            send_course_submitted_emails(course, request=request)

            msg = (
                f"Course '{course.title}' submitted successfully! 50 coins have been deposited. "
                f"Our admin team will review your bundled materials before publishing live."
            )
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg, 'course_slug': course.slug})
            messages.success(request, f"🎉 {msg}")
            return redirect('accounts:dashboard')
        else:
            if is_ajax:
                first_err = next(iter(form.errors.values()))[0] if form.errors else "Please review the errors in the course form."
                return JsonResponse({'status': 'error', 'message': str(first_err), 'errors': form.errors}, status=400)
            messages.error(request, "Please review the errors in the course form below.")
    else:
        form = TutorCourseCreateForm()

    my_courses = Course.objects.filter(creator=user).select_related('subject').prefetch_related('items').order_by('-created_at')

    return render(request, 'content_hub/tutor_course_create.html', {
        'form': form,
        'tutor_coins': tutor_coins,
        'my_courses': my_courses,
    })


@login_required
def admin_course_approvals_view(request):
    user = request.user
    if not (user.is_admin_role or user.is_staff or user.is_superuser):
        return HttpResponseForbidden("Access Denied: Admin authorization required.")

    status_filter = request.GET.get('status', 'PENDING')
    courses_qs = Course.objects.select_related('creator', 'subject', 'reviewed_by').prefetch_related('items')

    if status_filter != 'ALL':
        courses_qs = courses_qs.filter(status=status_filter)

    pending_count = Course.objects.filter(status='PENDING').count()

    if request.method == 'POST':
        action = request.POST.get('action')
        course_id = request.POST.get('course_id')
        notes = request.POST.get('admin_notes', '').strip()
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

        course = get_object_or_404(Course, id=course_id)

        if action == 'approve':
            course.status = 'APPROVED'
            course.reviewed_by = user
            course.reviewed_at = timezone.now()
            if notes:
                course.admin_notes = notes
            course.save()
            send_course_decision_email(course, approved=True, notes=notes, request=request)
            msg = f"Course '{course.title}' approved and published live in the Resource Hub!"
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.success(request, f"✅ {msg}")
            return redirect(f"{request.path}?status={status_filter}")

        elif action == 'reject':
            course.status = 'REJECTED'
            course.reviewed_by = user
            course.reviewed_at = timezone.now()
            course.admin_notes = notes or "Does not meet course bundle guidelines."
            course.save()

            # Refund tutor deposit fee
            creator_wallet, _ = StudentWallet.objects.get_or_create(user=course.creator)
            creator_wallet.credit_coins(
                course.creation_fee_coins,
                description=f"Course Submission Refund: {course.title}",
                admin_user=user,
                transaction_type='REFUND'
            )
            send_course_decision_email(
                course,
                approved=False,
                notes=course.admin_notes,
                refunded_coins=course.creation_fee_coins,
                request=request,
            )

            msg = f"Course '{course.title}' rejected. {course.creation_fee_coins} coins refunded to {course.creator.email}."
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.warning(request, f"❌ {msg}")
            return redirect(f"{request.path}?status={status_filter}")

    return render(request, 'content_hub/admin_course_approvals.html', {
        'courses': courses_qs,
        'status_filter': status_filter,
        'pending_count': pending_count,
    })


def subject_view(request, slug):
    subject = get_object_or_404(Subject, slug=slug)
    items = ContentItem.objects.filter(subject=subject, is_visible=True).order_by('grade', '-created_at')

    user_unlocked_ids = set()
    if request.user.is_authenticated:
        active_unlocks = ContentUnlock.objects.filter(user=request.user).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=timezone.now())
        )
        user_unlocked_ids = {u.content_item_id for u in active_unlocks}

    return render(request, 'content_hub/subject_detail.html', {
        'subject': subject,
        'items': items,
        'user_unlocked_ids': user_unlocked_ids,
    })


def view_content_view(request, item_slug):
    item = get_object_or_404(ContentItem, slug=item_slug)
    user = request.user

    # Free access items do NOT require login
    if item.is_free:
        has_access = True
    else:
        # Paid items require authentication and active unlock
        if not user.is_authenticated:
            return redirect(f"/accounts/login/?next={request.path}")
        has_access = user.has_unlocked(item)

    if not has_access:
        wallet, _ = StudentWallet.objects.get_or_create(user=user)
        return render(request, 'content_hub/content_locked.html', {
            'item': item,
            'wallet': wallet,
        })

    user_email_display = user.email if user.is_authenticated else "GUEST LEARNER"
    watermark_label = (
        "FREE STUDY RESOURCE • RODZ TUTORING • OPEN ACCESS"
        if item.is_free
        else f"LICENSED TO: {user_email_display} • RODZ TUTORING • STRICTLY CONFIDENTIAL"
    )

    # Route to appropriate viewer
    if item.content_type == 'PDF':
        import pypdfium2 as pdfium
        total_pages = 1
        if item.pdf_file and os.path.exists(item.pdf_file.path):
            try:
                pdf = pdfium.PdfDocument(item.pdf_file.path)
                total_pages = len(pdf)
                pdf.close()
            except Exception:
                total_pages = 1

        pages_list = list(range(1, total_pages + 1))
        return render(request, 'content_hub/pdf_viewer.html', {
            'item': item,
            'total_pages': total_pages,
            'pages_list': pages_list,
            'watermark_text': watermark_label,
        })
    elif item.content_type == 'VIDEO':
        video_watermark = (
            "FREE EDUCATIONAL VIDEO • RODZ TUTORING"
            if item.is_free
            else f"LICENSED TO: {user_email_display} • RODZ TUTORING • NON-DOWNLOADABLE STREAM"
        )
        return render(request, 'content_hub/video_viewer.html', {
            'item': item,
            'video_stream': item.video_stream_source,
            'watermark_text': video_watermark,
        })
    elif item.content_type == 'QUIZ':
        if hasattr(item, 'quiz'):
            return redirect('quizzes:take_quiz', quiz_id=item.quiz.id)
        else:
            messages.info(request, "This quiz is currently being finalized by the tutor.")
            return redirect('content_hub:catalog')

    return redirect('content_hub:catalog')


def render_pdf_page_view(request, item_slug, page_number):
    """
    Renders an individual PDF page as a high-resolution, watermarked image.
    Free items do not require login.
    """
    item = get_object_or_404(ContentItem, slug=item_slug)
    user = request.user

    if not item.is_free:
        if not user.is_authenticated or not user.has_unlocked(item):
            return HttpResponseForbidden("Access Denied: You must unlock this content with coins before viewing.")

    if not item.pdf_file or not os.path.exists(item.pdf_file.path):
        raise Http404("Document page is currently unavailable.")

    import pypdfium2 as pdfium
    from PIL import Image, ImageDraw
    import io

    try:
        pdf = pdfium.PdfDocument(item.pdf_file.path)
        total_pages = len(pdf)
        if page_number < 1 or page_number > total_pages:
            pdf.close()
            raise Http404("Page not found.")

        # Render page at 2x scale for sharp retina reading
        page = pdf[page_number - 1]
        pil_image = page.render(scale=2).to_pil()
        pdf.close()
        width, height = pil_image.size

        # Burn in dynamic security watermark
        overlay = Image.new('RGBA', (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)
        if item.is_free:
            watermark_text = "FREE STUDY RESOURCE • RODZ TUTORING • OPEN ACCESS"
        else:
            user_tag = user.email if user.is_authenticated else "UNLICENSED"
            watermark_text = f"LICENSED TO: {user_tag} • RODZ TUTORING • UNAUTHORIZED SHARING PROHIBITED"
        
        # Diagonal watermarks across the page
        draw.text((width // 6, height // 4), watermark_text, fill=(30, 58, 138, 35))
        draw.text((width // 6, height // 2), watermark_text, fill=(30, 58, 138, 42))
        draw.text((width // 6, 3 * height // 4), watermark_text, fill=(30, 58, 138, 35))

        final_image = Image.alpha_composite(pil_image.convert('RGBA'), overlay).convert('RGB')

        buf = io.BytesIO()
        final_image.save(buf, format='JPEG', quality=88, optimize=True)

        response = HttpResponse(buf.getvalue(), content_type='image/jpeg')
        response['Cache-Control'] = 'private, max-age=86400'
        return response
    except Exception as e:
        raise Http404(f"Failed to render page: {e}")


def stream_pdf_view(request, item_slug):
    item = get_object_or_404(ContentItem, slug=item_slug)
    user = request.user

    if not item.is_free:
        if not user.is_authenticated:
            return redirect(f"/accounts/login/?next={request.path}")
        if not user.has_unlocked(item):
            return HttpResponseForbidden("Access Denied: You must unlock this content with coins before viewing.")

    if not item.pdf_file or not os.path.exists(item.pdf_file.path):
        raise Http404("PDF document is currently unavailable.")

    # Redirect to in-app viewer to prevent any accidental direct browser download
    return redirect('content_hub:view_content', item_slug=item.slug)


def protected_pdf_guard_view(request, filename):
    """
    Prevents any direct file downloading of PDF files under media/protected_pdfs/.
    If the file belongs to a ContentItem, redirects to viewer or download if free & downloadable.
    Otherwise returns 403 Forbidden.
    """
    item = ContentItem.objects.filter(pdf_file__icontains=filename).first()
    if item:
        if item.can_download:
            return redirect('content_hub:download_content', item_slug=item.slug)
        if not item.is_free and not request.user.is_authenticated:
            return redirect(f"/accounts/login/?next={request.path}")
        return redirect('content_hub:view_content', item_slug=item.slug)
    return HttpResponseForbidden("Access Denied: Direct PDF downloads are disabled.")


def download_content_view(request, item_slug):
    """
    Allows direct file download strictly if the content item is free
    and the uploader enabled allow_download=True.
    """
    item = get_object_or_404(ContentItem, slug=item_slug)

    # Security verification: only free items with allow_download enabled may be downloaded
    if not (item.is_free and item.allow_download):
        return HttpResponseForbidden("Access Denied: This resource is not permitted for direct download.")

    target_file = item.pdf_file or item.video_file
    if not target_file or not target_file.name:
        raise Http404("No downloadable file is attached to this resource.")

    try:
        file_path = target_file.path
        if not os.path.exists(file_path):
            raise Http404("The requested file was not found on the server.")

        ext = os.path.splitext(file_path)[1]
        download_name = f"{item.slug}{ext}"
        return FileResponse(open(file_path, 'rb'), as_attachment=True, filename=download_name)
    except Exception as e:
        raise Http404(f"Failed to prepare download: {e}")


def _build_manage_resources_context(request, open_upload_modal=False):
    type_filter = request.GET.get('type', 'ALL').strip().upper()
    visibility_filter = request.GET.get('visibility', 'ALL').strip().upper()
    subject_filter = request.GET.get('subject', '').strip()
    query = request.GET.get('q', '').strip()
    view_mode = request.GET.get('view', 'list').strip().lower()
    if view_mode not in ('list', 'grid'):
        view_mode = 'list'

    all_items = ContentItem.objects.select_related('subject', 'curriculum_ref', 'deletion_requested_by').all()

    counts = {
        'all': all_items.count(),
        'PDF': all_items.filter(content_type='PDF').count(),
        'VIDEO': all_items.filter(content_type='VIDEO').count(),
        'QUIZ': all_items.filter(content_type='QUIZ').count(),
        'visible': all_items.filter(is_visible=True).count(),
        'hidden': all_items.filter(is_visible=False).count(),
        'pending_deletion': all_items.filter(deletion_requested=True).count(),
    }

    items = all_items
    if type_filter in ('PDF', 'VIDEO', 'QUIZ'):
        items = items.filter(content_type=type_filter)
    if visibility_filter == 'VISIBLE':
        items = items.filter(is_visible=True)
    elif visibility_filter == 'HIDDEN':
        items = items.filter(is_visible=False)
    elif visibility_filter == 'PENDING_DELETE':
        items = items.filter(deletion_requested=True)
    if subject_filter:
        items = items.filter(subject__slug=subject_filter)
    if query:
        items = items.filter(
            Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(subject__name__icontains=query)
            | Q(grade__icontains=query)
            | Q(curriculum__icontains=query)
        )

    user = request.user
    is_admin_user = bool(user.is_admin_role or user.is_staff or user.is_superuser)

    return {
        'items': items,
        'subjects': Subject.objects.all(),
        'counts': counts,
        'type_filter': type_filter,
        'visibility_filter': visibility_filter,
        'subject_filter': subject_filter,
        'query': query,
        'view_mode': view_mode,
        'upload_form': ContentItemUploadForm(),
        'open_upload_modal': open_upload_modal or request.GET.get('upload') == '1',
        'is_admin_user': is_admin_user,
    }


@login_required
def upload_resource_view(request):
    """
    Unified Uploaded Items + Upload Modal endpoint.
    GET renders the unified Uploaded Items page with the Upload modal open.
    POST creates a new ContentItem (supports AJAX JSON + standard POST).
    """
    user = request.user
    if not (user.is_tutor or user.is_admin_role or user.is_staff or user.is_superuser):
        messages.error(request, "Only verified Tutors and Admins can upload study resources.")
        return redirect('accounts:dashboard')

    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

    if request.method == 'POST':
        form = ContentItemUploadForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save()
            msg = f"Resource '{item.title}' has been uploaded and published!"
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg, 'slug': item.slug})
            messages.success(request, f"✓ {msg}")
            return redirect('content_hub:manage_resources')
        else:
            if is_ajax:
                first_err = next(iter(form.errors.values()))[0] if form.errors else "Please correct the form errors."
                return JsonResponse({'status': 'error', 'message': str(first_err), 'errors': form.errors}, status=400)
            messages.error(request, "Please correct the errors in the upload form below.")

    return render(request, 'content_hub/manage_resources.html', _build_manage_resources_context(request, open_upload_modal=True))


@login_required
def manage_resources_view(request):
    """
    Unified Admin & Tutor management view for all uploaded items (PDFs, Videos, Quizzes)
    with filtering by type, visibility, subject, search query, List/Grid layout, and Upload/Edit modal.
    """
    user = request.user
    if not (user.is_tutor or user.is_admin_role or user.is_staff or user.is_superuser):
        return HttpResponseForbidden("Only Tutors and Admins can manage uploaded resources.")

    return render(request, 'content_hub/manage_resources.html', _build_manage_resources_context(request))


@login_required
def edit_resource_view(request, item_slug):
    """
    Allows verified Tutors and Admins to update an uploaded ContentItem via AJAX modal or POST.
    """
    user = request.user
    if not (user.is_tutor or user.is_admin_role or user.is_staff or user.is_superuser):
        return HttpResponseForbidden("Only Tutors and Admins can edit study resources.")

    item = get_object_or_404(ContentItem, slug=item_slug)
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

    if request.method == 'POST':
        form = ContentItemUploadForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            updated = form.save()
            msg = f"Resource '{updated.title}' updated successfully!"
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg, 'slug': updated.slug})
            messages.success(request, f"✓ {msg}")
            return redirect('content_hub:manage_resources')
        else:
            if is_ajax:
                first_err = next(iter(form.errors.values()))[0] if form.errors else "Please correct the form errors."
                return JsonResponse({'status': 'error', 'message': str(first_err), 'errors': form.errors}, status=400)
            messages.error(request, "Please correct the errors below.")

    return redirect(f"{reverse('content_hub:manage_resources')}?edit={item.slug}")


@login_required
@require_POST
def toggle_resource_visibility_view(request, item_slug):
    """
    Toggles ContentItem.is_visible (Show / Hide in public Resource Hub).
    """
    user = request.user
    if not (user.is_tutor or user.is_admin_role or user.is_staff or user.is_superuser):
        return HttpResponseForbidden("Only Tutors and Admins can change resource visibility.")

    item = get_object_or_404(ContentItem, slug=item_slug)
    item.is_visible = not item.is_visible
    item.save(update_fields=['is_visible', 'updated_at'])

    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'
    state_label = 'visible' if item.is_visible else 'hidden'
    msg = f"'{item.title}' is now {state_label}."

    if is_ajax:
        return JsonResponse({'status': 'success', 'is_visible': item.is_visible, 'message': msg})
    messages.info(request, msg)
    return redirect(request.POST.get('next') or 'content_hub:manage_resources')


def _permanently_delete_content_item(item):
    for file_field in (item.pdf_file, item.video_file):
        if file_field and file_field.name:
            try:
                file_field.delete(save=False)
            except Exception:
                logger.warning("Could not delete stored file %s for ContentItem %s", file_field.name, item.slug)
    item.delete()


@login_required
@require_POST
def delete_resource_view(request, item_slug):
    """
    Admins/Staff delete study resources immediately.
    Non-admin Tutors submit a deletion request that awaits Admin approval.
    """
    user = request.user
    if not (user.is_tutor or user.is_admin_role or user.is_staff or user.is_superuser):
        return HttpResponseForbidden("Only Tutors and Admins can delete study resources.")

    item = get_object_or_404(ContentItem, slug=item_slug)
    title = item.title
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'
    is_admin = bool(user.is_admin_role or user.is_staff or user.is_superuser)

    if is_admin:
        _permanently_delete_content_item(item)
        msg = f"Resource '{title}' has been permanently deleted."
        if is_ajax:
            return JsonResponse({'status': 'success', 'deleted': True, 'pending_approval': False, 'message': msg})
        messages.success(request, f"✓ {msg}")
        return redirect(request.POST.get('next') or 'content_hub:manage_resources')

    # Tutor without admin privileges -> queue for Admin approval
    reason = request.POST.get('reason', '').strip()[:255]
    item.deletion_requested = True
    item.deletion_requested_by = user
    item.deletion_requested_at = timezone.now()
    item.deletion_reason = reason
    item.save(update_fields=['deletion_requested', 'deletion_requested_by', 'deletion_requested_at', 'deletion_reason', 'updated_at'])

    msg = f"Deletion request for '{title}' has been submitted and is awaiting admin approval."
    if is_ajax:
        return JsonResponse({'status': 'success', 'deleted': False, 'pending_approval': True, 'message': msg})
    messages.info(request, msg)
    return redirect(request.POST.get('next') or 'content_hub:manage_resources')


@login_required
@require_POST
def review_resource_deletion_view(request, item_slug):
    """
    Admin-only endpoint to approve or reject a Tutor's pending resource deletion request.
    """
    user = request.user
    if not (user.is_admin_role or user.is_staff or user.is_superuser):
        return HttpResponseForbidden("Only Admins can approve or reject resource deletion requests.")

    item = get_object_or_404(ContentItem, slug=item_slug)
    title = item.title
    decision = request.POST.get('decision', '').strip().lower()
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

    if decision == 'approve':
        _permanently_delete_content_item(item)
        msg = f"Deletion approved — '{title}' has been permanently deleted."
        if is_ajax:
            return JsonResponse({'status': 'success', 'approved': True, 'message': msg})
        messages.success(request, f"✓ {msg}")
        return redirect('content_hub:manage_resources')

    if decision == 'reject':
        item.deletion_requested = False
        item.deletion_requested_by = None
        item.deletion_requested_at = None
        item.deletion_reason = ''
        item.save(update_fields=['deletion_requested', 'deletion_requested_by', 'deletion_requested_at', 'deletion_reason', 'updated_at'])
        msg = f"Deletion request for '{title}' was rejected. Resource remains active."
        if is_ajax:
            return JsonResponse({'status': 'success', 'approved': False, 'message': msg})
        messages.info(request, msg)
        return redirect('content_hub:manage_resources')

    if is_ajax:
        return JsonResponse({'status': 'error', 'message': 'Invalid decision. Expected approve or reject.'}, status=400)
    messages.error(request, "Invalid deletion review decision.")
    return redirect('content_hub:manage_resources')


