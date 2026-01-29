from django.urls import path
from .views import (
    mark_attendance,
    attendance_report,
    student_attendance_history
)

urlpatterns = [
    path('mark/', mark_attendance, name='mark_attendance'),
    path('report/', attendance_report, name='attendance_report'),
    path('student/<int:student_id>/history/', student_attendance_history, name='student_attendance_history'),
]
