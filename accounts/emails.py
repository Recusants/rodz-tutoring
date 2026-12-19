import logging
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse

logger = logging.getLogger(__name__)


def _build_url(path_name, request=None, kwargs=None):
    """Build an absolute URL for email CTA buttons when possible."""
    try:
        path = reverse(path_name, kwargs=kwargs or {})
    except Exception:
        return None
    if request is not None:
        try:
            return request.build_absolute_uri(path)
        except Exception:
            pass
    return f"https://rodztutoring.co.za{path}"


def _admin_notification_email():
    return getattr(settings, 'NOTIFICATION_EMAIL', '') or getattr(settings, 'INFO_EMAIL', '')


def send_branded_email(
    subject,
    recipient_list,
    heading,
    body_lines,
    subtitle=None,
    details=None,
    cta_label=None,
    cta_url=None,
    footer_note=None,
    reply_to=None,
    fail_silently=True,
):
    """
    Send a branded multipart (plain-text + HTML) email using the active Django EMAIL_BACKEND.
    By default fails silently (logging the error) so transactional actions never crash if SMTP has an outage.
    """
    recipients = [addr.strip() for addr in (recipient_list or []) if addr and addr.strip()]
    if not recipients:
        return False

    full_subject = subject if subject.startswith('[Rodz Tutoring]') else f"[Rodz Tutoring] {subject}"
    context = {
        'subject': full_subject,
        'subtitle': subtitle or 'Empower Your Future • Platform Notification',
        'heading': heading,
        'body_lines': body_lines,
        'details': details or [],
        'cta_label': cta_label,
        'cta_url': cta_url,
        'footer_note': footer_note,
    }

    text_body = render_to_string('accounts/emails/notification.txt', context)
    html_body = render_to_string('accounts/emails/notification.html', context)
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', None) or getattr(settings, 'SYSTEM_EMAIL', None)

    try:
        msg = EmailMultiAlternatives(
            subject=full_subject,
            body=text_body,
            from_email=from_email,
            to=recipients,
            reply_to=reply_to,
        )
        msg.attach_alternative(html_body, 'text/html')
        msg.send(fail_silently=False)
        return True
    except Exception:
        logger.exception("Failed to send email '%s' to %s", full_subject, recipients)
        if not fail_silently:
            raise
        return False


# ---------------------------------------------------------------------------
# Account & Tutor Notifications
# ---------------------------------------------------------------------------

def send_welcome_email(user, request=None):
    name = user.full_name or user.email
    body_lines = [
        f"Hello {name},",
        "Welcome to Rodz Tutoring! Your account has been created and you now have access to our CAPS & IEB study vault, interactive quizzes, and coin wallet.",
    ]
    if user.tutor_status == 'PENDING':
        body_lines.append(
            "We have also received your tutor application. Our admin team will review your profile details and notify you by email once a decision is made."
        )

    send_branded_email(
        subject="Welcome to Rodz Tutoring!",
        recipient_list=[user.email],
        heading="Welcome to Rodz Tutoring",
        subtitle="Account Created",
        body_lines=body_lines,
        details=[
            ("Account Email", user.email),
            ("Grade", user.grade or "Not set"),
            ("Curriculum", user.curriculum or "CAPS"),
        ],
        cta_label="GO TO MY DASHBOARD",
        cta_url=_build_url('accounts:dashboard', request=request),
    )

    if user.tutor_status == 'PENDING':
        send_tutor_application_admin_alert(user, request=request)


def send_tutor_application_admin_alert(user, request=None):
    admin_email = _admin_notification_email()
    if not admin_email:
        return
    send_branded_email(
        subject=f"New Tutor Application: {user.full_name or user.email}",
        recipient_list=[admin_email],
        heading="New Tutor Application Pending Review",
        subtitle="Admin Action Required",
        body_lines=[
            "A user has submitted a tutor application and is awaiting manual review.",
        ],
        details=[
            ("Applicant", user.full_name or "Not provided"),
            ("Email", user.email),
            ("Phone", user.phone_number or "Not provided"),
            ("Qualifications / Bio", (user.bio or "Not provided")[:200]),
        ],
        cta_label="REVIEW TUTOR APPLICATIONS",
        cta_url=_build_url('accounts:admin_tutor_approvals', request=request),
    )


