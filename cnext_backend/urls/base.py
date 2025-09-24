from django.urls import include, path, re_path
from django.conf import settings
from django.contrib import admin
from django.conf.urls.static import static
from django.views.static import serve
from django.views.decorators.cache import never_cache

from mainsite import views as main_views

from .institutions_urls import urlpatterns as institutions_urls



urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", main_views.home, name="home"),
]

# Institutions URLS
urlpatterns += institutions_urls
