from datetime import datetime, timedelta, timezone

import cv2
import numpy as np
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..api import deps
from ..core.database import get_db
from ..models.models import AttendanceLog, Section, Student, User
from ..services.email_service import send_attendance_email, send_attendance_marked_email
from ..services.embeddings import MATCH_THRESHOLD, assign_matches, decode_embedding, threshold_for_face
from ..services.face_recognition import face_service

IST = timezone(timedelta(hours=5, minutes=30))

router = APIRouter()

@router.post("/recognize")
async def recognize_faces(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    section_id: int = Form(...),
    session_id: str = Form(...),
    db: Session = Depends(get_db),
    current_faculty: User = Depends(deps.get_current_staff)
):
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Could not read the uploaded image")

    faces = face_service.preprocess_image(img)

    section = db.query(Section).filter(Section.id == section_id).first()
    section_name = section.name if section else f"Section {section_id}"
    faculty_name = current_faculty.username

    # Load every current-model embedding for this section into one matrix.
    students = {s.id: s for s in db.query(Student).filter(Student.section_id == section_id).all()}
    known_vectors, known_owner_ids = [], []
    for student in students.values():
        for embed in student.embeddings:
            vector = decode_embedding(embed.embedding_vector)
            if vector is not None:
                known_vectors.append(vector)
                known_owner_ids.append(student.id)
    known_matrix = np.vstack(known_vectors) if known_vectors else None

    face_vectors = [face_service.generate_embedding(face["face_img"]) for face in faces]
    face_thresholds = [threshold_for_face(face["box"][2]) for face in faces]
    matches = assign_matches(face_vectors, known_matrix, known_owner_ids, face_thresholds=face_thresholds)

    response_data = []
    for i, (face, (student_id, similarity)) in enumerate(zip(faces, matches, strict=True)):
        if student_id is None:
            response_data.append({
                "bbox": face["box"],
                "status": "Unknown",
                "student": None,
                "name": "Unknown",
                "roll_number": None,
                "confidence": similarity,
                # Hint for the UI: tiny faces need the camera closer before they can be matched.
                "too_small": face_thresholds[i] > MATCH_THRESHOLD,
            })
            continue

        student = students[student_id]
        # A student seen again in the same session is logged only once.
        existing_log = db.query(AttendanceLog).filter(
            AttendanceLog.session_id == session_id,
            AttendanceLog.student_id == student_id,
        ).first()

        if not existing_log:
            log = AttendanceLog(
                student_id=student_id,
                session_id=session_id,
                status="Present",
                confidence_score=similarity,
            )
            db.add(log)
            db.commit()
            db.refresh(log)

            if student.email:
                background_tasks.add_task(
                    send_attendance_marked_email,
                    student.email,
                    student.name,
                    session_id,
                    log.timestamp,
                    section_name,
                    faculty_name,
                )

        response_data.append({
            "bbox": face["box"],
            "status": "Identified",
            "student": {"id": student.id, "name": student.name, "roll_number": student.roll_number},
            "name": student.name,
            "roll_number": student.roll_number,
            "confidence": similarity,
            "too_small": False,
        })

    return {"faces": response_data}

@router.get("/logs/{session_id}")
def get_session_logs(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_staff)
):
    logs = db.query(AttendanceLog).filter(AttendanceLog.session_id == session_id).all()
    # Join with Student
    results = []
    for log in logs:
        results.append({
            "student_id": log.student_id,
            "student_name": log.student.name,
            "roll_number": log.student.roll_number,
            "timestamp": log.timestamp,
            "status": log.status,
            "confidence_score": log.confidence_score
        })
    return results

@router.get("/export/{session_id}")
async def export_attendance(
    session_id: str,
    format: str = "csv",  # csv or excel
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_staff)
):
    """Export attendance report as CSV or Excel"""
    import io

    import pandas as pd
    from fastapi.responses import StreamingResponse
    
    # Get attendance logs with student details
    logs = db.query(AttendanceLog).filter(AttendanceLog.session_id == session_id).all()
    
    if not logs:
        raise HTTPException(status_code=404, detail="No attendance records found for this session")
    
    # Prepare data for export
    data = []
    for log in logs:
        data.append({
            "Student ID": log.student_id,
            "Name": log.student.name,
            "Roll Number": log.student.roll_number,
            "Section": log.student.section.name if log.student.section else "N/A",
            "Timestamp": log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "Status": log.status,
            "Confidence Score": round(log.confidence_score, 4)
        })
    
    df = pd.DataFrame(data)
    
    # Generate file based on format
    if format.lower() == "excel":
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Attendance')
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=attendance_{session_id}.xlsx"}
        )

    return StreamingResponse(
        iter([df.to_csv(index=False)]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=attendance_{session_id}.csv"}
    )

@router.get("/my-logs")
def get_my_logs(
    db: Session = Depends(get_db),
    current_user: User = Depends(deps.get_current_active_student)
):
    """Get attendance logs for the logged-in student"""
    # Find student record linked to this user (username = roll_number)
    student = db.query(Student).filter(Student.roll_number == current_user.username).first()
    
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found for this user")
        
    logs = db.query(AttendanceLog).filter(AttendanceLog.student_id == student.id).order_by(AttendanceLog.timestamp.desc()).all()
    
    return [
        {
            "session_id": log.session_id,
            "timestamp": log.timestamp,
            "status": log.status,
            "confidence": log.confidence_score
        }
        for log in logs
    ]

@router.post("/session/{session_id}/complete")
def complete_attendance_session(
    session_id: str,
    section_id: int = Form(...),
    db: Session = Depends(get_db),
    current_faculty: User = Depends(deps.get_current_staff)
):
    # Get all students for this section
    students = db.query(Student).filter(Student.section_id == section_id).all()
    # Get logs only for students in this section and this session
    section_student_ids = [student.id for student in students]
    logs = db.query(AttendanceLog).filter(
        AttendanceLog.session_id == session_id,
        AttendanceLog.student_id.in_(section_student_ids),
    ).all()

    present_student_ids = {log.student_id for log in logs if log.status == "Present"}
    
    date_str = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")
    
    absent_students = []
    present_students = []
    
    for student in students:
        status = "Present" if student.id in present_student_ids else "Absent"
        if status == "Absent":
            absent_students.append({
                "id": student.id, 
                "name": student.name, 
                "roll_number": student.roll_number, 
                "email": student.email
            })
        else:
            present_students.append({
                "id": student.id, 
                "name": student.name, 
                "roll_number": student.roll_number, 
                "email": student.email
            })
            
        if status == "Absent" and student.email:
            send_attendance_email(student.email, student.name, status, date_str, current_faculty.username)
            
    return {
        "message": "Session completed. Absent student emails dispatched.",
        "absent_students": absent_students,
        "present_students": present_students
    }

