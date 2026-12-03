from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.db.models import Count, Sum

from .models import Student, LeaveRequest, Attendance, Feedback, Fee, Outing
import csv
from django.http import HttpResponse
from io import TextIOWrapper
from decimal import Decimal
from django.contrib import messages
from math import radians, sin, cos, sqrt, atan2
from datetime import time, timedelta
from django.contrib import messages
from django.http import JsonResponse

# ================= HOME =================
def user_login(request):
    return render(request, 'index.html')


# ================= ADMIN LOGIN =================
@never_cache
def admin_login(request):
    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        # Allow admin + CC + HOD + Rector
        if user is not None and user.is_staff:
            login(request, user)
            return redirect('admin_dashboard')

    return render(request, 'admin_login.html')


# ================= STUDENT LOGIN =================
@never_cache
def student_login(request):
    if request.method == "POST":
        user = authenticate(
            request,
            username=request.POST.get('username'),
            password=request.POST.get('password')
        )

        if user:
            login(request, user)

            # ✅ SAFE CHECK
            if Student.objects.filter(user=user).exists():
                return redirect('student_dashboard')
            else:
                return render(request, 'error.html', {
                    'message': 'Student profile not found'
                })

    return render(request, 'student_login.html')

# ================= LOGOUT =================
@login_required
def user_logout(request):
    logout(request)
    return redirect('home')


# ================= ADMIN DASHBOARD =================

@login_required
def admin_dashboard(request):

    total_students = Student.objects.count()

    today = now().date()

    present_students = Attendance.objects.filter(
        date=today,
        status="Present"
    ).count()

    absent_students = total_students - present_students

    # ================= OVERDUE STUDENTS =================

    overdue_outings = Outing.objects.filter(
        status="OVERDUE"
    ).select_related(
        'student',
        'student__user'
    )

    # ================= LATE STUDENTS =================

    late_outings = Outing.objects.filter(
        status="LATE"
    ).select_related(
        'student',
        'student__user'
    )

    # ================= WAITING APPROVAL =================

    waiting_approval = Outing.objects.filter(
        status="WAITING_APPROVAL"
    ).select_related(
        'student',
        'student__user'
    )

    return render(request, 'admin_dashboard.html', {

        'total_students': total_students,

        'present_students': present_students,

        'absent_students': absent_students,

        'overdue_outings': overdue_outings,

        'late_outings': late_outings,

        'waiting_approval': waiting_approval,

    })
    
# ================= STUDENT LIST FROM DASHBOARD =================
@login_required
def student_attendance_list(request, type):

    today = now().date()

    # ================= TOTAL STUDENTS =================
    if type == "total":

        students = Student.objects.select_related('user').all()

        title = "Total Students"

    # ================= PRESENT STUDENTS =================
    elif type == "present":

        students = Student.objects.filter(
            attendance__date=today,
            attendance__status="Present"
        ).select_related('user').distinct()

        title = "Present Students"

    # ================= ABSENT STUDENTS =================
    elif type == "absent":

        present_ids = Attendance.objects.filter(
            date=today,
            status="Present"
        ).values_list('student_id', flat=True)

        students = Student.objects.exclude(
            id__in=present_ids
        ).select_related('user')

        title = "Absent Students"

    else:
        students = []
        title = "Students"

    return render(request, 'student_attendance_list.html', {
        'students': students,
        'title': title
    })


# ================= STUDENT STATISTICS POPUP =================
@login_required
def student_statistics(request, student_id):

    student = get_object_or_404(
        Student,
        id=student_id
    )

    present_count = Attendance.objects.filter(
        student=student,
        status="Present"
    ).count()

    absent_count = Attendance.objects.filter(
        student=student,
        status="Absent"
    ).count()

    attendance_records = Attendance.objects.filter(
        student=student
    ).order_by('-date')[:20]

    total_fees = sum(
        f.total_amount
        for f in Fee.objects.filter(student=student)
    )

    paid_fees = sum(
        f.paid_amount
        for f in Fee.objects.filter(student=student)
    )

    pending_fees = sum(
        f.pending_amount
        for f in Fee.objects.filter(student=student)
    )

    attendance_data = []

    for att in attendance_records:

        attendance_data.append({
            "date": att.date.strftime("%d-%m-%Y"),
            "status": att.status
        })

    return JsonResponse({

        "username": student.user.username,

        "hostel_id": student.hostel_id,

        "room_no": student.room_no,

        "department": student.department,

        "student_class": student.student_class,

        "present_count": present_count,

        "absent_count": absent_count,

        "total_fees": total_fees,

        "paid_fees": paid_fees,

        "pending_fees": pending_fees,

        "attendance": attendance_data

    })

