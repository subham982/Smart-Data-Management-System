import csv
import random
import pandas as pd

from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from openpyxl import Workbook

from .models import (
    UserProfile,
    StudentRecord,
    BusinessRecord,
    HospitalRecord,
    GeneralRecord,
    ActivityLog
)

# --- Helper Functions ---

def create_activity(user, action, module):
    ActivityLog.objects.create(
        user=user,
        action=action,
        module=module
    )

# --- Authentication Views ---

def home(request):
    return render(request, 'core/home.html')

def signup_view(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        username = request.POST.get('username')
        email = request.POST.get('email')
        user_type = request.POST.get('user_type')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return redirect('signup')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists.')
            return redirect('signup')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already exists.')
            return redirect('signup')

        otp = random.randint(100000, 999999)

        request.session['signup_data'] = {
            'full_name': full_name,
            'username': username,
            'email': email,
            'user_type': user_type,
            'password': password,
            'otp': str(otp),
        }

        subject = 'Your SDMS Signup OTP'
        message = (
            f'Hello {full_name},\n\n'
            f'Your OTP for Smart Data Management System signup is: {otp}\n\n'
            f'Do not share this OTP with anyone.'
        )

        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [email],
            fail_silently=False,
        )

        messages.success(request, 'OTP has been sent to your email.')
        return redirect('verify_otp')

    return render(request, 'core/signup.html')

def verify_otp(request):
    signup_data = request.session.get('signup_data')

    if not signup_data:
        messages.error(request, 'Signup session expired.')
        return redirect('signup')

    if request.method == 'POST':
        entered_otp = request.POST.get('otp')

        if entered_otp == signup_data['otp']:
            user = User.objects.create_user(
                username=signup_data['username'],
                email=signup_data['email'],
                password=signup_data['password'],
                first_name=signup_data['full_name']
            )

            UserProfile.objects.create(
                user=user,
                user_type=signup_data['user_type']
            )

            del request.session['signup_data']

            messages.success(request, 'Account created successfully.')
            return redirect('login')

        messages.error(request, 'Invalid OTP.')

    return render(request, 'core/verify_otp.html')

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect('dashboard')

        messages.error(request, 'Invalid username or password.')
        return redirect('login')

    return render(request, 'core/login.html')

def logout_view(request):
    logout(request)
    return redirect('home')

# --- Main Dashboard ---