def send_tutor_application_submitted_emails(user, request=None):
    name = user.full_name or user.email
    send_branded_email(
        subject="Tutor Application Received",
        recipient_list=[user.email],
        heading="We Received Your Tutor Application",
        subtitle="Tutor Onboarding",
        body_lines=[
            f"Hello {name},",
            "Thank you for applying to become a verified tutor on Rodz Tutoring. Our administration team will review your profile, photo, and credentials shortly.",
            "You will receive another email as soon as your application has been reviewed.",
        ],
        cta_label="VIEW YOUR DASHBOARD",
        cta_url=_build_url('accounts:dashboard', request=request),
    )
    send_tutor_application_admin_alert(user, request=request)


def send_tutor_application_decision_email(user, approved, reason='', request=None):
    name = user.full_name or user.email
    if approved:
        send_branded_email(
            subject="Your Tutor Application Has Been Approved!",
            recipient_list=[user.email],
            heading="Congratulations — You're Now a Verified Tutor!",
            subtitle="Tutor Application Approved",
            body_lines=[
                f"Hello {name},",
                "Great news! Your application to become a tutor on Rodz Tutoring has been approved.",
                "You can now switch to Tutor Mode from your dashboard, upload study resources, and publish course bundles.",
            ],
            cta_label="OPEN TUTOR DASHBOARD",
            cta_url=_build_url('accounts:dashboard', request=request),
        )
    else:
        body_lines = [
            f"Hello {name},",
            "Thank you for applying to become a tutor on Rodz Tutoring. After reviewing your application, we are unable to approve it at this time.",
        ]
        details = [("Review Note", reason)] if reason else []
        send_branded_email(
            subject="Update on Your Tutor Application",
            recipient_list=[user.email],
            heading="Tutor Application Not Approved",
            subtitle="Tutor Application Update",
            body_lines=body_lines,
            details=details,
            cta_label="UPDATE & REAPPLY",
            cta_url=_build_url('accounts:tutor_apply', request=request),
        )


def send_admin_password_reset_email(user, request=None):
    name = user.full_name or user.email
    send_branded_email(
        subject="Your Account Password Was Updated",
        recipient_list=[user.email],
        heading="Password Updated by Administrator",
        subtitle="Security Notice",
        body_lines=[
            f"Hello {name},",
            "An administrator has updated the password for your Rodz Tutoring account.",
            "If you requested this change, you can sign in with your new credentials and update your password anytime from your profile page. If you did not expect this change, please reset your password immediately or contact support.",
        ],
        cta_label="SIGN IN TO YOUR ACCOUNT",
        cta_url=_build_url('accounts:login', request=request),
    )


# ---------------------------------------------------------------------------
# Course Submission & Approval Notifications
# ---------------------------------------------------------------------------

def send_course_submitted_emails(course, request=None):
    creator = course.creator
    if creator and creator.email:
        send_branded_email(
            subject=f"Course Submitted for Review: {course.title}",
            recipient_list=[creator.email],
            heading="Course Bundle Submitted",
            subtitle="Course Review Queue",
            body_lines=[
                f"Hello {creator.full_name or creator.email},",
                f"Your course bundle '{course.title}' has been submitted for admin review.",
                "We will notify you by email as soon as it is approved and published live.",
            ],
            details=[
                ("Course Title", course.title),
                ("Publishing Deposit", f"{course.creation_fee_coins} coins"),
                ("Status", "Pending Admin Review"),
            ],
            cta_label="GO TO DASHBOARD",
            cta_url=_build_url('accounts:dashboard', request=request),
        )

    admin_email = _admin_notification_email()
    if admin_email:
        send_branded_email(
            subject=f"New Course Pending Approval: {course.title}",
            recipient_list=[admin_email],
            heading="New Course Bundle Pending Approval",
            subtitle="Admin Action Required",
            body_lines=[
                "A tutor has submitted a new course bundle for review.",
            ],
            details=[
                ("Course Title", course.title),
                ("Tutor", f"{creator.full_name or creator.email} ({creator.email})" if creator else "Unknown"),
                ("Deposit Paid", f"{course.creation_fee_coins} coins"),
            ],
            cta_label="REVIEW PENDING COURSES",
            cta_url=_build_url('content_hub:admin_course_approvals', request=request),
        )