# ================= STUDENT DASHBOARD =================
@login_required
def student_dashboard(request):
    student = Student.objects.filter(user=request.user).first()

    if not student:
        return render(request, 'error.html', {
            'message': 'Student profile not created'
        })

    return render(request, 'student_dashboard.html', {'student': student})


# ================= APPLY LEAVE =================
@login_required

def apply_leave(request):
    student = Student.objects.filter(user=request.user).first()

    if not student:
        return redirect('student_dashboard')

    if request.method == "POST":
        LeaveRequest.objects.create(
            student=student,
            from_date=request.POST.get('from_date'),
            to_date=request.POST.get('to_date'),
            reason=request.POST.get('reason'),
            place=request.POST.get('place'),

            room_no=student.room_no,
            student_phone=student.student_phone,
            parent_phone=student.parent_phone,
        )
        return redirect('leave_status')  # ✅ INSIDE IF

    return render(request, 'apply_leave.html')


# ================= LEAVE STATUS =================
@login_required
def leave_status(request):
    student = Student.objects.filter(user=request.user).first()

    if not student:
        return redirect('student_dashboard')

    leaves = LeaveRequest.objects.filter(student=student)
    return render(request, 'leave_status.html', {'leaves': leaves})


# ================= ADMIN LEAVE =================
from django.http import HttpResponse

@login_required
def leave_requests(request):
    try:
        dept = request.GET.get('dept')
        cls = request.GET.get('cls')

        # ================= STEP 1 =================
        if not dept:
            departments = [choice[0] for choice in Student.DEPARTMENT_CHOICES]
            return render(request, 'leave_departments.html', {
                'departments': departments
            })

        # ================= STEP 2 =================
        if dept and not cls:
            classes = [choice[0] for choice in Student.CLASS_CHOICES]

            return render(request, 'leave_classes.html', {
                'classes': classes,
                'dept': dept
            })

        # ================= STEP 3 =================
        leaves = LeaveRequest.objects.filter(
            student__department=dept,
            student__student_class=cls
        )

        # ================= ROLE FILTER =================
        if request.user.groups.filter(name='HOD').exists():
            leaves = leaves.filter(cc_status="Approved")

        elif request.user.groups.filter(name='RECTOR').exists():
            leaves = leaves.filter(hod_status="Approved")

       # ================= SAFE GROUPS =================
        groups = list(request.user.groups.values_list('name', flat=True)) if request.user.is_authenticated else []

       # ✅ ADD THESE
        is_cc = 'CC' in groups
        is_hod = 'HOD' in groups
        is_rector = 'RECTOR' in groups

        return render(request, 'leave_requests.html', {
            'leaves': leaves,
            'dept': dept,
            'cls': cls,
            'groups': groups,
            'readonly': request.user.is_superuser,

            # ✅ NEW FLAGS
            'is_cc': is_cc,
            'is_hod': is_hod,
            'is_rector': is_rector,
    })

    except Exception as e:
        return HttpResponse(f"<h1>ERROR:</h1><pre>{e}</pre>")
# ================= APPROVAL =================
@login_required
def approve_leave(request, leave_id, role, action):

    # ❌ SUPERUSER CANNOT MODIFY
    if request.user.is_superuser:
        return redirect('leave_requests')

    leave = get_object_or_404(LeaveRequest, id=leave_id)

    # ❌ Block students
    if Student.objects.filter(user=request.user).exists():
        return redirect('student_dashboard')

    # ================= CC =================
    if request.user.groups.filter(name='CC').exists() and role == "cc":
        leave.cc_status = action

        # 🔴 IF CC REJECTS → FINAL REJECTED
        if action == "Rejected":
            leave.final_status = "Rejected"

    # ================= HOD =================
    elif request.user.groups.filter(name='HOD').exists() and role == "hod" and leave.cc_status == "Approved":
        leave.hod_status = action

        # 🔴 IF HOD REJECTS → FINAL REJECTED
        if action == "Rejected":
            leave.final_status = "Rejected"

    # ================= RECTOR =================
    elif request.user.groups.filter(name='RECTOR').exists() and role == "rector" and leave.hod_status == "Approved":
        leave.rector_status = action

        # ✅ FINAL DECISION BY RECTOR
        if action == "Approved":
            leave.final_status = "Approved"
        else:
            leave.final_status = "Rejected"

    leave.save()
    # get dept & class from POST
    dept = request.POST.get('dept')
    cls = request.POST.get('cls')

    

