
from django.core.management.base import BaseCommand
from django.db.models import Q, Sum, Count, F, Max
from django.conf import settings
from institutions.models import (
    College, CollegeCourse, FeesBifurcation, Degrees, FeeDetails, OriginalCourseFeeAmountType, ProgrammeCertificate,
    FeeOverview, CollegeCourseFeeFeesType, OriginalCourseFeeDuration, CollegeCompare
)
import time
from seo.models import UrlAlias
from institutions.helpers.elastic_helpers import CollegeFeeOverviewCachingHelper
from itertools import groupby
from collections import defaultdict, Counter
from typing import Dict, List, Optional, Tuple, Union, Any
import sys
import os
import logging
from django.db.models import OuterRef, Subquery, Sum
from django.db.models import (
    OuterRef, Subquery, Sum, Max, F, Q, Value, IntegerField
)
from django.db.models import Q, Sum, Case, When, Value, CharField
from django.db.models.functions import Coalesce
from django.db.models import Q
from functools import reduce
import operator
import itertools
from functools import lru_cache 
from institutions.helpers.elastic_helpers import CollegeFeeOverviewCachingHelper
from bs4 import BeautifulSoup
import json
from datetime import datetime
from django.db.models import F, ExpressionWrapper, IntegerField
from cnext_backend.apps.institutions.helpers.common_helper import get_author_details
from institutions.models import ( College, CollegeSubmenuData)
from .constants import FEES_PAGE_META_PATTERN_ID,FEES_SUBMENU_ID

logger = logging.getLogger(__name__)

