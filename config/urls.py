from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views

from task.views import (
    RegisterView,
    ThrottledLoginView,
    ForgotPasswordView,
    ResetPasswordView,
    SetNewPasswordView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("task.urls")),
    # احراز هویت
    path("login/", ThrottledLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", RegisterView.as_view(), name="register"),
    # بازیابی رمز
    path("forgot-password/", ForgotPasswordView.as_view(), name="forgot_password"),
    path("reset-password/", ResetPasswordView.as_view(), name="reset_password"),
    path("set-new-password/", SetNewPasswordView.as_view(), name="set_new_password"),
]