# ✅ stay on same page
    return redirect(f'/leave_requests/?dept={dept}&cls={cls}')
    
# ================= ATTENDANCE =================
@login_required
def mark_attendance(request):

    gender = request.GET.get('gender')

    if not gender:
        return render(request, 'attendance_gender.html')

    # ✅ FIX CASE
    gender = gender.upper()

    students = Student.objects.filter(gender=gender)
    today = now().date()

    if request.method == "POST":
        for student in students:
            status = request.POST.get(f"status_{student.id}")

            if status:
                Attendance.objects.update_or_create(
                    student=student,
                    date=today,
                    defaults={'status': status}
                )

        return redirect('admin_dashboard')

    return render(request, 'mark_attendance.html', {
        'students': students,
        'gender': gender
    })

# ================= ROOM INFO =================
@login_required
def room_info(request):

    gender = request.GET.get('gender')

    # ================= SELECT GENDER PAGE =================
    if not gender:
        return render(request, 'room_gender_select.html')

    # ================= FILTER STUDENTS =================
    students = Student.objects.filter(gender=gender).order_by('room_no')

    # ================= ROOM COUNT =================
    rooms = (
        Student.objects
        .filter(gender=gender)
        .exclude(room_no="")
        .values('room_no')
        .annotate(total=Count('id'))
        .order_by('room_no')
    )

    # total hostel rooms
    if gender == "BOYS":
        total_rooms = 90
    else:
        total_rooms = 86

    # common calculation
    filled_rooms = sum(1 for r in rooms if r['total'] >= 3)
    vacant_rooms = total_rooms - len(rooms)

    return render(request, 'room_info.html', {
        'students': students,
        'rooms': rooms,
        'total_rooms': total_rooms,
        'filled_rooms': filled_rooms,
        'vacant_rooms': vacant_rooms,
        'gender': gender,
    })


# ================= UPDATE ROOM =================
@login_required
def update_room(request, student_id):
    student = get_object_or_404(Student, id=student_id)

    if request.method == "POST":
        student.room_no = request.POST.get('room_no')
        student.save()
        return redirect('room_info')

    return render(request, 'update_room.html', {'student': student})


# ================= STUDENT ROOM =================
@login_required
def student_room(request):
    student = Student.objects.filter(user=request.user).first()

    if not student:
        return render(request, 'error.html', {
            'message': 'Student profile not created.'
        })

    return render(request, 'student_room.html', {'student': student})


# ================= FEES (STUDENT) =================
@login_required
def fees_student(request):

    student = Student.objects.filter(user=request.user).first()

    if not student:
        return redirect('student_dashboard')

    fees = Fee.objects.filter(student=student)

    total = sum(f.total_amount for f in fees)
    paid = sum(f.paid_amount for f in fees)
    pending = sum(f.pending_amount for f in fees)

    return render(request, 'fees_student.html', {
        'fees': fees,
        'total': total,
        'paid': paid,
        'pending': pending
    })
# ================= FEES ADMIN =================

