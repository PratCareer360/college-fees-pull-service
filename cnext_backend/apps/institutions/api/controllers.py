import requests
import traceback
import threading
import re
from bs4 import BeautifulSoup
from copy import deepcopy
import traceback
from datetime import datetime
import datetime, time
import concurrent.futures
from django.conf import settings
from django.db.models import F, Q
from cnext_backend.apps.institution_review.helpers.reviews_mongo_helper import MongoUtils
from users.models import AuthorProfile, User
from utils.helpers.custom_permission import ApiKeyPermission
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from seo.models import UrlAlias, MetaTags
from utils.helpers.response import SuccessResponse, ErrorResponse
from django.core.cache import cache
from mainsite.models import CnextCachingApi
from institutions.models import CollegeSection, CollegeSectionData
from cnext_backend.apps.institutions.helpers.common_helper import get_college_submenu_updates
from django.urls import reverse

from institutions.models import (AdmissionDomainStream, College,
								 CollegeCourse,
								 CollegeExamCtaSlice,
								 CollegeExamCtaEntitiesSlice,
								 CollegeReviewUserVote,
								 CourseBrochure,
								 CPCutoffFinal,
								 CollegeAdmissionDetails,
								 CollegeFacility, CourseRelevantLinkUrl,
								 Question,
								 CollegePlacement,
								 QuestionAnswer,
								 RankingUploadList,
								 CollegeAdmissionDetails,
								 RankingUploadList,
								 AnswerLater,
								 QuestionReport,
								 CollegeExamCtaUserStats,
								 Degrees,
								 Domain
								 )

from institutions.api.serializers import (CollegeAdmissionDetailsSerializer,
										  CollegeFacilitySerializer,
										  OtherCampusesSerializer,
										  OtherSubCollegesCampusesSerializer,
										  CollegeDepartmentserializer
										  )
from ..helpers import college_helper,url_helper, college_helper_v1
from cnext_backend.apps.institutions.tasks import (
	send_download_brochure_email,
	send_enquire_brochure_email,
	send_fee_structure_cta_pdf_email,
	send_college_list_cta_email_pdf,
	send_course_list_cta_email_pdf,
	send_certification_brochure_email,
	send_admission_donwload_cta_email_pdf,
	send_placement_report_cta_pdf_email,
	send_cutoff_cta_pdf_email,
	send_college_contact_details_cta_email
)
from cnext_backend.apps.institutions.helpers.elastic_helpers import CollegeDetailCachingHelper
from cnext_backend.services.institute_service import InstituteService
from institutions.helpers.url_helper import college_url
from cnext_backend.services.cdn_cache_service import cdn_purge_urls
from utils.helpers.common import remove_tags_from_string
from institution_review.helpers.review_helper import ReviewDataHelper, review_filter_cache_helper, review_listing_cache_helper
from institutions.helpers.meta_data_service_helpers import CollegeMetaDataTags
from institutions.helpers.elastic_helpers import CollegeFeeOverviewCachingHelper

OPTMIZED_PARAM = settings.OPTMIZED_PARAM

class CustomPaginator(PageNumberPagination):
	page_size = 10

	def get_paginated_response(self, data,**kwargs):
		return {
			'total_page':kwargs.get('total_page'),
			'lastPage': self.page.paginator.count,
			'itemsOnPage': self.page_size,
			'current': self.page.number,
			'next': self.get_next_link(),
			'previous': self.get_previous_link(),
			'results': data
		}


class CollegeHeaderAPI(APIView):
	"""
	api for the header for college page
	ENDPOINT: api/<int:version>/institution/institution-header/
	version=1
	?slug=
	?college_id=
	"""
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)		

		if slug and not college_id:
			try:
				college_id = college_helper.college_id_from_slug(slug,flag)
			except Exception as e:
				return SuccessResponse('College Does not exist', status=status.HTTP_200_OK)
		try:
			if upgrade == "old":
				context = college_helper.college_header_helper(college_id, flag=flag)
			else:
				context = college_helper_v1.college_header_helper(college_id, flag=flag,slug=slug)
				
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return ErrorResponse(context, status=status.HTTP_404_NOT_FOUND)


class CollegeExamArticlesSubmenuAPI(APIView):
	
	"""
	api for the submenu for college page
	ENDPOINT: api/<int:version>/institution-exam-articles/submenu/
	version=1

	params:
	slug = jee-main-application-form
	"""

	permission_classes = (
		ApiKeyPermission,
	)
	def get(self, request, version, format=None):
		page_type = request.query_params.get('page_type', 'article')
		entity_id = request.query_params.get('entity_id')
		slug = request.query_params.get('slug')
		flag = request.query_params.get('flag')
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)

		# try:
		if not entity_id:
			if slug:
				entity_id = college_helper.college_id_from_slug(slug,flag)
			else:
				return ErrorResponse({'message':'college Does Not Exist or not published','status':0}, status=status.HTTP_404_NOT_FOUND)
		
		cache.delete(f"Submenu__data__dict__{page_type}_{entity_id}")
		if upgrade == 'old':
			submenu = college_helper.college_exam_articles_submenu_helper(page_type, entity_id, slug, flag=flag)
		else:
			submenu = college_helper.college_exam_articles_submenu_helper_v2(page_type, entity_id, slug, flag=flag)

		cache.set(f"Submenu__data__dict__{page_type}_{entity_id}", submenu, 86000)

		return SuccessResponse(submenu, status=status.HTTP_200_OK) 

		# except Exception as e:
		# 	context = {'message':str(e)}
		# 	return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegeOverviewAPI(APIView):
	"""
	Basic Information about the College and the Latest information w.r.t exams and News about college

	ENDPOINT: api/<int:version>/institution/institution-overview/<int:pk>
	version=1
	pk = college id
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):

		context = {}
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			
			if college_id:

				# # # For Author Details
				# if flag: ## cache key set from CollegeExamArticlesSubmenuAPI 
				# 	cache.delete(f"Submenu__data__dict__college_{college_id}")

				# auth_details = cache.get(f"Submenu__data__dict__college_{college_id}")
				# target_name = 'overview'
				# if auth_details:
				# 	auth_data = next((item for item in auth_details if item["submenu_name"] == target_name), None)
				# 	context.update({'author_details':auth_data})
				# else:
				# 	context.update({'author_details': get_college_submenu_updates(college_id, target_name, flag).get(target_name)})

				# ip = college_helper.get_client_ip(request)
				# device_type = 'mobile' #if request.user_agent.is_mobile else 'desktop'
				# college_helper.college_page_view(entity_type="college", entity_id=college_id, ip=ip, device_type=device_type)
				if upgrade == 'old':
					context.update(college_helper.college_overview_helper(college_id, flag=flag))
				else:
					context.update(college_helper.college_overview_helper_v2(college_id, flag=flag))

				return SuccessResponse(context, status=status.HTTP_200_OK)
			context = {'message': "check the slug for college"}
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			print(f'traceback at institution-overview: {traceback.format_exc()}')
			return SuccessResponse(context,status=status.HTTP_200_OK)

class CollegeCourseOverviewAPI(APIView):
	"""
	List of College Courses.

	EndPoint : api/<int:version>/institution/institution-courses/<int:pk>

	GET :
		-> api/1/institution/institution-courses/?college_id=2   ('college required')

	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug

	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == "old":
				institute_courses = college_helper.college_course_overview_helper(college_id, flag=flag)
			else:
				institute_courses = college_helper.college_course_overview_helper_v2(college_id, flag=flag)
			return SuccessResponse(institute_courses, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeCertificateOverviewAPI(APIView):
	"""
	Endpoint: api/<int:version>/institution/institution-certification/"

	Query params:
	college_id or slug
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)

		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				institute_certificates = college_helper.college_certificate_overview_helper(college_id, flag=flag)
			else:
				institute_certificates = college_helper.college_certificate_overview_helper_v1(college_id, flag=flag)
			return SuccessResponse(institute_certificates, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegeOnlineDegreeOverviewAPI(APIView):
	"""
	Endpoint: api/<int:version>/institution/institution-certification/"

	Query params:
	college_id or slug
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				institute_online_degrees = college_helper.college_online_degrees_overview_helper(college_id, flag=flag)
			# print(institute_online_degrees, "sdjdjhdj-->>")
			else:
				institute_online_degrees = college_helper.college_online_degrees_overview_helper_v1(college_id, flag=flag)
			return SuccessResponse(institute_online_degrees, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegePopularCoursesAPI(APIView):
	"""
	Retrive Detail of Colleges Course.

	EndPoint : api/<int:version>/institution/institution-popular-courses/
	-> Required: version -> 1

	api/1/institution/institution-popular-courses/?college_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			
			if upgrade == "old":
				context = college_helper.college_popular_courses_helper(college_id, flag=flag)
			else:
				context = college_helper_v1.college_popular_courses_helper(college_id, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeScholarshipAPI(APIView):
	"""
	Scholarship detail of the Colleges
	EndPoint : api/<int:version>/institution/institution-scholarship

	GET :
		-> api/1/institution/institution-scholarship/?college_id=2

	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug

	"""
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', None)
		
		try:

			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)

			
			college_scholarship_data = college_helper.college_scholarship_helper(college_id, flag=flag)
			return SuccessResponse(college_scholarship_data, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)

			


class OtherCampusesAPI(APIView):
	"""
	List of other campuses of the College

	EndPoint : api/<int:version>/institution/institution-other-campus/

	GET :
		-> api/1/institution/institution-other-campus/?college_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug

	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug')
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag')
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)


			college = College.objects.filter(id=college_id,status=1,published='published').values_list('relate_to', flat=True).first()
			if college:
				if upgrade == "old":
					campuses = College.objects.filter(relate_to=college, published='published').exclude(id=college_id)
					serializer = OtherCampusesSerializer(campuses, many=True)
					return SuccessResponse(serializer.data,status=status.HTTP_200_OK)
				else:
					college_data = college_helper_v1.fetch_other_campuses(college, college_id)
					return SuccessResponse(college_data,status=status.HTTP_200_OK)
			else:
				return ErrorResponse({'message':'other campuses Does Not Exist,relate_to is null','status':0}, status=status.HTTP_404_NOT_FOUND)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)
		



