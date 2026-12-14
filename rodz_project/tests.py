from django.conf import settings
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from rodz_project.views import (
    custom_bad_request_view,
    custom_permission_denied_view,
    custom_server_error_view,
)


@override_settings(
    STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage',
)
class CsrfAndErrorPagesTest(TestCase):
    def test_csrf_trusted_origins_configured(self):
        self.assertEqual(settings.SECURE_PROXY_SSL_HEADER, ('HTTP_X_FORWARDED_PROTO', 'https'))
        self.assertEqual(settings.CSRF_FAILURE_VIEW, 'rodz_project.views.csrf_failure_view')
        self.assertIn('https://rodztutoring.co.za', settings.CSRF_TRUSTED_ORIGINS)
        self.assertIn('https://www.rodztutoring.co.za', settings.CSRF_TRUSTED_ORIGINS)

    @override_settings(DEBUG=False)
    def test_csrf_failure_renders_branded_403_csrf_page(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse('accounts:login'),
            {'email': 'learner@example.com', 'password': 'secret'},
        )
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, '403_csrf.html')
        self.assertContains(response, 'Session Token Expired', status_code=403)
        self.assertContains(response, 'Refresh &amp; Try Again', status_code=403)
        self.assertNotContains(response, 'More information is available with DEBUG=True.', status_code=403)
        self.assertNotContains(response, 'CSRF verification failed. Request aborted.', status_code=403)
        self.assertIn('csrftoken', response.cookies)

    @override_settings(DEBUG=False)
    def test_csrf_failure_ajax_returns_json_403(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse('contact'),
            {'name': 'Test User'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.status_code, 403)
        data = response.json()
        self.assertEqual(data['status'], 'error')
        self.assertEqual(data['code'], 'csrf_failed')
        self.assertFalse(data['success'])

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['*'])
    def test_https_proxy_post_passes_csrf_verification(self):
        csrf_client = Client(enforce_csrf_checks=True)
        get_resp = csrf_client.get(
            reverse('accounts:login'),
            HTTP_HOST='custom-proxy-domain.example.com',
            HTTP_X_FORWARDED_PROTO='https',
        )
        self.assertEqual(get_resp.status_code, 200)
        self.assertIn('csrftoken', get_resp.cookies)
        csrf_cookie = get_resp.cookies['csrftoken'].value

        post_resp = csrf_client.post(
            reverse('accounts:login'),
            {
                'csrfmiddlewaretoken': csrf_cookie,
                'email': 'nobody@example.com',
                'password': 'wrongpassword',
            },
            HTTP_HOST='custom-proxy-domain.example.com',
            HTTP_X_FORWARDED_PROTO='https',
            HTTP_ORIGIN='https://custom-proxy-domain.example.com',
            HTTP_REFERER='https://custom-proxy-domain.example.com/accounts/login/',
        )
        # Reaches view (200 invalid credentials form) instead of 403 CSRF failure
        self.assertEqual(post_resp.status_code, 200)

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['*'])
    def test_trusted_origin_post_passes_without_forwarded_proto(self):
        csrf_client = Client(enforce_csrf_checks=True)
        get_resp = csrf_client.get(
            reverse('accounts:login'),
            HTTP_HOST='rodztutoring.co.za',
        )
        csrf_cookie = get_resp.cookies['csrftoken'].value

        post_resp = csrf_client.post(
            reverse('accounts:login'),
            {
                'email': 'nobody@example.com',
                'password': 'wrongpassword',
            },
            HTTP_HOST='rodztutoring.co.za',
            HTTP_ORIGIN='https://rodztutoring.co.za',
            HTTP_X_CSRFTOKEN=csrf_cookie,
        )
        self.assertEqual(post_resp.status_code, 200)

    def test_login_and_register_set_no_cache_and_csrf_cookie(self):
        for route in ('accounts:login', 'accounts:register'):
            response = self.client.get(reverse(route))
            self.assertEqual(response.status_code, 200)
            self.assertIn('csrftoken', response.cookies)
            cache_control = response.headers.get('Cache-Control', '')
            self.assertIn('no-store', cache_control)
            self.assertContains(response, '<meta name="csrf-token"')
            self.assertContains(response, 'window.getCsrfToken')

    @override_settings(DEBUG=False)
    def test_custom_404_page_rendered(self):
        response = self.client.get('/this-page-does-not-exist-404/')
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertContains(response, 'Page Not Found', status_code=404)

    @override_settings(DEBUG=False)
    def test_custom_403_400_500_views(self):
        factory = RequestFactory()

        req_403 = factory.get('/restricted/')
        resp_403 = custom_permission_denied_view(req_403)
        self.assertEqual(resp_403.status_code, 403)
        self.assertIn(b'Access Denied', resp_403.content)

        req_403_ajax = factory.get('/restricted/', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        resp_403_ajax = custom_permission_denied_view(req_403_ajax)
        self.assertEqual(resp_403_ajax.status_code, 403)
        self.assertEqual(resp_403_ajax['Content-Type'], 'application/json')

        req_400 = factory.get('/bad-request/')
        resp_400 = custom_bad_request_view(req_400)
        self.assertEqual(resp_400.status_code, 400)
        self.assertIn(b'Invalid Request', resp_400.content)

        req_500 = factory.get('/server-error/')
        resp_500 = custom_server_error_view(req_500)
        self.assertEqual(resp_500.status_code, 500)
        self.assertIn(b'Something Went Wrong', resp_500.content)

    def test_sentry_release_and_browser_sdk_rendering(self):
        self.assertTrue(settings.SENTRY_RELEASE.startswith('rodz-tutoring@'))
        self.assertEqual(settings.SENTRY_KEY, settings.SENTRY_DSN)

        # Strictly disabled when DEBUG=True (matches clarity-retail-lan production-only guard)
        with override_settings(
            DEBUG=True,
            SENTRY_BROWSER_DSN='https://examplePublicKey@o0.ingest.us.sentry.io/0',
            SENTRY_ENVIRONMENT='production',
        ):
            response = self.client.get(reverse('accounts:login'))
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, 'bundle.tracing.replay.min.js')

        # Active when DEBUG=False and DSN is set
        with override_settings(
            DEBUG=False,
            SENTRY_BROWSER_DSN='https://examplePublicKey@o0.ingest.us.sentry.io/0',
            SENTRY_ENVIRONMENT='production',
            SENTRY_TRACES_SAMPLE_RATE=0.1,
            SENTRY_REPLAYS_SESSION_SAMPLE_RATE=0.1,
            SENTRY_REPLAYS_ON_ERROR_SAMPLE_RATE=1.0,
        ):
            response = self.client.get(reverse('accounts:login'))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'bundle.tracing.replay.min.js')
            self.assertContains(response, 'Sentry.replayIntegration()')
            self.assertContains(response, 'https://examplePublicKey@o0.ingest.us.sentry.io/0')

        # Omitted when DSN is empty even in production
        with override_settings(DEBUG=False, SENTRY_BROWSER_DSN=''):
            response = self.client.get(reverse('accounts:login'))
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, 'bundle.tracing.replay.min.js')