@login_required
def fees_admin(request):

    dept = request.GET.get('dept')
    cls = request.GET.get('cls')

    # ================= CSV UPLOAD =================
    if request.method == "POST" and request.POST.get("upload_csv"):

        try:

            csv_file = request.FILES['csv_file']

            # READ CSV
            file_data = TextIOWrapper(
                csv_file.file,
                encoding='utf-8'
            )

            reader = csv.DictReader(file_data)

            updated = 0

            for row in reader:

                try:

                    username = row.get('username')
                    total_amount = int(row.get('total_amount', 0))
                    paid_amount = int(row.get('paid_amount', 0))

                    # FIND STUDENT
                    student = Student.objects.get(
                        user__username=username
                    )

                    # CREATE OR UPDATE FEE
                    fee, created = Fee.objects.get_or_create(
                        student=student,
                        defaults={
                            'total_amount': total_amount,
                            'paid_amount': paid_amount
                        }
                    )

                    fee.total_amount = total_amount
                    fee.paid_amount = paid_amount

                    fee.save()

                    updated += 1

                except Exception as e:
                    print("CSV ROW ERROR:", e)
                    continue

            messages.success(
                request,
                f"{updated} fee records uploaded successfully"
            )

            return redirect(
                f'/fees_admin/?dept={dept}&cls={cls}'
            )

        except Exception as e:

            print("CSV UPLOAD ERROR:", e)

            messages.error(
                request,
                f"Upload Failed: {e}"
            )

            return redirect(
                f'/fees_admin/?dept={dept}&cls={cls}'
            )

    # ================= STEP 1 =================
    if not dept:

        departments = [
            choice[0]
            for choice in Student.DEPARTMENT_CHOICES
        ]

        return render(request, 'fees_departments.html', {
            'departments': departments
        })

    # ================= STEP 2 =================
    if dept and not cls:

        classes = [
            choice[0]
            for choice in Student.CLASS_CHOICES
        ]

        return render(request, 'fees_classes.html', {
            'classes': classes,
            'dept': dept
        })

    # ================= FEES TABLE =================
    fees = Fee.objects.select_related(
        'student',
        'student__user'
    ).filter(
        student__department=dept,
        student__student_class=cls
    )

    # ================= TOTALS =================
    total_amount = sum(
        f.total_amount for f in fees
    )

    paid_amount = sum(
        f.paid_amount for f in fees
    )

    pending_amount = sum(
        f.pending_amount for f in fees
    )

    # ================= ADD PAYMENT =================
    if request.method == "POST" and request.POST.get("add_payment"):

        try:

            fee = get_object_or_404(
                Fee,
                id=request.POST.get("fee_id")
            )

            add_amount = int(
                request.POST.get("add_amount")
            )

            fee.paid_amount += add_amount

            fee.save()

        except Exception as e:
            print("PAYMENT ERROR:", e)

        return redirect(
            f'/fees_admin/?dept={dept}&cls={cls}'
        )

    return render(request, 'fees_admin.html', {
        'fees': fees,
        'dept': dept,
        'cls': cls,
        'total_amount': total_amount,
        'paid_amount': paid_amount,
        'pending_amount': pending_amount,
    })

# ================= OUTING =================

@login_required
def outing_student(request):

    student = Student.objects.filter(
        user=request.user
    ).first()

    if not student:
        return redirect('student_dashboard')

    outings = Outing.objects.filter(
        student=student
    ).order_by('-out_time')

    # ================= OVERDUE AUTO UPDATE =================

    for outing in outings:

        if (
            outing.status in ["OUT", "LATE"]
            and
            outing.expected_in_time
            and
            now() > outing.expected_in_time
        ):

            outing.status = "OVERDUE"

            outing.save()

    return render(
        request,
        'outing_student.html',
        {
            'outings': outings
        }
    )



# ================= DISTANCE FUNCTION =================

def calculate_distance(lat1, lon1, lat2, lon2):

    R = 6371000  # meters

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        +
        cos(radians(lat1))
        *
        cos(radians(lat2))
        *
        sin(dlon / 2) ** 2
    )

    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return R * c




# ================= HOSTEL LOCATION =================

HOSTEL_LAT = 18.25627987031854
HOSTEL_LON = 75.72082847354731

ALLOWED_DISTANCE_METERS = 100


# ================= MARK OUT =================

@login_required
def mark_out(request):

    student = Student.objects.filter(
        user=request.user
    ).first()

    if not student:
        return redirect('student_dashboard')

    # ACTIVE OUTING CHECK

    active = Outing.objects.filter(
        student=student,
        status__in=[
            "OUT",
            "OVERDUE",
            "WAITING_APPROVAL",
            "LATE"
        ]
    ).exists()

    if active:

        messages.error(
            request,
            "You already have active outing."
        )

        return redirect('outing_student')

    if request.method == "POST":

        destination = request.POST.get(
            'destination'
        )

        reason = request.POST.get(
            'reason'
        )

        outing_hours = int(
            request.POST.get('outing_hours')
        )

        outing_minutes = int(
            request.POST.get('outing_minutes')
        )

        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')

