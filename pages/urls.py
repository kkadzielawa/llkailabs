from django.urls import path
from . import views
from django.views.generic import TemplateView

app_name = "pages"

urlpatterns = [
    path("", views.home, name="home"),
    path(
        "services/",
        TemplateView.as_view(template_name="services.html"),
        name="services",
    ),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("contact/", views.contact, name="contact"),
]
