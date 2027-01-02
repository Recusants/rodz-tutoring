from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView
from content_hub import views as content_views

urlpatterns = [
    path('favicon.ico', RedirectView.as_view(url=f"{settings.STATIC_URL}assets/favicon.ico", permanent=True)),
    path('admin/', admin.site.urls),
    path('', content_views.home_view, name='home'),
    path('about/', content_views.about_view, name='about'),
    path('contact/', content_views.contact_view, name='contact'),
    path('how-to/', content_views.how_to_view, name='how_to'),
    path('how-it-works/', content_views.how_to_view, name='how_it_works'),
    path('tutoring/', content_views.tutoring_view, name='tutoring'),
    path('content/', include('content_hub.urls')),
    path('accounts/', include('accounts.urls')),
    path('wallet/', include('wallet.urls')),
    path('quizzes/', include('quizzes.urls')),
    path('media/protected_pdfs/<path:filename>', content_views.protected_pdf_guard_view, name='protected_pdf_guard'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler400 = 'rodz_project.views.custom_bad_request_view'
handler403 = 'rodz_project.views.custom_permission_denied_view'
handler404 = 'rodz_project.views.custom_page_not_found_view'
handler500 = 'rodz_project.views.custom_server_error_view'