@login_required
def dashboard(request):
    profile = UserProfile.objects.get(user=request.user)

    # 1. STUDENT DASHBOARD
    if profile.user_type == 'student':
        students = StudentRecord.objects.filter(user=request.user)
        total_students = students.count()

        if total_students > 0:
            average_marks = round(sum(s.marks for s in students) / total_students, 1)
            average_attendance = round(sum(s.attendance for s in students) / total_students, 1)
        else:
            average_marks = 0
            average_attendance = 0

        insights = []
        if total_students == 0:
            insights.append("No student records found. Add records to generate smart insights.")
        else:
            if average_marks >= 80:
                insights.append("Excellent academic performance. Most students are scoring well.")
            elif average_marks >= 60:
                insights.append("Average performance is moderate. Some students may need extra support.")
            else:
                insights.append("Average marks are low. Focus on revision, practice tests, and weak subjects.")

            if average_attendance < 75:
                insights.append("Attendance is below recommended level. Students may need attendance improvement.")
            else:
                insights.append("Attendance level is healthy and consistent.")

            low_performers = students.filter(marks__lt=40).count()
            if low_performers > 0:
                insights.append(f"{low_performers} student(s) are below passing marks and need attention.")

            top_students = students.filter(marks__gte=90).count()
            if top_students > 0:
                insights.append(f"{top_students} top performer(s) detected with marks above 90.")

        return render(request, 'core/student_dashboard.html', {
            'profile': profile,
            'total_students': total_students,
            'average_marks': average_marks,
            'average_attendance': average_attendance,
            'student_names': [s.student_name for s in students],
            'marks_data': [s.marks for s in students],
            'attendance_data': [s.attendance for s in students],
            'insights': insights,
        })

    # 2. BUSINESS DASHBOARD
    elif profile.user_type == 'business':
        records = BusinessRecord.objects.filter(user=request.user)
        total_sales = records.count()
        total_revenue = sum(r.quantity * r.price for r in records)

        business_insights = []

        if total_sales == 0:
            business_insights.append("No business records found. Add sales records to generate smart insights.")
        else:
            if total_revenue >= 100000:
                business_insights.append("Excellent revenue performance. Business growth looks strong.")
            elif total_revenue >= 50000:
                business_insights.append("Revenue is moderate. Focus on increasing sales volume.")
            else:
                business_insights.append("Revenue is low. Consider improving marketing, pricing, or customer outreach.")

            highest_record = max(records, key=lambda r: r.quantity * r.price)
            business_insights.append(
                f"Highest revenue product is {highest_record.product_name} with ₹{highest_record.quantity * highest_record.price}."
            )

            low_quantity = records.filter(quantity__lt=5).count()
            if low_quantity > 0:
                business_insights.append(f"{low_quantity} product sale(s) have low quantity. Check demand or stock planning.")

            high_quantity = records.filter(quantity__gte=20).count()
            if high_quantity > 0:
                business_insights.append(f"{high_quantity} product sale(s) show high demand.")

        return render(request, 'core/business_dashboard.html', {
            'profile': profile,
            'total_sales': total_sales,
            'total_revenue': total_revenue,
            'product_names': [r.product_name for r in records],
            'revenue_data': [r.quantity * r.price for r in records],
            'quantity_data': [r.quantity for r in records],
            'business_insights': business_insights,
        })

    # 3. HOSPITAL DASHBOARD
    elif profile.user_type == 'hospital':
        records = HospitalRecord.objects.filter(user=request.user)
        total_patients = records.count()
        pending_appointments = records.filter(status='Pending').count()
        completed_appointments = records.filter(status='Completed').count()
        cancelled_appointments = records.filter(status='Cancelled').count()

        disease_counts = {}
        for r in records:
            disease_counts[r.disease] = disease_counts.get(r.disease, 0) + 1

        disease_labels = list(disease_counts.keys())
        disease_data = list(disease_counts.values())

        hospital_insights = []

        if total_patients == 0:
            hospital_insights.append("No patient records found. Add hospital records to generate smart insights.")
        else:
            if pending_appointments > completed_appointments:
                hospital_insights.append("Pending appointments are higher than completed appointments. Immediate follow-up is recommended.")
            else:
                hospital_insights.append("Appointment completion rate looks healthy.")

            if cancelled_appointments > 0:
                hospital_insights.append(f"{cancelled_appointments} appointment(s) were cancelled. Review cancellation reasons.")

            if disease_counts:
                most_common_disease = max(disease_counts, key=disease_counts.get)
                hospital_insights.append(
                    f"Most common disease/problem recorded is {most_common_disease} with {disease_counts[most_common_disease]} patient(s)."
                )

            if pending_appointments >= 5:
                hospital_insights.append("High pending appointment load detected. Consider scheduling extra consultation slots.")

        return render(request, 'core/hospital_dashboard.html', {
            'profile': profile,
            'total_patients': total_patients,
            'pending_appointments': pending_appointments,
            'completed_appointments': completed_appointments,
            'cancelled_appointments': cancelled_appointments,
            'disease_labels': disease_labels,
            'disease_data': disease_data,
            'hospital_insights': hospital_insights,
        })

    # 4. GENERAL DASHBOARD
    else:
        records = GeneralRecord.objects.filter(user=request.user)
        total_records = records.count()
        total_value = sum(r.value for r in records)

        category_counts = {}
        for r in records:
            category_counts[r.category] = category_counts.get(r.category, 0) + 1

        # --- Updated General Insights Logic ---
        general_insights = []

        if total_records == 0:
            general_insights.append("No general records found. Add custom records to generate smart insights.")
        else:
            if total_value >= 100000:
                general_insights.append("High total value detected. Your dataset contains strong financial/measurement records.")
            elif total_value >= 50000:
                general_insights.append("Moderate total value detected. Continue tracking records for better analysis.")
            else:
                general_insights.append("Total value is currently low. Add more records for stronger insights.")

            highest_record = max(records, key=lambda r: r.value)
            general_insights.append(
                f"Highest value record is {highest_record.title} with value ₹{highest_record.value}."
            )

            if category_counts:
                most_used_category = max(category_counts, key=category_counts.get)
                general_insights.append(
                    f"Most used category is {most_used_category} with {category_counts[most_used_category]} record(s)."
                )

            low_value_records = records.filter(value__lt=1000).count()
            if low_value_records > 0:
                general_insights.append(f"{low_value_records} low-value record(s) detected below ₹1000.")

        return render(request, 'core/general_dashboard.html', {
            'profile': profile,
            'total_records': total_records,
            'total_value': total_value,
            'category_labels': list(category_counts.keys()),
            'category_data': list(category_counts.values()),
            'value_labels': [r.title for r in records],
            'value_data': [float(r.value) for r in records],
            'general_insights': general_insights,
        })

