from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from .models import Student
from .serializers import StudentCreateSerializer
from attendance.models import FaceEncoding
from ai.face_service import generate_face_encoding
import os


# =========================
# ADMIN AUTHENTICATION
# =========================
@api_view(["POST"])
def admin_login(request):
    """
    Admin login using Django's built-in auth_user table.
    Only superusers can add students.
    """
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response(
            {"error": "Username and password required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        user = authenticate(username=username, password=password)
        if user is None:
            return Response(
                {"error": "Invalid credentials"},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        if not user.is_superuser:
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN
            )

        return Response({
            "message": "Admin login successful",
            "admin_id": user.id,
            "username": user.username,
            "email": user.email
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# =========================
# STUDENT LOGIN (FINAL)
# =========================
@api_view(["POST"])
def student_login(request):
    """
    Student login using custom Student model.
    Username and password must match in students table.
    """
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response(
            {"error": "Username and password required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        student = Student.objects.get(username=username)
    except Student.DoesNotExist:
        return Response(
            {"error": "Invalid credentials"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    if not student.check_password(password):
        return Response(
            {"error": "Invalid credentials"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    return Response({
        "message": "Login successful",
        "student_id": student.id,
        "username": student.username,
        "name": student.name,
        "email": student.email
    }, status=status.HTTP_200_OK)


# ===================================
# ADMIN CREATE STUDENT + FACE REGISTER
# ===================================
@api_view(["POST"])
def admin_create_student(request):
    """
    Admin endpoint to create a new student with face encoding.
    
    Required fields:
    - username (unique)
    - password (will be hashed)
    - name
    - email
    - face_image (multipart file)
    
    Validations:
    - Image must contain exactly ONE face
    - Duplicate username check
    - All fields required
    """
    
    # Validate required fields
    required_fields = ["username", "password", "name", "email"]
    for field in required_fields:
        if not request.data.get(field):
            return Response(
                {"error": f"{field} is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

    # Check if student already exists
    if Student.objects.filter(username=request.data.get("username")).exists():
        return Response(
            {"error": "Username already exists"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Validate face image
    if "face_image" not in request.FILES:
        return Response(
            {"error": "Face image is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    serializer = StudentCreateSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # Create student (password will auto-hash via save() method)
    student = serializer.save()

    # Generate and validate face encoding
    image_path = student.face_image.path
    
    try:
        encoding = generate_face_encoding(image_path)

        if encoding is None:
            student.delete()
            return Response(
                {
                    "error": "Invalid face image. Please ensure:",
                    "details": [
                        "Image contains exactly ONE clear face",
                        "Face is visible and not obscured",
                        "Image is well-lit"
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Store face encoding in database
        FaceEncoding.objects.create(
            student=student,
            encoding=encoding.tobytes()
        )

        return Response({
            "message": "Student created successfully",
            "student_id": student.id,
            "username": student.username,
            "name": student.name
        }, status=status.HTTP_201_CREATED)

    except Exception as e:
        student.delete()
        return Response(
            {"error": f"Error processing face image: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ===================================
# GET STUDENT DETAILS
# ===================================
@api_view(["GET"])
def get_student_details(request, student_id):
    """
    Get student details (accessible to the student themselves).
    """
    try:
        student = Student.objects.get(id=student_id)
        return Response({
            "id": student.id,
            "username": student.username,
            "name": student.name,
            "email": student.email,
            "created_at": student.created_at
        }, status=status.HTTP_200_OK)
    except Student.DoesNotExist:
        return Response(
            {"error": "Student not found"},
            status=status.HTTP_404_NOT_FOUND
        )

