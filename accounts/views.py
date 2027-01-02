from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import CustomUser
from .forms import RegistrationForm, LoginForm, TutorApplicationForm
from .emails import (
    send_welcome_email,
    send_tutor_application_submitted_emails,
    send_tutor_application_decision_email,
    send_admin_password_reset_email,
    send_manual_coin_credit_email,
)
from wallet.models import StudentWallet, ContentUnlock, CoinTransaction
from content_hub.models import ContentItem
from quizzes.models import QuizAttempt


@never_cache
@ensure_csrf_cookie
def register_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = RegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            send_welcome_email(user, request=request)
            if user.tutor_status == 'PENDING':
                messages.info(
                    request,
                    f"Welcome, {user.full_name or user.email}! Your tutor application has been submitted and is currently "
                    f"Pending Admin Review. Administrators will review your profile picture and contact details. "
                    f"In the meantime, you have full student access to explore the learning vault."
                )
            else:
                messages.success(request, f'Welcome to Rodz Tutoring, {user.full_name or user.email}! Your account has been created.')
            return redirect('accounts:dashboard')
    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


@never_cache
@ensure_csrf_cookie
def login_view(request):
    from django.utils.http import url_has_allowed_host_and_scheme

    next_url = (request.POST.get('next') or request.GET.get('next') or '').strip()
    if next_url and not url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = ''

    if request.user.is_authenticated:
        return redirect(next_url or 'accounts:dashboard')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.full_name or user.email}!')
            return redirect(next_url or 'accounts:dashboard')
    else:
        form = LoginForm(request)

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been successfully logged out.')
    return redirect('home')


@login_required
def switch_mode_view(request, mode):
    """
    Switches active role mode (Student, Tutor, Admin) for multi-role users.
    Validates that user possesses the requested role.
    """
    mode = mode.lower().strip()
    available = request.user.available_roles
    if mode in available:
        request.session['active_role_mode'] = mode
        messages.success(request, f"✓ Switched to {mode.capitalize()} Mode.")
    else:
        messages.error(request, f"You do not possess the {mode.capitalize()} role.")

    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER')
    if next_url and '/accounts/switch-mode/' not in next_url:
        return redirect(next_url)
    return redirect('accounts:dashboard')


@login_required
def dashboard_view(request):
    user = request.user
    active_mode = user.get_active_mode(request)
    wallet, _ = StudentWallet.objects.get_or_create(user=user)

    context = {
        'user': user,
        'wallet': wallet,
        'active_mode': active_mode,
    }

    if active_mode == 'student':
        from django.db.models import Q
        from django.utils import timezone
        from wallet.models import CourseUnlock
        unlocked_records = ContentUnlock.objects.filter(user=user).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=timezone.now())
        ).select_related('content_item', 'content_item__subject')

        unlocked_ids = {u.content_item_id for u in unlocked_records}
        recommended_items = []
        if user.grade:
            recommended_items = ContentItem.objects.filter(
                grade=user.grade
            ).exclude(id__in=unlocked_ids).select_related('subject')[:6]

        unlocked_courses = CourseUnlock.objects.filter(user=user).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=timezone.now())
        ).select_related('course', 'course__subject').prefetch_related('course__items')

        recent_transactions = CoinTransaction.objects.filter(wallet=wallet)[:8]
        quiz_attempts = QuizAttempt.objects.filter(student=user).select_related('quiz', 'quiz__content_item')[:6]

        context.update({
            'unlocked_records': unlocked_records,
            'unlocked_courses': unlocked_courses,
            'recommended_items': recommended_items,
            'recent_transactions': recent_transactions,
            'quiz_attempts': quiz_attempts,
        })
    elif active_mode == 'tutor':
        from content_hub.models import Course
        tutor_content_count = ContentItem.objects.count()
        recent_items = ContentItem.objects.select_related('subject')[:10]
        my_courses = Course.objects.filter(creator=user).select_related('subject').prefetch_related('items')
        context.update({
            'tutor_content_count': tutor_content_count,
            'recent_items': recent_items,
            'my_courses': my_courses,
        })
    elif active_mode == 'admin':
        from django.db.models import Count, Q
        from wallet.models import CoinPaymentRequest
        from content_hub.models import Course
        user_stats = CustomUser.objects.aggregate(
            total=Count('id'),
            students=Count('id', filter=Q(is_student=True)),
            tutors=Count('id', filter=Q(is_tutor=True)),
        )
        total_users = user_stats['total']
        student_count = user_stats['students']
        tutor_count = user_stats['tutors']
        pending_payments = CoinPaymentRequest.objects.filter(status='PENDING').count()
        pending_courses_count = Course.objects.filter(status='PENDING').count()
        recent_users = CustomUser.objects.order_by('-date_joined')[:6]
        recent_payments = CoinPaymentRequest.objects.filter(status='PENDING').select_related('student', 'bundle')[:5]

        context.update({
            'total_users': total_users,
            'student_count': student_count,
            'tutor_count': tutor_count,
            'pending_payments': pending_payments,
            'pending_courses_count': pending_courses_count,
            'recent_users': recent_users,
            'recent_payments': recent_payments,
        })

    return render(request, 'accounts/dashboard.html', context)


