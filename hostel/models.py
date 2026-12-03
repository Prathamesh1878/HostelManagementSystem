from django.db import models
from django.contrib.auth.models import User
from django.utils.timezone import now
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator


# ================= PHONE VALIDATOR =================

phone_validator = RegexValidator(
    regex=r'^[6-9]\d{9}$',
    message="Enter valid 10-digit Indian mobile number"
)


# ================= STUDENT PROFILE =================

class Student(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    room_no = models.CharField(
        max_length=20,
        blank=True
    )

    hostel_id = models.CharField(
        max_length=20,
        unique=True,
        blank=True
    )

    # ================= PHONE NUMBERS =================

    student_phone = models.CharField(
        max_length=10,
        validators=[phone_validator]
    )

    parent_phone = models.CharField(
        max_length=10,
        validators=[phone_validator]
    )

    # ================= CHOICES =================

    GENDER_CHOICES = [
        ('BOYS', 'Boys'),
        ('GIRLS', 'Girls'),
    ]

    DEPARTMENT_CHOICES = [
        ('CSE', 'CSE'),
        ('ENTC', 'ENTC'),
        ('MECH', 'MECH'),
        ('CIVIL', 'CIVIL'),
        ('ECE', 'ECE'),
    ]

    CLASS_CHOICES = [
        ('FY', 'FY'),
        ('SY', 'SY'),
        ('TY', 'TY'),
        ('BE', 'BE'),
    ]

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES
    )

    department = models.CharField(
        max_length=10,
        choices=DEPARTMENT_CHOICES
    )

    student_class = models.CharField(
        max_length=5,
        choices=CLASS_CHOICES
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    # ================= VALIDATION =================

    def clean(self):

        if self.student_phone == self.parent_phone:

            raise ValidationError(
                "Student and Parent phone numbers cannot be same."
            )

    # ================= SAVE =================

    def save(self, *args, **kwargs):

        self.full_clean()

       # ================= HOSTEL ID =================

        if not self.hostel_id:

            # GET USED HOSTEL IDS
            used_ids = Student.objects.exclude(
                hostel_id=""
            ).values_list(
                'hostel_id',
                flat=True
            )

            used_numbers = []

            for hid in used_ids:

                try:
                    num = int(hid.replace('HST', ''))
                    used_numbers.append(num)

                except:
                    continue

            # FIND FIRST FREE ID
            available_id = None

            for i in range(1, 529):

                if i not in used_numbers:

                    available_id = i
                    break

            # HOSTEL FULL
            if not available_id:

                raise ValidationError(
                    "Hostel capacity full (528 students)"
                )

            # ASSIGN HOSTEL ID
            self.hostel_id = f"HST{available_id:03d}"

        # ================= FLOOR MAP =================

        class_floors = {
            'FY': [0, 1],
            'SY': [2],
            'TY': [3],
            'BE': [4],
        }

        # ================= AUTO ROOM =================

        if not self.room_no:

            floors = class_floors[self.student_class]

            room_list = []

            for floor in floors:

                blocks = [
                    [1, 2, 3, 4],
                    [5, 6, 7, 8],
                    [9],
                    [10],
                    [11, 12, 13, 14],
                    [15, 16, 17, 18],
                ]

                for block_index, block in enumerate(blocks, start=1):

                    prefix = "B" if self.gender == "BOYS" else "G"

                    block_code = f"{floor}{block_index:02d}"

                    for room in block:

                        room_code = f"{prefix}{block_code}-{room}"

                        room_list.append(room_code)

            # ================= ROOM LIMIT =================

            if self.gender == "GIRLS":
                room_list = room_list[:86]

            if self.gender == "BOYS":
                room_list = room_list[:90]

            # ================= AUTO ASSIGN =================

            for room in room_list:

                count = Student.objects.filter(
                    gender=self.gender,
                    room_no=room
                ).count()

                if count < 3:

                    self.room_no = room
                    break

            if not self.room_no:

                raise ValidationError(
                    "No room available"
                )

        # ================= MAX 3 STUDENTS =================

        existing = Student.objects.filter(
            gender=self.gender,
            room_no=self.room_no
        ).exclude(id=self.id).count()

        if existing >= 3:

            raise ValidationError(
                "Room already full"
            )

        super().save(*args, **kwargs)

    def __str__(self):

        return self.user.username

# ================= LEAVE REQUEST =================
class LeaveRequest(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="leaves")

    from_date = models.DateField()
    to_date = models.DateField()

    room_no = models.CharField(max_length=10)
    student_phone = models.CharField(max_length=15)
    parent_phone = models.CharField(max_length=15)

    place = models.CharField(max_length=100)
    reason = models.TextField()

    # Multi-level approval
    cc_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    hod_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    rector_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')

    final_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.user.username} | {self.from_date} → {self.to_date}"


# ================= FEES =================
class Fee(models.Model):

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Partial', 'Partial'),
        ('Paid', 'Paid'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="fees"
    )

    total_amount = models.PositiveIntegerField()

    paid_amount = models.PositiveIntegerField(default=0)

    pending_amount = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    paid_on = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):

        # ================= PENDING =================
        self.pending_amount = self.total_amount - self.paid_amount

        # ================= STATUS =================
        if self.pending_amount <= 0:
            self.status = "Paid"
            self.pending_amount = 0

        elif self.paid_amount > 0:
            self.status = "Partial"

        else:
            self.status = "Pending"

        # ================= PAID DATE =================
        if self.status == "Paid":
            self.paid_on = now()

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.user.username} - ₹{self.total_amount}"


# ================= OUTING =================
class Outing(models.Model):

    STATUS_CHOICES = [
        ('OUT', 'OUT'),
        ('RETURNED', 'RETURNED'),
        ('LATE', 'LATE'),
        ('OVERDUE', 'OVERDUE'),
        ('WAITING_APPROVAL', 'WAITING_APPROVAL'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE
    )

    reason = models.TextField()

    destination = models.CharField(max_length=200)

    outing_hours = models.FloatField(default=1)

    expected_in_time = models.DateTimeField(null=True, blank=True)

    out_time = models.DateTimeField(auto_now_add=True)

    in_time = models.DateTimeField(null=True, blank=True)

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='OUT'
    )

    # LOCATION
    out_latitude = models.FloatField(null=True, blank=True)
    out_longitude = models.FloatField(null=True, blank=True)

    in_latitude = models.FloatField(null=True, blank=True)
    in_longitude = models.FloatField(null=True, blank=True)

    rector_approved = models.BooleanField(default=False)

    class Meta:
        ordering = ['-out_time']

    def __str__(self):
        return self.student.user.username
# ================= ATTENDANCE =================
class Attendance(models.Model):
    STATUS_CHOICES = [
        ('Present', 'Present'),
        ('Absent', 'Absent'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance")

    date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)

    class Meta:
        unique_together = ('student', 'date')
        ordering = ['-date']

    def __str__(self):
        return f"{self.student.user.username} | {self.date} | {self.status}"


# ================= FEEDBACK =================
class Feedback(models.Model):
    FEEDBACK_TYPE = [
        ('Mess', 'Mess'),
        ('Hostel', 'Hostel'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feedbacks")

    type = models.CharField(max_length=20, choices=FEEDBACK_TYPE)
    message = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.type}"