def send_course_decision_email(course, approved, notes='', refunded_coins=0, request=None):
    creator = course.creator
    if not creator or not creator.email:
        return
    name = creator.full_name or creator.email
    if approved:
        details = [("Course Title", course.title), ("Status", "Approved & Live")]
        if notes:
            details.append(("Admin Notes", notes))
        send_branded_email(
            subject=f"Course Approved & Live: {course.title}",
            recipient_list=[creator.email],
            heading="Your Course Bundle Is Now Live!",
            subtitle="Course Approved",
            body_lines=[
                f"Hello {name},",
                f"Congratulations! Your course bundle '{course.title}' has been approved and is now live in the Resource Hub.",
            ],
            details=details,
            cta_label="VIEW YOUR COURSE",
            cta_url=_build_url('content_hub:course_detail', request=request, kwargs={'slug': course.slug}),
        )
    else:
        details = [
            ("Course Title", course.title),
            ("Status", "Declined"),
            ("Refunded Deposit", f"{refunded_coins} coins"),
        ]
        if notes:
            details.append(("Admin Notes", notes))
        send_branded_email(
            subject=f"Course Submission Update: {course.title}",
            recipient_list=[creator.email],
            heading="Course Bundle Not Approved",
            subtitle="Course Review Update",
            body_lines=[
                f"Hello {name},",
                f"Your course bundle '{course.title}' was not approved during review. Your publishing deposit of {refunded_coins} coins has been refunded to your wallet.",
            ],
            details=details,
            cta_label="GO TO DASHBOARD",
            cta_url=_build_url('accounts:dashboard', request=request),
        )


# ---------------------------------------------------------------------------
# Wallet, Coin Payment, Transfer, Cash-out & Course Sale Notifications
# ---------------------------------------------------------------------------

def send_payment_request_submitted_emails(coin_req, request=None):
    student = coin_req.student
    if student and student.email:
        send_branded_email(
            subject="Coin Payment Request Received",
            recipient_list=[student.email],
            heading="Payment Activation Request Received",
            subtitle="Wallet Top-Up",
            body_lines=[
                f"Hello {student.full_name or student.email},",
                "We have received your Proof of Payment and coin activation request. Our team will verify your payment and credit your wallet shortly.",
            ],
            details=[
                ("Request ID", f"#{coin_req.id}"),
                ("Bundle", coin_req.bundle_name_snapshot or (coin_req.bundle.name if coin_req.bundle else "Coin Pack")),
                ("Coins Requested", f"{coin_req.coins_to_credit} coins"),
                ("Amount Paid", f"R{coin_req.amount_paid}"),
                ("Reference", coin_req.reference_number or "N/A"),
            ],
            cta_label="VIEW WALLET & REQUESTS",
            cta_url=_build_url('wallet:buy_coins', request=request),
        )

    admin_email = _admin_notification_email()
    if admin_email:
        send_branded_email(
            subject=f"New Coin Payment Request #{coin_req.id} ({coin_req.coins_to_credit} coins)",
            recipient_list=[admin_email],
            heading="New Coin Payment Awaiting Verification",
            subtitle="Admin Action Required",
            body_lines=[
                "A learner has uploaded Proof of Payment for a coin bundle and is awaiting approval.",
            ],
            details=[
                ("Request ID", f"#{coin_req.id}"),
                ("Student", f"{student.full_name or student.email} ({student.email})"),
                ("Coins", f"{coin_req.coins_to_credit} coins"),
                ("Amount", f"R{coin_req.amount_paid}"),
                ("Reference", coin_req.reference_number or "N/A"),
            ],
            cta_label="REVIEW PAYMENT REQUESTS",
            cta_url=_build_url('wallet:admin_payment_requests', request=request),
        )


