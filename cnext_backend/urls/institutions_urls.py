from django.urls.conf import include
from django.urls import URLPattern, path
from cnext_backend.apps.institution_review.api import controllers as review_views

from institutions.api import controllers as institute_api_views


urlpatterns =[
    path("health",
        institute_api_views.HealthCheckAPI.as_view(),
        name="api.institute.institution.health-check",
    )
]