class OtherSubCollegesCampusesAPI(APIView):
	"""
	List of other campuses of the College

	EndPoint : api/<int:version>/institution/institution-other-sub-colleges-campus/

	GET :
		-> api/1/institution/institution-other-campus/?college_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug

	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug')
		flag = request.query_params.get('flag')
		college_id = request.query_params.get('college_id', None)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)

			college = College.objects.get(id=college_id,status=1,published='published').id		
			if college:
				if upgrade == "old":
					campuses = College.objects.filter( published='published',sub_entity=6,entity_reference=college).exclude(id=college_id)
					serializer = OtherSubCollegesCampusesSerializer(campuses, many=True)
					return SuccessResponse(serializer.data,status=status.HTTP_200_OK)
				else:
					data = college_helper_v1.fetch_other_sub_campuses(college)
					return SuccessResponse(data,status=status.HTTP_200_OK)
			else:
				return ErrorResponse({'message':'other campuses Does Not Exist,relate_to is null','status':0}, status=status.HTTP_404_NOT_FOUND)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)




class CollegeComparisonAPI(APIView):
    """
    Comparison between colleges

    EndPoint : api/<int:version>/institution/institution-college-compare/

    GET :
        -> api/1/institution/institution-college-compare/?college_id=2&compare=true

    Pass the value of college_id or slug as query params
    Query Params:
    college_id or slug
    compare (true/false) - Optional, defaults to false
    """

    permission_classes = (
        ApiKeyPermission,
    )

    def get(self, request, version, format=None):
        slug = request.query_params.get('slug', None)
        college_id = request.query_params.get('college_id', None)
        flag = request.query_params.get('flag', 0)
        compare = request.query_params.get('compare', 'false').lower() == 'true'  # New parameter
        upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)

        try:
            if slug and not college_id:
                college_id = college_helper.college_id_from_slug(slug, flag)
                
            if upgrade == 'old':
                context = college_helper.college_compare_helper(college_id, flag=flag, compare=compare)  # Pass compare parameter
            else:
                context = college_helper.college_compare_helper_v2(college_id, flag=flag, compare=compare) 
                
            if context:
                return SuccessResponse(context, status=status.HTTP_200_OK)
            else:
                return ErrorResponse('Data Not Found.', status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            context = {'message': str(e)}
            return SuccessResponse(context, status=status.HTTP_200_OK)



class AffiliatedCollegesDetailAPI(APIView):
	
	"""
	Affiliated Colleges of the college

	EndPoint : api/<int:version>/institution/institution-detail-affiliated

	GET :
		-> api/1/institution/institution-detail-affiliated/?college_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug
	Body Params:
	college_status
	institute_type
	ownership
	stream

	Param for Affilated College List Pdf
	list_pdf
	"""

	permission_classes = (
		ApiKeyPermission,
	)
	
	def get(self, request, version, format=None):
		slug = request.query_params.get('slug')
		college_id = request.query_params.get('college_id', None)
		list_pdf = request.query_params.get('list_pdf', None)
		college_status = request.data.get('college_status', 0)
		ownership = request.data.get('ownership', 0)
		stream = request.data.get('stream', 0)
		flag = request.query_params.get('flag', 0)
		page = int(request.query_params.get('page', 1))
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			affiliated_colleges = college_helper.college_affiliated_detail_helper(college_id, college_status, ownership, stream, list_pdf, flag=flag)
			paginator = CustomPaginator()
			paginator.page_size = 20
			
			row_per_page = paginator.page_size
			
			if type(affiliated_colleges) in [dict]:
				if len(affiliated_colleges['college'])//row_per_page < len(affiliated_colleges['college'])/row_per_page:
					total_page = (len(affiliated_colleges['college'])//row_per_page) +1
				else:
					total_page = len(affiliated_colleges['college'])/row_per_page

				if page > total_page:
					return ErrorResponse('Data Not Found.', status=status.HTTP_404_NOT_FOUND)

				affiliated_colleges = paginator.paginate_queryset(affiliated_colleges['college'], request)
				serializer = college_helper.affiliated_detail_serializer_helper(affiliated_colleges,college_status)
				serializer_response = paginator.get_paginated_response(serializer,total_page=total_page)
				return SuccessResponse(serializer_response, status=status.HTTP_200_OK)
			else:
				if len(affiliated_colleges)//row_per_page < len(affiliated_colleges)/row_per_page:
					total_page = (len(affiliated_colleges)//row_per_page) +1
				else:
					total_page = len(affiliated_colleges)/row_per_page
				if page > total_page:
					return ErrorResponse('Data Not Found.', status=status.HTTP_404_NOT_FOUND)

				affiliated_colleges = paginator.paginate_queryset(affiliated_colleges, request)
				serializer = college_helper.affiliated_detail_serializer_helper(affiliated_colleges,college_status)
				serializer_response = paginator.get_paginated_response(serializer,total_page=total_page)
				return SuccessResponse(serializer_response, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class AffiliatedCollegesFilterAPI(APIView):
	
	permission_classes = (
		ApiKeyPermission,
	)
	def get(self, request, version, format=None):
		slug = request.query_params.get('slug')
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
				
			college_status = request.query_params.get('college_status', None)
			ownership = request.query_params.get('ownership', None)
			stream = request.query_params.get('stream', None)
			if upgrade == 'old':
				context = college_helper.college_affiliated_filter_helper(college_id=college_id, college_status=college_status,ownership=ownership,stream=stream, flag=flag)
			else:
				context = college_helper.college_affiliated_filter_helper_v2(college_id=college_id, college_status=college_status,ownership=ownership,stream=stream, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeYouMayBeInterestedAPI(APIView):
	"""
	API for childpage link of other adjacent colleges

	EndPoint : api/<int:version>/institution/institution-interested-in

	GET :
		-> api/1/institution/institution-interested-in/?college_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug

	child_page

	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug')
		college_id = int(request.query_params.get('college_id', 0))
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			try:
				if slug:
					college_id = int(college_helper.college_id_from_slug(slug,flag))
			except Exception as e:
				return ErrorResponse({'message':'check the slug or college_id'},status=status.HTTP_400_BAD_REQUEST)
			child_page = int(request.query_params.get('child_page', 0))
			if upgrade == "old":
				you_may_be_interested_colleges = college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=child_page, flag=flag)
			else:
				you_may_be_interested_colleges = college_helper_v1.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=child_page, flag=flag)
			return SuccessResponse(you_may_be_interested_colleges, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class TopRankedCollegeAPI(APIView):
	
	permission_classes = (
		ApiKeyPermission,
	)
	
	def get(self, request, version, format=None):
		slug = request.query_params.get('slug')
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				context = college_helper.college_top_rank_helper(college_id, flag=flag)
			else:
				context = college_helper.college_top_rank_helper_v2(college_id, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class BranchCertificationAPI(APIView):
	"""
	Branch Specific Certiication Right Hand Block

	EndPoint : api/<int:version>/institution/branch-certification

	GET :
		-> api/1/institution/branch-certification?course_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	course_id
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		course_id = request.query_params.get('course_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				course_id = college_helper.course_id_from_slug(slug)
			if upgrade == 'old':
				context = college_helper.branch_certification_helper(course_id, flag=flag)
			else:
				context = college_helper.branch_certification_helper_v2(course_id, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class PopularCollegeCourseAPI(APIView):
	"""
	Popular colleges offering same course

	EndPoint : api/<int:version>/institution/popular-colleges-course

	GET :
		-> api/1/institution/popular-colleges-course?course_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	course_id
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		course_id = request.query_params.get('course_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				course_id = college_helper.course_id_from_slug(slug)
			if upgrade == 'old':
				popular_college_course = college_helper.popular_college_course_helper(course_id, flag=flag)
			else:
				popular_college_course = college_helper.popular_college_course_helper_v1(course_id, flag=flag)

			return SuccessResponse(popular_college_course, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegeCourseDetailAPI(APIView):
	"""
	Detail Page for the Course

	EndPoint : api/<int:version>/institution/institution-course-detail

	GET :
		-> api/1/institution/institution-course-detail?course_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	course_id or slug

	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		course_id = request.query_params.get('course_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				course_id = college_helper.course_id_from_slug(slug)

			course = CollegeCourse.objects.filter(id=course_id, published='published',status=1).first()
			if not course:
				return SuccessResponse({'message':'Course does not exists, unpublished'}, status=status.HTTP_404_NOT_FOUND)
			if upgrade == 'old':
				context = college_helper.college_course_detail_helper(course_id, flag=flag)
			else:
				context = college_helper.college_course_detail_helper_v2(course_id, flag=flag, course=course)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CourseDetailArticleAPI(APIView):
	"""
	To show the articles on online and certificate course detail page

	EndPoint : api/<int:version>/institution/course-detail-articles

	GET :
		-> api/1/institution/course-detail-articles?course_id=2
	Pass the value of course_id or slug as query params
	Query Params:
	course_id
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		course_id = request.query_params.get('course_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		if slug:
			course_id = college_helper.course_id_from_slug(slug)
		if upgrade == 'old':
			course_detail_articles = college_helper.course_detail_articles_helper(course_id, flag=flag)
		else:
			course_detail_articles = college_helper.course_detail_articles_helper_v2(course_id, flag=flag)
		return SuccessResponse(course_detail_articles,status=status.HTTP_200_OK)



class PopularCollegeStateAPI(APIView):
	"""
	Popular Colleges in State Block

	EndPoint : api/<int:version>/institution/institution-popular-college-state

	GET :
		-> api/1/institution/institution-popular-college-state?college_id=2
	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug
	cta_check
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug')
		college_id = request.query_params.get('college_id', None)
		cta_check = request.query_params.get('cta_check', 0)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				context = college_helper.popular_college_state_helper(cta_check=cta_check, college_id=college_id, flag=flag)
			else:
				context = college_helper.popular_college_state_helper_v2(cta_check=cta_check, college_id=college_id, flag=flag)
			return SuccessResponse(context,status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegesAdmissionAPI(APIView):
	"""
	List of Colleges Admission .
	EndPoint : api/<int:version>/institution/institution-admission/<int:pk>

	GET :
		-> api/1/institution/institution-admission/2
		pk -> institute_id

	POST :
		-> api/1/colleges/colleges-admission/
		-> BODY parameters : admission_process , college
		-> Required: college
		-> {
				"admission_process": "test for put admission-college_process",
				"college": 2
			}
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		is_overview = request.query_params.get('is_overview', 0)
		flag = request.query_params.get('flag', 0)
		context= {}

		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)

			# # # For Author Details
			# if flag: ## cache key set from CollegeExamArticlesSubmenuAPI 
			# 	cache.delete(f"Submenu__data__dict__college_{college_id}")

			# auth_details = cache.get(f"Submenu__data__dict__college_{college_id}")
			# target_name = 'admission'
			# if auth_details:
			# 	auth_data = next((item for item in auth_details if item["submenu_name"] == target_name), None)
			# 	context.update({'author_details':auth_data})
			# else:
			# 	context.update({'author_details': get_college_submenu_updates(college_id, target_name, flag).get(target_name)})

			context.update(college_helper.college_admission_helper(college_id, flag=flag, is_overview=is_overview))
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


	def post(self, request, version, format=None, **kwargs):
		try:
			serializer = CollegeAdmissionDetailsSerializer(data=request.data)
			if serializer.is_valid():
				serializer.save()
				return SuccessResponse(serializer.data, status=status.HTTP_200_OK)
			else:
				return SuccessResponse(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegesAdmissionDetailAPI(APIView):
	"""
	Retrive Detail of Affiliated Colleges .

	EndPoint : api/<int:version>/colleges/college-admission/<int:pk>

	GET :
		-> api/1/colleges/college-admission/5399
		-> Required: pk

	PUT :
		-> api/1/colleges/college-admission/5399  ("pk" should present in url)
		-> Required: college
		->{
			"admission_process": "test for put admission-college_process",
			"college": 2
			}

	DELETE :
		-> Required: pk
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get_object(self, pk):
		try:
			return CollegeAdmissionDetails.objects.get(pk=pk)
		except CollegeAdmissionDetails.DoesNotExist:
			return Response(status=status.HTTP_404_NOT_FOUND)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		pk = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag')
		try:
			if slug:
				pk = college_helper.college_id_from_slug(slug,flag)
			admission = self.get_object(pk)
			serializer = CollegeAdmissionDetailsSerializer(admission)
			return SuccessResponse(serializer.data, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


	def put(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		pk = request.query_params.get('college_id', None)
		try:
			if slug:
				pk = college_helper.college_id_from_slug(slug,flag)
			admission = self.get_object(pk)

			serializer = CollegeAdmissionDetailsSerializer(admission, data=request.data)
			if serializer.is_valid():
				serializer.save()
				return SuccessResponse(serializer.data, status=status.HTTP_201_CREATED)
			else:
				return SuccessResponse(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


	def delete(self, request, version, format=None):
		flag = request.query_params.get('flag')
		slug = request.query_params.get('slug', None)
		pk = request.query_params.get('college_id', None)
		try:
			if slug:
				pk = college_helper.college_id_from_slug(slug,flag)
			college = self.get_object(pk)
			college.delete()
			return SuccessResponse({'message': 'Colleges Admission detail has been deleted.'})
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeReviewOverviewAPI(APIView):
	"""
	Retrive Overview of College Review .

	EndPoint : api/<int:version>/colleges/college-overview-review/<int:pk>

	GET :
		-> api/1/colleges/college-overview-review/177433
		-> Required: pk

		Query params:
		course_id -> for course_detail page
		course_slug
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag', 0)
		college_id = request.query_params.get('college_id', None)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			# context = None 
			if not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				context = college_helper.college_review_overview_helper(college_id, flag=flag)
			else:
				context = college_helper.college_review_overview_helper_v2(college_id, flag=flag)
			if not context:
				return ErrorResponse(message="No Review Found", status=status.HTTP_404_NOT_FOUND)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message': str(e)}
			return SuccessResponse(context, status=status.HTTP_200_OK)



class CollegeReviewDetailAPI(APIView):
	
	"""
	Retrive Overview of College Review .

	EndPoint : api/<int:version>/colleges/institution-detail-review

	GET :
		-> api/1/colleges/institution-detail-review?college_id=177433
		-> Required: college_id,slug

	Query Params:
	verified
	rating
	sort_by
	review_category

	Body Params:
	degree_id
	branch_id
	study_mode
	{
		"degree_id": [],
		"study_mode":[],
		"branch_id": []
	}
	"""

	permission_classes = (
		ApiKeyPermission,
	)
	

	def get(self, request, version, format=None):
		if request.GET.get('review_flag' , None):
			key,listing_data = review_listing_cache_helper(request)
			if listing_data:
				review_data = listing_data
			else:
				page = int(request.GET.get('page',1))
				helper = ReviewDataHelper()
				review_data = helper.get_review_data(request,page)
				cache.set(key, review_data,1800)
				if int(page)>review_data['pagination']['total_pages'] and review_data['pagination']['total_pages'] != 0:
					return ErrorResponse (message="data not found",status=status.HTTP_404_NOT_FOUND)
			return SuccessResponse(review_data, status=status.HTTP_200_OK)

	def post(self, request, version, format=None):
		page_size = request.data.get('page_size', 10)
		slug = request.data.get('slug', None)
		flag = request.query_params.get('flag')
		college_id = request.data.get('college_id', None)
		page = request.data.get('page_size', 1)
		
		import copy
		try:	
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			
			verified = request.data.get('verified', 0)
			rating = request.data.get('rating', 0)
			sort_by = int(request.data.get('sort_by', 0))
			review_category = int(request.data.get('review_category', 0))
			study_mode = request.data.get('study_mode', 0)
			degree_id = request.data.get('degree', 0)
			branch_id = request.data.get('branch', 0)
			flag = request.data.get('flag', 0)
			
			context = college_helper.college_review_detail_helper(college_id, verified, rating, sort_by, review_category, study_mode, degree_id, branch_id,flag=flag)
			review_detail_fields = context.get('review_detail_fields')
			review_detail = copy.deepcopy(context.get('review_detail_fields'))
			paginator = CustomPaginator()
			paginator.page_size = page_size

			row_per_page = paginator.page_size
			if len(review_detail_fields)//row_per_page < len(review_detail_fields)/row_per_page:
				total_page = (len(review_detail_fields)//row_per_page) +1
			else:
				total_page = len(review_detail_fields)/row_per_page

			if int(page)>total_page:
				return ErrorResponse (message="data not found",status=status.HTTP_404_NOT_FOUND)

			review_detail_fields = paginator.paginate_queryset(review_detail_fields, request)
			serializer_response = paginator.get_paginated_response(review_detail_fields,total_page=total_page)
			
			is_verified = False
			sort_by_latest = False
			sort_by_detailed = False
			if review_detail.filter(mark_status='pv'):
				is_verified = True

			if review_detail.order_by('-added_on'):
				sort_by_latest = True

			if review_detail.filter(college_infra__isnull=False, academics__isnull=False,placements__isnull=False, value_for_money__isnull=False,campus_life__isnull=False).exclude(Q(college_infra="") | Q(academics="") | Q(placements="") | Q(value_for_money="") | Q(campus_life="") | Q(anything_else="")).order_by('-added_on'):
				sort_by_detailed = True
			block_filter = {
				'is_verified':is_verified,
				'latest':sort_by_latest,
				'detailed':sort_by_detailed,
				'most_helpful':True,
			}
			context = {
				"degree": context.get('formatted_degrees'),
				"branch": context.get('formatted_branches'),
				"study_mode": context.get('study_mode_formatted'),
				"total_review_count": context.get('count_review'),
				"college_avg_parameter_rating": {key: round(value / 20, 1) if value else None for key, value in context.get('college_avg_parameter_rating').items()},
				"institute_review_data": serializer_response,
				'block_filter':block_filter
			}
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			if str(e) == "Invalid page.":
				return ErrorResponse(message="No QNA Found", status=status.HTTP_404_NOT_FOUND)
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)

	
class ReviewUpvoteDownvoteAPI(APIView):
	
	permission_classes = (
		ApiKeyPermission,
	)
	
	def post(self, request,version, format=None):
		review_id = request.data.get('review_id',0)
		user_id = request.data.get('user_id',0)
		user_ip = request.data.get('user_ip',0)
		value = request.data.get('value',None)
		verified = request.data.get('verified',0)
		rating = request.data.get('rating',0)
		sort_by = request.data.get('sort_by',0)
		review_category = request.data.get('review_category',0)
		study_mode = request.data.get('study_mode',0)
		degree_id = request.data.get('degree_id',0)
		branch_id = request.data.get('branch_id',0)
		college_id = request.data.get('college_id',0)
		try:

			if user_id and review_id:
				# if not CollegeReviewUserVote.objects.filter(review_id=review_id,ip=user_ip,uid=user_id,value=value).first():
				review_upvote = CollegeReviewUserVote.objects.create(value=value, review_id=review_id,ip=user_ip,uid=user_id, added_on = datetime.datetime.now())
				cache_key = f"institute_{college_id}_review_detail_helper_{verified}_{rating}_{sort_by}_{review_category}_{study_mode}_{degree_id}_{branch_id}"
				cache.delete(cache_key)
				college_helper.college_review_detail_helper(college_id=college_id, verified=verified, rating=rating, sort_by=sort_by, review_category=review_category, study_mode=study_mode, degree_id=degree_id, branch_id=branch_id)
				context = {'message':'review upvoted','review_update_id':review_upvote.id}
				return SuccessResponse(context,status=status.HTTP_200_OK)
				# return SuccessResponse('review with same user already exists',status=status.HTTP_400_BAD_REQUEST)
			return ErrorResponse('correct user_id and review_id need to be passed',status=status.HTTP_400_BAD_REQUEST)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class AffiliatedCollegesOverviewAPI(APIView):
	
	"""
	List of Affiliated Colleges .

	EndPoint : api/<int:version>/colleges/affiliated-colleges/

	GET :
		-> api/1/colleges/affiliated-colleges/?college_id=2
		-> QUERY_PARAMS: college_id, institute, ownership, college_status

	POST :
		-> api/1/colleges/affiliated-colleges/
		-> BODY parameters : country_id , type_of_entity , name , entity_reference , published , created_by , updated_by , location_id , reviewed_by , adm_client
		-> {
			"country_id":1,
			"type_of_entity":2,
			"name":"test college affilated",
			"entity_reference":2,
			"published":"published",
			"created_by":3706,
			"updated_by":10410681,
			"location_id":105,
			"reviewed_by":"10410681",
			"adm_client":0
			}
	"""

	permission_classes = (
		ApiKeyPermission,
	)
	def get(self, request, version, format=None):
		college_id = request.query_params.get('college_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag', 0)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)

			page_domain = request.query_params.get("Domain", request.headers.get("Domain", request.data.get("Domain")))
			if settings.DEBUG:
				host_domain = f'https://{page_domain}/'
			else:
				host_domain = 'https://www.careers360.com/'
			cached_affiliated = college_helper.college_affiliated_overview_helper(college_id, host_domain, flag=flag)
			return SuccessResponse(cached_affiliated, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegeFacilityOverviewAPI(APIView):
	
	
	"""
	List of College Facility .

	EndPoint : api/<int:version>/colleges/colleges-facility/

	GET :
		-> api/1/colleges/colleges-facility/?college_id=7089
		-> QUERY_PARAMS: college_id

	POST :
		-> api/1/colleges/colleges-facility/
		-> BODY parameters : college_id, facility, description
		-> {
				"facility": "4",
				"description": "this is for testing , to check that post api for facilities is working fine.",
				"college": 7089
			}
	"""
	
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		is_overview = request.query_params.get('is_overview', 0)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			context = college_helper.college_facility_overview_helper(college_id, flag=flag)

			if is_overview and context['facility_detail'] and context['facility_detail']['facilities']:
				context['facility_detail']['facilities'] = remove_tags_from_string(context['facility_detail']['facilities'])

			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeFacilityDetailAPI(APIView):
	"""
	Retrive Detail of College Facility .

	EndPoint : api/<int:version>/institution/institution-detail-facility

	GET :
		-> api/1/institution/institution-detail-facility/?college_id=3
		-> Required: slug or college_id

	DELETE :
		-> Required: slug or query_param
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get_object(self, pk):
		try:
			return CollegeFacility.objects.filter(college=pk)
		except CollegeFacility.DoesNotExist:
			return Response(status=status.HTTP_404_NOT_FOUND)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		pk = request.query_params.get('college_id', None)
		try:
			if slug:
				pk = college_helper.college_id_from_slug(slug,flag)
			try:
				if pk:
					facility = self.get_object(pk)
					serializer = CollegeFacilitySerializer(facility, many=True)
					facility_detail = CollegeAdmissionDetails.objects.filter(college=pk).values('facilities')
					context = {
						"facility_detail": facility_detail,
						"facility_data": serializer.data
					}
					return SuccessResponse(context, status=status.HTTP_200_OK)
			except Exception as e:
				return ErrorResponse(message={'Required': str(e) + 'college_id or slug as query params'},
									status=status.HTTP_404_NOT_FOUND)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeFaqPagesAPI(APIView):
	"""
	To get the FAQ's reltaed to the page on which the user is present
	END POINT: api/<int:version>/institution/institution-faq/<int:pk>
	version-> 1
	pk -> College id

	api/1/institution/institution-faq/2?college_faq=1

	Query Params(MANDATORY atleast 1):
	college_faq -> Faq for college overview page
	college_admission_faq -> FAQ for admission page
	college_course_listing_faq -> FAQ for Course Listing page
	college_placement_faq -> FAQ for Placement page
	college_cutoff_faq -> FAQ for cut off page
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):

		college_faq = int(request.query_params.get('college_faq', 1))
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			
			if upgrade == "old":
				faqs = college_helper.college_faq_helper(college_id,college_faq, flag=flag)
			else:
				faqs = college_helper_v1.college_faq_helper(college_id,college_faq, flag=flag)
			return SuccessResponse(faqs, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeNotableAlumniAPI(APIView):
	
	permission_classes = (
		ApiKeyPermission,
	)
	def get(self, request, version, format=None):
		page_type = request.query_params.get('page_type', 'overview')
		slug = request.query_params.get('slug', None)
		page_size = request.query_params.get('page_size', 10)
		college_id = request.query_params.get('college_id', None)
		alum_name = request.query_params.get('alum_name', None) 
		flag = request.query_params.get('flag', 0)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			notable_alumnis = college_helper.college_notable_alumni_helper(page_type, college_id, alum_name, flag=flag)
			if type(notable_alumnis) in [dict]:
				notable_alumnis = notable_alumnis.get('data') if notable_alumnis else None
			# notable_alumnis = sorted(notable_alumnis, key=lambda x: x['alumni__alumni_photo'] is None)
			if page_type == 'detail':
				if notable_alumnis:
					paginator = CustomPaginator()
					page_size = int(page_size)
					paginator.page_size = page_size

					row_per_page = paginator.page_size
					if len(notable_alumnis)//row_per_page < len(notable_alumnis)/row_per_page:
						total_page = (len(notable_alumnis)//row_per_page) +1
					else:
						total_page = len(notable_alumnis)/row_per_page

					alum_detail_paginated = paginator.paginate_queryset(notable_alumnis, request)
					serializer_response = paginator.get_paginated_response(alum_detail_paginated,total_page=total_page)
					return SuccessResponse(serializer_response, status = status.HTTP_200_OK)
			return SuccessResponse(notable_alumnis,status = status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeExamAcceptedAPI(APIView):
	"""
	Retrieve details of accepted exams.
	EndPoint : api/<int:version>/institution/institution-accepted-exam/
	int:version -> 1

	Pass the value of college_id or slug as query params
	Query Params:
	?college_id= or ?slug=
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				seriailizer = college_helper.college_exam_accepted_helper(college_id, flag=flag)
			else:
				seriailizer = college_helper.college_exam_accepted_helper_v2(college_id, flag=flag)
			return SuccessResponse(seriailizer, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)




class CollegeQnaAPI(APIView):
	"""
	Filter out the questions pertaining to a college being viewed
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		sorting_order = request.query_params.get('sorting_order', 'latest')
		page_type = request.query_params.get('page_type', 1)
		page_size = request.query_params.get('page_size', 10)
		filter_selected = request.query_params.get('filter_selected',0)
		page = request.query_params.get('page',0)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if not page_type:
				return ErrorResponse(message='Please enter page_type in query_params', status=status.HTTP_400_BAD_REQUEST)
			
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			
			if upgrade == "old":
				context = college_helper.college_qna_helper(college_id=college_id, page_type=page_type,
														sorting_order=sorting_order,filter_selected=filter_selected,page=page,request=request,page_size=page_size, flag=flag)
			else:
				context = college_helper_v1.college_qna_helper(college_id=college_id, page_type=page_type,
														sorting_order=sorting_order,filter_selected=filter_selected,page=page,request=request,page_size=page_size, flag=flag)
				
			if not context:
				return ErrorResponse(message="No QNA Found", status=status.HTTP_404_NOT_FOUND)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			if str(e) == "Invalid page.":
				return ErrorResponse(message="No QNA Found", status=status.HTTP_404_NOT_FOUND)
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


	def post(self, request, version, format=None):
		answer_cta = request.data.get('answer_cta', None)
		answer_later_cta = request.data.get('answer_later_cta', None)
		report_question_cta = request.data.get('report_question_cta', None)
		user_id = request.data.get('user_id', None)
		text = request.data.get('text', None)
		question_id = request.data.get('question_id', None)
		device_type = request.data.get('device_type')
		report_reason_id = request.data.get('report_reason_id', 0)
		flag = 0
		question = Question.objects.get(id=question_id)
		if answer_cta:
			if user_id:

				if question_id:
					first_answer_check = QuestionAnswer.objects.filter(question=question_id, user_id=user_id).values(
						'first_answer').first()
					if first_answer_check:
						flag = 1
					if text:
						answer_entry = QuestionAnswer.objects.create(user_id=user_id, question=question, text=text,
																	 first_answer=flag, modified_by=user_id)
						context = {
							"answer_id": answer_entry.id,
							"question_id": question_id,
						}
						return SuccessResponse(context, status=status.HTTP_201_CREATED)

		if answer_later_cta:
			if question_id:
				if user_id:
					answer_later_entry = AnswerLater.objects.create(question_id=question_id, user_id=user_id,
																	answered_on=None, device_type=device_type)
					context = {"message": 'answer updated in answer later', "question_id": question_id,
							   "user_id": user_id, }
					return SuccessResponse(context, status=status.HTTP_201_CREATED)

		if report_question_cta and question_id and user_id and report_reason_id:
			if not QuestionReport.objects.filter(question_id=question_id, user_id=user_id):
				reported_question = QuestionReport.objects.create(question_id=question_id, user_id=user_id,
																  report_reason_id=report_reason_id,
																  device_type=device_type,
																  question_user_id=question.user_id)
				context = {"message": "question reported", "question_id": question_id, "reported_by_user_id": user_id,
						   "reported_reason_id": report_reason_id}
				return SuccessResponse(context, status=status.HTTP_201_CREATED)
			else:
				return ErrorResponse("question has already been reported by the user", status=status.HTTP_403_FORBIDDEN)


class CollegeDepartmentAPI(APIView):
	"""
	APi to fetch the child colleges of a college being searched
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, version, request, format=None):
		flag = request.query_params.get('flag')
		slug = request.query_params.get('slug', None)
		pk = request.query_params.get('college_id', None)
		try:
			if slug:
				pk = college_helper.college_id_from_slug(slug,flag)

			departments = College.objects.filter(entity_reference=pk, published='published').values('name', 'location_id',
																									'status', 'published')
			serializer = CollegeDepartmentserializer(departments, many=True)
			return SuccessResponse(serializer, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeGalleryAPI(APIView):
	""""
	Gallery of the College.

	EndPoint : api/<int:version>/institution/institution-gallery/
	int:version -> 1

	Pass the value of college_id or slug as query params
	Query Params:
	college_id or slug
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				context = college_helper.college_gallery_helper(college_id, flag=flag)
			else:
				context = college_helper.college_gallery_helper_v2(college_id, flag=flag)

			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeListingHeaderAPI(APIView):
	"""
	To get College Listing Header Content

	EndPoint : api/<int:version>/institution/header-content

	GET :
		-> api/1/institution/header-content?url=https://engineering.careers360.com/colleges/list-of-engineering-colleges-in-tamil-nadu&page_type=facets
		-> QUERY_PARAMS: url,page_type
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):
		request_data = request.GET.copy()
		url = request_data.get('url')
		page_type = request_data.get('page_type')

		try:
			context = college_helper.college_listing_header_helper(url, request_data, page_type)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeListingFAQAPI(APIView):
	"""
	To get College Listing FAQ

	EndPoint : api/<int:version>/institution/listing/faq

	GET :
		-> api/1/institution/listing/faq?url=https://engineering.careers360.com/colleges/list-of-engineering-colleges-in-tamil-nadu
		-> QUERY_PARAMS: url,
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):
		request_data = request.GET.copy()
		url = request_data.get('url')
		context = []
		try:
			if url:
				question_id = Question.objects.filter(listing_url=url, is_faq=1, entity_type='college_facet').values('id','title')
				
				for question in question_id:
					answers = QuestionAnswer.objects.filter(question_id=question['id']).values('text')

					for answer in answers:
						context.append({"question": question['title'], "answer": answer['text']})

				return SuccessResponse(context, status=status.HTTP_200_OK)
			else:
				return SuccessResponse({'Required': 'URL Not Found.'}, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class AffilatedCollegesAPI(APIView):
	
	"""
	endpoint = api/<int:version>/institution/affilated-colleges
	pass


	pass college_id and slug in query params
	college_id = api/1/institution/AffilatedColleges?college_id=<int:id>
	slug = api/1/institution/AffilatedColleges/?<slug>

	"""
	
	permission_classes = (
		ApiKeyPermission,
	)
	

	def get(self, request, version, format=None, **kwargs):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
				
			
			page_domain = request.query_params.get("Domain", request.headers.get("Domain", request.data.get("Domain")))
			host_domain = 'https://www.careers360.com/'
			if upgrade == 'old':
				context = college_helper.college_affiliate_helper(college_id, page_domain, host_domain, flag=flag)
			else:
				context = college_helper.college_affiliate_helper_v2(college_id, page_domain, host_domain, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class BrowseByDegreeAPI(APIView):
	""""
	endpoint = api/<int:version>/institution/BrowseByDegreeAPI/",
	get = api/<int:version>/institution/BrowseByDegreeAPI/",

	pass college_id and slug in query params
	college_id = api/<int:version>/institution/BrowseByDegreeAPI/<int:pk>",
	slug = api/<int:version>/institutiBrowseon/BrowseByDegreeAPI/<slug>
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				context = college_helper.college_browse_degree_helper(college_id, flag=flag)
			else:
				context = college_helper.college_browse_degree_helper_v2(college_id, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)




class CollegeOtherExamsAPI(APIView):
	"""
	To Get Others Exams

	EndPoint : api/<int:version>/institution/other-exam

	GET :
		-> api/1/institution/other-exam?domain=1
		-> domain = 1
	"""

	permission_classes=(
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):

		request_data = request.GET.copy()
		domain = request_data.get('stream')
		flag = request.query_params.get('flag', 0)
		try:
			if domain:
				context = college_helper.college_other_exam_helper(domain, flag=flag)
				return SuccessResponse(context, status=status.HTTP_200_OK)
			else:
				return SuccessResponse({"exception": "Domain Not Found"}, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class AdmissionblockCollegesAPI(APIView):
	"""
	To admission blocks API

	EndPoint : api/<int:version>/institution/college-courses/

	GET :
		-> api/<int:version>/institution/college-courses?college_id=1
		-> college_id = 1
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):

		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if CollegeCourse.objects.filter(college_id=college_id, college__published="published").exists() is False:
				return ErrorResponse(message="false", status=status.HTTP_404_NOT_FOUND)
			if upgrade == 'old':
				context = college_helper.college_admission_block_helper(college_id, flag=flag)
			else:
				context = college_helper.college_admission_block_helper_v1(college_id, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeRankingBubbleGraphAPI(APIView):
	"""
	API to fetch the data points regarding the bubble graph
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, fortmat=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		ranking_authority = request.query_params.get('ranking_authority', 'NIRF')
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				context = college_helper.college_graph_helper(college_id,ranking_authority, flag=flag)
			else:
				context = college_helper.college_graph_helper_v1(college_id,ranking_authority, flag=flag)
			if type(context) in [dict]:
				context = context['data']
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegeRankingOverviewAPI(APIView):
	"""
	APi to fetch the data related to the ranking by the college
	END POINT: api/<int:version>/institution/institution-ranking-overview/
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):

		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag')
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				context = college_helper.college_ranking_overview_helper(college_id, flag=flag)
			else:
				context = college_helper.college_ranking_overview_helper_v2(college_id, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)

	
		  
class CollegeDiversityAPI(APIView):
	"""
	TO Retrive Student Diversity of College.

	ENDPOINT -> api/<int:version>/institution/institution-diversity/

	GET -> api/1/institution/institution-diversity/?college_id=8
		->Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):

		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', None)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)

			context = college_helper.college_diversity_helper(college_id, flag=flag)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegePlacementFilterAPI(APIView):
	"""
	TO Retrive College Placement Filter.

	ENDPOINT -> api/<int:version>/institution/placement-filter/

	GET -> api/1/institution/placement-filter/?college_id=8&stream_id=1&duration=5
		-> Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		college_id = request.query_params.get('college_id', None)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if college_id :
				filter_list = college_helper.college_placement_filter_helper(college_id)
				return SuccessResponse({'data': filter_list}, status=status.HTTP_200_OK)
			return ErrorResponse({'message': 'College Id Is Mandatory.'}, status=status.HTTP_400_BAD_REQUEST)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegePlacementOverviewAPI(APIView):
	"""
	TO Retrive College Placement Stats.

	ENDPOINT -> api/<int:version>/institution/placement-overview/

	GET ->api/1/institution/placement-overview/?college_id=8&stream_id=2&duration=2
		->Required (college_id)

	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):

		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		stream_id = request.query_params.get('stream_id', 0)
		duration = request.query_params.get('duration', 0)
		graph_filter = request.query_params.get('graph_filter', None)
		ranking_authority = request.query_params.get('ranking_authority', 'NIRF')
		flag = request.query_params.get('flag', 0)
		is_overview = request.query_params.get('is_overview', 0)
		level_id = request.query_params.get('level_id', None)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		response = {}

		try:
			context = {}
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)

			if upgrade == "old":
				context = college_helper.college_placement_overview_helper(college_id=college_id, global_stream_id=stream_id, duration=duration, graph_filter=graph_filter, ranking_authority=ranking_authority, flag=flag, level_id=level_id)
			else:
				context = college_helper_v1.college_placement_overview_helper(college_id=college_id, global_stream_id=stream_id, duration=duration, graph_filter=graph_filter, ranking_authority=ranking_authority, flag=flag, level_id=level_id)

			if is_overview and context['data_response']['placements']:
				context['data_response']['placements'] = remove_tags_from_string(context['data_response']['placements'])

			# # # For Author Details
			# if flag: ## cache key set from CollegeExamArticlesSubmenuAPI 
			# 	cache.delete(f"Submenu__data__dict__college_{college_id}")

			# auth_details = cache.get(f"Submenu__data__dict__college_{college_id}")
			# target_name = 'placement'
			# if auth_details:	
			# 	auth_data = next((item for item in auth_details if item["submenu_name"] == target_name), None)
			# 	response.update({'author_details':auth_data})
			# else:
			# 	response.update({'author_details': get_college_submenu_updates(college_id, target_name, flag).get(target_name)})

			response.update({
				'latest_year': context.get('latest_year'),
				'data_response': context.get('data_response'), 
				'filter_list': context.get('filter_list')
				})

			return SuccessResponse(response, status=status.HTTP_200_OK)

		except Exception as e:
			context = {'message':str(e)}
			print(f'traceback at process message: {traceback.format_exc()}')
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegePlacementOverviewInsightAPI(APIView):
	
	permission_classes = (
		ApiKeyPermission,
	)
	
	def get_placement_percentage(self, p_data):
		total_no_placed = total_graduating_students = 0
		try:
			for pd in p_data:
				total_no_placed = total_no_placed + int(pd['no_placed'] or 0)
				total_graduating_students = total_graduating_students + int(pd['graduating_students'] or 0)
				try:
					placement_percentage = (total_no_placed / total_graduating_students) * 100
				except ZeroDivisionError:
					placement_percentage = 0
				placement_percentage = round(placement_percentage)
			return placement_percentage
		except Exception as e:
			return None
		
	def get_avg_median_salary(self, ms_data):
		try:
			for data in ms_data:
				median_salary = avg = 0
				if data['median_salary'] != None:
					median_salary = median_salary + int(data['median_salary'] or 0)
					avg += 1
				try:
					median_salary = round(median_salary / avg)
				except ZeroDivisionError:
					median_salary = 0
			return median_salary
		except Exception as e:
			return None
		
	def get_insights_data(self, college_id, ranking_id, year, stream_id, duration):
		overall_rank = RankingUploadList.objects.filter(college=college_id, ranking__id=ranking_id).values('overall_rank')[0][
				'overall_rank']
		placement_data = CollegePlacement.objects.filter(
			Q(published='published') & Q(stream=stream_id) & Q(programme=duration) & Q(year=year)).values(
			'median_salary', 'no_placed', 'graduating_students')
		college_median_salary = self.get_avg_median_salary(ms_data=placement_data.filter(college_id=college_id))
		college_placement = self.get_placement_percentage(p_data=placement_data.filter(college_id=college_id))
		
		ms_count = pp_count = count = 0
		for i in range(1, int(overall_rank)):
			better_college = RankingUploadList.objects.filter(ranking__id=ranking_id, overall_rank=str(i)).values(
				'college_id')
			if better_college:
				filter = placement_data.filter(college_id__in=better_college)
				
				ms = self.get_avg_median_salary(ms_data=filter)
				if ms and ms < college_median_salary:
					ms_count += 1
					
				pp = self.get_placement_percentage(p_data=filter)
				if pp and pp < college_placement:
					pp_count += 1
				count += 1
		
		return [count, ms_count, pp_count]
	
	def get(self, request, version, format=None, **kwargs):
		
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		college_id = request.query_params.get('college_id', None)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			
			stream_id = request.query_params.get('stream_id', None)
			duration = request.query_params.get('duration', None)
			ranking_authority = request.query_params.get('ranking_authority', 'NIRF')
			
			data_response = college_helper.college_overview_insight_helper(college_id, stream_id, duration, ranking_authority)
			if data_response:
				return SuccessResponse(data_response, status=status.HTTP_200_OK)
			else:
				return SuccessResponse({'message': "No Data Available."}, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CollegePlacementDetailAPI(APIView):
	"""
	TO Retrive College Placement Details.

	ENDPOINT -> api/<int:version>/institution/placement-detail/

	GET -> api/1/institution/placement-detail/?stream_id=2&college_id=8
		-> Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):

		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if upgrade == 'old':
				data_response = college_helper.college_placement_detail_helper(college_id, flag=flag)
			else:
				data_response = college_helper.college_placement_detail_helper_v2(college_id, flag=flag)
			return SuccessResponse(data_response, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class DownloadBrochureCoursesAPI(APIView):
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		try:
			college_id = request.query_params.get('college_id')
			brochure_courses = college_helper.college_download_brochure_course_hepler(college_id)
			return SuccessResponse(brochure_courses, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class DownloadBrochureAPI(APIView):
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		course_id = request.query_params.get('course_id')
		user_id = request.query_params.get('user_id')
		device = request.query_params.get('device')
		brochure_type = request.query_params.get('brochure_type', 'C360')
		url = request.query_params.get('url')
		try:
			CollegeExamCtaSlice.objects.create(uid=user_id, action='download-brochure', device=device,
										college_course_id=course_id, brochure_type=brochure_type,
										action_location='college_view_widget', url=url)

			brochure_pdf_path = f'{settings.CDN_MEDIA_DIR}{CollegeCourse.objects.filter(id=course_id,brochure_pdf_path__isnull=False).first().brochure_pdf_path}'
			return SuccessResponse(brochure_pdf_path, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class KnowYourChancesCtaAPI(APIView):
	"""
	TO Retrive Know Your Chances CTA.

	ENDPOINT -> api/<int:version>/institution/know-your-chances-cta/

	GET -> api/1/institution/know-your-chances-cta/?college_id=8
		-> Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None, **kwargs):

		slug = request.query_params.get('slug')
		college_id = request.query_params.get('college_id')
		flag = request.query_params.get('flag', 0)
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)

			context = college_helper.know_your_chances_cta_helper(college_id, flag=flag)
			return SuccessResponse(context,status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class EnquireCtaAPI(APIView):
	"""
	CTA for Enquire

	endpoint: api/<int:version>/institution/enquire-cta

	GET -> api/1/institution/enquire-cta?course_id=55
	Query Params:
	Required (course_id)
	action_location
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def brochure_check(self, college_id, stream, degree):
		details = AdmissionDomainStream.objects.filter(college_id=college_id).values('domain', 'upload_brochure',
																					 'degree')
		if not details:
			return None

		for i in details:
			if i['domain'] == 'all':
				return i['upload_brochure']
			elif str(stream) == i['domain']:
				if not i['degree']:
					return i['upload_brochure']
				elif degree == i['degree']:
					return i['upload_brochure']

		return None

	def get(self, request, version, **kwargs):
		flag = request.query_params.get('flag')
		# slug = request.query_params.get('slug',None)
		# pk = request.query_params.get('college_id',None)
		# if slug:
		#   pk = college_helper.college_id_from_slug(slug,flag)
		course_id = request.query_params.get('course_id')
		action_location = request.query_params.get('action_location')
		user_id = request.query_params.get('user_id')
		device = request.query_params.get('device')
		try:
			college_course = None
			if course_id:
				college_course = \
					CollegeCourse.objects.filter(id=course_id).values('id', 'college_id', 'degree_domain', 'credential',
																	'degree_id', 'study_mode', 'brochure_pdf_path')[0]
				if college_course['study_mode'] == 4 or college_course['credential'] == 2:
					pdf = CourseBrochure.objects.filter(course_id=course_id).values_list('upload_brochure', flat=True)
					college_course['college_brochure'] = pdf[0] if pdf else None
				else:
					college_course['college_brochure'] = self.brochure_check(college_course['college_id'],
																			college_course['degree_domain'],
																			college_course['degree_id'])
				if action_location:
					try:
						if college_course['college_brochure']:
							brochure = CollegeExamCtaSlice.objects.create(uid=user_id, action='download-brochure', device=device,
																	college_course_id=course_id, brochure_type='Official',
																	action_location=action_location)
						else:
							brochure = CollegeExamCtaSlice.objects.create(uid=user_id, action='download-brochure', device=device,
																	college_course_id=course_id, brochure_type='C360',
																	action_location=action_location)
						entity = CollegeExamCtaEntitiesSlice.objects.create(college_exam_cta_id=brochure.id,
																	entity_id=college_course['college_id'],
																	entity_type='College')
					except:
						return ErrorResponse(message='error', status=status.HTTP_400_BAD_REQUEST)

			return SuccessResponse(college_course, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)

class CollegeCutoffFilterAPI(APIView):
	"""
	CTA for Compare
	endpoint: api/<int:version>/institution/college-cutoff
	GET -> api/1/institution/college-cutoff/?college_id=8
	Query Params:
	Required (college_id)
	slug
	"""
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		context = {}
		college_id = request.query_params.get('college_id')
		slug = request.query_params.get('slug',None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)

			if not college_id:
				return ErrorResponse("College does not exists 1")

			data = CollegeAdmissionDetails.objects.select_related('college').filter(college_id=college_id).values('cutoffs','college__short_name','college__name').first()

			heading_college_short_name = data.get('college__short_name')
			heading_college_full_name = data.get('college__name')
			# heading_college_name = heading_college_short_name.strip() if heading_college_short_name and heading_college_short_name.strip() else (heading_college_full_name.strip() if heading_college_full_name and heading_college_full_name.strip() else "")
			# faq_heading_title = f"About Cutoff at {heading_college_name}"
			faq_heading_title = f"About Cutoff at {heading_college_short_name.strip() if heading_college_short_name and heading_college_short_name.strip() else (heading_college_full_name.strip() if heading_college_full_name and heading_college_full_name.strip() else '')}".strip()

			cutoff_text = data['cutoffs']
			if not CPCutoffFinal.objects.filter(college_id=college_id).exists():	

				data_placements = college_helper.extract_h2_sections_content(cutoff_text, faq_heading_title)

				context['cutoff_data'] = [{
					'cutoffs': data_placements.get('content'),
					'header_list': data_placements.get('heading_list'),
					'data': data_placements.get('card_content'),
				}]

				context['message']="Cutoff does not exists 2"
				return SuccessResponse(context,status=status.HTTP_200_OK)

			gender_id = request.query_params.get('gender_id', 0)
			page_domain = request.headers.get("HTTP_X_DOMAIN", request.data.get("x-Domain", request.query_params.get('Domain')))
			request_data = deepcopy(request.query_params)
			request_data['gender_id'] = gender_id
			if upgrade == "old":
				context = college_helper.cutoff_filter_helper(request_data, college_id=college_id, page_domain=page_domain, flag=flag)
			else:
				context = college_helper_v1.cutoff_filter_helper(request_data, college_id=college_id, page_domain=page_domain, flag=flag)
			# data = CollegeAdmissionDetails.objects.filter(college_id=college_id).values('cutoffs') if CollegeAdmissionDetails.objects.filter(college_id=college_id).values('cutoffs') else None

			# context.update(college_helper.cutoff_filter_helper(request_data,college_id=college_id,page_domain=page_domain, flag=flag))
			# data = CollegeAdmissionDetails.objects.filter(college_id=college_id).values('cutoffs') if CollegeAdmissionDetails.objects.filter(college_id=college_id).values('cutoffs') else None
			# heading_list = []
			# cutoff_text = data['cutoffs']
			# soup = BeautifulSoup(cutoff_text, 'html.parser')
			# tags = soup.find_all(['h2', 'h3'])
			# for tag in tags:
			# 	updated_id = tag.get_text().replace(' ', '_')
			# 	tag['id'] = updated_id
			# 	heading_list.append({
			# 	'tag': tag.name,
			# 	'id': tag.get_text()
			# 	})
			# context['cutoff_data'] = [{'cutoffs': str(soup),'header_list':heading_list}]

			data_placements = college_helper.extract_h2_sections_content(cutoff_text, faq_heading_title)

			context['cutoff_data'] = [{
				'cutoffs': data_placements.get('content'),
				'header_list': data_placements.get('heading_list'),
				'data': data_placements.get('card_content'),
			}]

			return SuccessResponse(context,status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)

		

class RedirectionCtasAPI(APIView):
	"""
	CTA for Compare

	endpoint: api/<int:version>/institution/redirection-cta

	GET -> api/1/institution/redirection-cta/?college_id=8
	Query Params:
	Required (college_id)
	course_id
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		college_id = request.query_params.get('college_id')
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)

			context = {
				'all_certification': f'https://www.careers360.com/courses-certifications/all-courses?credential=2&provider={college_id}',
				'admission_redirection': url_helper.child_page_url(college_id, 'admission'),
				'facility_redirection': url_helper.child_page_url(college_id, 'facilities'),
				'all_degrees_redirection': url_helper.child_page_url(college_id, 'courses'),
				'placement_redirection': url_helper.child_page_url(college_id, 'placement'),
				'all_qna_redirection': url_helper.child_page_url(college_id, 'all-questions')
			}
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class CourseListDownloadPDFAPI(APIView):
	"""
	CTA for pdf download of course list

	endpoint: api/<int:version>/institution/course-list-pdf

	GET -> api/1/institution/course-list-pdf/?college_id=8
	Query Params:
	Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		college_id = request.query_params.get('college_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		child_page = request.query_params.get('child_page', 10)
		user_id = request.query_params.get('user_id', None)
		try:
			user_id = int(user_id)
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			send_course_list_cta_email_pdf(self,user_id=user_id, college_id=college_id, child_page=child_page)

			return SuccessResponse("Mail Sent Successfully", status=status.HTTP_200_OK)
		except Exception as e:
			context= {}
			context['message'] = str(e)
			return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)

class CollegeListDownloadPDFAPI(APIView):
	"""
	CTA for pdf download of college list

	endpoint: api/<int:version>/institution/college-list-pdf

	GET -> api/1/institution/college-list-pdf/?college_id=8
	Query Params:
	Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		college_id = request.query_params.get('college_id')
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		user_id = request.query_params.get('user_id', None)
		try:
			user_id = int(user_id)
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			send_college_list_cta_email_pdf(self,college_id=college_id, user_id=user_id)

			return SuccessResponse("Mail Sent Successfully", status=status.HTTP_200_OK)
		except Exception as e:
			context= {}
			context['message'] = str(e)
			return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)

class PlacementReportAPI(APIView):
	""" 
	CTA for Placement Roport.
	EndPoint: api/<int:version>/institution/placement-report-cta
	GET -> api/1/institution/placement-report-cta?college_id=8
	Query Params: Required (college_id)"""
	def get(self, request, version, **kwargs):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		course_id = request.query_params.get('course_id', None)
		user_id = request.query_params.get('user_id')
		flag = request.query_params.get('flag')
		try:
			user_id = int(user_id)
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			send_placement_report_cta_pdf_email(self,user_id=user_id, course_id=course_id, college_id=college_id)
			context = {}
			context['college_id'] = college_id
			context['course_id'] = course_id
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context= {}
			context['message'] = str(e)
			return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)
	


class AdmissionDownloadPDFAPI(APIView):
	"""
	CTA for pdf download of admission details

	endpoint: api/<int:version>/institution/admission-details-pdf

	GET -> api/1/institution/admission-details-pdf/?college_id=8
	Query Params:
	Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		college_id = request.query_params.get('college_id')
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		user_id = request.query_params.get('user_id', None)
		try:
			user_id = int(user_id)
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)

			course_id = request.query_params.get('course_id')

			send_admission_donwload_cta_email_pdf(self,user_id=user_id, course_id=course_id, college_id=college_id)
			context = {}
			context['college_id'] = college_id
			context['course_id'] = course_id
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {}
			context['message'] = str(e)
			return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)


class BreadcrumbAPI(APIView):
	"""
	Create breadcrumb corresponding to a specific college
	ENDPOINT: api/<int:version>/institution/breadcrumb?college_id=2 or ?slug=university/indian-institute-of-technology-delhi
	"""
	
	permission_classes = (
		ApiKeyPermission,
	)
	
	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		college_id = request.query_params.get('college_id', None)
		course_id = request.query_params.get('course_id', None)
		course_slug =  request.query_params.get('course_slug', None)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if course_slug and not course_id:
				course_id = college_helper.course_id_from_slug(course_slug)
				college_course = CollegeCourse.objects.get(id=course_id)
				if not college_id:
					college_id = college_course.college_id
			
			page_domain = request.query_params.get("Domain", request.headers.get("Domain", request.data.get("Domain")))
		
			context = college_helper.college_breadcrumb_helper(college_id,page_domain,course_id)
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class FeeStructureDownloadPDFAPI(APIView):
	"""
	CTA for pdf download of fee structure

	endpoint: api/<int:version>/institution/college-fees-structure-pdf

	GET -> api/1/institution/college-fees-structure-pdf?college_id=8
	Query Params:
	Required (college_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		# child_page = 10 is hardcoded into the task_service function, hence not accepted in the api
		flag = request.query_params.get('flag')
		college_id = request.query_params.get('college_id', None)
		slug = request.query_params.get('slug', None)
		user_id = request.query_params.get('user_id')
		try:
			user_id = int(user_id)
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)

			course_id = request.query_params.get('course_id')
			send_fee_structure_cta_pdf_email(self,course_id, college_id, user_id)

			context = {}
			context['course_id'] = course_id
			context['college_id'] = college_id

			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {}
			context['message'] = str(e)
			return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)


class DownloadBrochureMailerAPI(APIView):
	"""
	CTA for download course brochure

	endpoint: api/<int:version>/institution/download-brochure-mailer

	GET -> api/1/institution/download-brochure-mailer?course_id=8
	Query Params:
	Required (course_id)
	"""
	permission_classes = (
		ApiKeyPermission, 
	)

	def get(self, request, version, **kwargs):
		course_id = request.query_params.get('course_id')
		college_id = request.query_params.get('college_id')
		slug = request.query_params.get('slug', None)
		user_id = request.query_params.get('user_id', 0)
		# try:
		user_id = int(user_id)
		if slug:
			course_id = college_helper.course_id_from_slug(slug)

		send_download_brochure_email(self,college_id, course_id, user_id=user_id)
		context = college_helper.download_enquire_c360pdf_checker(college_id=college_id,course_id=course_id)
		context['course_id'] = course_id
		context['college_id'] = college_id
		return SuccessResponse(context, status=status.HTTP_200_OK)
		# except Exception as e:
		# 	context = {}
		# 	context['message'] = str(e)
		# 	return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)

class EnquireMailerAPI(APIView):
	"""
	CTA for enquire brochure mailer

	endpoint: api/<int:version>/institution/enquire-mailer

	GET -> api/1/institution/enquire-mailer?course_id=8
	Query Params:
	Required (course_id)
	"""
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		course_id = request.query_params.get('course_id')
		college_id = request.query_params.get('college_id')
		slug = request.query_params.get('slug', None)
		user_id = request.query_params.get('user_id', None)
		try:
			user_id = int(user_id)
			if slug:
				course_id = college_helper.course_id_from_slug(slug)
			send_enquire_brochure_email(self,college_id=college_id, course_id=course_id, user_id=user_id)

			context = college_helper.download_enquire_c360pdf_checker(college_id=college_id,course_id=course_id)
			context['course_id'] = course_id
			context['college_id'] = college_id
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {}
			context['message'] = str(e)
			return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)



class CertificateDetailPDFAPI(APIView):
	"""
	CTA for pdf download of admission details

	endpoint: api/<int:version>/institution/certificate-detail-pdf

	GET -> api/1/institution/certificate-detail-pdf/?course_id=8
	Query Params:
	Required (course_id)
	"""

	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, **kwargs):
		course_id = request.query_params.get('course_id')
		slug = request.query_params.get('slug', None)
		user_id = request.query_params.get('user_id', None)
		try:
			user_id = int(user_id)
			if slug:
				course_id = college_helper.course_id_from_slug(slug)
			send_certification_brochure_email(self,course_id=course_id, user_id=user_id)

			context = {}
			context['course_id'] = course_id
			# context['college_id'] = college_id
			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {}
			context['message'] = str(e)
			return ErrorResponse(context,status=status.HTTP_400_BAD_REQUEST)

class ClientCollegeDownloadBrochureAPI(APIView):
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		try:
			domain_id = request.query_params.get('domain_id')
			data = college_helper.client_college_helper(domain_id=domain_id)
			return SuccessResponse(data, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CutoffCtaPdfAPI(APIView):
	
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		college_id = request.query_params.get('college_id', None)
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
			user_id = request.query_params.get('user_id', None)
			send_cutoff_cta_pdf_email(self,college_id=college_id, user_id=user_id)
			return SuccessResponse("Mail sent Successfully", status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CollegeAccreditationOverviewAPI(APIView):
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		college_id = request.query_params.get('college_id', None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)

			if upgrade == "old":
				context = college_helper.college_accredition_overview_helper(college_id, flag=flag)
			else:
				context = college_helper_v1.college_accredition_overview_helper(college_id, flag=flag)

			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class DownloadEnquireCtaUpdateAPI(APIView):
	
	permission_classes=(ApiKeyPermission,)

	def get(self, request, version, format=None):
		request_get = request.query_params
		uid = request_get.get('uid',0)
		action = request_get.get('action','')
		stat_entity_id = request_get.get('entity_id',0)
		stat_entity_type = request_get.get('entity_type','')

		if not uid or not action or not stat_entity_id or not stat_entity_type:
			return ErrorResponse(message=f'Required parameter not found.',status=status.HTTP_400_BAD_REQUEST)

		resp_dict = {
			"message": "NO entry found",
			"result": False,
			"user_action_location":None
		}

		user_action_location = User.objects.filter(id=uid).values('action_location').first()
		if user_action_location:
			resp_dict['user_action_location']  =  user_action_location['action_location']

		if CollegeExamCtaUserStats.objects.filter(uid=uid, entity_id=stat_entity_id, entity_type=stat_entity_type, action=action).exists():
			resp_dict['message'] , resp_dict['result'] = "entry found", True

		return SuccessResponse(resp_dict, status=status.HTTP_200_OK)


	def post(self, request, version, *args, **kwargs):
		uid = request.data.get('uid')
		action = request.data.get('action')
		# device = request.data.get('device','desktop')
		college_course_id = request.data.get('college_course_id',0)
		brochure_types = request.data.get('brochure_types',[])
		action_location = request.data.get('action_location',"")
		entity_id = request.data.get('entity_id',0) #college_id , exam_id 
		entity_type = request.data.get('entity_type','college') # college, college_course,
		stat_entity_id  =request.data.get('stat_entity_id',0)
		stat_entity_type = request.data.get('stat_entity_type',"")
		url = request.data.get('url','')

		device = request.headers.get("Device-Type")
		if not device:
			device = request.data.get("device","desktop")

		if device in ['Android', 'ios', 'android']  and college_course_id in ["null", None]:
			college_course_id = 0

		if not uid or not action or not url:
			return ErrorResponse(message=f'Required parameter not found.',status=status.HTTP_400_BAD_REQUEST)

		try:
			if int(college_course_id) == 0:
				college_course_id = None
				
			if uid:
				if len(brochure_types)>=1:
					for brochure_type in brochure_types:
						college_exam_cta = CollegeExamCtaSlice.objects.create(uid=uid, action=action, device=device, college_course_id=college_course_id, brochure_type=brochure_type, action_location=action_location, url=url)
						CollegeExamCtaEntitiesSlice.objects.create(college_exam_cta=college_exam_cta, entity_id=entity_id, entity_type=entity_type)
				else:
					college_exam_cta = CollegeExamCtaSlice.objects.create(uid=uid, action=action, device=device, college_course_id=college_course_id, brochure_type='', action_location=action_location, url=url)
					CollegeExamCtaEntitiesSlice.objects.create(college_exam_cta=college_exam_cta, entity_id=entity_id, entity_type=entity_type)
			if not CollegeExamCtaUserStats.objects.filter(uid=uid, entity_id=stat_entity_id, entity_type=stat_entity_type, action=action).exists():
				CollegeExamCtaUserStats.objects.create(uid=uid, entity_id=stat_entity_id, entity_type=stat_entity_type, action=action, count=1)
			else:
				CollegeExamCtaUserStats.objects.filter(uid=uid, entity_id=stat_entity_id, entity_type=stat_entity_type, action=action).update(count=F('count')+1)
			
			return SuccessResponse({"message": "success", "id": entity_id}, status=status.HTTP_201_CREATED)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)



class FatfooterAPI(APIView):

	permission_classes=(ApiKeyPermission,)

	def get(self,request,version, format=None):
		
		slug = request.query_params.get('slug',None)
		college_id = request.query_params.get('college_id',None)
		flag = request.query_params.get('flag', 0)
		upgrade = request.query_params.get('upgrade', OPTMIZED_PARAM)
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if int(college_id) in [587,1195,1545,1196,25468]:
				message='Fatfooter temporarily removed for selected foreign colleges with ids -> 587,1195,1545,1196,25468'
				return SuccessResponse({'message':message,'flag':0},status=status.HTTP_200_OK)
			else:
				if upgrade == 'old':
					context = college_helper.fat_footer_helper(college_id, flag=flag)
				else:
					context = college_helper.fat_footer_helper_v2(college_id, flag=flag)
				return SuccessResponse(context,status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)


class CourseOnlineCertificateCTARedirectionAPI(APIView):
	"""
	   To get course online and certificate cta redirection url
	"""
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		course_id = request.query_params.get('course_id', None)
		slug = request.query_params.get('slug', None)
  
		if slug:
			course_id = college_helper.course_id_from_slug(slug)
		try:
			course = CollegeCourse.objects.get(id=course_id)
	
			if course.credential == 2:
				utm_medium = request.query_params.get('utm_medium', 'certificate-view')
			elif course.credential == 0 and course.study_mode == 4:
				utm_medium = request.query_params.get('utm_medium', 'online-degree-view')
			elif course.credential == 1 and course.study_mode == 4:
				utm_medium = request.query_params.get('utm_medium', 'online-diploma-view')
			else:
				utm_medium = ""
	
			course_relevant_url = None
			course_relevant = CourseRelevantLinkUrl.objects.filter(college_course_id=course_id, relevant_links='official_course_url').first()
			if course_relevant and course_relevant.relevant_url:
				course_relevant_url = course_relevant.relevant_url
			
			context = {
				'course_relevant_url':f'{course_relevant_url}?utm_source=careers360&utm_campaign=careers360&utm_medium={utm_medium}' if course_relevant_url else '',
			}
			return SuccessResponse(context, status=status.HTTP_200_OK)

		except Exception as e:
				return SuccessResponse('Course id not valid', status=status.HTTP_200_OK)
		
class CollegeListingSeoTagsAPI(APIView):
	"""
	TO Get Listing Seo Tags.
	ENDPOINT -> api/<int:version>/institution/listing-seo-tags/
	GET -> api/1/institution/listing-seo-tags?domain&state&city&branch&degree&ownership&institutions&mode&stream
		-> parmas domain,state,city,branch,degree,ownership,institutions,mode,stream,exam,type
	"""
	permission_classes=(
		ApiKeyPermission,
		)
		
	def get(self, request, version, format=None, **kwargs):
		
		request_data = request.GET.copy()
		context = dict()

		aliasData = list(UrlAlias.objects.filter(alias=request_data.get('slug')).values('id', 'h1_tag'))
		if aliasData:
			aliasID = aliasData[0]['id']
			metaDetails = list(MetaTags.objects.filter(page_url=aliasID).values('title',
																				'meta_desc',
																				'meta_og_title',
																				'meta_og_type',
																				'meta_og_description',
																				'meta_og_url',
																				'meta_og_image',
																				'meta_og_image_height',
																				'meta_og_image_width',
																				'twitter_card',
																				'twitter_title',
																				'twitter_desc',
																				'twitter_url',
																				'twitter_image',
																				'twitter_image_width',
																				'twitter_image_height',
																				'meta_og_site_name'))
			if metaDetails:
				metaDetails = metaDetails[0]
				context.update(metaDetails)
				if context['title']:
					context['listing_h1_tag'] = context['title'].split(':')[0]

		return SuccessResponse(context, status=status.HTTP_200_OK)



class FatfooterStaticAPI(APIView):
	"""
		TO Get Fatfooter static url.
	"""
	def get(self,request,version, format=None):
		data = {}
		most_viewed_courses = {}
		browse_most_popular_courses = {}
		browse_trending_reads = {}
		explore_trending_courses = [
			{"label":"Digital Marketing Courses",
			"url":"https://www.careers360.com/courses-certifications/digital-marketing-courses-brpg"},
			{"label":"Fashion Design Courses",
			"url":"https://www.careers360.com/courses-certifications/fashion-design-courses-brpg"},
			{"label":"Data Science Courses",
			"url":"https://www.careers360.com/courses-certifications/data-science-courses-brpg"},
			{"label":"Interior Design Courses",
			"url":"https://www.careers360.com/courses-certifications/interior-design-courses-brpg"},
			{"label":"Graphic Designing Courses",
			"url":"https://www.careers360.com/courses-certifications/graphic-designing-courses-brpg"},
			{"label":"Cyber Security Courses",
			"url":"https://www.careers360.com/courses-certifications/cyber-security-courses-brpg"},
			{"label":"Nursing Courses",
			"url":"https://www.careers360.com/courses-certifications/nursing-courses-brpg"},
			{"label":"Tally Courses",
			"url":"https://www.careers360.com/courses-certifications/tally-courses-brpg"},
			{"label":"Data Analysis Courses",
			"url":"https://www.careers360.com/courses-certifications/data-analysis-courses-brpg"},
			{"label":"Web Designing Courses",
			"url":"https://www.careers360.com/courses-certifications/web-designing-courses-brpg"},
			{"label":"Artificial Intelligence Courses",
			"url":"https://www.careers360.com/courses-certifications/artificial-intelligence-courses-brpg"},
			{"label":"Ethical Hacking Courses",
			"url":"https://www.careers360.com/courses-certifications/ethical-hacking-courses-brpg"}
			  
		]
		explore_free_courses = [
			{"label":"Free Digital Marketing Courses",
			"url":"https://www.careers360.com/courses-certifications/free-digital-marketing-courses"},
			{"label":"Free Artificial Intelligence Courses",
			"url":"https://www.careers360.com/courses-certifications/free-artificial-intelligence-courses"},
			{"label":"Free Data Analysis Courses",
			"url":"https://www.careers360.com/courses-certifications/free-data-analysis-courses"},
			{"label":"Free Cyber Security Courses",
			"url":"https://www.careers360.com/courses-certifications/free-cyber-security-courses"},
			{"label":"Free Data Science Courses",
			"url":"https://www.careers360.com/courses-certifications/free-data-science-courses"},
			{"label":"Free Cloud Computing Courses",
			"url":"https://www.careers360.com/courses-certifications/free-cloud-computing-courses"},
			{"label":"Free Python Courses",
			"url":"https://www.careers360.com/courses-certifications/free-python-courses"},
			{"label":"Free Fashion and Textile Courses",
			"url":"https://www.careers360.com/courses-certifications/free-fashion-and-textiles-courses"},
			{"label":"Free Graphic Designing Courses",
			"url":"https://www.careers360.com/courses-certifications/free-graphic-designing-courses"},
			{"label":"Free Web Designing Courses",
			"url":"https://www.careers360.com/courses-certifications/free-web-designing-courses"}
			
		]
		
		most_popular_branches = [
			{"label":"General Management Courses",
			"url":"https://www.careers360.com/courses-certifications/general-management-courses-brpg"},
			{"label":"Teaching and Education Courses",
			"url":"https://www.careers360.com/courses-certifications/teaching-and-education-courses-brpg"}, 
			{"label":"Financial Management Courses",
			"url":"https://www.careers360.com/courses-certifications/financial-management-courses-brpg"},   
			{"label":"Public Health Courses",
			"url":"https://www.careers360.com/courses-certifications/public-health-courses-brpg"},  
			{"label":"Web Development Courses",
			"url":"https://www.careers360.com/courses-certifications/web-development-courses-brpg"},  
			{"label":"Programming Courses",
			"url":"https://www.careers360.com/courses-certifications/programming-courses-brpg"},  
			{"label":"Cyber Security Courses",
			"url":"https://www.careers360.com/courses-certifications/cyber-security-courses-brpg"},  
			{"label":"Mathematics Courses",
			"url":"https://www.careers360.com/courses-certifications/mathematics-courses-brpg"},  
			{"label":"Digital Marketing Courses",
			"url":"https://www.careers360.com/courses-certifications/digital-marketing-courses-brpg"},  
			{"label":"Project Management Courses",
			"url":"https://www.careers360.com/courses-certifications/project-management-courses-brpg"},  
			{"label":"Data Science Courses",
			"url":"https://www.careers360.com/courses-certifications/data-science-courses-brpg"},  
			{"label":"Mechanical Engineering Courses",
			"url":"https://www.careers360.com/courses-certifications/mechanical-engineering-courses-brpg"},  
			{"label":"Explore All Courses",
			"url":"https://www.careers360.com/courses-certifications/all-courses"}	
		]
		most_popular_platforms = [
			{"label":"Upgrad Courses",
			"url":"https://www.careers360.com/courses-certifications/upgrad-courses-list-org"},
			{"label":"Udemy Courses",
			"url":"https://www.careers360.com/courses-certifications/udemy-courses-list-org"},
			{"label":"edx Courses",
			"url":"https://www.careers360.com/courses-certifications/edx-courses-list-org"},
			{"label":"Swayam Courses",
			"url":"https://www.careers360.com/courses-certifications/swayam-courses-list-org"},
			{"label":"Coursera Courses",
			"url":"https://www.careers360.com/courses-certifications/coursera-courses-list-org"},
			{"label":"Futurelearn Courses",
			"url":"https://www.careers360.com/courses-certifications/futurelearn-courses-list-org"},
			{"label":"Mindmajix Technologies Courses",
			"url":"https://www.careers360.com/courses-certifications/mindmajix-technologies-courses-list-org"},
			{"label":"Vskills Courses",
			"url":"https://www.careers360.com/courses-certifications/vskills-courses-list-org"},
			{"label":"MSBM Courses",
			"url":"https://www.careers360.com/university/msbm/courses-frnp"},
			{"label":"Emeritus Courses",
			"url":"https://www.careers360.com/courses-certifications/emeritus-courses-list-org"},
			{"label":"Simpliv Learning courses",
			"url":"https://www.careers360.com/courses-certifications/simpliv-learning-courses-list-org"},
			{"label":"Explore All Providers",
			"url":"https://www.careers360.com/courses-certifications/list-of-providers"}
		]
		popular_reads = [
			{"label":"10 Reasons to Enrol Yourself in a Digital Marketing Course",
			"url":"https://www.careers360.com/courses-certifications/articles/10-reasons-enrol-yourself-in-digital-marketing-course"},
			{"label":"8 Must-Have Skills for AWS Cloud Architects",
			"url":"https://www.careers360.com/courses-certifications/articles/8-must-have-skills-for-aws-cloud-architects"},
			{"label":"Planning to Upskill Yourself? Enrol for a Program in Data Science",
			"url":"https://www.careers360.com/courses-certifications/articles/planning-upskill-yourself-enrol-for-program-in-data-science"},
			{"label":"25+ Tips for Improving Your Graphic Design Skills",
			"url":"https://www.careers360.com/courses-certifications/articles/25-tips-for-improving-your-graphic-design-skills"},
			{"label":"Top Universities in India Offering Cyber Security Courses",
			"url":"https://www.careers360.com/courses-certifications/articles/top-universities-in-india-offering-cyber-security-courses"},
			
		]
		professional_guides = [
			{"label":"15+ Courses for Learning Data Mining",
			"url":"https://www.careers360.com/courses-certifications/articles/15-courses-for-learning-data-mining"},
			{"label":"How to Make a Career in the Field of Artificial Intelligence",
			"url":"https://www.careers360.com/courses-certifications/articles/how-make-career-in-field-of-artificial-intelligence"},
			{"label":"Top 10 Benefits of Holding a Certification in Business Intelligence",
			"url":"https://www.careers360.com/courses-certifications/articles/top-10-benefits-of-holding-certification-in-business-intelligence"},
			{"label":"Which are the best certification courses for Photography in India",
			"url":"https://www.careers360.com/courses-certifications/articles/which-are-best-certification-courses-for-photography-in-india"},
			{"label":"A Beginner's Guide to Pursue Python Programming",
			"url":"https://www.careers360.com/courses-certifications/articles/python-programming-course-beginners-guide-pursue-career"},
   
		]
		knowledge_boosters = [
			{"label":"Want to Pursue a Career in Blockchain Technology? Here is all that you need to Know",
			"url":"https://www.careers360.com/courses-certifications/articles/want-pursue-career-in-blockchain-technology"},
			{"label":"How Entrepreneurs Can Use Machine Learning to Make their Business Successful?",
			"url":"https://www.careers360.com/courses-certifications/articles/how-entrepreneurs-can-use-machine-learning-make-their-business-successful"},
			{"label":"The Scope of Artificial Intelligence in India",
			"url":"https://www.careers360.com/courses-certifications/articles/scope-of-artificial-intelligence-in-india"},
			{"label":"Top 10 Online Courses for Travel Lovers",
			"url":"https://www.careers360.com/courses-certifications/articles/top-10-online-courses-for-travel-lovers"},
			{"label":"10 Best Certification Courses After Hospital and Healthcare Management",
			"url":"https://www.careers360.com/courses-certifications/articles/10-best-certification-courses-after-hospital-and-healthcare-management"},
		]
		most_viewed_courses['explore_trending_courses'] = explore_trending_courses
		most_viewed_courses['explore_free_courses'] = explore_free_courses
		browse_most_popular_courses['most_popular_branches'] = most_popular_branches
		browse_most_popular_courses['most_popular_platforms'] = most_popular_platforms
		browse_trending_reads['popular_reads'] = popular_reads
		browse_trending_reads['professional_guides'] = professional_guides
		browse_trending_reads['knowledge_boosters'] = knowledge_boosters
		data['most_viewed_courses'] = most_viewed_courses
		data['browse_most_popular_courses'] = browse_most_popular_courses
		data['browse_trending_reads'] = browse_trending_reads
		data['flag'] = 1
		return SuccessResponse(data, status=status.HTTP_200_OK)
	

	
class CollegeReviewDetailFilterAPI(APIView):
	
	"""
	Retrive Overview of College Review .

	EndPoint : api/<int:version>/colleges/institution-detail-review-filter
	"""
	permission_classes = (ApiKeyPermission,)

	def get(self, request, version, format=None):
		request_data = request.GET.copy()
		flag = request.query_params.get('flag')
		
		

		review_filters = deepcopy(request_data)
		if request.GET.get('review_flag',None):
			key,filter_data = review_filter_cache_helper(request)
			if filter_data:
				context = filter_data
			else:
				# degree_filter = MongoUtils().get_degree_filter_data(request)
				# stream_filter = MongoUtils().get_stream_filter_data(request)
				# branch_filter = MongoUtils().get_branch_filter_data(request)
				# study_mode_filter = MongoUtils().get_studymode_filter_data(request)
				context = {}
				mongo_db = MongoUtils()
				context['sorting']= mongo_db.apply_sorting()
				context['rating'] = mongo_db.get_rating()
				t1 = threading.Thread(target=mongo_db.get_degree_filter_data, args=(request,))
				t2 = threading.Thread(target=mongo_db.get_stream_filter_data, args=(request,))
				t3 = threading.Thread(target=mongo_db.get_branch_filter_data, args=(request,))
				t4 = threading.Thread(target=mongo_db.get_studymode_filter_data, args=(request,))
				t1.start(); t2.start(); t3.start(); t4.start();
				t1.join(); t2.join(); t3.join(); t4.join();
				stream_filter = request.session.get('mng_stream_filter')
				degree_filter = request.session.get('mng_degree_filter')
				branch_filter = request.session.get('mng_branch_filter')
				study_mode_filter = request.session.get('mng_study_mode_filter')
				context['streams'] = stream_filter
				context['degrees'] = degree_filter
				context['branches'] = branch_filter
				context['study_modes'] = study_mode_filter

				if 'mng_stream_filter' in request.session.keys():
					del request.session['mng_stream_filter']
				if 'mng_degree_filter' in request.session.keys():
					del request.session['mng_degree_filter']
				if 'mng_branch_filter' in request.session.keys():
					del request.session['mng_branch_filter']
				if 'mng_study_mode_filter' in request.session.keys():
					del request.session['mng_study_mode_filter']

				mongo_db.client.close()
				cache.set(key, context,1800)

			return SuccessResponse(context, status=status.HTTP_200_OK)

		if request_data.get('slug'):
			college_id = college_helper.college_id_from_slug(request_data.get('slug'),flag)

			request_data['college_id']=college_id
			review_filters['college_id']=college_id

		if request_data['college_id']:
			try:
				response = college_helper.college_review_detail_filter_helper(request_data)

				if request_data.get('degree'):
					review_filters['degree'] = ''
					review_filters['branch'] = request_data.get('branch')
					review_filters['study_mode'] = request_data.get('study_mode')
					context = college_helper.college_review_detail_filter_helper(review_filters)
				if request_data.get('degree'):
					tmpDict = []
					for ctx in context['degree']:
						if str(ctx['id']) not in request_data.get('degree','').split(","):
							tmpDict.append(ctx)
					response['degree'] = (response['degree'] + tmpDict)
				# response = response

				if request_data.get('branch'):
					review_filters['branch'] = ''
					review_filters['degree'] = request_data.get('degree')
					review_filters['study_mode'] = request_data.get('study_mode')
					context = college_helper.college_review_detail_filter_helper(review_filters)
				if request_data.get('branch'):
					tmpDict = []
					for ctx in context['branch']:
						if str(ctx['id']) not in request_data.get('branch','').split(","):
							tmpDict.append(ctx)
					response['branch'] = (response['branch'] + tmpDict)
				# response = response

				if request_data.get('study_mode'):
					review_filters['study_mode'] = ''
					review_filters['branch'] = request_data.get('branch')
					review_filters['degree'] = request_data.get('degree')
					context = college_helper.college_review_detail_filter_helper(review_filters)
				if request_data.get('study_mode'):
						tmpDict = []
						for ctx in context['study_mode']:
							if str(ctx['id']) not in request_data.get('study_mode','').split(","):
								tmpDict.append(ctx)
						response['study_mode'] = (response['study_mode'] + tmpDict)
				# response = response

				return SuccessResponse(response, status=status.HTTP_200_OK)
			except Exception as e:
				return ErrorResponse(message=f'Enter valid slug or id or {e}.',status=status.HTTP_400_BAD_REQUEST)
		return ErrorResponse(message=f'Enter valid slug or college_id.',status=status.HTTP_400_BAD_REQUEST)


class CourseListingH1TagAPI(APIView):
	permission_classes = (ApiKeyPermission,)

	def get(self, request, version, format=None):
		context = {}
		h1_tag = None
		title = None
		description = None

		try:
			h1_tag, title, description = college_helper.generate_h1_title_desc(request_data=request.GET)
			context['h1_tag'] = h1_tag
			context['title'] = title
			context['description'] = description
			return SuccessResponse(context,status=status.HTTP_200_OK)
		except Exception as e:
			return ErrorResponse(message=f'Enter valid slug or id or {e}.',status=status.HTTP_400_BAD_REQUEST)


class HealthCheckAPI(APIView):


	def get(self, request, format=None):
		context = {'status':'OK'}
		return SuccessResponse(context,status=status.HTTP_200_OK)

		

class CollegeEsUpdateAPI(APIView):

	permission_classes = (
		ApiKeyPermission,
		)

	def get(self,request,version,college_id,format=None):
		from cnext_backend.services.institute_service import InstituteService
		es_update_service = InstituteService()
		es_update_service.build_college_cache_with_args(college_list = [college_id],flag=1)
		return SuccessResponse('hello',status=status.HTTP_200_OK)

class CollegeExamDatesAPI(APIView):
	permission_classes = (
		ApiKeyPermission,
		)
	
	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		college_id = request.query_params.get('college_id', None)
		date_time = request.query_params.get('year', datetime.datetime.now())
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			seriailizer = college_helper.college_exam_dates_helper(college_id, date_time)
			if len(seriailizer)==0:
				seriailizer='No dates found.'
			return SuccessResponse(seriailizer, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_200_OK)

class CollegeCertificationDatesAPI(APIView):
	"""
		TO Retrive College/University Certification Dates.

		ENDPOINT -> api/<int:version>/institution/college-certification-dates

		GET ->api/1/institution/college-certification-dates?college_id=8
			->Required (college_id or slug such as slug=university/indian-institute-of-technology-delhi)

	"""
	permission_classes = (
		ApiKeyPermission,
	)

	def get(self, request, version, format=None):
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		date_time = request.query_params.get('year',datetime.datetime.now())
		try:
			if slug:
				college_id = college_helper.college_id_from_slug(slug,flag)
				course_id = college_helper.course_id_from_slug(slug)
			seriailizer = college_helper.college_certification_dates_helper(college_id, course_id, date_time)
			# if len(seriailizer)==0:
			# 	seriailizer='No dates found.'
			return SuccessResponse(seriailizer, status=status.HTTP_200_OK)
		except Exception as e:
			context = {'message':str(e)}
			return SuccessResponse(context,status=status.HTTP_500_INTERNAL_SERVER_ERROR)
		

class CollegeContactDetailsMailerAPI(APIView):
	"""
	CTA for college contact details button
	ENDPOINT: api/1/institution/college-contact-details-mailer
	MANDATORY PARAMS: user_id, college_id or slug
	"""
	permission_classes = ( 
		ApiKeyPermission,
	)

	def get(self,request,version, format=None):
		college_id = request.query_params.get('college_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		user_id   = request.query_params.get('user_id', None)
		child_page = int(request.query_params.get('child_page', 10))
		if not user_id:
			return ErrorResponse("User Id is mandatory, user must be logged in")
		user = User.objects.get(id=user_id)
		
		if not user.is_authenticated:
			return ErrorResponse("User must be logged in")
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			if college_id:
				context = college_helper.college_overview_helper(college_id)
				send_college_contact_details_cta_email(self,user_id=user_id, college_id=college_id, child_page=child_page)
				return SuccessResponse(context,status=status.HTTP_200_OK)
		except Exception as e:
			return ErrorResponse(message=f'college not found error: {str(e)}',status=status.HTTP_404_NOT_FOUND)


class UpdateCollegeCache(APIView):

	permission_classes = (
		ApiKeyPermission,
		)

	def update_apis(self, api, college_id):
		faq_mappings = {
			1: 'college',
			2: 'college_course_listing',
			3: 'college_admission',
			4: 'college_placement',
			5: 'college_cut_off'
		}
		headers = {
			'Content-Type': 'application/json',
			'x-api-key': settings.WEB_API_KEY
		}
		if api == '/institution/institution-faq':
			for k, v in faq_mappings.items():
				url = f"{settings.BASE_URL}api/1{api}?college_id={college_id}&college_faq={k}&flag=1"
				requests.get(url, headers=headers)
		else:
			url = f"{settings.BASE_URL}api/1{api}?college_id={college_id}&flag=1"
			requests.get(url, headers=headers)
		print("REQUEST COMPLETE.")

	def get(self, request, version, format=None):
		entity_type = request.query_params.get('entity_type')
		college_id = request.query_params.get('entity_id')
		flag = 1

		if not college_id:
			return ErrorResponse(message="Please Enter College Id.")

		try:
			time1 = time.perf_counter()
			caching_apis = list(CnextCachingApi.objects.all().values_list('url', flat=True))
			with concurrent.futures.ThreadPoolExecutor(len(caching_apis)) as workers:
				api_result = [workers.submit(self.update_apis, api, college_id) for api in caching_apis]
				concurrent.futures.wait(api_result)
			time2 = time.perf_counter()

			institution_service = InstituteService()

			elastic_listing_updation_thread = threading.Thread(target=institution_service._elastic_listing_updation, args=(college_id,))
			elastic_listing_updation_thread.start()

			elastic_course_listing_updation_thread = threading.Thread(target=institution_service._elastic_course_listing_updation, args=(college_id,))
			elastic_course_listing_updation_thread.start()

			elastic_course_listing_updation_thread = threading.Thread(target=institution_service._elastic_abroad_course_listing_updation, args=(college_id,))
			elastic_course_listing_updation_thread.start()

			build_course_cache_thread = threading.Thread(target=institution_service._build_course_cache, args=(college_id, flag))
			build_course_cache_thread.start()

			time.sleep(1)

			urls = college_url(college_id)

			update_cdn = threading.Thread(target=cdn_purge_urls, args=([urls],), kwargs={'entity_type': 'college', 'article_type': None})
			update_cdn.start()
			time3 = time.perf_counter()

			reload_page_thread = threading.Thread(target=institution_service.reload_page_after_invalidation, kwargs={'colleges_count': 10})
			reload_page_thread.start()
			print("CACHING...")

			context = {
				'status': 'College Cache Build Successfull.',
			}

			return SuccessResponse(context, status=status.HTTP_200_OK)
		except Exception as e:
			return ErrorResponse(message=e)


class CollegeBrochureTypesAPI(APIView):
	"""
	College brochure api
	ENDPOINT: api/1/institution/college-brochure-types
	MANDATORY PARAMS: college_id or slug
	"""
	permission_classes = ( 
		ApiKeyPermission,
	)

	def get(self,request,version, format=None):
		college_id = request.query_params.get('college_id', None)
		course_id = request.query_params.get('course_id', None)
		slug = request.query_params.get('slug', None)
		flag = request.query_params.get('flag')
		try:
			if slug and not college_id:
				college_id = college_helper.college_id_from_slug(slug,flag)
			
			if college_id:

				context = college_helper.download_enquire_c360pdf_checker(college_id=college_id, course_id=course_id)
				context['course_id'] = course_id
				context['college_id'] = college_id

				return SuccessResponse(context,status=status.HTTP_200_OK)
		except Exception as e:
			return ErrorResponse(message=f'college not found error: {str(e)}',status=status.HTTP_404_NOT_FOUND)

		return SuccessResponse(message=f'college not found error',status=status.HTTP_404_NOT_FOUND)

class AicteCollegePlacementGraph(APIView):

	"""
	AICTE College Placement Graph on Overview Page

	ENDPOINT: api/<int:version>/institution/aicte-college-placement-graph/
	version=1
	MANDATORY PARAMS: college_id or slug
	"""

	permission_classes = (
		ApiKeyPermission,
		)

	def get(self, request, version, format=None):
		college_id = request.query_params.get('college_id')
		slug = request.query_params.get('slug')
		flag = request.query_params.get('flag')
		if slug and not college_id:
			college_id = college_helper.college_id_from_slug(slug,flag)

		if college_id:
			try:
				placement_graph_data = college_helper.college_aicte_placement_data_helper(college_id=college_id, flag=flag)
				return SuccessResponse(placement_graph_data,status=status.HTTP_200_OK) 
			except Exception as e:
				return ErrorResponse(message=f"College Error: {str(e)}", status=status.HTTP_404_NOT_FOUND)
		return ErrorResponse(message=f"College id missing.", status=status.HTTP_404_NOT_FOUND)


class CollegeExamsTweetsNewsAPI(APIView):
	permission_classes = (ApiKeyPermission,)

	def get(self, request, version, *args, **kwargs):
		slug = request.query_params.get("slug")
		entity_id = request.query_params.get("college_id",'')
		entity_type = request.query_params.get("entity_type",'').split(',')

		flag = request.query_params.get("flag",0)
		tweet_limit = request.query_params.get("tweet_limit",4)
		news_limit = request.query_params.get("news_limit",8)
		upgrade = request.query_params.get("upgrade", OPTMIZED_PARAM)

		if slug and not entity_id:
			entity_id = college_helper.college_id_from_slug(slug,flag)

		if not entity_id:
			return ErrorResponse("Entity id require.",status=status.HTTP_400_BAD_REQUEST)

		response_data = {
					"tweets": [],
					"news": [],
				}
		try:
			if upgrade == "old":
				tweets, news = college_helper.get_latest_tweets_news(flag, entity_id.split(','), entity_type, None, int(tweet_limit), int(news_limit))
			else:
				tweets, news = college_helper_v1.get_latest_tweets_news(flag, entity_id.split(','), entity_type, None, int(tweet_limit), int(news_limit))
			response_data = {
						"tweets": tweets,
						"news": news,
					}
			return SuccessResponse(response_data,status=status.HTTP_200_OK)
		except Exception as error:
			print("error:",error)
			return ErrorResponse("Something needs your attentions.",status=status.HTTP_400_BAD_REQUEST)


class CollegeConsumerH1Data(APIView):
	"""
	This api to be used in college consumer only
	"""
	permission_classes = (
		ApiKeyPermission,
		)
	
	def post(self, request, version, format=None):
		college_ids = request.data.get('college_id',[])
		pattern_id = request.data.get('pattern_id',[])
		meta_tag = request.data.get('meta_tag',[])

		instance = CollegeMetaDataTags({"college_id":college_ids,"pattern_id":pattern_id,"meta_tag":meta_tag})
		execution = instance.college_meta_tag_service()
		try:
			if execution:
				for college_id in college_ids:				
					college_helper.college_header_helper(college_id,flag=True)
		except Exception as e:
			print('error while updatig cache',e)

		return SuccessResponse("Done",status=status.HTTP_200_OK)


class CollegeSearchAPI(APIView):
    """
    API to search for colleges by name.
    ENDPOINT: api/<int:version>/colleges/search/
    version=1

    params:
    query: The search keyword for the college name or short name.
    limit: Optional parameter to specify the number of results. Default is 100.
    exclude_college_id: ID of the college to exclude from the search results.
    """

    permission_classes = (ApiKeyPermission,)

    def get(self, request, version, format=None):
        query = request.query_params.get('query', '').strip()
        limit = int(request.query_params.get('limit', 100))
        exclude_college_id = request.query_params.get('exclude_college_id', None)

        if not query:
            return ErrorResponse(
                {
                    'message': 'Query parameter is required',
                    'status': 0
                }, 
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            colleges = college_helper.college_search_helper(query, limit, exclude_college_id)

            return SuccessResponse(colleges, status=status.HTTP_200_OK)

        except Exception as e:
            context = {
                'message': str(e)
            }
            return ErrorResponse(context, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
		
  
class CollegeFeeContentAPI(APIView):
    """
		API to retrieve fee-related content for a specific college.
		Endpoint: api/<int:version>/institution/college-fee-content/
		GET:
			- api/1/institution/college-fee-content/?college_id=2
			- api/1/institution/college-fee-content/?slug=<college_slug>
		Query Parameters:
			- college_id: (int) Unique identifier of the college.
			- slug: (str) Unique slug of the college.
		Returns:
			- Fee structure and related financial details for the specified college.
    """
    permission_classes = (
			ApiKeyPermission,
		)

    def get(self, request, version, format=None):
        slug = request.query_params.get('slug')
        college_id = int(request.query_params.get('college_id', 0))
        flag = request.query_params.get('flag', 0)
        try:
            try:
                if slug:
                    college_id = int(college_helper.college_id_from_slug(slug,flag))
            except Exception as e:
                return ErrorResponse({'message':'check the slug or college_id'},status=status.HTTP_400_BAD_REQUEST)
            college_fee_overview = CollegeFeeOverviewCachingHelper(flag=flag)
            data = college_fee_overview._get_college_from_es_by_key(college_id)
            if not data:
                return SuccessResponse({}, status=status.HTTP_200_OK)

            for section in data.get("fee_section", []):
                fee_details = section.get("fee_details", {})
                table = fee_details.get("table", [])
                trimmed_table = table[:5]
                fee_details["table"] = trimmed_table


            return SuccessResponse(data, status=status.HTTP_200_OK)
        except Exception as e:
            import sys,os
            context = {'message':str(e)}
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno)
            return SuccessResponse(context,status=status.HTTP_200_OK)