def send_payment_request_decision_email(coin_req, approved, new_balance=None, request=None):
    student = coin_req.student
    if not student or not student.email:
        return
    name = student.full_name or student.email
    if approved:
        details = [
            ("Request ID", f"#{coin_req.id}"),
            ("Coins Credited", f"+{coin_req.coins_to_credit} coins"),
            ("Reference", coin_req.reference_number or "N/A"),
        ]
        if new_balance is not None:
            details.append(("New Wallet Balance", f"{new_balance} coins"))
        if coin_req.admin_notes:
            details.append(("Admin Note", coin_req.admin_notes))
        send_branded_email(
            subject=f"Payment Approved: {coin_req.coins_to_credit} Coins Credited!",
            recipient_list=[student.email],
            heading="Your Coins Have Been Credited!",
            subtitle="Payment Approved",
            body_lines=[
                f"Hello {name},",
                f"Your payment request #{coin_req.id} has been verified and {coin_req.coins_to_credit} coins have been added to your wallet.",
            ],
            details=details,
            cta_label="EXPLORE RESOURCE HUB",
            cta_url=_build_url('content_hub:catalog', request=request),
        )
    else:
        details = [
            ("Request ID", f"#{coin_req.id}"),
            ("Coins Requested", f"{coin_req.coins_to_credit} coins"),
            ("Reason", coin_req.admin_notes or "Proof of payment could not be verified."),
        ]
        send_branded_email(
            subject=f"Update on Coin Payment Request #{coin_req.id}",
            recipient_list=[student.email],
            heading="Payment Request Could Not Be Verified",
            subtitle="Payment Declined",
            body_lines=[
                f"Hello {name},",
                f"Unfortunately, your coin payment request #{coin_req.id} was declined. Please check the note below and resubmit with a clear Proof of Payment or contact us on WhatsApp.",
            ],
            details=details,
            cta_label="VIEW WALLET",
            cta_url=_build_url('wallet:buy_coins', request=request),
        )


def send_manual_coin_credit_email(user, amount, new_balance, note='', request=None):
    if not user or not user.email:
        return
    name = user.full_name or user.email
    is_credit = amount >= 0
    verb = "credited to" if is_credit else "adjusted on"
    sign = f"+{amount}" if is_credit else f"{amount}"
    send_branded_email(
        subject=f"Wallet Update: {sign} Coins",
        recipient_list=[user.email],
        heading="Your Coin Wallet Was Updated",
        subtitle="Wallet Notification",
        body_lines=[
            f"Hello {name},",
            f"{abs(amount)} coins have been {verb} your Rodz Tutoring wallet by an administrator.",
        ],
        details=[
            ("Adjustment", f"{sign} coins"),
            ("New Balance", f"{new_balance} coins"),
            ("Note", note or "Admin wallet adjustment"),
        ],
        cta_label="VIEW COIN HISTORY",
        cta_url=_build_url('wallet:coin_history', request=request),
    )


def send_coin_transfer_emails(sender, recipient, amount, fee, sender_balance, recipient_balance, note='', request=None):
    if sender and sender.email:
        details = [
            ("Recipient", f"{recipient.full_name or recipient.email} ({recipient.email})"),
            ("Amount Sent", f"{amount} coins"),
            ("Platform Fee", f"{fee} coins"),
            ("Remaining Balance", f"{sender_balance} coins"),
        ]
        if note:
            details.append(("Note", note))
        send_branded_email(
            subject=f"Coin Transfer Sent: {amount} Coins",
            recipient_list=[sender.email],
            heading="Coin Transfer Completed",
            subtitle="Transfer Receipt",
            body_lines=[
                f"Hello {sender.full_name or sender.email},",
                f"You successfully transferred {amount} coins to {recipient.full_name or recipient.email}.",
            ],
            details=details,
            cta_label="VIEW COIN HISTORY",
            cta_url=_build_url('wallet:coin_history', request=request),
        )

    if recipient and recipient.email:
        details = [
            ("From", f"{sender.full_name or sender.email} ({sender.email})"),
            ("Amount Received", f"+{amount} coins"),
            ("New Balance", f"{recipient_balance} coins"),
        ]
        if note:
            details.append(("Note", note))
        send_branded_email(
            subject=f"You Received {amount} Coins!",
            recipient_list=[recipient.email],
            heading="You Received Coins!",
            subtitle="Incoming Coin Transfer",
            body_lines=[
                f"Hello {recipient.full_name or recipient.email},",
                f"{sender.full_name or sender.email} just sent you {amount} coins on Rodz Tutoring.",
            ],
            details=details,
            cta_label="VIEW COIN HISTORY",
            cta_url=_build_url('wallet:coin_history', request=request),
        )


