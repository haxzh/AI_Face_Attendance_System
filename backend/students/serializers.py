from rest_framework import serializers
from .models import Student

class StudentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        fields = ["username", "password", "name", "email", "face_image"]