class FeeOverviewDetails:
    help = 'Fees Content Seeder'
    SESSION_DOMAIN_NAME = f"https://www{settings.SESSION_DOMAIN_NAME}"
    limit = None
    college_ids = None
    college_id = None
    credential = (0 , 'Degree', 1, 'Diploma', 2, 'Certificate')
    study_mode = (1, 'Part Time', 2, 'Full Time', 3, 'Distance', 4, 'Online')
    DEGREE_TYPE_MAPPER = {
            0: 'Offline Degree/Diploma',
            1: 'Online Degree/Diploma',
            2: 'Certificate'
        }
    STUDY_MODE_MAPPING = {
            1: "Part Time",
            2: "Full Time",
            3: "Distance",
            4: "Online"
}
    def format_number_indian(self,number):
        """Format a number according to the Indian numbering system (e.g., 1,00,000)."""
        if number is None or number == "":
            return None
        num_str = str(number)
        if len(num_str) <= 3:
            return num_str 
        last_three = num_str[-3:]
        rest = num_str[:-3]
        rest = ",".join([rest[max(i-2, 0):i] for i in range(len(rest), 0, -2)][::-1])
        return rest + "," + last_three if rest else last_three
    
    def generate_fee_overview_data(self, institute_name):
        return f"""
            {institute_name} fees structure is an amalgamation of various fees components like – tuition fees, hostel fees, caution deposit etc.
            Below mentioned course fees for the entire duration involves all components which may vary based on accommodation availed and specialization chosen by the students.
            The fee payment frequency will depend on the institute whether it is one-time payment or in instalments.
            Fees details are based on the latest data available on careers360.
        """

    def generate_degree_specific(self, institute_name, degree_name, lowest_tuition_fee, highest_tuition_fee):
        if lowest_tuition_fee == highest_tuition_fee or highest_tuition_fee is None or lowest_tuition_fee is None:
            return f"""
            The total fee for {degree_name} at {institute_name} depends on the specialization and mode opted by the students. 
            Below mentioned is the specialization specific tuition fees along with total fees of the course.
            """
        else:
            return f"""
                The total fee for {degree_name} at {institute_name} depends on the specialization and mode opted by the students. 
                The tuition fees ranges from INR {lowest_tuition_fee} to INR {highest_tuition_fee} excluding the other fees elements.
                Below mentioned is the specialization specific tuition fees along with total fees of the course.
                """

    def generate_degree_comparison(self, institute_name):
        return f"""Below mentioned is the fees comparison of {institute_name} with its competitors offering the same degree and specialization."""

    def online_degree_specific(self, institute_name, count_of_online_degree_and_diploma, lowest_fee, highest_fee):
        if lowest_fee == highest_fee or lowest_fee is None or highest_fee is None:
            return f"""The {institute_name} offers {count_of_online_degree_and_diploma} degree and diploma courses in the online mode.
            Below mentioned is the total amount of the course along with the duration."""
        else:
            return f"""The {institute_name} offers {count_of_online_degree_and_diploma} degree and diploma courses in the online mode.
            Below mentioned is the total amount of the course along with the duration.
            The fees ranges from INR {lowest_fee} to INR {highest_fee} depending on the course and duration."""

    def certification_specific(self, institute_name, count_of_online_degree_and_diploma, lowest_fee, highest_fee):
        if lowest_fee == highest_fee or lowest_fee is None or highest_fee is None:
            return f"""The {institute_name} offers {count_of_online_degree_and_diploma} certification courses in the hybrid and online mode.
            Below mentioned is the total amount of the course along with the duration and mode."""
        else:
            return f"""The {institute_name} offers {count_of_online_degree_and_diploma} certification courses in the hybrid and online mode.
            Below mentioned is the total amount of the course along with the duration and mode. 
            The fees ranges from INR {lowest_fee} to INR {highest_fee} depending on the course and duration."""
    
    @lru_cache(maxsize=128)
    def get_institute_url(self,institute_id):
        try:
            return UrlAlias.objects.get(source=f"college/{institute_id}").alias
        except Exception as e:
            print("NO URL ALRIA FOUND",e)
            return None

    def remove_duplicated(self, college):
        try:
            overview = FeeOverview.objects.get(college = college)
            
            seen = set()
            duplicates = []
            fee_details = FeeDetails.objects.filter(fee_overview=overview).order_by('-added_on')  # newest first
            for record in fee_details:
                key = (record.degree_type, record.degree_name)
                if key in seen:
                    duplicates.append(record.id)
                else:
                    seen.add(key)
            if duplicates:
                FeeDetails.objects.filter(id__in=duplicates).delete()
                print(f"Deleted {len(duplicates)} duplicates for FeeOverview ID {overview.id}")
            overview.initial =True
            overview.save()
        except Exception as e:
            return
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno, e)
   

    def generate_text(self, data):
        try:
            institute_name = data.get('college_name')
            institute_id = data.get('college_id')
            institute_url = self.get_institute_url(institute_id)
            institute_name = f"<a href='{self.SESSION_DOMAIN_NAME}/{institute_url}'>{data.get('college_name')}</a>"
            
            college = data.get('college')
            degrees = data.get('degrees')
            print(degrees)
            for degree in degrees:
                degree_name = degree.get('degree_name')
                degree_type = degree.get('degree_type')
                degree_id = degree.get('degree_id')
                courses_count = degree.get('total_courses')

                lowest_fee  = self.format_number_indian(degree.get('lowest_fee'))
                highest_fee  = self.format_number_indian(degree.get('highest_fee'))

                fee_overview = None
                fee_details = None
                fee_comparison = None
                fee_overview = self.generate_fee_overview_data(institute_name)

                if degree_type == "Online Degree/Diploma":
                    fee_details = self.online_degree_specific(
                        institute_name,
                        degree_name,
                        lowest_fee,
                        highest_fee
                    )

                if degree_type == "Offline Degree/Diploma":
                    fee_comparison = f"Below mentioned is the fees comparison of {institute_name} with its competitors offering the same degree and specialization."
                    fee_details = self.generate_degree_specific(
                        institute_name,
                        degree_name,
                        lowest_fee,
                        highest_fee,
                    )

                if degree_type == "Certificate":
                    fee_details = self.certification_specific(
                        institute_name,
                        courses_count,
                        lowest_fee,
                        highest_fee
                    )
                    
                fee_overview_obj,created = FeeOverview.objects.get_or_create(
                    college = college,
                )
                if  created:
                    fee_overview_obj.is_published = True
                    
                if created or not fee_overview_obj.fee_overview:
                    fee_overview_obj.fee_overview = fee_overview
                fee_overview_obj.save()

                fee_details_qs = FeeDetails.objects.filter(
                fee_overview=fee_overview_obj,
                degree_type=degree_type,
                degree_name=degree_name
            )
                if fee_details_qs.count() > 1:
                    last_record = fee_details_qs.latest('id')
                    fee_details_qs.exclude(id=last_record.id).delete()
        
    
    
                fee_details_obj,created_fd = FeeDetails.objects.get_or_create(
                    fee_overview = fee_overview_obj,
                    degree_type = degree_type,
                    degree_name = degree_name
                )
                fee_details_obj.is_published = True

                if created_fd or not fee_details_obj.fee_details:
                    fee_details_obj.fee_details = fee_details
                if created_fd or not fee_details_obj.fee_comparison:
                    fee_details_obj.fee_comparison = fee_comparison
                fee_details_obj.save()
    
                college_submenu_data = CollegeSubmenuData.objects.filter(college_id = institute_id,submenu_id = 1)
                now = datetime.now()
                formatted = now.strftime('%Y-%m-%d %H:%M:%S')

                if college_submenu_data.exists():
                    college_submenu_data = college_submenu_data[0]
                    data = json.loads(college_submenu_data.data)
                    updated_by = data['s1']['last_updated_by']
                    updated_at = data['s1']['last_updated_at']
                    submenu_s1_data = {
                        's1': {
                            'last_updated_by': updated_by,
                            'last_updated_at': formatted
                        }
                    }
                    self.create_update_submenu_data(institute_id,FEES_SUBMENU_ID,submenu_s1_data,'fees')

        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)

    def create_update_submenu_data(self, clg_id, submenu_id, submenu_s1_data, menu_name):
        """
        Creates or updates CollegeSubmenuData entries for a given submenu.
        """
        college_submenu_data = CollegeSubmenuData.objects.filter(college_id = clg_id,submenu_id = 1)

        if college_submenu_data.exists():
            college_submenu_data = college_submenu_data[0]
            data = json.loads(college_submenu_data.data)
            updated_by = data['s1']['last_updated_by']
            updated_at = data['s1']['last_updated_at']
            submenu_s1_data = {
                's1': {
                    'last_updated_by': updated_by,
                    'last_updated_at': updated_at
                }
            }  

        csd_records = CollegeSubmenuData.objects.filter(college_id=clg_id, submenu_id=submenu_id)
        if submenu_s1_data:
            if csd_records.exists():
                current_data = json.loads(csd_records.values('data')[0]['data'])
                current_data['s1'].update({"last_updated_at": submenu_s1_data['s1']['last_updated_at']})
                csd_records.update(
                    data=json.dumps(current_data),
                    updated_by=submenu_s1_data['s1']['last_updated_at']
                    )
            else:
                auth_id = get_author_details(1,submenu_s1_data['s1']['last_updated_by'])
                submenu_s1_data['s1'].update({"last_updated_by": auth_id.get('author_id')})
                CollegeSubmenuData.objects.create(
                    college_id=clg_id, 
                    submenu_id=submenu_id, 
                    data=json.dumps(submenu_s1_data),
                    updated_by=auth_id.get('author_id')
                    )
        return True

    def process_certificate(self, college):

        try:
            institute_id = college.id
            institute_name = college.short_name or college.name
            institute_url = self.get_institute_url(institute_id)
            institute_name = f"<a href='{self.SESSION_DOMAIN_NAME}/{institute_url}'>{institute_name}</a>"
            
            if college.type_of_entity == 1:
                related_colleges = College.objects.filter(
                    entity_reference=college.id,
                    published="published",
                    country_id=1
                )
                colleges_to_process = list(related_colleges) + [college]
            else:
                colleges_to_process = [college]
            
            college_course = dict(
                CollegeCourse.objects.filter(
                    credential=2, college__in=colleges_to_process, status=1, published='published'
                ).values_list('id', 'course_name')
            )
            if not len(college_course):
                return
            course_count = len(college_course)
            results = []
            all_fees = []

            for course_id, course_name in college_course.items():
                certificate = ProgrammeCertificate.objects.filter(course=course_id).values_list(
                    'course__id', 'course_price', 'duration', 'course_currency',
                    'course_type', 'fee', 'currency'
                ).order_by('course_price').first()

                if certificate:
                    course_id, course_price, duration, course_currency, course_type, fee, currency = certificate
                    final_price = course_price or fee
                    if final_price is not None and final_price > 0:
                        all_fees.append(final_price)
                    results.append({
                        'course_id': course_id,
                        'course_name': course_name,
                        'course_price': final_price,
                        'duration': duration,
                        'course_currency': course_currency,
                    })


            lowest_fee = self.format_number_indian(int(min(all_fees))) if all_fees else None
            highest_fee = self.format_number_indian(int(max(all_fees))) if all_fees else None
            fee_overview_obj, created_fo = FeeOverview.objects.get_or_create(college=college)
            if created_fo or not fee_overview_obj.fee_overview:
                fee_overview_obj.fee_overview = self.generate_fee_overview_data(institute_name)
                fee_overview_obj.save()
                
            fee_details_obj, created_fd = FeeDetails.objects.get_or_create(
                fee_overview=fee_overview_obj,
                degree_type="Certificate",
            )
            fee_details_obj.is_published = True
            
            if created_fd or not fee_details_obj.fee_details:
                fee_details_obj.fee_details = self.certification_specific(
                    institute_name, course_count, lowest_fee, highest_fee
                )
            fee_details_obj.fee_comparison = None
            fee_details_obj.save()
            
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno)

    
    def process_online_courses(self, college):
        try:
            institute_id = college.id
            institute_name = college.short_name or college.name
            institute_url = self.get_institute_url(institute_id)
            institute_name = f"<a href='{self.SESSION_DOMAIN_NAME}/{institute_url}'>{institute_name}</a>"
            
            if college.type_of_entity == 1:
                related_colleges = College.objects.filter(
                    entity_reference=college.id,
                    published="published",
                    country_id=1
                )
                colleges_to_process = list(related_colleges) + [college]
            else:
                colleges_to_process = [college]
            
            college_course_qs = CollegeCourse.objects.filter(
                credential__in=[0,1], study_mode = 4, college__in=colleges_to_process, status=1, published='published'
            ).annotate(
                duration_years=ExpressionWrapper(F('course_duration') / 12, output_field=IntegerField())
            ).values_list('id', 'course_name', 'duration_years')
            college_course_dict = {id: {'course_name': course_name, 'course_duration': f"{course_duration} Years"} for id, course_name, course_duration in college_course_qs}
            college_course_ids = list(college_course_dict.keys())
            fees_bifurcation = FeesBifurcation.objects.filter(
                       college_course__in = college_course_ids, category="gn").values_list('college_course__id','total_fees' )
            fees = []
            for course_id, total_fees in fees_bifurcation:
                if course_id in college_course_dict:
                    college_course_dict[course_id]['total_fees'] = total_fees
                    fees.append(total_fees)
            lowest_fee = None
            highest_fee = None
            if len(fees):
                valid_fees = [fee for fee in fees if fee not in (None, 0)]
                if valid_fees:
                    lowest_fee = min(valid_fees)
                    highest_fee = max(valid_fees)
                else:
                    lowest_fee = highest_fee = None
            
            if len(college_course_qs):
                fee_overview_obj, created_fo  = FeeOverview.objects.get_or_create(college=college)
                if created_fo or not fee_overview_obj.fee_overview:
                    fee_overview_obj.fee_overview = self.generate_fee_overview_data(institute_name)
                    fee_overview_obj.save()
                
                fee_details_objs = FeeDetails.objects.filter(fee_overview=fee_overview_obj,degree_type="Online Degree/Diploma")
                if fee_details_objs.count() >= 2:
                    fee_details_to_keep = fee_details_objs.order_by('id').first()
                    fee_details_objs.exclude(id=fee_details_to_keep.id).delete()
        
                fee_details_obj, created_fd = FeeDetails.objects.get_or_create(
                fee_overview=fee_overview_obj,degree_type="Online Degree/Diploma")
                
                fee_details_obj.is_published = True
                if created_fd or not fee_details_obj.fee_details:
                    fee_details_obj.fee_details = self.online_degree_specific(
                        institute_name, len(college_course_qs), lowest_fee, highest_fee)
                fee_details_obj.fee_comparison = None
                fee_details_obj.save()

        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)

    def  process_college(self):
        colleges = []
        condition_applied = False
        if self.limit:
            colleges = College.objects.filter(published="published")[:self.limit]
            condition_applied = True
            
        if self.college_ids:
            colleges = College.objects.filter(id__in = self.college_ids, published="published")
            condition_applied = True
            
        if self.college_id:
            colleges = College.objects.filter(id = self.college_id, published="published")
            condition_applied = True
        
        if self.university:
            colleges = College.objects.filter(published='published',status=1, type_of_entity=1)
            condition_applied = True
            print("-------------------------------------------------")
            print("##### FEE DB HELPER STARTED FOR UNIVERSITY ######")
            print("-------------------------------------------------")
        
        
            
            
        if not condition_applied:
            colleges = College.objects.filter(published="published")
                    

        colleges = colleges.filter(country_id = 1)
        if self.order_by:
            colleges = colleges.order_by('pk')
        else:
            colleges = colleges.order_by('-pk')
        
        for college in colleges:
            print(f"Fee Overview Creation Started {college.name}")
            if not self.get_institute_url(college.id):
                continue
            has_valid_fees = self.check_college_has_valid_fees(college.id)
            print(has_valid_fees,"has_valid_fees")
            if not has_valid_fees:
                print(f"Skipping URL alias creation for fees of college {college.id} {college.name} - no valid fees found")
                continue
            credential = (0 , 'Degree', 1, 'Diploma', 2, 'Certificate')
            study_mode = (1, 'Part Time', 2, 'Full Time', 3, 'Distance', 4, 'Online')
            DEGREE_TYPE_MAPPER = {
                    0: 'Offline Degree/Diploma',
                    1: 'Online Degree/Diploma',
                    2: 'Certificate'
                }
            
            if college.type_of_entity == 1:
                related_colleges = College.objects.filter(
                    entity_reference=college.id,
                    published="published",
                    country_id=1
                )
                colleges_to_process = list(related_colleges) + [college]
            else:
                colleges_to_process = [college]
            
            try:
                #print(f"Dumping Data for {college.name} on SQL!")
                print("#########")
                print("These are the colleges ->",colleges_to_process)
                print("#########")
                courses = CollegeCourse.objects.filter(
                    credential__in = [0,1], study_mode__in = [1,2],college__in=colleges_to_process, status =True).select_related('degree').prefetch_related('fee_details')
                
                fees_dict = (FeesBifurcation.objects.filter(college_course__in=courses, category="gn").values('college_course_id').annotate(total_fees=Sum('total_fees')))		
                print(fees_dict,"fees_dict")
                print("----->>>>")
                print("courses", courses)
                print("----->>>>")
                
                degree_map = defaultdict(lambda: {
                    "degree_name": "",
                    "degree_id": None,
                    "degree_type": "",
                    "courses": [],
                    "fees": [],  
                    "lowest_fee": None,
                    "highest_fee": None
                })
                
                fees_mapping = {item['college_course_id']: item['total_fees'] for item in fees_dict}
                print(fees_mapping,"fees_mapping")
    
                course_list = []  
                for course in courses:
                    print(course.course_name, course.degree.name, course.credential)
                    degree = course.degree
                    course_fee = fees_mapping.get(course.id, 0)
                    course_data = {
                    "course_id": course.id,
                    "course_name": course.course_name,
                    "course_fee": course_fee
                    }
                    degree_info = degree_map[degree.id]
                    degree_info.update({
                            "degree_name": degree.name,
                            "degree_id": degree.id,
                            "degree_type": "Offline Degree/Diploma"
                        })
                    degree_info["courses"].append(course_data)
                    degree_info["fees"].append(course_fee)
                
                sort_key = lambda x: (x["course_fee"] is None, x["course_fee"] or 0)
                college_courses_sorted = sorted(course_list, key=sort_key, reverse=True)

                for degree in degree_map.values():
                    fees = [fee for fee in degree["fees"] if fee]
                    if fees:
                        degree["lowest_fee"] = min(fees)
                        degree["highest_fee"] = max(fees)
                    degree["courses"] = sorted(degree["courses"], key=sort_key, reverse=True)
                    degree["total_courses"] = len(degree["courses"])
                    del degree["fees"]

                college_data = {
                    "college_name": college.short_name or college.name,
                    "college_id": college.id,
                    "college": college,
                    "college_courses": college_courses_sorted,
                    "degrees": list(degree_map.values())
                }
                from django.db.models.signals import post_save
                from institutions.signals import fee_url_alias_creation
                post_save.disconnect(fee_url_alias_creation, sender=FeeOverview)

                self.process_online_courses(college)
                self.process_certificate(college)
                self.generate_text(college_data)
                self.remove_duplicated(college)

                fee_overview = FeeOverview.objects.get(college=college)
                fee_overview.initial = True
                fee_overview.save(update_fields=['initial'])
                try:
                    print(f"Dump Completed for {college.name} on SQL!")
                finally:
                    post_save.connect(fee_url_alias_creation, sender=FeeOverview)
                    fee_url_alias_creation(sender=FeeOverview, instance=fee_overview, created=False)
                                
                print(f"Dump Completed for {college.name} on SQL!")
            except Exception as e:
                exc_type, exc_obj, exc_tb = sys.exc_info()
                fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
                print(exc_type, fname, exc_tb.tb_lineno,e)


    def __init__(self,*args, **kwargs):
        self.limit = kwargs.get('limit')
        self.college_id = kwargs.get('college_id')
        self.college_ids = kwargs.get('college_ids')
        self.university = kwargs.get('u')
        self.order_by = kwargs.get('o')

    def check_college_has_valid_fees(self, college):
        """Check if the college has any courses with valid fees (including offline, online, certificate, hostel, admission fees)"""
        try:
            # Check for offline courses with fees
            offline_courses = CollegeCourse.objects.filter(
                college=college,
                credential__in=[0, 1],
                study_mode__in = [1,2],  # Degree/Diploma
                status=1,
                published='published',
                degree__published = "published",
            )
            print(offline_courses,"offline_courses")
            
            # Check if any of these courses have fees in FeesBifurcation
            has_offline_fees = FeesBifurcation.objects.filter(
                college_course__in=offline_courses,
                category="gn",
                total_fees__gt=0
            ).exists()
            print(has_offline_fees,"has_offline_fees")
            
            if has_offline_fees:
                return True

            online_courses = CollegeCourse.objects.filter(
                college=college,
                credential__in=[0,1],
                study_mode__in = [4],
                status=1,
                published='published',
                degree__published = "published",
            )

            has_online_fees = FeesBifurcation.objects.filter(
                college_course__in=online_courses,
                category="gn",
                total_fees__gt=0
            ).exists()

            if has_online_fees:
                return True

            return False
            
        except Exception as e:
            print(f"Error checking valid fees for college {college.id}: {e}")
            return False

    # def handle(self, *args, **options):
    #     print("Command options >",options,"\n")        
    #     self.limit = options.get("limit")
    #     self.college_id = options.get("college_id")
    #     self.college_ids = options.get("college_ids")
    #     self.process_college()
    #     print("Colleges Fees Processed :)")