# --- Student Management ---

@login_required
def student_list(request):
    query = request.GET.get('q')
    students = StudentRecord.objects.filter(user=request.user)

    if query:
        students = students.filter(
            student_name__icontains=query
        ) | students.filter(
            roll_number__icontains=query
        ) | students.filter(
            course__icontains=query
        ) | students.filter(
            subject__icontains=query
        )

    return render(request, 'core/student_list.html', {
        'students': students.order_by('-created_at'),
        'query': query
    })

@login_required
def add_student(request):
    if request.method == 'POST':
        StudentRecord.objects.create(
            user=request.user,
            student_name=request.POST.get('student_name'),
            roll_number=request.POST.get('roll_number'),
            course=request.POST.get('course'),
            subject=request.POST.get('subject'),
            marks=request.POST.get('marks'),
            attendance=request.POST.get('attendance')
        )
        create_activity(request.user, 'Added a new student record', 'Student')
        return redirect('student_list')
    return render(request, 'core/add_student.html')

@login_required
def edit_student(request, student_id):
    student = StudentRecord.objects.get(id=student_id, user=request.user)
    if request.method == 'POST':
        student.student_name = request.POST.get('student_name')
        student.roll_number = request.POST.get('roll_number')
        student.course = request.POST.get('course')
        student.subject = request.POST.get('subject')
        student.marks = request.POST.get('marks')
        student.attendance = request.POST.get('attendance')
        student.save()
        create_activity(request.user, 'Updated a student record', 'Student')
        return redirect('student_list')
    return render(request, 'core/edit_student.html', {'student': student})

@login_required
def delete_student(request, student_id):
    student = StudentRecord.objects.get(id=student_id, user=request.user)
    create_activity(request.user, f'Deleted student record: {student.student_name}', 'Student')
    student.delete()
    return redirect('student_list')

@login_required
def import_students(request):
    if request.method == 'POST':
        file = request.FILES.get('student_file')
        if not file:
            messages.error(request, 'Please select a file.')
            return redirect('student_list')
        try:
            if file.name.endswith('.csv'):
                df = pd.read_csv(file)
            elif file.name.endswith('.xlsx'):
                df = pd.read_excel(file)
            else:
                messages.error(request, 'Only CSV and Excel files are allowed.')
                return redirect('student_list')

            required_columns = ['student_name', 'roll_number', 'course', 'subject', 'marks', 'attendance']
            for column in required_columns:
                if column not in df.columns:
                    messages.error(request, f'Missing column: {column}')
                    return redirect('student_list')

            count = 0
            for _, row in df.iterrows():
                StudentRecord.objects.create(
                    user=request.user,
                    student_name=row['student_name'],
                    roll_number=row['roll_number'],
                    course=row['course'],
                    subject=row['subject'],
                    marks=int(row['marks']),
                    attendance=int(row['attendance'])
                )
                count += 1

            create_activity(request.user, f'Imported {count} student records', 'Student')
            messages.success(request, f'{count} student records imported successfully.')
        except Exception as e:
            messages.error(request, f'Import failed: {e}')
        return redirect('student_list')
    return redirect('student_list')

@login_required
def export_students_csv(request):
    students = StudentRecord.objects.filter(user=request.user)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="students.csv"'
    writer = csv.writer(response)
    writer.writerow(['Student Name', 'Roll Number', 'Course', 'Subject', 'Marks', 'Attendance'])
    for student in students:
        writer.writerow([student.student_name, student.roll_number, student.course, student.subject, student.marks, student.attendance])
    create_activity(request.user, 'Exported student records as CSV', 'Student')
    return response

@login_required
def export_students_excel(request):
    students = StudentRecord.objects.filter(user=request.user)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Student Records"
    sheet.append(["Student Name", "Roll Number", "Course", "Subject", "Marks", "Attendance"])
    for student in students:
        sheet.append([student.student_name, student.roll_number, student.course, student.subject, student.marks, student.attendance])
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="student_records.xlsx"'
    workbook.save(response)
    create_activity(request.user, "Exported student records as Excel", "Student")
    return response

# --- Business Management ---

@login_required
def business_list(request):
    records = BusinessRecord.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'core/business_list.html', {'records': records})

@login_required
def add_business(request):
    if request.method == 'POST':
        BusinessRecord.objects.create(
            user=request.user,
            product_name=request.POST.get('product_name'),
            customer_name=request.POST.get('customer_name'),
            quantity=request.POST.get('quantity'),
            price=request.POST.get('price'),
            date=request.POST.get('date')
        )
        return redirect('business_list')
    return render(request, 'core/add_business.html')

