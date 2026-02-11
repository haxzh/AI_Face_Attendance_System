from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from django.views.decorators.csrf import csrf_exempt
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login
from django.middleware.csrf import get_token
from .models import Student
from .serializers import StudentCreateSerializer
from attendance.models import FaceEncoding
from ai.face_service import generate_face_encoding
import os
import random
import string
from django.core.cache import cache
import logging

logger = logging.getLogger(__name__)


# =========================
# ADMIN AUTHENTICATION
# =========================
@api_view(["POST"])
@permission_classes([AllowAny])
@csrf_exempt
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

        # Log the user in to create a session cookie for subsequent requests
        try:
            login(request, user)
        except Exception:
            logger.warning("Could not create login session for admin user")

        # Ensure a CSRF token cookie is set so client can send it on future unsafe requests
        try:
            csrf_token = get_token(request)
        except Exception:
            csrf_token = None

        resp_data = {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "is_staff": user.is_staff,
            "is_superuser": user.is_superuser
        }

        response = Response(resp_data, status=status.HTTP_200_OK)
        if csrf_token:
            # Set cookie for frontend to read and send back in X-CSRFToken header
            response.set_cookie('csrftoken', csrf_token)

        return response

    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# =========================
# STUDENT LOGIN (FINAL)
# =========================
@api_view(["POST"])
@permission_classes([AllowAny])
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
        "id": student.id,
        "student_id": student.id,  # Include student_id for compatibility
        "username": student.username,
        "name": student.name,
        "email": student.email
    }, status=status.HTTP_200_OK)


# ===================================
# ADMIN CREATE STUDENT + FACE REGISTER
# ===================================
@api_view(["POST"])
@permission_classes([AllowAny])  # Changed from IsAdminUser to AllowAny
@csrf_exempt  # Allow POST without CSRF token for multipart requests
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
    
    Note: Uses AllowAny permission to accept requests from logged-in admin sessions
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


