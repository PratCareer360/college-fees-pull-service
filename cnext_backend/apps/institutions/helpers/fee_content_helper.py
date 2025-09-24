import math
from django.core.management.base import BaseCommand
from django.db.models import Q, Sum, Count, F, Max
from django.conf import settings
from .constants import FEES_PAGE_META_PATTERN_ID
from institutions.models import (
    College, CollegeCourse, FeeContentCreated, FeesBifurcation, Degrees, FeeDetails, OriginalCourseFeeAmountType, ProgrammeCertificate,
    FeeOverview, CollegeCourseFeeFeesType, OriginalCourseFeeDuration, CollegeCompare
)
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
from django.db import transaction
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

logger = logging.getLogger(__name__)


class CollegeFees:
    """Handles college fee calculations and data generation."""
    
    FEE_CATEGORIES = ["institute_fee", "hostel_fee"]
    FEE_TYPES = ["tuition fees", "mess deposit", "mess charges"]
    SESSION_DOMAIN_NAME = f"{settings.SESSION_DOMAIN_NAME}"
    
    DEGREE_TYPE_MAPPER = {
        0: 'Offline Degree/Diploma',
        1: 'Online Degree/Diploma',
        2: 'Certificate'
    }
    
    def __init__(self,*args, **kwargs):
        self.limit = kwargs.get('limit')
        self.college_id = kwargs.get('college_id')
        self.college_ids = kwargs.get('college_ids')
        self.greater = kwargs.get('greater')
        self.university = kwargs.get('u')
        self.order_by = kwargs.get('o')
        
        
    def format_number_indian(self, number: Union[float, str, None]) -> Optional[str]:
        """Format numbers to Indian notation (L for lakhs, C for crores, K for thousands)."""

        
        if number is None or number == "" or number == 0 or number == "None" or number == "none":
            return None
    
        if type(number) == str and  'None' in str(number):
            return None
        
        try:
            # If it's already a string that ends with L, C, or K, return as is
            if isinstance(number, str) and any(number.endswith(suffix) for suffix in ['L', 'C', 'K']):
                return number
                
            # Convert to number if it's a string
            num = float(number) if isinstance(number, str) else number
            return self.fee_range_converter(num, num)
        except (ValueError, TypeError):
            return str(number)
     
    def get_min_max_fee(self , fees:List):
        try:
            filtered_list = [x for x in fees if x not in (0, None) and x > 0] 
            if not len(filtered_list):
                return None
            min_fee = min(filtered_list)
            max_fee = max(filtered_list)
            if (max_fee - min_fee) < 1000:
                min_fee = max_fee
            return self.fee_range_converter(min_fee, max_fee)
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
            return None
    
    def convert_to_scale(self,amount,to_add_rupee_sign=True):
        if not amount:
            return None
        try:
            if amount >= 10000000:  # Crore
                amount= f"{amount / 10000000:.2f} C"
            elif amount >= 100000:  # Lakh
                amount= f"{amount / 100000:.2f} L"
            elif amount >= 1000:  # Thousand
                amount= f"{amount / 1000:.2f} K"
            else:
                amount =f"{amount:.2f}"     
            if to_add_rupee_sign:
                return f"₹ {amount}"   
            return amount
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
            return None

    def fee_range_converter(self, min_fee: float, max_fee: float) -> str:
        try:
            """Convert fee range to human-readable format with appropriate scale (C, L, K)."""
            if min_fee == max_fee:
            
                return self.convert_to_scale(min_fee)

            min_fee_str = self.convert_to_scale(min_fee,False)
            max_fee_str = self.convert_to_scale(max_fee,False)
            return f"₹ {min_fee_str} - {max_fee_str}"
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)

    def get_compare_colleges(self, college_id: int, degree_id: int, **kwargs) -> Optional[Dict]:
        """Get colleges to compare with the current college for a given degree."""
        try:
            # Get colleges that are compared with this college
            colleges_compared = CollegeCompare.objects.filter(college_1=college_id)
            
            # Extract colleges from different comparison fields
            list_1 = colleges_compared.filter(college_2__isnull=False).values(college=F("college_2")).annotate(count=Count("college_2"))
            list_2 = colleges_compared.filter(college_3__isnull=False).values(college=F("college_3")).annotate(count=Count("college_3"))
            list_3 = colleges_compared.filter(college_4__isnull=False).values(college=F("college_4")).annotate(count=Count("college_4"))
            
            # Combine all comparison lists
            final_list = list_1.union(list_2, list_3, all=True)
            final_list = list(final_list.values_list('college', 'count'))
            final_list = sorted(final_list, key=lambda k: k[0])
            
            # Group by college
            colleges = []
            for key, group in groupby(final_list, key=lambda x: x[0]):
                group_count = sum(r[1] for r in group)
                colleges.append((key, group_count))
            
            # Sort by comparison count
            colleges = sorted(colleges, key=lambda k: k[1], reverse=True)
            
            # Find most common branch for these colleges with this degree
            college_ids = [c[0] for c in colleges]
            branch_counts = Counter(
                CollegeCourse.objects.filter(
                    college_id__in=college_ids, 
                    degree_id=degree_id, 
                    status=1, 
                    published='published'
                ).values_list('branch_id', flat=True)
            )
            
            if not branch_counts:
                return None
                
            most_common_branch = branch_counts.most_common(1)[0][0]
            
            # Get a course from these colleges to use as reference
            selected_course = (
                CollegeCourse.objects.filter(
                    college_id__in=college_ids,
                    degree_id=degree_id, 
                    status=1, 
                    published='published',
                    branch_id=most_common_branch
                )
                .select_related('college')
                .first()
            )
            
            if not selected_course:
                return None
                
            selected_course_id = selected_course.id
            detail = [
                selected_course.course_name, 
                selected_course.branch_id,
                selected_course.degree_domain, 
                selected_course.degree_id,
                selected_course.study_mode, 
                selected_course.level
            ]
            
            # Find comparable colleges with similar courses
            comparable_colleges = []
            count = 0
            
            for college_id_count in colleges:
                college_id_to_compare = college_id_count[0]
                try:
                    course = (
                        CollegeCourse.objects.filter(
                            college_id=college_id_to_compare, 
                            degree_id=degree_id, 
                            status=1, 
                            published='published',
                            branch_id=most_common_branch, 
                            degree_domain=detail[2], 
                            study_mode=detail[4], 
                            level=detail[5]
                        )
                        .values_list('id', 'course_name')
                        .first()
                    )
                    
                    if course:
                        comparable_colleges.append((college_id_to_compare, course[0], course[1]))
                        count += 1
                        
                    if count >= 5:
                        break
                except Exception:
                    continue
            
            # If we don't have enough colleges, add more
            if count < 4:
                additional_colleges = (
                    CollegeCourse.objects.filter(
                        degree_id=degree_id, 
                        status=1, 
                        published='published', 
                        branch_id=most_common_branch
                    )
                    .exclude(college_id=college_id)
                    [:5 - count]
                )
                
                for course in additional_colleges:
                    comparable_colleges.append((course.college_id, course.id, course.course_name))
                    count += 1
                    if count >= 4:
                        break
            
            # Prepare result
            context = {}
            
            if comparable_colleges:
                college_ids_to_fetch = [c[0] for c in comparable_colleges] + [college_id]
                college_names = dict(
                    College.objects.filter(id__in=college_ids_to_fetch)
                    .values_list('id', 'name')
                )
            else:
                college_names = dict(
                    College.objects.filter(id=college_id)
                    .values_list('id', 'name')
                )
            
            main_college_name = college_names.get(college_id, "Unknown College")
            
            context['main_college_name'] = main_college_name
            context['course_name'] = detail[0]
            context['colleges'] = []
            
            for compare_college_id, compare_course_id, compare_course_name in comparable_colleges:
                if int(compare_college_id) != int(college_id):
                    temp = {
                        'college_id': compare_college_id,
                        'college_name': college_names.get(compare_college_id, "Unknown College"),
                        'course_name': compare_course_name,
                        'url': f'https://www{self.SESSION_DOMAIN_NAME}/compare-colleges?college={college_id}-{compare_college_id}&course={selected_course_id}-{compare_course_id}'
                    }
                    context['colleges'].append(temp)
            
            return context
            
        except Exception as e:
            logger.error(f"Error getting comparable colleges: {e}", exc_info=True)
            return None
        
    
    def remove_degree_with_fee_range_null(self ,table):
        final_table = []
        fee_fields = [
            'fees_range', 'tution_fee', 'hostel_fee', 'tution_fees',
            'total_fees', 'hostel_fees', 'fees'
        ]
        for table in table:
            for field in fee_fields: 
                if table.get(field):
                    final_table.append(table)
        return final_table
    
    def clean_fee_comparison(self , fee_comparison, college_id = None):
        try:
            is_fee_available = False
            if fee_comparison and fee_comparison.get('table'):
                for t in fee_comparison.get('table'):
                    if t.get('tution_fees') or t.get('hostel_fee'):
                        is_fee_available = True
            if is_fee_available:
                return fee_comparison
            return None
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
    
    def remove_fee_section(self , fee_sections, valid_degree, college_id =None):
        try:
            updated_fee_sections = []
            for fee_section in fee_sections:    
                if fee_section and fee_section.get('degree_id') in valid_degree:
                    print("Yes its a valid degree ",fee_section.get('degree_id'),valid_degree )
                    updated_fee_sections.append(fee_section)
                if isinstance(fee_section, dict):
                    if fee_section.get('fee_comparison'):
                        fee_section['fee_comparison'] = self.clean_fee_comparison(fee_section['fee_comparison'],college_id)
                    
            return updated_fee_sections
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
        return fee_sections
                
    
    def check_null_for_online_and_certificate(self, fee_sections):
        valid_degree = []
        for fee_section in fee_sections:
            degree_id = fee_section.get('degree_id')
            tables = (fee_section.get('fee_details') or {}).get('table') or []  # Ensure it's iterable
            if degree_id in (-1, -5):
                for table in tables:
                    if table.get('fees'):
                        valid_degree.append(degree_id)
                        break  # Avoid appending multiple times for the same degree
        return valid_degree
    
    
    def cleanFeeSections(self, fee_sections,college_id = None):
        valid_degree = []
        fee_fields = [
            'fees_range', 'tution_fee', 'hostel_fee', 'tution_fees',
            'total_fees', 'hostel_fees', 'fees'
        ]
        updated_fee_sections = []
        for fee_section in fee_sections:
            if isinstance(fee_section, dict):
                if fee_section.get('fee_comparison'):
                    fee_section['fee_comparison'] = self.clean_fee_comparison(fee_section['fee_comparison'],college_id)
        
            tables = (fee_section.get('fee_details') or {}).get('table') or []
            for table in tables:
                for fee_field in fee_fields:
                    if table.get(fee_field):
                        updated_fee_sections.append(fee_section)
                        valid_degree.append(fee_section.get('degree_id'))
            
                
                        
        return updated_fee_sections, valid_degree
    
    def filterCoursesWithoutFees(self, data, college_id):
        #from .data_dump import fee_sections
        try:
            is_fee_available = False
            fee_sections = data.get("fee_section", [])
            fee_overview = data.get("fee_overview", {})
            fee_overview_degree = data.get('fee_overview') 
            updated_fee_sections,valid_degree = self.cleanFeeSections(fee_sections, college_id)
            data['fee_section'] = updated_fee_sections
            # data['fee_section '] = updated_fee_sections
            if fee_overview and len(fee_overview):
                updated_tables = []
                tables = fee_overview.get('table') or []
                for table in tables:
                    if table.get('degree_id') in valid_degree:
                        updated_tables.append(table)
                data['fee_overview']['table'] = updated_tables
        

            for fee_section in data.get('fee_section',[]):
                fee_details = fee_section.get('fee_details', {})
                fee_comparison = fee_section.get('fee_comparison', {})
                if fee_details:
                    fee_details['table'] = [
                        table for table in fee_details.get('table', [])
                        if table.get('tution_fees') or table.get('total_fees') or table.get('fees')
                    ]
                    for table in fee_details['table']:
                        if table.get('tution_fees') or table.get('total_fees'):
                            is_fee_available = True
                            
                if fee_comparison:
                    fee_comparison['table'] = [
                        table for table in fee_comparison.get('table', [])
                        if (table.get('tution_fees') or table.get('hostel_fee'))
                    ]
                    
                    if len(fee_comparison):
                        college = College.objects.get(id = college_id)
                        existing_ids = {entry.get('college_id') for entry in fee_comparison['table']}
                        if college.id not in existing_ids:
                            fee_comparison['table'].insert(0, { 
                            "college_id": college.id,
                            "college_name": college.short_name or college.name,
                            "tution_fees": None,
                            "hostel_fee": None,
                            "compare": None
                        })
                    else:
                        data['fee_comparison'] = None

                        

                        
                    
            if not is_fee_available:
                urls_alias = UrlAlias.objects.filter(source = f"college/{college_id}/fees").update(
                    status = 0, status_code = 404)
                return None

            return data
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
            return None
            
    
    def deduplicate_fee_section(self,data):
        try:
            """
            Removes duplicate entries by degree_id in 'fee_section' of the provided data dict.
            Keeps the first occurrence of each unique degree_id.
            """
            fee_section = data.get("fee_section", [])
            seen = set()
            unique_section = []
            is_all_fee_null = True

            for item in fee_section:
                degree_id = item.get("degree_id")
                if degree_id is None:
                    continue
                if degree_id not in seen:
                    seen.add(degree_id)
                    unique_section.append(item)
            data["fee_section"] = unique_section
            return data    
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno)
            return data
    
    def dump_data_to_json(self , data, college_id):
        os.makedirs('dumps', exist_ok=True)
        file_path = os.path.join('dumps', f'{college_id}_data.json')
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        
    def dump_data_to_elastic(self,data, college_id, max_chunk_size=45 * 1024 * 1024):
        try:
            data = self.filterCoursesWithoutFees(data, college_id)
            if not data:
                print(f"No valid fee data found in dump_data_to_elastic for college {college_id}, skipping URL alias creation")
                return None
            college = College.objects.get(id=college_id)
            if not self.check_college_has_valid_fees(college):
                print(f"College {college_id} doesn't meet requirements for fees page (no valid courses+fees)")
                UrlAlias.objects.filter(source = f"college/{college_id}/fees").update(
                    status = 0, status_code = 404)
                return None


            data = self.deduplicate_fee_section(data)

            # Check if any valid fees exist
            has_valid_fees = any(
                table.get('tution_fees') or table.get('total_fees') or table.get('fees')
                for section in data.get('fee_section', [])
                for table in section.get('fee_details', {}).get('table', [])
            )
            if not has_valid_fees:
                print(f"No valid fees found for college {college_id}, skipping URL alias creation")
                return None
            college_fee_overview = CollegeFeeOverviewCachingHelper()
            heading_list = self.h2_generator(data)
            data['heading_list'] = heading_list
            data_size = len(json.dumps(data).encode('utf-8'))

            if data_size > max_chunk_size:
                print(f"Large payload detected ({data_size/1024/1024:.2f}MB), splitting into chunks...")

                fee_sections = data.get('fee_section', [])
                if not fee_sections:
                    return None

                avg_section_size = data_size / max(len(fee_sections), 1)
                sections_per_chunk = max(1, int(max_chunk_size // avg_section_size))

                total_chunks = math.ceil(len(fee_sections) / sections_per_chunk)
                print(f"Splitting {len(fee_sections)} fee sections into {total_chunks} chunks")

                # Get existing ES data
                existing_data = college_fee_overview._get_college_from_es_by_key(college_id) or {}
                base_data = {
                    'fee_overview': data.get('fee_overview') or existing_data.get('fee_overview'),
                    'fee_section': [],
                    'hostel_fee_details': data.get('hostel_fee_details') or existing_data.get('hostel_fee_details'),
                    'heading_list': heading_list   
                }

                for idx in range(0, len(fee_sections), sections_per_chunk):
                    chunk = fee_sections[idx: idx + sections_per_chunk]
                    chunk_data = base_data.copy()
                    chunk_data['fee_section'] = chunk
                    college_fee_overview._create_or_update_college_from_es_by_key(
                        college_id, chunk_data
                    )
                    print(f"Chunk {idx//sections_per_chunk + 1}/{total_chunks} sent for college {college_id}")

            else:
                # Normal case (single-shot)
                college_fee_overview._create_or_update_college_from_es_by_key(
                    college_id, data
                )

            print(f"Data Dump on Elastic Success for College id : {college_id}")
            try:
                fee_content_created, _ = FeeContentCreated.objects.get_or_create(college_id=college_id)
                fee_content_created.is_created = True
                fee_content_created.save()
            except Exception as e:
                print(e)
        except Exception as e:
            logger.error(f"Dump Failed for College {college_id}: {e}", exc_info=True)
            return None

    def h2_generator(self, data):
        from .college_helper import id_insertor,h2_extractor
        heading_list = []
        for key, value in data.items():
            if key == 'fee_overview' and value:
                data[key]['text'] = id_insertor(data[key]['text'])
                heading_list.append({
                    'tag': 'h2',
                    'id': value.get('title')
                })
                heading_list += h2_extractor(value.get('text'))

            elif key == 'fee_section':
                for section in value: 
                    fee_details = section.get('fee_details')
                    if fee_details and fee_details.get('text') and fee_details.get('title'):
                        fee_details['text'] = id_insertor(fee_details['text'])
                        heading_list.append({
                            'tag': 'h2',
                            'id': fee_details['title'],
                        })
                        heading_list += h2_extractor(fee_details['text'])

                    fee_comparison = section.get('fee_comparison')
                    if fee_comparison and fee_comparison.get('text') and fee_comparison.get('title'):
                        fee_comparison['text'] = id_insertor(fee_comparison['text'])
                        heading_list.append({
                            'tag': 'h3',
                            'id': fee_comparison['title'],
                        })
                        heading_list += h2_extractor(fee_comparison['text'])
        return heading_list
    
    def html_text_corrector_1(self, html):
        try:
            import re
            cleaned_html = re.sub(
                r'<p[^>]*>Powered by <a[^>]*>Froala Editor</a></p>',
                '',
                html,
                flags=re.IGNORECASE
            )
            return cleaned_html
        except Exception as e:
            return html
       
    def html_text_corrector_2(self, html):
        try:
            soup = BeautifulSoup(html, 'html.parser')
            for p in soup.find_all('p'):
                if 'froala.com/wysiwyg-editor' in p.decode_contents():
                    p.decompose()

            cleaned_html = str(soup)
            return cleaned_html
        except Exception as e:
            return html

    def html_text_corrector_3(self, html):
        try:
            soup = BeautifulSoup(html, 'html.parser')
            for p_tag in soup.find_all('p', attrs={'data-f-id': 'pbf'}):
                p_tag.decompose()
                
            cleaned_html = str(soup)
            return cleaned_html
        except Exception as e:
            return html 

            
    def html_text_corrector(self , html):
        html = self.html_text_corrector_1(html)
        html = self.html_text_corrector_2(html)
        html = self.html_text_corrector_3(html)
        
        return html
        
        
    # def insert_certificates_and_courses(self,sorted_fee_section, certificates=None, online_courses=None):
    #     result = sorted_fee_section.copy()
    #     inserts = [item for item in (certificates, online_courses) if item is not None]
    #     if inserts:
    #         insert_index = min(3, len(result))  
    #         for i, item in enumerate(inserts):
    #             result.insert(insert_index + i, item)
    #     return result
    
    def insert_certificates_and_courses(self, sorted_fee_section, certificates=None, online_courses=None):
        result = sorted_fee_section.copy()
        inserts = [item for item in (certificates, online_courses) if item is not None]
        result.extend(inserts)
        return result
    
    def check_all_null_fees(self, courses: List[Dict]) -> bool:
        for course in courses:
            if course.get('tution_fee') or course.get('course_fee'):
                return True
        return False

    def generate_data(self, data: Dict, college, session=2025) -> Dict:
        try:
            fees_dict = self.get_tution_and_hostel_fee(data)
            college_hostel_fees = fees_dict.get('hostel_fees',0)
            college_tution_fees = fees_dict.get('tution_fees',0)
            degree_tuition_fees = {}
            degree_course_fees = {}
            degree_hostel_fees = {}
            degree_hostel_details = {}
            for degree_id, degree_info in data.items():
                tuition_fees = [course['tution_fee'] for course in degree_info['courses'] if course.get('tution_fee') is not None]
                hostel_fees = [course['hostel_fee'] for course in degree_info['courses'] if course.get('hostel_fee') is not None]

                course_hostel_details = [
                {
                    'course_id': course['course_id'],
                    'course_name': course['course_name'],
                    'hostel_fee': course.get('hostel_fee'),
                    'formatted_hostel_fee': self.format_number_indian(course.get('hostel_fee'))
                }
                for course in degree_info['courses']
            ]
            
                valid_hostel_fees = [h for h in hostel_fees if h is not None and h > 0]
                if valid_hostel_fees:
                    min_hostel = min(valid_hostel_fees)
                    max_hostel = max(valid_hostel_fees)
                    hostel_range = self.fee_range_converter(min_hostel, max_hostel)
                else:
                    hostel_range = None
                    
                degree_hostel_details[degree_id] = {
                    'courses': course_hostel_details,
                    'hostel_fee_range': hostel_range,
                    'min_hostel_fee': min(valid_hostel_fees) if valid_hostel_fees else None,
                    'max_hostel_fee': max(valid_hostel_fees) if valid_hostel_fees else None
                }

                if tuition_fees:
                    degree_tuition_fees[degree_id] = self.get_min_max_fee(tuition_fees)
                else:
                    degree_tuition_fees[degree_id] = college_tution_fees
                if hostel_fees:
                    degree_hostel_fees[degree_id] = self.get_min_max_fee(hostel_fees)
                else:
                    degree_hostel_fees[degree_id] = college_hostel_fees


            institute_name = college.short_name or college.name
            institute_id = college.id
            fee_overview_obj = None     
            try:
                fee_overview_obj = FeeOverview.objects.get(college=college)
            except FeeOverview.DoesNotExist:
                print(f"FeeOverview not found for college {college.id}")

            fee_overview_published = fee_overview_obj.is_published if fee_overview_obj else False
            fee_overview_text =  self.html_text_corrector(fee_overview_obj.fee_overview) if fee_overview_obj else ""
            fee_overview_title = f"{institute_name} Fee Structure"
            header = ["Course", "Total Tution Fees"]
            fee_overview_table = []
            degree_names = {}
            
            for key , value in data.items():
                fee_overview_table.append({
                    'degree_id' : value['degree_id'],
                    'degree_name' : value['degree_name'],
                    'course_count' : len(value['courses']),
                    'fees_range' : value['course_fee'],
                    'actual_fee' : value['actual_fee'],
                    'url' : value['url']
                })
            fee_overview_table = sorted(
                fee_overview_table, 
                key=lambda x: x.get('actual_fee') or 0, 
                reverse=True
            )
            for fot in fee_overview_table:
                degree_names[fot['degree_name']] = fot['degree_id']


            degree_order = [entry['degree_id'] for entry in fee_overview_table]

            fee_section = []                
            source_urls = self.generate_url_alias_for_degree(college, degree_order)
            if fee_overview_obj:
                for fee_detail in fee_overview_obj.fee_details.all():
                    degree_name = fee_detail.degree_name
                    degree_id  = degree_names.get(degree_name)

                    if not degree_id:
                        continue
                    
                    if not fee_detail.is_published:
                        continue
                    
                    degree_type =  fee_detail.degree_type
                    fee_detail_text =  self.html_text_corrector(fee_detail.fee_details)
                    fee_comparison_text =  self.html_text_corrector(fee_detail.fee_comparison)
                    fee_detail_title = f"{institute_name} {degree_name} Fees {session if session else ''}"
                    fee_comparison_title = f"{institute_name} {degree_name} Fee Comparison"
                    is_published = fee_detail.is_published
                    
                    
                    fee_details_table = []
                    fee_comparison_table = []
                    fee_comparison = {}
                    _header = []
                    course_count = 0
                    
                    if degree_type != "Certificate":
                        _header = ["Courses", "Tuition Fees", "Total Fees"]
                        courses_sorted = sorted(
                            data[degree_id]['courses'],
                            key=lambda x: x['course_fee'],
                            reverse=True
                        )
                        all_null_fees = self.check_all_null_fees(data[degree_id]['courses'])
                        for course in  courses_sorted:
                            
                            course_count += 1
                            fee_details_table.append({
                                'course_id' : course['course_id'],
                                'course_name' : course['course_name'],
                                'tution_fees' : self.format_number_indian(course['tution_fee']),
                                'total_fees' : self.format_number_indian(course['course_fee']),
                                'url' : course['url'],
                                'published' : course['published'],
                                'status' :  course['status'],
                                'degree_type': degree_type,
                            })
                            fee_comparison = {
                                'title' : fee_comparison_title,
                                'text' : fee_comparison_text,
                                'header'  : ['Colleges', 'Tution Fees', 'Hostel Fees'],
                                'table' : fee_comparison_table
                            }
                        current_degree_tuition = degree_tuition_fees.get(degree_id, college_tution_fees)
                        current_degree_hostel = degree_hostel_fees.get(degree_id, college_hostel_fees)


                        # if not data.get(degree_id) or 'compared' not in data[degree_id]:
                        #     continue
                        if degree_id in data and data[degree_id].get('compared'):
                            for compare in data[degree_id].get('compared'):
                                compared_college_data = self.process_college_query(compare['college_id'])
                                compared_fees = self.get_tution_and_hostel_fee(compared_college_data, degree_id)
                                if compared_fees['tution_fees'] or compared_fees.get('hostel_fee', 0) or compared_fees.get('hostel_fees', 0):
                                    fee_comparison_table.append({
                                        'college_id' : compare['college_id'],
                                        'college_name' : compare['college_name'],
                                        'tution_fees' : compared_fees['tution_fees'],
                                        'hostel_fee' : compared_fees.get('hostel_fee', 0) or compared_fees.get('hostel_fees', 0),
                                        'compare' : compare['compare']
                                    })
                            if len(fee_comparison_table):
                                fee_comparison_table.insert(0, {
                                'college_id': institute_id,
                                'college_name': college.short_name or college.name,
                                'tution_fees': current_degree_tuition,
                                'hostel_fee': current_degree_hostel,
                                'compare': None
                            })
                            
                        else:
                            fee_comparison = None

                    else:
                        _header = ["Courses", "Fees", "Duration"]
                        fee_details_table.append({
                                'course_id' : course['course_id'],
                                'course_name' : course['course_name'],
                                'tution_fees' : course['tution_fee'],
                                'total_fees' : course['course_fee'],
                                'url' : course['url'],
                                "duration" : course['duration'],
                                'published' : course['published'],
                                'status' :  course['status'],
                                'degree_type': degree_type,
                            })
                    
                    source = source_urls.get(degree_id)
                    if source:
                        source = source.get('url')
                    if course_count < 5:
                        source = None
                    fee_details = {
                        'title' : fee_detail_title,
                        'view_all_courses' :source,
                        'text' : fee_detail_text,
                        'header' : _header,
                        'table' : fee_details_table,
                        'course_counter' : len(fee_details_table),
                        'is_published' : is_published,
                        'fees_structure': all_null_fees
                    }
                    fee_section.append({
                        'degree_name' : degree_name,
                        'degree_id' : degree_id,
                        'degree_type' : degree_type,
                        'fee_details' : fee_details,
                        'fee_comparison' : fee_comparison
                    })

            # print(fee_section)
            sorted_fee_section = sorted(
                    fee_section,
                    key=lambda x: x.get('fee_details', {}).get('course_counter', 0),
                    reverse=True
                )
            # print(sorted_fee_section)
            certificates = self.process_certificate(college)
            online_courses = self.process_online_course(college)
            sorted_fee_section = self.insert_certificates_and_courses(
                sorted_fee_section=sorted_fee_section,
                certificates=certificates,
                online_courses=online_courses)
            print("Sorting Completed and Items Injected")
            
            fee_overview_dict = None
            only_online = all(section.get("degree_type") == "Online Degrees" for section in sorted_fee_section)
            fee_overview_dict = {
                'title' : fee_overview_title,
                'text' : fee_overview_text, 
                'header' : header,
                'table' : fee_overview_table,
                'is_published' : fee_overview_published
            }
            if only_online:
                fee_overview_dict.pop("header", None)
                fee_overview_dict.pop("table", None)
            
            if not fee_overview_published:
                fee_overview_dict = None
                
            data = {
                'fee_overview' : fee_overview_dict, 
                'fee_section' : sorted_fee_section,
                'hostel_fee_details': degree_hostel_details
            }
            

            #print(json.dumps(data))
            self.dump_data_to_elastic(data, college_id=college.id)
            
            print(f"Processed {institute_name}")
        except Exception as e:
            logger.error(f"Error generating data: {e}", exc_info=True)
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
            return {}
    
    
    def generate_url_alias_for_degree(self , college, degree_ids):
        try:
            url_to_find = []
            college_id = college.id
            for degree in degree_ids:
                url_to_find.append(f"college/{college_id}/courses/stream=&degree={degree}&study_mode=")

            college_url_alias = UrlAlias.objects.get(source = f"college/{college_id}",
                                                     url_meta_pattern_id=4
                                                     ).alias
            
            url_alias = UrlAlias.objects.filter(source__in=url_to_find).values_list('alias', 'source')
            degree_urls = {}
            degree_urls_generated = []
            for alias, source in url_alias:
                query_string = source.split('courses/')[-1]
                params = query_string.split('&')
                param_dict = {}
                for param in params:
                    if '=' in param:
                        key, value = param.split('=', 1)
                        param_dict[key] = value
                degree_id = int(param_dict['degree']) if 'degree' in param_dict and param_dict['degree'].isdigit() else None
                degree_urls[degree_id] = {'url' :f"https://www{self.SESSION_DOMAIN_NAME}/{alias}"}
                degree_urls_generated.append(degree_id)
                
            pending_urls  = [x for x in degree_ids if x not in degree_urls_generated]
            for pending_url in pending_urls:
                degree_urls[pending_url] ={'url' : f"https://www{self.SESSION_DOMAIN_NAME}/{college_url_alias}/courses?degree={pending_url}"}
            return degree_urls
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e, f"college ID: {college}")
            return {}
                    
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
            # print(offline_courses,"offline_courses")
            
            # Check if any of these courses have fees in FeesBifurcation
            has_offline_fees = FeesBifurcation.objects.filter(
                college_course__in=offline_courses,
                category="gn",
                total_fees__gt=0
            ).exists()
            # print(has_offline_fees,"has_offline_fees")
            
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
            print(online_courses,"online_courses")

            has_online_fees = FeesBifurcation.objects.filter(
                college_course__in=online_courses,
                category="gn",
                total_fees__gt=0
            ).exists()
            print(has_online_fees,"has_online_fees")

            if has_online_fees:
                return True

            return False
            
        except Exception as e:
            print(f"Error checking valid fees for college {college.id}: {e}")
            return False
    
    def generate_url_alias_for_course(self , college ,course_ids):
        try:
            url_to_find = []            
            actual_courses = CollegeCourse.objects.filter(id__in = course_ids).select_related('college')
            for course in actual_courses:
                url_to_find.append(f"college/{course.college.id}/course/{course.id}")
                
            url_alias = UrlAlias.objects.filter(source__in=url_to_find, status = 1).values_list('alias', 'source')
            course_urls = {}
            for alias, source in url_alias:
                try:
                    course_id = int(source.split('/')[-1])
                    course_urls[course_id] = {'url':f"https://www{self.SESSION_DOMAIN_NAME}/{alias}" if alias else None}
                except (IndexError, ValueError):
                    continue  
            return course_urls
                    
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
            return {}
    
    
    def get_tution_and_hostel_fee(self, data,degree_id=None):
        hostel_fees = []
        tution_fees = []
        if degree_id is not None and degree_id in data:
            for course in data[degree_id]['courses']:
                tution_fees.append(course['tution_fee'])
                hostel_fees.append(course['hostel_fee'])
        else:
            for key, value in data.items():
                for course in value['courses']:
                    tution_fees.append(course['tution_fee'])
                    hostel_fees.append(course['hostel_fee'])

        tution_fees = self.get_min_max_fee(tution_fees)
        hostel_fees = self.get_min_max_fee(hostel_fees)
        return {
            'tution_fees' : tution_fees,
            'hostel_fees' : hostel_fees
        }
        
            
    @lru_cache(maxsize=128)
    def process_college_query(self , college_id, flag=1):
        try:
            college = College.objects.get(id = college_id)
            college_name = college.short_name or college.name
            college_id = college.id
            sessions = []
            course_ids = []
            fees_subquery = FeesBifurcation.objects.filter(
                        college_course=OuterRef('pk'), category='gn'
                    ).values('college_course').annotate(
                        total=Sum('total_fees')
                    ).values('total')[:1]
            
            if college.type_of_entity == 1:
                related_colleges = College.objects.filter(
                    entity_reference=college.id,
                    published="published",
                    country_id=1
                )
                colleges_to_process = list(related_colleges) + [college]
            else:
                colleges_to_process = [college]
            
                    
            latest_session_subquery = OriginalCourseFeeDuration.objects.filter(
                college_course=OuterRef('pk')).order_by('-session').values('session')[:1]
            
            
            
            tution_fee_subquery = CollegeCourseFeeFeesType.objects.filter(fee_data__course_fee_duration__college_course=OuterRef('pk'),fee_data__course_fee_duration__session=Subquery(latest_session_subquery),fee_data__fee_category='institute_fee',fee_type__name__iexact='tuition fees').annotate(general_val=F('fee_data__general')).values('general_val')
            hostel_fee_subquery = CollegeCourseFeeFeesType.objects.filter(fee_data__course_fee_duration__college_course=OuterRef('pk'),fee_data__course_fee_duration__session=Subquery(latest_session_subquery),fee_data__fee_category='hostel_fee',fee_type__name__in=["hostel fees", "mess charges", "mess deposit"]).annotate(general_val=F('fee_data__general')).values('general_val')
            college_course = CollegeCourse.objects.filter(
                college__in=colleges_to_process, status=1,published='published',
                degree__published = "published",
                credential__in = [0,1], study_mode__in = [1, 2, 4] 
                ).exclude(credential =2)
            # print("college_course",college_course)
            courses = (college_course.select_related('degree').prefetch_related('fee_details').annotate(total_fees=Subquery(fees_subquery),latest_session=Subquery(latest_session_subquery),))
            if not college_course.exists():
                print("NO COLLEGE COURSE FOUND")
                self.filterCoursesWithoutFees({}, college_id=college.id)
                return {}
            
            latest_fees = OriginalCourseFeeDuration.objects.filter(
                college_course__in=college_course,
                session=Subquery(
                    OriginalCourseFeeDuration.objects.filter(
                        college_course=OuterRef('college_course')
                    ).order_by('-session').values('session')[:1]
                )
            ).select_related('college_course')
            college_course_with_latest_sessions = {}
            for latest_fee in latest_fees:
                
                course_id = latest_fee.college_course.id
                if course_id not in college_course_with_latest_sessions:
                    college_course_with_latest_sessions[course_id] = {
                        'original_course_fee_duration': []
                    }
                college_course_with_latest_sessions[course_id]['original_course_fee_duration'].append(latest_fee.id)

            
            degree_data = {}
            course_session_pairs = []
            degree_ids = set()
            degree_id = None
            for course in courses:
                degree_id = course.degree.id
                degree_name = course.degree.name or course.degree.full_name
                if course.degree.published == "unpublished":
                    continue
                duration = course.course_duration
                credential = course.credential
                degree_type = "Offline Degree/Diploma" #self.DEGREE_TYPE_MAPPER.get(credential, "Unknown") if credential is not None else "Unknown"
                course_id = course.id
                status = course.status
                course_name = course.course_name
                published = course.published
                course_fee = course.total_fees or 0
                session = course.latest_session
                degree_ids.add(degree_id)
                course_session_pairs.append({'course_id' : course.id, 'session' : course.latest_session})
                course_ids.append(course.id)
                sessions.append(course.latest_session)
                course_info = {
                    'course_id': course_id,
                    'course_name': course_name,
                    'course_fee': course_fee,
                    'session': session,
                    'published': published,
                    'status': status,
                    'credential': credential,
                    'duration': float(duration) if duration else 0
                }
                degree_info = degree_data.setdefault(degree_id, {
                    'degree_id': degree_id,
                    'degree_name': degree_name,
                    'degree_type': degree_type,
                    'courses': []
                })
                degree_info['courses'].append(course_info)
            course_urls = self.generate_url_alias_for_course(college, course_ids)
            degree_urls = self.generate_url_alias_for_degree(college, list(degree_ids))
            conditions = [
                    Q(college_course_id=pair['course_id'], session=pair['session'])
                    for pair in course_session_pairs
                ]
            conditions = [
                Q(fee_data__course_fee_duration__college_course_id=pair['course_id'],
                fee_data__course_fee_duration__session=pair['session'])
                for pair in course_session_pairs
            ]
            if conditions:
                course_session_filter = reduce(operator.or_, conditions)
            else:
                course_session_filter = Q()
            
            hostel_course_with_fees = {}
            for college_course_with_latest_session,value in college_course_with_latest_sessions.items():
                origianl_course_fee = OriginalCourseFeeAmountType.objects.filter(
                    fee_category = "hostel_fee",
                    course_fee_duration__in = value['original_course_fee_duration']).aggregate(hostel_fees = Sum('general'))
                # print("---->>>>")
                # print(origianl_course_fee, college_course_with_latest_session)
                # print("---->>>>")
                if origianl_course_fee.get('hostel_fees'):
                    hostel_course_with_fees[college_course_with_latest_session] = origianl_course_fee.get('hostel_fees')
                
            
            
            
            aggregated_data = CollegeCourseFeeFeesType.objects.filter(
                course_session_filter,fee_data__fee_category__in=["institute_fee", "hostel_fee"],
                fee_type__name__in=["tuition fees", "mess deposit", "mess charges"]).annotate(
            normalized_fee_type=Case(When(fee_type__name="tuition fees", then=Value("tution_fee")),
            When(fee_type__name__in=["mess deposit", "mess charges"], 
            then=Value("hostel_fee")),output_field=CharField())).values(
            'fee_data__course_fee_duration__college_course__course_name',
            'fee_data__course_fee_duration__college_course__id',
            'normalized_fee_type').annotate(total_general_fee=Sum('fee_data__general'))
            # print("-------->>>>>>>")
            # print(aggregated_data.query)
            # print("-------->>>>>>>")
            
            course_with_hostel_tution_fees = {}
            for record in aggregated_data:
                course_id = record['fee_data__course_fee_duration__college_course__id']
                fee_type = record['normalized_fee_type']
                fee_amount = record['total_general_fee']
                if course_id not in course_with_hostel_tution_fees:
                    course_with_hostel_tution_fees[course_id] = {}
                course_with_hostel_tution_fees[course_id][fee_type] = fee_amount
                course_with_hostel_tution_fees[course_id]['degree_id'] = degree_id  
                
            for course_id, hostel_fees in hostel_course_with_fees.items():
                if course_id not in course_with_hostel_tution_fees:
                    course_with_hostel_tution_fees[course_id] = {}
                course_with_hostel_tution_fees[course_id]['hostel_fee'] = hostel_fees
                course_with_hostel_tution_fees[course_id]['degree_id'] = degree_id 
            
            
            hostel_fees_range = defaultdict(list)
            hostel_fees_with_degrees = defaultdict(list)
            for degree in degree_data.values():
                hostel_fees = []
                course_fees = []
                tution_fees = []
                degree_url_data = degree_urls.get(degree['degree_id'])
                degree['url'] = degree_url_data.get('url') if degree_url_data else None
                for course in degree['courses']:
                    fee_info = course_with_hostel_tution_fees.get(course['course_id'])
                    course_url_data = course_urls.get(course['course_id'])
                    course['url'] = course_url_data.get('url') if course_url_data else None
                    course['tution_fee'] = 0
                    course['hostel_fee'] = 0

                    if fee_info:
                        course['tution_fee'] = fee_info.get('tution_fee', 0)
                        course['hostel_fee'] = fee_info.get('hostel_fee',0)
                    course['numeric_hostel_fee'] = course['hostel_fee'] if course['hostel_fee'] else 0
                    
                    course_fees.append(course['course_fee'])
                    hostel_fees_range[degree['degree_id']].append(course['hostel_fee'])
                    hostel_fees_with_degrees[degree['degree_id']].append(course['hostel_fee'])
                    

                max_fee = 0
                if len(course_fees):
                    valid_fees = [fee for fee in course_fees if fee is not None]
                    max_fee = max(valid_fees) if valid_fees else None
                  

                degree['course_fee'] = self.get_min_max_fee(course_fees)
                degree['actual_fee'] = max_fee
            # degree_data['hostel_fees_range'] = hostel_fees_range
            # print(degree_data,"degree_datadegree_datadegree_datadegree_data")
            return degree_data
                        
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
            return {}
            
    def check_url_exists(self, college):
        try:
            # First check if college has any valid fees
            if not self.check_college_has_valid_fees(college.id):
                print(f"No valid fees found for college in check_url_exists {college.id}, skipping URL alias creation")
                return
                
            # Only proceed if we have valid fees
            if not FeeOverview.objects.filter(college = college).exists():
                print("--->>>>>>>")
                print("Fee Overview not found going to create")
                print("--->>>>>>>")
                from institutions.helpers.fee_db_helpers import FeeOverviewDetails
                fee_overview_details = FeeOverviewDetails(college_id=college.id)
                fee_overview_details.process_college()
                                    
        except Exception as e:
            print(f"Error in check_url_exists: {e}")

    
    def process_entire_data(self, college, flag=1):
        college_id = college.id
        print(f"Elastic Dump started for College {college.name}")
        degree_ids = []
        
        self.check_url_exists(college)
        degree_data = self.process_college_query(college_id, flag)
        if not len(degree_data):
            return 
        for key, value in degree_data.items():
            degree_ids.append(key)
        
        for degree_id in degree_ids:
            data = self.get_compare_colleges(college_id, degree_id)
            if data is None:
                continue
            colleges = data.get('colleges')
            if colleges:
                index = 0
                compare_data = []
                for _college in colleges:                    
                    index += 1
                    compare_url = _college['url']
                    _college = College.objects.get(id = _college['college_id'])
                    
                    processed_data = self.process_college_query(_college.id)
                    fees_dict = self.get_tution_and_hostel_fee(processed_data, degree_id)
                    compare_data.append({
                        'college_id' :_college.id,
                        'college_name' : _college.short_name or _college.name,
                        'tution_fees' : fees_dict['tution_fees'],
                        'hostel_fee' : fees_dict['hostel_fees'],
                        'compare' : compare_url
                    })
                degree_data[degree_id]['compared'] = compare_data         

        self.generate_data(degree_data, college)


                


    def process_colleges(self, flag=1):
        """Process colleges and update fee data in ElasticSearch."""
        colleges = []
        condition_applied = False

        if self.greater:
            colleges = College.objects.filter(id__gte=self.greater,published='published',status=1)
            condition_applied = True
        
        if self.limit:
            colleges = College.objects.filter(published='published',status=1)[:self.limit]
            condition_applied = True
            
        if self.college_ids:
            preserved_order = Case(*[When(id=cid, then=pos) for pos, cid in enumerate(self.college_ids)])
            colleges = College.objects.filter(id__in = self.college_ids,published='published',status=1).order_by(preserved_order)
            _colleges = colleges
            for college in colleges:
                if college.type_of_entity == 2:
                    parent_college = College.objects.filter(id = college.entity_reference)
                    _colleges = _colleges | parent_college
            colleges = _colleges 
            condition_applied = True
            
        if self.college_id:
            colleges = College.objects.filter(id = self.college_id,published='published',status=1)
            _colleges = colleges
            for college in colleges:
                if college.type_of_entity == 2:
                    parent_college = College.objects.filter(id = college.entity_reference)
                    _colleges = _colleges | parent_college
            colleges = _colleges   
            condition_applied = True
        
        if self.university:
            colleges = College.objects.filter(published='published',status=1, type_of_entity=1)
            condition_applied = True
            print("-------------------------------------------------")
            print("##### FEE CONTENT HELPER STARTED FOR UNIVERSITY ######")
            print("-------------------------------------------------")
            
        
        if not condition_applied:
            colleges = College.objects.all().filter(published='published',status=1).order_by('id')    

        print("#####################################")
        print(f"######## Going to Process these colleges {colleges} #################")
        print("#####################################")
        
    
        colleges = colleges.filter(country_id = 1)
        
        if self.order_by:
            colleges = colleges.order_by('-pk')
        else:
            colleges = colleges.order_by('pk')
        
        for college in colleges:
            print(f"Process Started for College - {college.name}-{college.id}")
            self.process_entire_data(college = college, flag=flag)
        
    def process_online_course(self , college):
        try:
            institute_name = college.short_name or college.name
            college_id = college.id
            current_year = datetime.now().year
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
                    credential__in=[0,1],study_mode = 4, college__in=colleges_to_process, status=1, published='published'
                ).annotate(
                    duration_years=ExpressionWrapper(F('course_duration') / 12, output_field=IntegerField())
                ).values_list('id', 'course_name', 'duration_years')                
            college_course_dict = {id: {'course_name': course_name, 'course_duration': f"{course_duration} Years"} for id, course_name, course_duration in college_course_qs}
            college_course_ids = list(college_course_dict.keys())
            fees_bifurcation = FeesBifurcation.objects.filter(
                    college_course__in = college_course_ids, category="gn").values_list('college_course__id','total_fees' )
            for course_id, total_fees in fees_bifurcation:
                if course_id in college_course_dict:
                    college_course_dict[course_id]['total_fees'] = total_fees
            
            actual_courses = CollegeCourse.objects.filter(id__in = college_course_ids).select_related('college')
            url_to_find =[]
            for course in actual_courses:
                url_to_find.append(f"college/{course.college.id}/course/{course.id}")    
            url_alias = UrlAlias.objects.filter(source__in=url_to_find, status = 1).values_list('alias', 'source')        
            
            course_urls = {}
            for alias, source in url_alias:
                try:
                    course_id = int(source.split('/')[-1])
                    full_url = f"https://www{self.SESSION_DOMAIN_NAME}/{alias}" if alias else None
                    course_urls[course_id] = {'url': full_url}
                except Exception as e:
                    print(e)
            table = []
            for key in college_course_dict:
                college_course_dict[key]['url'] = None
                
            for key, value in course_urls.items():
                url = None
                if course_urls.get(key):
                    url = course_urls.get(key).get('url')
                college_course_dict[key]['url'] = url
            table = []
            for key, value in college_course_dict.items():
                table.append({
                    'course_id' : key,
                    'course_name' : value['course_name'],
                    'fees' : self.convert_to_scale(value.get('total_fees')),
                    'tution_fees' : self.format_number_indian(value.get('total_fees')),
                    'actual_fees' : value.get('total_fees'),
                    'url' : value['url'],
                    'duration' : value['course_duration'],
                })
            if not len(table):
                return None

            fee_overview_obj = FeeOverview.objects.get(college = college)
            fee_details = FeeDetails.objects.get(
                fee_overview = fee_overview_obj,
                degree_type = "Online Degree/Diploma",
            )
            fee_overview_obj.inital = True
            fee_overview_obj.save()
            
            fee_details.fee_details =  self.html_text_corrector(fee_details.fee_details)
            fee_details.fee_comparison =  self.html_text_corrector(fee_details.fee_comparison)
            fee_details.save()
        
            view_all_courses = None
            if len(table) >= 5:                        
                institute_url = UrlAlias.objects.get(source = f"college/{college_id}").alias
                course_credentials = set(CollegeCourse.objects.filter(id__in=college_course_ids).values_list('credential', flat=True))
                if course_credentials == {1}:
                    credential_param = "1"
                elif course_credentials == {0}:
                    credential_param = "0"
                else:
                    credential_param = "0%2C1"
    
                view_all_courses = f"https://www{self.SESSION_DOMAIN_NAME}/{institute_url}/courses?sort_by=1&credential={credential_param}"

            table = sorted(
                table,
                key=lambda x: (
                    x['actual_fees'] is None or x['actual_fees'] == 0,   # False (0) for valid fees, True (1) for None/0
                    -(x['actual_fees'] or 0)                              # Negate to sort high to low
                )
            )
            
            for t in table:
                try:
                    t.pop('actual_fees')
                except Exception as e:
                    print(e)
            
            if not fee_details.is_published:
                return None

            payload = {
                "degree_name" : "Online Degrees",
                "degree_id" : -1,
                "degree_type" : "Online Degrees",
                "fee_details" : {
                        "title" : f"{institute_name} Online Degrees Fees {current_year}",
                        "view_all_courses" : view_all_courses,
                        "text" : fee_details.fee_details,
                        "header" : ['Certificate', 'Fees', 'Duration'],
                        "table" : table[:5],
                        "is_published" : fee_details.is_published
                    }
            }
            
            return payload
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)
            return None
                
    def get_course_duration(self, course_duration):
        try:
            if course_duration is None:
                return course_duration
            years = course_duration // 12
            months = course_duration % 12
            parts = []
            if years > 0:
                parts.append(f"{years} Year" + ("s" if years > 1 else ""))
            if months > 0:
                parts.append(f"{months} Month" + ("s" if months > 1 else ""))
            return " ".join(parts) if parts else "0 Month"
        except Exception as e:
            return course_duration
        
    def process_certificate(self , college):
        try:
            institute_name = college.short_name or college.name
            college_id = college.id
            current_year = datetime.now().year
            if college.type_of_entity == 1:
                related_colleges = College.objects.filter(
                    entity_reference=college.id,
                    published="published",
                    country_id=1
                )
                colleges_to_process = list(related_colleges) + [college]
            else:
                colleges_to_process = [college]
            courses = CollegeCourse.objects.filter(credential=2, college__in=colleges_to_process, status=1, published='published').values('id', 'course_name', 'course_duration')
            college_course = {
                course['id']: {
                    'course_name': course['course_name'],
                    'duration': self.get_course_duration(course['course_duration'])
                }
                for course in courses
            }
            college_course_ids = list(college_course.keys())
            currency_symbols = {
                'INR' : '₹',
                'USD': '$',
                'AED': 'د.إ',
                'POUND': '£',
                'RUB': '₽',
                'AUD': 'A$',
                'CHF': 'CHF',
            }
            fees = ProgrammeCertificate.objects.filter(
                course__in=college_course_ids,
            ).values_list('course__id','course_price', 'course_currency', 'course_type', 'fee', 'currency')
            
            fees_dict = {}
            for course_id, price, currency,course_type ,fee, currency in fees:
                course_price = price or fee
                price = price or fee
                if course_price is not None:
                    course_price = self.convert_to_scale(course_price,False)
                
                fees_dict[course_id] = {
                    'course_price' : course_price,
                    'course_currency'  : currency_symbols.get(currency) or currency,
                    'actual_price' : price,
                    'course_type' : course_type,
                    'fee' : fee,
                }
            for course_id, data in college_course.items():
                data['actual_fees'] = 0
                data['total_fees'] = 0
                data['actual_actual_fees'] = 0
                if course_id in fees_dict:
                    course_info = fees_dict.get(course_id, {})
                    course_currency = course_info.get('course_currency')
                    symbol = currency_symbols.get(course_currency, '₹')
                    course_type =  fees_dict.get(course_id)['course_type']
                    if course_type == 'free' or course_type == 'Free':
                        data['total_fees'] = 'Free'
                        data['actual_fees'] = 0
                    else:
                        data['total_fees'] =  f"{symbol} {fees_dict.get(course_id)['course_price']}"
                        data['actual_fees'] = fees_dict.get(course_id)['actual_price'] or 0
                        data['actual_actual_fees'] = fees_dict.get(course_id)['course_price'] 
                    data['course_currency'] = fees_dict.get(course_id)['course_currency']
                    
               
            def safe_fee(fee):
                from decimal import Decimal
                return fee if isinstance(fee, (int, float, Decimal)) else float('inf')
                    
            sorted_college_course = dict(
                sorted(
                    college_course.items(),
                    key=lambda item: safe_fee(item[1].get('actual_fees')),
                    reverse=True  # Descending order
                )
            )      
            #college/2/certificate/356206
            actual_courses = CollegeCourse.objects.filter(id__in = college_course_ids).select_related('college')
            url_to_find =[]
            for course in actual_courses:
                url_to_find.append(f"college/{course.college.id}/certificate/{course.id}")    
            url_alias = UrlAlias.objects.filter(source__in=url_to_find, status = 1).values_list('alias', 'source')        
            course_urls = {}
            for alias, source in url_alias:
                try:
                    course_id = int(source.split('/')[-1])
                    full_url = f"https://www{self.SESSION_DOMAIN_NAME}/{alias}" if alias else None
                    course_urls[course_id] = {'url': full_url}
                except ValueError:
                    continue

            result = []
            for key , value in sorted_college_course.items():
                url = course_urls.get(course_id, {}).get('url')

                formatted_price = self.format_number_indian(value['total_fees'])
                result.append({
                    'course_id': key,
                    'course_name': value['course_name'],
                    'url': url,
                    'fees': formatted_price,
                    'duration': value['duration'],
                    'course_currency': '',
                    'actual_fees' : value['total_fees']
                })
            if not len(result):
                return None
            
            fee_overview_obj = FeeOverview.objects.get(college = college)
            fee_details = FeeDetails.objects.filter(
                fee_overview = fee_overview_obj,
                degree_type = "Certificate",
            )
            if fee_details.exists():
                fee_details = fee_details[0]
            else:
                fee_details = FeeDetails.objects.create(fee_overview = fee_overview_obj,degree_type = "Certificate")
            
            fee_details.fee_details =  self.html_text_corrector(fee_details.fee_details)
            fee_details.fee_comparison =  self.html_text_corrector(fee_details.fee_comparison)
            fee_details.save()
            
            is_published = fee_details.is_published
            if not fee_details.is_published:
                return None
            
            view_all_courses = None
            if len(result) >= 5:                        
                institute_url = UrlAlias.objects.get(source = f"college/{college_id}").alias
                view_all_courses = f"https://www{self.SESSION_DOMAIN_NAME}/{institute_url}/courses?sort_by=1&credential=2"
            payload = {
                "degree_name" : "Certificate",
                "degree_id" : -5,
                "degree_type" : "Certificate",
                "fee_details" : {
                        "title" : f"{institute_name} Certificate Fees {current_year}",
                        "text" : fee_details.fee_details,
                        "header" : ['Certificate', 'Fees', 'Duration'],
                        "table" : result[:5],
                        "view_all_courses" : view_all_courses,
                        "course_counter" : len(result),
                        "is_published" : is_published
                    }
            }
            return payload
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)            
            return None
        
    def has_valid_fees(self, courses: List[Dict]) -> bool:
        """Check if any course in the list has valid tuition or total fees."""
        for course in courses:
            if course.get('tution_fees') not in (None, 0, "₹ 0", "0", "₹ 0.00", "₹ 0.00K", "₹ 0.00L", "₹ 0.00C"):
                return True
            if course.get('total_fees') not in (None, 0, "₹ 0", "0", "₹ 0.00", "₹ 0.00K", "₹ 0.00L", "₹ 0.00C"):
                return True
        return False
            
    def handle(self, *args, **options):
        """Command handler for Django management command.""" 
        college_ids  = options.get('college_ids')
        if college_ids:
            print("Process started ---:" , self.college_ids)
            self.process_colleges(college_ids)
            print("Process Completed :" , college_ids)
            
            