# ================= LOCATION REQUIRED =================

        if not latitude or not longitude:

            messages.error(
                request,
                "Please allow location access."
            )

            return redirect('outing_student')

        latitude = float(latitude)
        longitude = float(longitude)

        # ================= DISTANCE CHECK =================

        distance = calculate_distance(
            HOSTEL_LAT,
            HOSTEL_LON,
            latitude,
            longitude
        )

        if distance > ALLOWED_DISTANCE_METERS:

            messages.error(
                request,
                "You must be near hostel gate to mark OUT."
            )

            return redirect('outing_student')
# ================= EXPECTED RETURN TIME =================

        current_time = now()

        outing_minutes = int(
            request.POST.get('outing_minutes')
        )

        expected_time = (
            current_time +
            timedelta(
                hours=outing_hours,
                minutes=outing_minutes
            )
        )
        # ================= CREATE OUTING =================
        print("OUTING CREATED")

        Outing.objects.create(

            student=student,

            destination=destination,

            reason=reason,

            outing_hours=outing_hours + (outing_minutes / 60),

            expected_in_time=expected_time,

            out_latitude=latitude,

            out_longitude=longitude,

            status="OUT"
        )

        messages.success(
            request,
            "Outing marked successfully."
        )

    return redirect('outing_student')


# ================= MARK IN =================

@login_required
def mark_in(request, outing_id):

    outing = get_object_or_404(
        Outing,
        id=outing_id
    )

    if request.method == "POST":

        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')

# ================= LOCATION REQUIRED =================

        if not latitude or not longitude:

            messages.error(
                request,
                "Please allow location access."
            )

            return redirect('outing_student')

        latitude = float(latitude)
        longitude = float(longitude)


        # ================= DISTANCE CHECK =================

        distance = calculate_distance(
            HOSTEL_LAT,
            HOSTEL_LON,
            latitude,
            longitude
        )

        if distance > ALLOWED_DISTANCE_METERS:

            messages.error(
                request,
                "You must be near hostel gate to mark IN."
            )

            return redirect('outing_student')

        current_time = now()

        outing.in_time = current_time

        outing.in_latitude = latitude

        outing.in_longitude = longitude

        gate_close_time = time(21, 30)

        # ================= LATE RETURN CHECK =================

        if (
            outing.expected_in_time
            and
            current_time > outing.expected_in_time
        ):

            outing.status = "LATE"

        else:

            outing.status = "RETURNED"

        # ================= GATE CLOSE CHECK =================

        if current_time.time() > gate_close_time:

            outing.status = "WAITING_APPROVAL"

            messages.warning(
                request,
                "Hostel gate closed. Waiting for rector approval."
            )

        outing.save()

        messages.success(
            request,
            "Marked IN successfully."
        )

    return redirect('outing_student')

# ================= ADMIN OUTING =================

@login_required
def outing_admin(request):

    outings = Outing.objects.select_related(
        'student',
        'student__user'
    ).all().order_by('-out_time')

    out_count = outings.filter(
    status__in=[
        "OUT",
        "OVERDUE",
        "LATE",
        "WAITING_APPROVAL"
    ]
).count()

    returned_count = outings.filter(
    status="RETURNED"
).count()

    return render(request, 'outing_admin.html', {
        'outings': outings,
        'out_count': out_count,
        'returned_count': returned_count,
    })

# ================= APPROVE LATE ENTRY =================

@login_required
def approve_outing(request, outing_id):

    # ONLY RECTOR
    if not request.user.groups.filter(name='RECTOR').exists():
        return redirect('outing_admin')

    outing = get_object_or_404(
        Outing,
        id=outing_id
    )

    outing.rector_approved = True

    outing.status = "RETURNED"

    outing.save()

    messages.success(
        request,
        "Late entry approved successfully."
    )

    return redirect('outing_admin')


# ================= FEEDBACK =================
@login_required
def feedback_submit(request):
    if request.method == "POST":
        Feedback.objects.create(
            user=request.user,
            type=request.POST.get("type"),
            message=request.POST.get("message")
        )
        return redirect('feedback_submit')

    return render(request, 'feedback_submit.html')