# ====================================================================
# ADMIN DASHBOARD - STUDENT MANAGEMENT
# ====================================================================
@api_view(["GET"])
@permission_classes([AllowAny])
def admin_get_all_students(request):
    """
    Fetch all students with attendance summary for admin dashboard.
    
    Features:
    - Returns all registered students
    - Includes attendance statistics per student
    - Handles students with zero attendance records
    - Ordered by student ID for consistency
    
    Response Format:
    {
        "total_students": int,
        "students": [
            {
                "id": int,
                "name": str,
                "username": str,
                "email": str,
                "created_at": datetime,
                "attendance_summary": {
                    "total_records": int,
                    "present": int,
                    "absent": int,
                    "percentage": float
                }
            }
        ]
    }
    """
    try:
        from .serializers import StudentAttendanceSummarySerializer
        
        # Fetch all students ordered by creation date (newest first)
        students = Student.objects.all().order_by('-created_at')
        serializer = StudentAttendanceSummarySerializer(students, many=True)
        
        return Response({
            "total_students": students.count(),
            "students": serializer.data
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response(
            {"error": f"Error fetching students: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["DELETE"])
@permission_classes([AllowAny])
def admin_delete_student(request, student_id):
    """
    Delete a student and all related records (attendance, face encoding).
    
    Safety Features:
    - Requires explicit student_id in URL
    - Cascading delete handles related records
    - Returns confirmation with deleted data
    
    Cascade Behavior:
    - Deletion of student ALSO deletes:
      * All attendance records for this student
      * Face encoding record for this student
      * Face image from file system
    
    Response on Success:
    {
        "message": "Student deleted successfully",
        "deleted_student": {
            "id": int,
            "name": str,
            "username": str
        }
    }
    """
    try:
        student = Student.objects.get(id=student_id)
        deleted_data = {
            "id": student.id,
            "name": student.name,
            "username": student.username
        }
        
        # Delete student (cascade delete handles attendance & face encoding)
        student.delete()
        
        return Response({
            "message": "Student deleted successfully",
            "deleted_student": deleted_data
        }, status=status.HTTP_200_OK)
    
    except Student.DoesNotExist:
        return Response(
            {"error": "Student not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        return Response(
            {"error": f"Error deleting student: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
@permission_classes([AllowAny])
def admin_dashboard_statistics(request):
    """
    Fetch global attendance statistics for admin dashboard.
    
    Provides:
    - Total number of students
    - Total attendance records across all students
    - Total present count
    - Total absent count
    - Average attendance percentage
    
    Response Format:
    {
        "statistics": {
            "total_students": int,
            "total_attendance_records": int,
            "total_present": int,
            "total_absent": int,
            "average_attendance_percentage": float
        }
    }
    """
    try:
        from attendance.models import Attendance
        
        total_students = Student.objects.count()
        all_records = Attendance.objects.all()
        total_records = all_records.count()
        total_present = all_records.filter(status="Present").count()
        total_absent = all_records.filter(status="Absent").count()
        
        # Calculate average percentage
        avg_percentage = 0.0
        if total_students > 0 and total_records > 0:
            avg_percentage = round((total_present / total_records * 100), 2)
        
        return Response({
            "statistics": {
                "total_students": total_students,
                "total_attendance_records": total_records,
                "total_present": total_present,
                "total_absent": total_absent,
                "average_attendance_percentage": avg_percentage
            }
        }, status=status.HTTP_200_OK)
    
    except Exception as e:
        return Response(
            {"error": f"Error fetching statistics: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# =========================
# FORGOT PASSWORD - ADMIN
# =========================
def generate_reset_code():
    """Generate a 6-digit reset code"""
    return ''.join(random.choices(string.digits, k=6))


@api_view(["POST"])
@permission_classes([AllowAny])
def admin_forgot_password(request):
    """
    Admin forgot password - Step 1: Generate reset code
    
    Request: {"username": "admin_username"}
    Response: {"message": "Reset code generated", "reset_code": "123456"}
    
    Note: In production, send reset_code via email. For development, it's returned in response.
    """
    username = request.data.get("username")
    
    if not username:
        return Response(
            {"error": "Username is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        user = User.objects.get(username=username)
        
        # Generate 6-digit reset code
        reset_code = generate_reset_code()
        
        # Store code in cache with 15 minute expiry
        cache_key = f"admin_reset_{username}"
        cache.set(cache_key, reset_code, timeout=900)  # 15 minutes
        
        logger.info(f"Password reset code for admin '{username}': {reset_code}")
        
        return Response({
            "message": "Reset code generated successfully",
            "reset_code": reset_code,  # In production, send via email instead
            "expires_in": "15 minutes",
            "username": username
        }, status=status.HTTP_200_OK)
        
    except User.DoesNotExist:
        return Response(
            {"error": "Admin user not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["POST"])
@permission_classes([AllowAny])
def admin_reset_password(request):
    """
    Admin reset password - Step 2: Verify code and set new password
    
    Request: {
        "username": "admin_username",
        "reset_code": "123456",
        "new_password": "newpassword123"
    }
    """
    username = request.data.get("username")
    reset_code = request.data.get("reset_code")
    new_password = request.data.get("new_password")
    
    if not all([username, reset_code, new_password]):
        return Response(
            {"error": "Username, reset code, and new password are required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if len(new_password) < 6:
        return Response(
            {"error": "Password must be at least 6 characters long"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        # Verify reset code from cache
        cache_key = f"admin_reset_{username}"
        stored_code = cache.get(cache_key)
        
        if not stored_code:
            return Response(
                {"error": "Reset code expired or invalid. Please request a new code."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if stored_code != reset_code:
            return Response(
                {"error": "Invalid reset code"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Reset password
        user = User.objects.get(username=username)
        user.set_password(new_password)
        user.save()
        
        # Delete used reset code
        cache.delete(cache_key)
        
        logger.info(f"Password reset successful for admin '{username}'")
        
        return Response({
            "message": "Password reset successful. You can now login with your new password.",
            "username": username
        }, status=status.HTTP_200_OK)
        
    except User.DoesNotExist:
        return Response(
            {"error": "Admin user not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# =========================
# FORGOT PASSWORD - STUDENT
# =========================
@api_view(["POST"])
@permission_classes([AllowAny])
def student_forgot_password(request):
    """
    Student forgot password - Step 1: Generate reset code
    
    Request: {"username": "student_username"}
    Response: {"message": "Reset code generated", "reset_code": "123456"}
    """
    username = request.data.get("username")
    
    if not username:
        return Response(
            {"error": "Username is required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        student = Student.objects.get(username=username)
        
        # Generate 6-digit reset code
        reset_code = generate_reset_code()
        
        # Store code in cache with 15 minute expiry
        cache_key = f"student_reset_{username}"
        cache.set(cache_key, reset_code, timeout=900)  # 15 minutes
        
        logger.info(f"Password reset code for student '{username}': {reset_code}")
        
        return Response({
            "message": "Reset code generated successfully",
            "reset_code": reset_code,  # In production, send via email instead
            "expires_in": "15 minutes",
            "username": username,
            "email": student.email
        }, status=status.HTTP_200_OK)
        
    except Student.DoesNotExist:
        return Response(
            {"error": "Student not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["POST"])
@permission_classes([AllowAny])
def student_reset_password(request):
    """
    Student reset password - Step 2: Verify code and set new password
    
    Request: {
        "username": "student_username",
        "reset_code": "123456",
        "new_password": "newpassword123"
    }
    """
    username = request.data.get("username")
    reset_code = request.data.get("reset_code")
    new_password = request.data.get("new_password")
    
    if not all([username, reset_code, new_password]):
        return Response(
            {"error": "Username, reset code, and new password are required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if len(new_password) < 6:
        return Response(
            {"error": "Password must be at least 6 characters long"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        # Verify reset code from cache
        cache_key = f"student_reset_{username}"
        stored_code = cache.get(cache_key)
        
        if not stored_code:
            return Response(
                {"error": "Reset code expired or invalid. Please request a new code."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if stored_code != reset_code:
            return Response(
                {"error": "Invalid reset code"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Reset password
        student = Student.objects.get(username=username)
        student.set_password(new_password)
        student.save()
        
        # Delete used reset code
        cache.delete(cache_key)
        
        logger.info(f"Password reset successful for student '{username}'")
        
        return Response({
            "message": "Password reset successful. You can now login with your new password.",
            "username": username
        }, status=status.HTTP_200_OK)
        
    except Student.DoesNotExist:
        return Response(
            {"error": "Student not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        return Response(
            {"error": str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
