from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from tracker import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("ticket/nuevo/", views.ticket_crear, name="ticket_crear"),
    path("ticket/<int:pk>/", views.ticket_detalle, name="ticket_detalle"),
    path("ticket/<int:pk>/editar/", views.ticket_editar, name="ticket_editar"),
    path("importar/", views.importar_archivo, name="importar"),
    path("api/ultimo/", views.api_ultimo, name="api_ultimo"),
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="tracker/login.html"),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