from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.views import (
    PasswordResetView,
    PasswordResetDoneView,
    PasswordResetConfirmView,
    PasswordResetCompleteView
)
from django.urls import reverse_lazy
from django.core.mail import send_mail
from .forms import (
    UserProfileForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
    AdminSystemSettingsForm
)
from .env_manager import read_env_file, update_env_file


@login_required
def profile_view(request):
    user = request.user
    profile_form = UserProfileForm(instance=user)
    password_form = StyledPasswordChangeForm(user=user)
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_profile':
            profile_form = UserProfileForm(request.POST, instance=user)
            if profile_form.is_valid():
                profile_form.save()
                msg = 'Your profile details have been successfully updated.'
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': msg})
                messages.success(request, msg)
                return redirect('accounts:profile')
            elif is_ajax:
                first_err = next(iter(profile_form.errors.values()))[0] if profile_form.errors else 'Please check your profile inputs.'
                return JsonResponse({'status': 'error', 'message': str(first_err), 'errors': profile_form.errors}, status=400)
        elif action == 'change_password':
            password_form = StyledPasswordChangeForm(user=user, data=request.POST)
            if password_form.is_valid():
                password_form.save()
                update_session_auth_hash(request, password_form.user)
                msg = 'Your password has been changed successfully!'
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': msg})
                messages.success(request, msg)
                return redirect('accounts:profile')
            elif is_ajax:
                first_err = next(iter(password_form.errors.values()))[0] if password_form.errors else 'Could not update password.'
                return JsonResponse({'status': 'error', 'message': str(first_err), 'errors': password_form.errors}, status=400)

    return render(request, 'accounts/profile.html', {
        'user': user,
        'profile_form': profile_form,
        'password_form': password_form,
    })


class RodzPasswordResetView(PasswordResetView):
    template_name = 'accounts/password_reset.html'
    email_template_name = 'accounts/emails/password_reset_email.txt'
    html_email_template_name = 'accounts/emails/password_reset_email.html'
    subject_template_name = 'accounts/emails/password_reset_subject.txt'
    success_url = reverse_lazy('accounts:password_reset_done')
    form_class = StyledPasswordResetForm


class RodzPasswordResetDoneView(PasswordResetDoneView):
    template_name = 'accounts/password_reset_done.html'


class RodzPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'accounts/password_reset_confirm.html'
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy('accounts:password_reset_complete')


class RodzPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = 'accounts/password_reset_complete.html'


def is_admin_or_staff(user):
    return user.is_authenticated and (user.is_admin_role or user.is_staff or user.is_superuser)


from django.contrib.auth.decorators import user_passes_test