@login_required
def edit_business(request, id):
    record = BusinessRecord.objects.get(id=id, user=request.user)
    if request.method == 'POST':
        record.product_name = request.POST.get('product_name')
        record.customer_name = request.POST.get('customer_name')
        record.quantity = request.POST.get('quantity')
        record.price = request.POST.get('price')
        record.date = request.POST.get('date')
        record.save()
        return redirect('business_list')
    return render(request, 'core/edit_business.html', {'record': record})

@login_required
def delete_business(request, id):
    BusinessRecord.objects.get(id=id, user=request.user).delete()
    return redirect('business_list')

# --- Hospital Management ---

@login_required
def hospital_list(request):
    query = request.GET.get('q')
    records = HospitalRecord.objects.filter(user=request.user)
    if query:
        records = records.filter(patient_name__icontains=query) | \
                  records.filter(disease__icontains=query) | \
                  records.filter(doctor_name__icontains=query) | \
                  records.filter(status__icontains=query)
    return render(request, 'core/hospital_list.html', {
        'records': records.order_by('-created_at'),
        'query': query
    })

@login_required
def add_hospital(request):
    if request.method == 'POST':
        HospitalRecord.objects.create(
            user=request.user,
            patient_name=request.POST.get('patient_name'),
            age=request.POST.get('age'),
            gender=request.POST.get('gender'),
            disease=request.POST.get('disease'),
            doctor_name=request.POST.get('doctor_name'),
            appointment_date=request.POST.get('appointment_date'),
            status=request.POST.get('status')
        )
        return redirect('hospital_list')
    return render(request, 'core/add_hospital.html')

@login_required
def edit_hospital(request, id):
    record = HospitalRecord.objects.get(id=id, user=request.user)
    if request.method == 'POST':
        record.patient_name = request.POST.get('patient_name')
        record.age = request.POST.get('age')
        record.gender = request.POST.get('gender')
        record.disease = request.POST.get('disease')
        record.doctor_name = request.POST.get('doctor_name')
        record.appointment_date = request.POST.get('appointment_date')
        record.status = request.POST.get('status')
        record.save()
        return redirect('hospital_list')
    return render(request, 'core/edit_hospital.html', {'record': record})

@login_required
def delete_hospital(request, id):
    HospitalRecord.objects.get(id=id, user=request.user).delete()
    return redirect('hospital_list')

# --- General Management ---

@login_required
def general_list(request):
    query = request.GET.get('q')
    records = GeneralRecord.objects.filter(user=request.user)
    if query:
        records = records.filter(title__icontains=query) | \
                  records.filter(category__icontains=query) | \
                  records.filter(description__icontains=query)
    return render(request, 'core/general_list.html', {
        'records': records.order_by('-created_at'),
        'query': query
    })

@login_required
def add_general(request):
    if request.method == 'POST':
        GeneralRecord.objects.create(
            user=request.user,
            title=request.POST.get('title'),
            category=request.POST.get('category'),
            description=request.POST.get('description'),
            value=request.POST.get('value'),
            record_date=request.POST.get('record_date')
        )
        return redirect('general_list')
    return render(request, 'core/add_general.html')

@login_required
def edit_general(request, id):
    record = GeneralRecord.objects.get(id=id, user=request.user)
    if request.method == 'POST':
        record.title = request.POST.get('title')
        record.category = request.POST.get('category')
        record.description = request.POST.get('description')
        record.value = request.POST.get('value')
        record.record_date = request.POST.get('record_date')
        record.save()
        return redirect('general_list')
    return render(request, 'core/edit_general.html', {'record': record})

@login_required
def delete_general(request, id):
    GeneralRecord.objects.get(id=id, user=request.user).delete()
    return redirect('general_list')

# --- Profile and Logs ---

@login_required
def profile_view(request):
    profile = UserProfile.objects.get(user=request.user)
    if request.method == 'POST':
        request.user.first_name = request.POST.get('full_name')
        request.user.email = request.POST.get('email')
        profile.user_type = request.POST.get('user_type')
        request.user.save()
        profile.save()
        create_activity(request.user, 'Updated profile information', 'Profile')
        messages.success(request, 'Profile updated successfully.')
        return redirect('profile')
    return render(request, 'core/profile.html', {'profile': profile})

@login_required
def activity_log(request):
    activities = ActivityLog.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'core/activity_log.html', {'activities': activities})