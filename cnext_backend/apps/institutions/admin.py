from django.contrib import admin
from institutions.models import College, CollegeCourse

# Register your models here.
class CollegeAdmin(admin.ModelAdmin):
    model = College


admin.site.register(College,CollegeAdmin)
admin.site.register(CollegeCourse)

