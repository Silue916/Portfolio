from django.urls import path

from . import api, cv, views


urlpatterns = [
    path("", views.home, name="home"),
    path("cv/", cv.download_cv, name="download-cv"),
    path("certificats/<int:pk>/", views.certificate_pdf, name="certificate-pdf"),
    path("api/profile/", api.profile, name="api-profile"),
    path("api/projects/", api.projects, name="api-projects"),
    path("api/skills/", api.skills, name="api-skills"),
    path("api/contact/", api.contact, name="api-contact"),
]