@user_passes_test(is_admin_or_staff)
def admin_system_settings_view(request):
    from django.conf import settings as django_settings
    from .emails import send_branded_email

    env_data = read_env_file()

    initial_data = {
        'system_email': env_data.get('SYSTEM_EMAIL', getattr(django_settings, 'SYSTEM_EMAIL', 'info@rodztutoring.co.za')),
        'notification_email': env_data.get('NOTIFICATION_EMAIL', getattr(django_settings, 'NOTIFICATION_EMAIL', 'admin@rodztutoring.co.za')),
        'contact_form_recipient_email': env_data.get('CONTACT_FORM_RECIPIENT_EMAIL', getattr(django_settings, 'CONTACT_FORM_RECIPIENT_EMAIL', 'rodstutoring@gmail.com')),
        'email_host': env_data.get('EMAIL_HOST', getattr(django_settings, 'EMAIL_HOST', 'smtp-relay.brevo.com')),
        'email_port': int(env_data.get('EMAIL_PORT', getattr(django_settings, 'EMAIL_PORT', 587))),
        'email_host_user': env_data.get('EMAIL_HOST_USER', ''),
        'email_use_tls': env_data.get('EMAIL_USE_TLS', 'True').lower() in ('true', '1', 'yes'),
        'email_use_ssl': env_data.get('EMAIL_USE_SSL', 'False').lower() in ('true', '1', 'yes'),
        'whatsapp_phone': env_data.get('WHATSAPP_PHONE', '27745685212'),
        'whatsapp_display_phone': env_data.get('WHATSAPP_DISPLAY_PHONE', '+27 74 568 5212'),
    }

    smtp_is_active = (
        getattr(django_settings, 'EMAIL_BACKEND', '') == 'django.core.mail.backends.smtp.EmailBackend'
        and bool(getattr(django_settings, 'EMAIL_HOST_USER', '').strip())
        and bool(getattr(django_settings, 'EMAIL_HOST_PASSWORD', '').strip())
    )

    if request.method == 'POST':
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

        if 'test_email' in request.POST:
            test_recipient = request.POST.get('test_recipient', '').strip() or request.user.email
            if not smtp_is_active and getattr(django_settings, 'EMAIL_BACKEND', '') == 'django.core.mail.backends.console.EmailBackend':
                msg = (
                    "SMTP credentials are not configured yet — email is currently in Console Mode. "
                    "Save your SMTP Username and Password / API Key first, then run the test."
                )
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': msg}, status=400)
                messages.warning(request, msg)
                return redirect('accounts:system_settings')
            try:
                send_branded_email(
                    subject='SMTP Test Diagnostic',
                    recipient_list=[test_recipient],
                    heading='SMTP Email Delivery Is Active!',
                    subtitle='Diagnostic Verification',
                    body_lines=[
                        'This is a live verification email from your Rodz Tutoring system settings.',
                        'Your transactional SMTP configuration is working properly for password resets and system notifications.',
                    ],
                    details=[
                        ('SMTP Host', getattr(django_settings, 'EMAIL_HOST', '')),
                        ('SMTP Port', str(getattr(django_settings, 'EMAIL_PORT', ''))),
                        ('From Address', getattr(django_settings, 'DEFAULT_FROM_EMAIL', '')),
                    ],
                    fail_silently=False,
                )
                msg = f"Diagnostic test email successfully sent to {test_recipient}!"
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': msg})
                messages.success(request, f"✓ {msg}")
            except Exception as e:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': f"SMTP Test Failed: {e}"}, status=400)
                messages.error(request, f"SMTP Test Failed: {e}")
            return redirect('accounts:system_settings')

        section = request.POST.get('section', '').strip()
        if section in ('emails', 'smtp', 'whatsapp'):
            updates = {}
            if section == 'emails':
                sys_em = request.POST.get('system_email', '').strip()
                not_em = request.POST.get('notification_email', '').strip()
                con_em = request.POST.get('contact_form_recipient_email', '').strip() or not_em
                if not sys_em or not not_em:
                    return JsonResponse({'status': 'error', 'message': 'System Sender and Admin Notification emails are required.'}, status=400)
                updates = {
                    'SYSTEM_EMAIL': sys_em,
                    'NOTIFICATION_EMAIL': not_em,
                    'CONTACT_FORM_RECIPIENT_EMAIL': con_em,
                }
            elif section == 'smtp':
                host = request.POST.get('email_host', '').strip()
                port = request.POST.get('email_port', '587').strip()
                user_val = request.POST.get('email_host_user', '').strip()
                pw_val = request.POST.get('email_host_password', '').strip()
                use_tls = request.POST.get('email_use_tls') in ('1', 'true', 'True', 'on')
                use_ssl = request.POST.get('email_use_ssl') in ('1', 'true', 'True', 'on')
                if use_tls and use_ssl:
                    return JsonResponse({'status': 'error', 'message': 'Select either TLS (587) or SSL (465), not both.'}, status=400)
                if not host:
                    return JsonResponse({'status': 'error', 'message': 'SMTP Host is required.'}, status=400)
                updates = {
                    'EMAIL_HOST': host,
                    'EMAIL_PORT': port or '587',
                    'EMAIL_HOST_USER': user_val,
                    'EMAIL_USE_TLS': 'True' if use_tls else 'False',
                    'EMAIL_USE_SSL': 'True' if use_ssl else 'False',
                }
                if pw_val:
                    updates['EMAIL_HOST_PASSWORD'] = pw_val
            elif section == 'whatsapp':
                wa_num = request.POST.get('whatsapp_phone', '').strip()
                wa_disp = request.POST.get('whatsapp_display_phone', '').strip()
                if not wa_num or not wa_disp:
                    return JsonResponse({'status': 'error', 'message': 'Both WhatsApp link number and display format are required.'}, status=400)
                updates = {
                    'WHATSAPP_PHONE': wa_num,
                    'WHATSAPP_DISPLAY_PHONE': wa_disp,
                }

            update_env_file(updates)
            msg = f"{section.upper()} settings updated and applied immediately!"
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.success(request, msg)
            return redirect('accounts:system_settings')

        form = AdminSystemSettingsForm(request.POST)
        if form.is_valid():
            cleaned = form.cleaned_data
            updates = {
                'SYSTEM_EMAIL': cleaned['system_email'],
                'NOTIFICATION_EMAIL': cleaned['notification_email'],
                'CONTACT_FORM_RECIPIENT_EMAIL': cleaned.get('contact_form_recipient_email') or cleaned['notification_email'],
                'EMAIL_HOST': cleaned['email_host'].strip(),
                'EMAIL_PORT': str(cleaned['email_port']),
                'EMAIL_HOST_USER': cleaned['email_host_user'].strip(),
                'EMAIL_USE_TLS': 'True' if cleaned['email_use_tls'] else 'False',
                'EMAIL_USE_SSL': 'True' if cleaned['email_use_ssl'] else 'False',
                'WHATSAPP_PHONE': cleaned['whatsapp_phone'].strip(),
                'WHATSAPP_DISPLAY_PHONE': cleaned['whatsapp_display_phone'].strip(),
            }
            new_password = cleaned.get('email_host_password')
            if new_password:
                updates['EMAIL_HOST_PASSWORD'] = new_password.strip()

            update_env_file(updates)
            messages.success(request, 'System settings and .env configuration updated successfully!')
            return redirect('accounts:system_settings')
    else:
        form = AdminSystemSettingsForm(initial=initial_data)

    has_configured_password = bool(env_data.get('EMAIL_HOST_PASSWORD'))

    return render(request, 'accounts/admin_system_settings.html', {
        'form': form,
        'cfg': initial_data,
        'has_configured_password': has_configured_password,
        'smtp_is_active': smtp_is_active,
        'active_email_backend': getattr(django_settings, 'EMAIL_BACKEND', ''),
        'current_system_email': env_data.get('SYSTEM_EMAIL', 'info@rodztutoring.co.za'),
        'current_whatsapp': env_data.get('WHATSAPP_DISPLAY_PHONE', '+27 74 568 5212'),
    })