@login_required
def feedback_admin(request):
    feedbacks = Feedback.objects.select_related('user').all().order_by('-created_at')
    return render(request, 'feedback_admin.html', {'feedbacks': feedbacks})


import csv
from io import TextIOWrapper
from django.contrib.auth.models import User
from django.contrib import messages


# ================= BULK UPLOAD STUDENTS =================
import csv
from io import TextIOWrapper
from django.contrib.auth.models import User
from django.contrib import messages

@login_required
def bulk_upload_students(request):

    if request.method == "POST":

        csv_file = request.FILES.get('file')

        if not csv_file:
            messages.error(request, "Please select CSV file")
            return redirect('bulk_upload')

        try:

            file_data = TextIOWrapper(
                csv_file.file,
                encoding='utf-8'
            )

            reader = csv.DictReader(file_data)

            created = 0
            skipped = 0

            for row in reader:

                try:

                    username = row.get('username', '').strip()
                    password = row.get('password', '').strip()
                    email = row.get('email', '').strip()

                    gender = row.get('gender', '').strip().upper()
                    department = row.get('department', '').strip().upper()
                    student_class = row.get('student_class', '').strip().upper()

                    student_phone = row.get('student_phone', '').strip()
                    parent_phone = row.get('parent_phone', '').strip()

                    # ================= EMPTY CHECK =================

                    if not username or not password:
                        skipped += 1
                        continue

                    # ================= USER EXISTS =================

                    if User.objects.filter(username=username).exists():
                        skipped += 1
                        continue

                    # ================= CREATE USER =================

                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=password
                    )

                    # ================= CREATE STUDENT =================

                    Student.objects.create(
                        user=user,
                        gender=gender,
                        department=department,
                        student_class=student_class,
                        student_phone=student_phone,
                        parent_phone=parent_phone
                    )

                    created += 1

                except Exception as e:

                    print("ROW ERROR:", e)
                    skipped += 1
                    continue

            messages.success(
                request,
                f"{created} students uploaded successfully"
            )

            if skipped > 0:
                messages.warning(
                    request,
                    f"{skipped} rows skipped due to errors"
                )

            return redirect('admin_dashboard')

        except Exception as e:

            print("UPLOAD ERROR:", e)

            messages.error(
                request,
                f"Upload Failed: {e}"
            )

            return redirect('bulk_upload')

    return render(request, 'bulk_upload.html')

# ================= BULK DELETE STUDENTS =================
import csv
from io import TextIOWrapper
from django.contrib import messages
from django.contrib.auth.models import User


@login_required
def bulk_delete_students(request):

    if request.method == "POST":

        csv_file = request.FILES.get('file')

        if not csv_file:
            messages.error(request, "Please upload CSV file")
            return redirect('bulk_delete')

        file_data = TextIOWrapper(csv_file.file, encoding='utf-8')

        reader = csv.DictReader(file_data)

        deleted = 0

        for row in reader:

            username = row['username']

            try:
                user = User.objects.get(username=username)

                # delete user + student
                user.delete()

                deleted += 1

            except User.DoesNotExist:
                continue

        messages.success(request, f"{deleted} students deleted successfully")

        return redirect('admin_dashboard')

    return render(request, 'bulk_delete.html')

# ================= DOWNLOAD ATTENDANCE =================
@login_required
def download_attendance(request):

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="attendance.csv"'

    writer = csv.writer(response)

    # Header
    writer.writerow([
        'Username',
        'Department',
        'Class',
        'Room No',
        'Date',
        'Status'
    ])

    attendance_data = Attendance.objects.select_related(
        'student',
        'student__user'
    ).all().order_by('-date')

    for attendance in attendance_data:
        writer.writerow([
            attendance.student.user.username,
            attendance.student.department,
            attendance.student.student_class,
            attendance.student.room_no,
            attendance.date,
            attendance.status
        ])

    return response


# ================= TEST EMAIL =================

from django.core.mail import send_mail
from django.conf import settings


def test_email(request):

    send_mail(
        'Test Email',
        'Email working successfully.',
        settings.EMAIL_HOST_USER,
        ['yourgmail@gmail.com'],  # replace with your email
        fail_silently=False,
    )

    return HttpResponse("Email Sent Successfully")