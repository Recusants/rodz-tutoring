import logging
from django.conf import settings
from django.http import HttpResponseServerError, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.template import loader
from django.utils.http import url_has_allowed_host_and_scheme

logger = logging.getLogger(__name__)


def _is_ajax_request(request):
    """Return True if the request expects a JSON response."""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return True
    accept = request.headers.get('Accept', '')
    return 'application/json' in accept and 'text/html' not in accept


def _safe_retry_url(request):
    """Return a safe same-origin URL the user can reload to get a fresh CSRF token."""
    referer = request.META.get('HTTP_REFERER', '')
    if referer and url_has_allowed_host_and_scheme(
        url=referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return referer
    return request.path or '/'


def csrf_failure_view(request, reason=""):
    """
    Custom CSRF failure handler that replaces Django's plain-text 403 page.
    - Logs diagnostic headers server-side for troubleshooting.
    - Issues a fresh CSRF cookie on the response.
    - Returns JSON for AJAX/fetch requests so client-side handlers fail gracefully.
    - Renders the branded 403_csrf.html page for browser requests.
    """
    logger.warning(
        "CSRF verification failed | path=%s | reason=%s | host=%s | origin=%s | referer=%s | secure=%s",
        request.path,
        reason,
        request.META.get('HTTP_HOST', ''),
        request.META.get('HTTP_ORIGIN', ''),
        request.META.get('HTTP_REFERER', ''),
        request.is_secure(),
    )

    # Ensure the browser receives a fresh CSRF cookie for the retry
    get_token(request)

    if _is_ajax_request(request):
        return JsonResponse(
            {
                'status': 'error',
                'success': False,
                'code': 'csrf_failed',
                'message': 'Your security token expired or could not be verified. Please refresh the page and try again.',
            },
            status=403,
        )

    context = {
        'retry_url': _safe_retry_url(request),
        'csrf_reason': reason if settings.DEBUG else '',
        'debug_mode': settings.DEBUG,
    }
    return render(request, '403_csrf.html', context=context, status=403)


def custom_bad_request_view(request, exception=None):
    return render(request, '400.html', status=400)


def custom_permission_denied_view(request, exception=None):
    if _is_ajax_request(request):
        return JsonResponse(
            {
                'status': 'error',
                'success': False,
                'code': 'permission_denied',
                'message': 'You do not have permission to perform this action.',
            },
            status=403,
        )
    return render(request, '403.html', status=403)


def custom_page_not_found_view(request, exception=None):
    return render(request, '404.html', status=404)


def custom_server_error_view(request):
    template = loader.get_template('500.html')
    return HttpResponseServerError(template.render({}, None))
