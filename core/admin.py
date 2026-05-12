from django.contrib import admin
from .models import (
    UserProfile,
    StudentRecord,
    BusinessRecord,
    HospitalRecord,
    GeneralRecord,
    ActivityLog
)


admin.site.register(UserProfile)
admin.site.register(StudentRecord)
admin.site.register(BusinessRecord)
admin.site.register(HospitalRecord)
admin.site.register(GeneralRecord)
admin.site.register(ActivityLog)