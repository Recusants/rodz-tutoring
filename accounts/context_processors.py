from django.conf import settings
from wallet.models import ContentUnlock


def brand_context(request):
    from content_hub.models import ContactInfo, AboutContent
    from wallet.models import SystemWallet
    contact_info = ContactInfo.get_solo()
    about_content = AboutContent.get_solo()
    system_wallet = SystemWallet.get_instance()

    ctx = {
        'BRAND_NAME': 'Rodz Tutoring',
        'WHATSAPP_PHONE': contact_info.whatsapp_number,
        'WHATSAPP_DISPLAY_PHONE': contact_info.phone_number,
        'INFO_EMAIL': contact_info.email_address,
        'site_contact': contact_info,
        'site_about': about_content,
        'system_wallet': system_wallet,
        'currency_code': system_wallet.currency_code,
        'currency_symbol': system_wallet.currency_symbol,
        'transfer_fee_coins': system_wallet.transfer_fee_coins,
        'cashout_rate_per_coin': system_wallet.cashout_rate_per_coin,
        'SENTRY_BROWSER_DSN': '' if settings.DEBUG else getattr(settings, 'SENTRY_BROWSER_DSN', ''),
        'SENTRY_ENVIRONMENT': getattr(settings, 'SENTRY_ENVIRONMENT', 'production'),
        'SENTRY_RELEASE': getattr(settings, 'SENTRY_RELEASE', ''),
        'SENTRY_TRACES_SAMPLE_RATE': getattr(settings, 'SENTRY_TRACES_SAMPLE_RATE', 0.1),
        'SENTRY_REPLAYS_SESSION_SAMPLE_RATE': getattr(settings, 'SENTRY_REPLAYS_SESSION_SAMPLE_RATE', 0.1),
        'SENTRY_REPLAYS_ON_ERROR_SAMPLE_RATE': getattr(settings, 'SENTRY_REPLAYS_ON_ERROR_SAMPLE_RATE', 1.0),
        'SENTRY_TRACE_META': '',
        'SENTRY_BAGGAGE_META': '',
    }

    if not settings.DEBUG and ctx['SENTRY_BROWSER_DSN']:
        try:
            import sentry_sdk
            ctx['SENTRY_TRACE_META'] = sentry_sdk.get_traceparent() or ''
            ctx['SENTRY_BAGGAGE_META'] = sentry_sdk.get_baggage() or ''
        except Exception:
            pass

    user = getattr(request, 'user', None)
    if user and user.is_authenticated:
        # Get user's wallet
        wallet = getattr(user, 'wallet', None)
        ctx['user_coins'] = wallet.coins if wallet else 0
        
        # Fast set of unlocked item IDs for template badges
        unlocked_ids = set(ContentUnlock.objects.filter(user=user).values_list('content_item_id', flat=True))
        ctx['user_unlocked_ids'] = unlocked_ids

        # Active role mode for multi-role users (Student, Tutor, Admin)
        active_mode = user.get_active_mode(request)
        ctx['active_mode'] = active_mode
        ctx['has_multiple_roles'] = user.has_multiple_roles
        ctx['available_roles'] = user.available_roles
    else:
        ctx['user_coins'] = 0
        ctx['user_unlocked_ids'] = set()
        ctx['active_mode'] = 'student'
        ctx['has_multiple_roles'] = False
        ctx['available_roles'] = []

    return ctx