from django.db.models import Q
from .forms import (
    AdminUserEditForm,
    AdminUserCreateForm,
    AdminDirectPasswordResetForm,
    AdminWalletAdjustForm,
    AdminGrantUnlockForm
)
from wallet.models import calculate_academic_year_expiry


@user_passes_test(is_admin_or_staff)
def admin_user_list_view(request):
    search_q = request.GET.get('q', '').strip()
    role_filter = request.GET.get('role', 'ALL')
    grade_filter = request.GET.get('grade', 'ALL')
    status_filter = request.GET.get('status', 'ALL')

    users_qs = CustomUser.objects.all().order_by('-date_joined')

    if search_q:
        users_qs = users_qs.filter(
            Q(email__icontains=search_q) |
            Q(full_name__icontains=search_q) |
            Q(phone_number__icontains=search_q)
        )

    if role_filter == 'STUDENT':
        users_qs = users_qs.filter(is_student=True)
    elif role_filter == 'TUTOR':
        users_qs = users_qs.filter(is_tutor=True)
    elif role_filter == 'ADMIN':
        users_qs = users_qs.filter(Q(is_admin_role=True) | Q(is_staff=True) | Q(is_superuser=True))

    if grade_filter != 'ALL':
        users_qs = users_qs.filter(grade=grade_filter)

    if status_filter == 'ACTIVE':
        users_qs = users_qs.filter(is_active=True)
    elif status_filter == 'SUSPENDED':
        users_qs = users_qs.filter(is_active=False)

    total_count = CustomUser.objects.count()
    student_count = CustomUser.objects.filter(is_student=True).count()
    tutor_count = CustomUser.objects.filter(is_tutor=True).count()
    admin_count = CustomUser.objects.filter(Q(is_admin_role=True) | Q(is_staff=True)).count()

    return render(request, 'accounts/admin_user_list.html', {
        'users': users_qs,
        'search_q': search_q,
        'role_filter': role_filter,
        'grade_filter': grade_filter,
        'status_filter': status_filter,
        'total_count': total_count,
        'student_count': student_count,
        'tutor_count': tutor_count,
        'admin_count': admin_count,
        'grade_choices': CustomUser.GRADE_CHOICES,
    })