def send_coin_cashout_emails(user, coins_sold, payout_amount, currency_symbol, bank_name, account_holder, request=None):
    if user and user.email:
        send_branded_email(
            subject=f"Coin Cash-Out Queued: {currency_symbol}{payout_amount}",
            recipient_list=[user.email],
            heading="Cash-Out Request Received",
            subtitle="Payout Queued",
            body_lines=[
                f"Hello {user.full_name or user.email},",
                f"Your cash-out of {coins_sold} coins for {currency_symbol}{payout_amount} has been queued for payout to your bank account.",
            ],
            details=[
                ("Coins Sold", f"{coins_sold} coins"),
                ("Payout Amount", f"{currency_symbol}{payout_amount}"),
                ("Bank", bank_name or "Provided on form"),
                ("Account Holder", account_holder or user.full_name or user.email),
            ],
            cta_label="VIEW COIN HISTORY",
            cta_url=_build_url('wallet:coin_history', request=request),
        )

    admin_email = _admin_notification_email()
    if admin_email:
        send_branded_email(
            subject=f"New Coin Cash-Out Request: {currency_symbol}{payout_amount}",
            recipient_list=[admin_email],
            heading="User Coin Cash-Out Queued",
            subtitle="Admin Payout Notice",
            body_lines=[
                "A user has sold coins back to the treasury and queued a bank payout.",
            ],
            details=[
                ("User", f"{user.full_name or user.email} ({user.email})"),
                ("Coins Sold", f"{coins_sold} coins"),
                ("Payout Amount", f"{currency_symbol}{payout_amount}"),
                ("Bank", bank_name or "Not specified"),
                ("Account Holder", account_holder or "Not specified"),
            ],
            cta_label="OPEN ADMIN PANEL",
            cta_url=_build_url('wallet:admin_coin_pricing', request=request),
        )


def send_course_unlocked_emails(student, course, coins_spent, request=None):
    if student and student.email:
        send_branded_email(
            subject=f"Course Unlocked: {course.title}",
            recipient_list=[student.email],
            heading="Course Bundle Unlocked!",
            subtitle="Purchase Confirmation",
            body_lines=[
                f"Hello {student.full_name or student.email},",
                f"You now have full access to all materials in '{course.title}'.",
            ],
            details=[
                ("Course", course.title),
                ("Coins Spent", f"{coins_spent} coins"),
            ],
            cta_label="OPEN COURSE",
            cta_url=_build_url('content_hub:course_detail', request=request, kwargs={'slug': course.slug}),
        )

    creator = course.creator
    if coins_spent > 0 and creator and creator != student and creator.email:
        send_branded_email(
            subject=f"Course Sale Earning: +{coins_spent} Coins!",
            recipient_list=[creator.email],
            heading="You Earned Coins from a Course Sale!",
            subtitle="Tutor Earnings",
            body_lines=[
                f"Hello {creator.full_name or creator.email},",
                f"A learner just unlocked your course bundle '{course.title}'. {coins_spent} coins have been credited to your wallet!",
            ],
            details=[
                ("Course", course.title),
                ("Coins Earned", f"+{coins_spent} coins"),
            ],
            cta_label="VIEW COIN HISTORY",
            cta_url=_build_url('wallet:coin_history', request=request),
        )
