from django.urls import path
from .views import student_login, admin_login, admin_create_student, get_student_details

urlpatterns = [
    path("login/", student_login, name="student_login"),
    path("admin/login/", admin_login, name="admin_login"),
    path("admin/create-student/", admin_create_student, name="admin_create_student"),
    path("<int:student_id>/", get_student_details, name="get_student_details"),
]
