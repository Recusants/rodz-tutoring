from django.conf import settings
from django.core.cache import cache
from django.utils.functional import SimpleLazyObject
from wallet.models import ContentUnlock

BRAND_CACHE_KEYS = {
    'contact': 'rodz:site_contact',
    'about': 'rodz:site_about',
    'system_wallet': 'rodz:system_wallet',
}


def invalidate_brand_cache(**kwargs):
    cache.delete_many(list(BRAND_CACHE_KEYS.values()))


def _get_cached_singletons():
    from content_hub.models import ContactInfo, AboutContent
    from wallet.models import SystemWallet

    contact_info = cache.get(BRAND_CACHE_KEYS['contact'])
    if contact_info is None:
        contact_info = ContactInfo.get_solo()
        cache.set(BRAND_CACHE_KEYS['contact'], contact_info, 120)

    about_content = cache.get(BRAND_CACHE_KEYS['about'])
    if about_content is None:
        about_content = AboutContent.get_solo()
        cache.set(BRAND_CACHE_KEYS['about'], about_content, 120)

    system_wallet = cache.get(BRAND_CACHE_KEYS['system_wallet'])
    if system_wallet is None:
        system_wallet = SystemWallet.get_instance()
        cache.set(BRAND_CACHE_KEYS['system_wallet'], system_wallet, 60)

    return contact_info, about_content, system_wallet


def brand_context(request):
    contact_info, about_content, system_wallet = _get_cached_singletons()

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
        wallet = getattr(user, 'wallet', None)
        ctx['user_coins'] = wallet.coins if wallet else 0

        # Lazy query: only hits the DB on templates that actually read user_unlocked_ids
        ctx['user_unlocked_ids'] = SimpleLazyObject(
            lambda: set(ContentUnlock.objects.filter(user=user).values_list('content_item_id', flat=True))
        )

        active_mode = user.get_active_mode(request)
        ctx['active_mode'] = active_mode
        ctx['has_multiple_roles'] = user.has_multiple_roles
        ctx['available_roles'] = user.available_roles

        is_admin_user = bool(user.is_admin_role or user.is_staff or user.is_superuser)
        path = getattr(request, 'path', '') or ''
        ctx['is_admin_ui'] = is_admin_user and (
            active_mode == 'admin'
            or '/admin/' in path
            or '/admin-' in path
            or '/payment-requests/' in path
            or '/system-settings/' in path
        )
        ctx['is_tutor_ui'] = (not ctx['is_admin_ui']) and bool(user.is_tutor) and active_mode == 'tutor'
    else:
        ctx['user_coins'] = 0
        ctx['user_unlocked_ids'] = set()
        ctx['active_mode'] = 'student'
        ctx['has_multiple_roles'] = False
        ctx['available_roles'] = []
        ctx['is_admin_ui'] = False
        ctx['is_tutor_ui'] = False

    return ctx