@user_passes_test(is_admin_or_staff)
def admin_user_detail_view(request, user_id):
    from django.shortcuts import get_object_or_404
    target_user = get_object_or_404(CustomUser, id=user_id)
    target_wallet, _ = StudentWallet.objects.get_or_create(user=target_user)

    profile_form = AdminUserEditForm(instance=target_user)
    password_form = AdminDirectPasswordResetForm()
    wallet_form = AdminWalletAdjustForm()
    grant_unlock_form = AdminGrantUnlockForm()

    if request.method == 'POST':
        action = request.POST.get('action')
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'

        if action == 'edit_profile':
            profile_form = AdminUserEditForm(request.POST, request.FILES, instance=target_user)
            if profile_form.is_valid():
                profile_form.save()
                msg = f"Profile and roles for {target_user.email} updated successfully!"
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': msg})
                messages.success(request, f"✓ {msg}")
                return redirect('accounts:admin_user_detail', user_id=target_user.id)
            else:
                if is_ajax:
                    err_text = "; ".join([f"{k}: {', '.join(v)}" for k, v in profile_form.errors.items()])
                    return JsonResponse({'status': 'error', 'message': err_text or "Please check the form fields."}, status=400)
                messages.error(request, "Please correct the errors in the profile form.")

        elif action == 'direct_password':
            password_form = AdminDirectPasswordResetForm(request.POST)
            if password_form.is_valid():
                new_pw = password_form.cleaned_data['new_password']
                target_user.set_password(new_pw)
                target_user.save()
                send_admin_password_reset_email(target_user, request=request)
                msg = f"Password for {target_user.email} updated successfully!"
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': msg})
                messages.success(request, f"✓ {msg}")
                return redirect('accounts:admin_user_detail', user_id=target_user.id)
            else:
                if is_ajax:
                    err_text = "; ".join([f"{', '.join(v)}" for v in password_form.errors.values()])
                    return JsonResponse({'status': 'error', 'message': err_text or "Failed to update password."}, status=400)
                messages.error(request, "Failed to update password. Please check the requirements.")

        elif action == 'adjust_wallet':
            wallet_form = AdminWalletAdjustForm(request.POST)
            if wallet_form.is_valid():
                act = wallet_form.cleaned_data['action_type']
                amt = wallet_form.cleaned_data['coins']
                desc = wallet_form.cleaned_data['description']
                if act == 'CREDIT':
                    target_wallet.credit_coins(amt, description=desc or "Admin Manual Credit", admin_user=request.user, transaction_type='ADMIN_CREDIT')
                    send_manual_coin_credit_email(target_user, amt, target_wallet.coins, note=desc or "Admin Manual Credit", request=request)
                    msg = f"Credited {amt} coins to {target_user.email}. New balance: {target_wallet.coins} coins."
                    if is_ajax:
                        return JsonResponse({'status': 'success', 'message': msg, 'new_balance': target_wallet.coins})
                    messages.success(request, f"✓ {msg}")
                elif act == 'DEBIT':
                    target_wallet.debit_coins(amt, description=desc or "Admin Manual Deduction", admin_user=request.user, transaction_type='ADMIN_CREDIT')
                    send_manual_coin_credit_email(target_user, -amt, target_wallet.coins, note=desc or "Admin Manual Deduction", request=request)
                    msg = f"Deducted {amt} coins from {target_user.email}. New balance: {target_wallet.coins} coins."
                    if is_ajax:
                        return JsonResponse({'status': 'success', 'message': msg, 'new_balance': target_wallet.coins})
                    messages.success(request, f"✓ {msg}")
                return redirect('accounts:admin_user_detail', user_id=target_user.id)
            elif is_ajax:
                err_text = "; ".join([f"{', '.join(v)}" for v in wallet_form.errors.values()])
                return JsonResponse({'status': 'error', 'message': err_text or "Invalid wallet adjustment."}, status=400)

        elif action == 'grant_unlock':
            grant_unlock_form = AdminGrantUnlockForm(request.POST)
            if grant_unlock_form.is_valid():
                item = grant_unlock_form.cleaned_data['content_item']
                unlock, created = ContentUnlock.objects.get_or_create(
                    user=target_user,
                    content_item=item,
                    defaults={'coins_spent': 0, 'expires_at': calculate_academic_year_expiry()}
                )
                if not created:
                    unlock.expires_at = calculate_academic_year_expiry()
                    unlock.save()
                    messages.info(request, f"Renewed active academic access for '{item.title}'.")
                else:
                    messages.success(request, f"✓ Granted access to '{item.title}' for {target_user.email}!")
                return redirect('accounts:admin_user_detail', user_id=target_user.id)

        elif action == 'revoke_unlock':
            unlock_id = request.POST.get('unlock_id')
            unlock = get_object_or_404(ContentUnlock, id=unlock_id, user=target_user)
            item_title = unlock.content_item.title
            unlock.delete()
            messages.success(request, f"✓ Access to '{item_title}' revoked for {target_user.email}.")
            return redirect('accounts:admin_user_detail', user_id=target_user.id)

        elif action == 'toggle_status':
            if target_user == request.user:
                msg = "Safety alert: You cannot suspend your own account."
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': msg}, status=400)
                messages.error(request, msg)
            else:
                target_user.is_active = not target_user.is_active
                target_user.save()
                status_str = "activated" if target_user.is_active else "suspended"
                msg = f"Account for {target_user.email} has been {status_str}."
                if is_ajax:
                    return JsonResponse({'status': 'success', 'message': msg, 'is_active': target_user.is_active})
                messages.success(request, msg)
            return redirect('accounts:admin_user_detail', user_id=target_user.id)

        elif action == 'approve_tutor':
            target_user.is_tutor = True
            target_user.tutor_status = 'APPROVED'
            target_user.tutor_approved_at = timezone.now()
            target_user.tutor_reviewed_by = request.user
            target_user.save()
            send_tutor_application_decision_email(target_user, approved=True, request=request)
            messages.success(request, f"✓ Tutor status for {target_user.email} has been APPROVED.")
            return redirect('accounts:admin_user_detail', user_id=target_user.id)

        elif action == 'reject_tutor':
            reason = request.POST.get('rejection_reason', '').strip()
            target_user.is_tutor = False
            target_user.tutor_status = 'REJECTED'
            target_user.tutor_rejection_reason = reason or "Declined after administrator review."
            target_user.tutor_reviewed_by = request.user
            target_user.save()
            send_tutor_application_decision_email(target_user, approved=False, reason=target_user.tutor_rejection_reason, request=request)
            messages.warning(request, f"Tutor application for {target_user.email} has been REJECTED.")
            return redirect('accounts:admin_user_detail', user_id=target_user.id)

    user_unlocks = ContentUnlock.objects.filter(user=target_user).select_related('content_item', 'content_item__subject')
    user_transactions = CoinTransaction.objects.filter(wallet=target_wallet).order_by('-created_at')[:20]
    user_quizzes = QuizAttempt.objects.filter(student=target_user).select_related('quiz')[:10]

    return render(request, 'accounts/admin_user_detail.html', {
        'target_user': target_user,
        'target_wallet': target_wallet,
        'profile_form': profile_form,
        'password_form': password_form,
        'wallet_form': wallet_form,
        'grant_unlock_form': grant_unlock_form,
        'user_unlocks': user_unlocks,
        'user_transactions': user_transactions,
        'user_quizzes': user_quizzes,
    })


