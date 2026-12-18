"""
Main URL file for QueueLess.

Every address that starts with "admin/" goes to Django's admin site.
Everything else is handled by the core app (core/urls.py).
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
]

# While developing, Django can serve uploaded files itself
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
