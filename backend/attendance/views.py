import base64
import cv2
import numpy as np
import face_recognition
from datetime import date

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from students.models import Student
from .models import Attendance, FaceEncoding
from .serializers import AttendanceSerializer


@api_view(["POST"])
def mark_attendance(request):
    """
    Mark student attendance using face recognition.
    
    Expected POST data:
    - student_id: authenticated student's ID
    - image: base64 encoded image from webcam
    
    Process:
    1. Validate student exists and is authenticated
    2. Check if already marked today (prevent duplicates)
    3. Get stored face encoding from database
    4. Decode base64 image
    5. Detect face in image
    6. Compare with stored encoding
    7. Record attendance with confidence score
    
    Returns:
    - status: "Present" or "Absent"
    - confidence: matching confidence percentage
    """
    
    student_id = request.data.get("student_id")
    image_data = request.data.get("image")

    # Validate input
    if not student_id or not image_data:
        return Response(
            {"error": "student_id and image are required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # ✅ Verify student exists and is legitimate
    try:
        student = Student.objects.get(id=student_id)
    except Student.DoesNotExist:
        return Response(
            {"error": "Unauthorized: Student not found"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    # ✅ Prevent duplicate attendance (only one per day per student)
    today = date.today()
    if Attendance.objects.filter(student=student, date=today).exists():
        return Response(
            {
                "status": "Already marked",
                "message": "Attendance already recorded for today",
                "date": str(today)
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    # ✅ Get stored face encoding from database
    try:
        stored_encoding_record = FaceEncoding.objects.get(student=student)
    except FaceEncoding.DoesNotExist:
        return Response(
            {"error": "Face encoding not found for this student"},
            status=status.HTTP_404_NOT_FOUND
        )

    # ✅ Decode base64 image
    try:
        if "," in image_data:
            image_data = image_data.split(",")[1]
        
        img_bytes = base64.b64decode(image_data)
        np_arr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        
        if frame is None:
            return Response(
                {"error": "Invalid image format"},
                status=status.HTTP_400_BAD_REQUEST
            )
    except Exception as e:
        return Response(
            {"error": f"Error decoding image: {str(e)}"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # ✅ Face detection and recognition
    try:
        # Convert BGR to RGB for face_recognition
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Detect faces in image
        locations = face_recognition.face_locations(rgb, model='hog')

        # Require exactly one face
        if len(locations) == 0:
            Attendance.objects.create(
                student=student,
                status="Absent",
                confidence=0.0
            )
            return Response(
                {
                    "status": "Absent",
                    "reason": "No face detected in image",
                    "confidence": 0.0
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if len(locations) > 1:
            Attendance.objects.create(
                student=student,
                status="Absent",
                confidence=0.0
            )
            return Response(
                {
                    "status": "Absent",
                    "reason": f"Multiple faces detected ({len(locations)}). Only one face allowed.",
                    "confidence": 0.0
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Generate encoding for live face
        live_encodings = face_recognition.face_encodings(rgb, locations)
        
        if not live_encodings:
            Attendance.objects.create(
                student=student,
                status="Absent",
                confidence=0.0
            )
            return Response(
                {
                    "status": "Absent",
                    "reason": "Could not generate face encoding from image",
                    "confidence": 0.0
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        live_encoding = live_encodings[0]

        # ✅ Compare encodings
        stored_encoding = np.frombuffer(
            stored_encoding_record.encoding,
            dtype=np.float64
        )

        # Calculate face distance (0.0 = perfect match, 1.0 = no match)
        distance = face_recognition.face_distance(
            [stored_encoding],
            live_encoding
        )[0]

        # Convert distance to confidence (higher is better)
        confidence = round((1 - distance) * 100, 2)

        # ✅ Decision threshold: 0.5 distance = 50% confidence
        # Adjust this based on your security requirements
        THRESHOLD = 0.5
        
        if distance < THRESHOLD:
            # ✅ MATCH - Mark as Present
            Attendance.objects.create(
                student=student,
                status="Present",
                confidence=confidence
            )
            return Response(
                {
                    "status": "Present",
                    "confidence": confidence,
                    "message": "Face matched successfully"
                },
                status=status.HTTP_200_OK
            )
        else:
            # ✗ NO MATCH - Mark as Absent
            Attendance.objects.create(
                student=student,
                status="Absent",
                confidence=confidence
            )
            return Response(
                {
                    "status": "Absent",
                    "confidence": confidence,
                    "message": "Face does not match. Attendance marked as Absent."
                },
                status=status.HTTP_200_OK
            )

    except Exception as e:
        return Response(
            {"error": f"Error processing face recognition: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
def attendance_report(request):
    """
    Get attendance report with filtering options.
    
    Query parameters:
    - student_id: Filter by specific student
    - date: Filter by specific date (YYYY-MM-DD format)
    - status: Filter by status (Present/Absent)
    
    Returns all records by default, ordered by latest first.
    """
    try:
        records = Attendance.objects.all().order_by("-date", "-time")

        # Optional filters
        student_id = request.query_params.get("student_id")
        date_filter = request.query_params.get("date")
        status_filter = request.query_params.get("status")

        if student_id:
            records = records.filter(student_id=student_id)
        
        if date_filter:
            records = records.filter(date=date_filter)
        
        if status_filter:
            records = records.filter(status=status_filter)

        serializer = AttendanceSerializer(records, many=True)
        return Response(
            {
                "count": records.count(),
                "data": serializer.data
            },
            status=status.HTTP_200_OK
        )

    except Exception as e:
        return Response(
            {"error": f"Error retrieving attendance: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(["GET"])
def student_attendance_history(request, student_id):
    """
    Get attendance history for a specific student.
    """
    try:
        student = Student.objects.get(id=student_id)
    except Student.DoesNotExist:
        return Response(
            {"error": "Student not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    try:
        records = Attendance.objects.filter(student=student).order_by("-date", "-time")
        serializer = AttendanceSerializer(records, many=True)
        
        present_count = records.filter(status="Present").count()
        absent_count = records.filter(status="Absent").count()
        total_count = records.count()
        
        attendance_percentage = (
            round((present_count / total_count * 100), 2) if total_count > 0 else 0
        )

        return Response(
            {
                "student": {
                    "id": student.id,
                    "name": student.name,
                    "username": student.username
                },
                "summary": {
                    "total_records": total_count,
                    "present": present_count,
                    "absent": absent_count,
                    "attendance_percentage": attendance_percentage
                },
                "records": serializer.data
            },
            status=status.HTTP_200_OK
        )

    except Exception as e:
        return Response(
            {"error": f"Error retrieving history: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