@user_passes_test(is_admin_or_staff)
def admin_user_create_view(request):
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'
    if request.method == 'POST':
        form = AdminUserCreateForm(request.POST)
        if form.is_valid():
            new_user = form.save()
            initial_coins = form.cleaned_data.get('initial_coins') or 0
            if initial_coins > 0:
                wallet, _ = StudentWallet.objects.get_or_create(user=new_user)
                wallet.credit_coins(initial_coins, description="Initial welcome allocation", admin_user=request.user, transaction_type='BONUS')
            msg = f"Account for {new_user.email} successfully created!"
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg, 'user_id': new_user.id})
            messages.success(request, f"✓ {msg}")
            return redirect('accounts:admin_user_detail', user_id=new_user.id)
        elif is_ajax:
            err_text = "; ".join([f"{k}: {', '.join(v)}" for k, v in form.errors.items()])
            return JsonResponse({'status': 'error', 'message': err_text or "Please check all required fields."}, status=400)
        messages.error(request, "Please check all required fields.")
        return redirect('accounts:admin_user_list')

    from django.urls import reverse
    return redirect(f"{reverse('accounts:admin_user_list')}?create=1")


@user_passes_test(is_admin_or_staff)
def admin_user_delete_view(request, user_id):
    from django.shortcuts import get_object_or_404
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'
    target_user = get_object_or_404(CustomUser, id=user_id)
    if target_user == request.user:
        msg = "Safety alert: You cannot delete your own account."
        if is_ajax:
            return JsonResponse({'status': 'error', 'message': msg}, status=400)
        messages.error(request, msg)
        return redirect('accounts:admin_user_detail', user_id=user_id)

    if request.method == 'POST':
        email = target_user.email
        target_user.delete()
        msg = f"Account {email} has been permanently deleted."
        if is_ajax:
            return JsonResponse({'status': 'success', 'message': msg})
        messages.success(request, msg)
        return redirect('accounts:admin_user_list')

    return redirect('accounts:admin_user_detail', user_id=user_id)


@login_required
def tutor_apply_view(request):
    """
    Allows registered learners to apply to become a verified Tutor by uploading a photo,
    providing phone number and qualifications.
    """
    user = request.user
    if user.is_tutor:
        messages.info(request, "You are already an approved Tutor!")
        return redirect('accounts:dashboard')

    if request.method == 'POST':
        form = TutorApplicationForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            app_user = form.save(commit=False)
            app_user.tutor_status = 'PENDING'
            app_user.tutor_applied_at = timezone.now()
            app_user.is_tutor = False
            app_user.save()
            send_tutor_application_submitted_emails(app_user, request=request)
            messages.success(
                request,
                "✓ Your tutor application has been submitted for manual admin review! "
                "Our administration team will review your photo, credentials, and contact details."
            )
            return redirect('accounts:dashboard')
        else:
            messages.error(request, "Please correct the errors in the tutor application form below.")
    else:
        form = TutorApplicationForm(instance=user)

    return render(request, 'accounts/tutor_apply.html', {'form': form, 'user_obj': user})


@user_passes_test(is_admin_or_staff)
def admin_tutor_approvals_view(request):
    """
    Admin dashboard to review, approve, or reject tutor applications with photos,
    email, phone number, and manual notes.
    """
    from django.shortcuts import get_object_or_404

    if request.method == 'POST':
        action = request.POST.get('action')
        user_id = request.POST.get('user_id')
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.POST.get('is_ajax') == '1'
        applicant = get_object_or_404(CustomUser, id=user_id)

        if action == 'approve':
            applicant.is_tutor = True
            applicant.tutor_status = 'APPROVED'
            applicant.tutor_approved_at = timezone.now()
            applicant.tutor_reviewed_by = request.user
            applicant.save()
            send_tutor_application_decision_email(applicant, approved=True, request=request)
            msg = f"Tutor application for {applicant.full_name or applicant.email} has been APPROVED."
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.success(request, f"✓ {msg}")
            return redirect('accounts:admin_tutor_approvals')

        elif action == 'reject':
            reason = request.POST.get('rejection_reason', '').strip()
            applicant.is_tutor = False
            applicant.tutor_status = 'REJECTED'
            applicant.tutor_rejection_reason = reason or "Declined after manual review."
            applicant.tutor_reviewed_by = request.user
            applicant.save()
            send_tutor_application_decision_email(applicant, approved=False, reason=applicant.tutor_rejection_reason, request=request)
            msg = f"Tutor application for {applicant.full_name or applicant.email} has been REJECTED."
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.warning(request, msg)
            return redirect('accounts:admin_tutor_approvals')

    pending_applicants = CustomUser.objects.filter(tutor_status='PENDING').order_by('-tutor_applied_at')
    approved_tutors = CustomUser.objects.filter(tutor_status='APPROVED').order_by('-tutor_approved_at')[:30]
    rejected_applicants = CustomUser.objects.filter(tutor_status='REJECTED').order_by('-tutor_applied_at')[:30]

    return render(request, 'accounts/admin_tutor_approvals.html', {
        'pending_applicants': pending_applicants,
        'approved_tutors': approved_tutors,
        'rejected_applicants': rejected_applicants,
    })

