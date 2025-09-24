import copy
import os
import re
import random
from bs4 import BeautifulSoup
from django.db.models import Case, When, Value as V, F, Q, Count, Sum, Avg, Subquery, Max, CharField
from collections import defaultdict
from django.conf import settings
from itertools import chain, groupby

import requests
from seo.models import UrlAlias,MetaTags
import re,pytz,sys
from datetime import datetime, timezone,timedelta,date
from rest_framework.pagination import PageNumberPagination
from django.core.cache import cache
from mainsite.models import Domain, BaseHit
from seo.models import Keywords
from users.models import User
from exams.models import Exam,ExamDetails
from cnext_backend.apps.institutions.helpers.elastic_helpers import CollegeDetailCachingHelper
from django.db.models.functions import Concat
from institutions.helpers.common_helper import convert_gmt_to_ist_time, get_college_submenu_updates, get_college_submenu_author_data
from institutions.models import (
	College,
	CollegeCourse,
	ProgrammeDate,
	NotableAlumniLevelMapping,
	CollegeExamCtaSlice,
	SocialMediaGallary,
	CollegeReview,
	RankingUploadList,
	Ranking,
	QuestionKeyword,
	Question,
	CollegePlacement,
	CollegeAccrediationApproval,
	CollegeCourseExam,
	Exam,
	Gender,
	ApprovalAccrediation,
	CollegeAdmissionDetails,
	CollegeFacility,
	ProgrammeCertificate,
	ProgrammeCourseCategory,
	ProgrammeServiceProvider,
	ProgrammeContentProvider,
	ProgrammeFAQs,
	CollegeData,
	CPCutoffFinal,
	CollegeExamCtaEntitiesSlice,
	AdmissionDomainStream,
	QuestionFilter,
	FeesBifurcation,
	CourseApprovalAccrediation,
	ProgrammeCurriculum,
	CourseApplication,
	CourseStudyMode,
	ProgrammeCareers,
	ProgrammeSkills,
	ProgrammeOffering,
	CertificateProvidingAuthority,
	CourseLearningMode,
	ProgrammeModeOfDelivery,
	ProgrammeInstructionMedium,
	Company,
	CourseJob,
	Instructor,
	JobQualification,
	CollegeCompare,
	CPProductCampaignItems,
	CPProductMapping,
	CPProductCampaign,
	CollegeReviewMedia,
	CollegeReviewUserVote,
	PlacementDegrees,
	ClientCollegeBrochure,
	CPCaste,
	CPAdmissionCategory,
	CPGender,
	DegreeDomain,
	BranchStream,
	DegreesDomainCount,
	CollegeMedia,
	SocialVideoUrl,
	Degrees,
	CollegeApprovalNaccLog,
	QuestionAnswer,
	CollegeExam,
	CollegeCourseDomains,
	StudyAbroadStream,
	DegreeDomainSaStreamMap,
	Branches,
	PreferredEducationLevel,
	AictePlacement,
	Tweets,
	RelateTo,
	)
from institutions.api import serializers, custom_serializers
from content.models import Article,ArticleEntities
from exams.models import ExamArticleMapping,ExamDates
from utils.helpers.common import get_data_from_django
from institutions.forms import CollegeCutoffForm
from institutions.helpers import url_helper
from institutions.helpers import ranking_helper
from utils.helpers.common import get_profile_picture_url
from operator import itemgetter
from utils.helpers.common import remove_tags_from_string
from institutions.helpers.query_helper import QueryForCollegeGraphData
import concurrent.futures
import pytz
from django.db.models import Count, Case, When, IntegerField, F

UTC = pytz.utc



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


def question_id_or_slug(slug=None, question_id=None):
	cache_key = f'question_id_from_slug_{question_id}'
	try:
		temp_question_id = cache.get(cache_key)
		
		if not temp_question_id:
			temp_question_id = UrlAlias.objects.filter(alias=slug).first().source
			cache.set(cache_key, temp_question_id, settings.MAX_CACHE_TIMEOUT)
	except:
		context = {'message':"Question id not present in the data absent at the moment"}
		return context
	
	question_id = re.search('qna\/question\/(.*)',temp_question_id).group(1)
	return question_id
	

def college_id_from_slug(slug,flag):
	cache_key = f'college_id_from_slug_{slug}'
	college_id = 0
	if flag:
		cache.delete(cache_key)
	try:
		# temp_col_id = cache.get(cache_key)
		# if not temp_col_id:
		temp_col_id = UrlAlias.objects.filter(alias=slug, source__isnull=False).first().source
			# cache.set(cache_key, temp_col_id, 0)

	except Exception as e:
		return college_id
	
	try:
		if re.search('college\/(.*\d)\/',temp_col_id): 
			college_id=re.search('college\/(.*\d)\/',temp_col_id).group(1)
			return college_id
		if re.search('college\/(.*\d)',temp_col_id):
			college_id = re.search('college\/(.*\d)',temp_col_id).group(1)
			return college_id
	except Exception as e:
		return college_id
		

def course_id_from_slug(slug):
	cache_key = f'course_id_from_slug_{slug}'
	course_id = 0
	try:
		temp_cor_id = cache.get(cache_key)
		if not temp_cor_id:
			temp_cor_id = UrlAlias.objects.filter(alias=slug,source__isnull=False,status = 1).first().source
			cache.set(cache_key, temp_cor_id, settings.MAX_CACHE_TIMEOUT)
	except:
		return course_id
	try:
		if re.search('college\/.*\d\/course\/(.*)',temp_cor_id):
			course_id=re.search('college\/.*\d\/course\/(.*)',temp_cor_id).group(1)

		elif re.search('college\/.*\d\/certificate\/(.*)',temp_cor_id):
			course_id = re.search('college\/.*\d\/certificate\/(.*)',temp_cor_id).group(1)
		else: 
			course_id=0
		
		return course_id

	except Exception as e:
		return course_id

def get_child_colleges_v2(college_id) -> set:
	"""Fetch all child colleges, including nested children, in an optimized way using set."""
	college_id = int(college_id)
	# Fetch direct child college IDs (Uses entity_reference_published index)
	child_ids = set(College.objects.filter(
		entity_reference=college_id, published='published'
	).values_list('id', flat=True))  # Convert to set early

	# Fetch nested child college IDs (Uses entity_reference_published index)
	nested_child_ids = set(College.objects.filter(
		entity_reference__in=child_ids, published='published'
	).values_list('id', flat=True))

	# Combine all IDs using set union (fastest way)
	all_child = child_ids | nested_child_ids | {college_id}

	return all_child

def get_child_colleges(college_id):
	child_ids = list(College.objects.filter(entity_reference=college_id,published='published').values_list('id',flat=True))
	all_child = College.objects.filter(Q(entity_reference__in=child_ids,published='published') | Q(id__in=child_ids) | Q(id=college_id))
	return all_child
		
def get_child_colleges_affiliated(college_id):
	child_ids = list(College.objects.filter(entity_reference=college_id,published='published').values_list('id',flat=True))
	all_child = College.objects.filter(Q(entity_reference__in=child_ids,published='published') | Q(id__in=child_ids) | Q(id=college_id)).values('id','type_of_entity','sub_entity','name','short_name','entity_reference','university_category','ownership','institute_type_1','institute_type_2','published','status')
	return all_child


def currency_format_college(number):
	"""
	function to get currency format
	:param number:
	:return: currency format
	"""
	if number >= 10000000:
		n = number / 10000000
		if float(n).is_integer():
			if "%i" % n == '1':
				return "%i" % n + ' Crore'
			else:
				return "%i" % n + ' Crores'
		else:
			return "%.2f" % n + ' Crores'
	elif number >= 100000:
		n = number / 100000
		if float(n).is_integer():
			if "%i" % n == '1':
				return "%i" % n + ' Lakh'
			else:
				return "%i" % n + ' Lakhs'
		else:
			return "%.2f" % n + ' Lakhs'
	elif number >= 1000:
		n = number / 1000
		if float(n).is_integer():
			return "%i" % number
		else:
			return "%.2f" % n + ' K'

	elif number < 1000:
		if float(number).is_integer():
			return "%i" % number
		else:
			return "%.2f" % number


def college_notable_alumni_helper(page_type, college_id, alumni_name, **kwargs):
	cache_key = f'institute_{college_id}_alumni_{page_type}_{alumni_name}'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_alumnies = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)

	if not cached_alumnies:
		alumnies = (
			NotableAlumniLevelMapping.objects
			.filter(college=college_id, alumni__published=1)
			.annotate(alumni__sort_order=F("sort_order"))
			.values(
				'alumni__name',
				'alumni__current_designation',
				'alumni__fb_wiki_linkedin_twitter',
				'alumni__alumni_photo',
				'alumni__company__name',
				'alumni__sort_order',
				'alumni__remark'
			)
			.distinct()
		)
		alumnies = alumnies.order_by(
			F('sort_order').asc(nulls_last=True),
			'alumni__name',
			F('alumni__alumni_photo').desc(nulls_last=True),
		)

		if alumni_name:
			alumnies = alumnies.filter(alumni__name__icontains=alumni_name)

		for i in alumnies:
			if i['alumni__alumni_photo']:
				i['alumni__alumni_photo'] = f"{settings.CDN_MEDIA_DIR}{i['alumni__alumni_photo']}"	
			else:
				i['alumni__alumni_photo']=None

		if page_type == 'overview':
			alumnies = alumnies[:20]
		cached_alumnies = alumnies
		if not cached_alumnies:
			cached_alumnies=None
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, cached_alumnies)
	return cached_alumnies

def extract_institute_accredidation_or_approval(value):
	approval_accrediation = ApprovalAccrediation.objects.filter(id=int(value)).values('short_name','full_name').exclude(id=19).first()
	return approval_accrediation

def extract_approval_accreditations(college_id):
	institute_check = CollegeAccrediationApproval.objects.filter(college=college_id,status='published')
	context = {}
	final_approvals,final_accreditations = [],[]
	if institute_check:
		for i in institute_check.values('value','accrediation_approval_type'):
			if i['accrediation_approval_type'] == 'college_approvals':
				approvals = extract_institute_accredidation_or_approval(value=i['value'])
				final_approvals.append(approvals)
			elif i['accrediation_approval_type'] == 'college_accrediation':
				accreditations = extract_institute_accredidation_or_approval(i['value'])
				final_accreditations.append(accreditations)
		college_accreditations = final_accreditations 
		college_approvals = final_approvals
		context = {
			'flag':1,
			'accreditation':college_accreditations,
			'approvals':college_approvals
			}
		return context
	else:
		flag=int(0)
		context = {
			'flag':flag,
			'accreditation':final_accreditations,
			'approvals':final_approvals
			}
		return context


def popular_college_course_helper(course_id,**kwargs):
	cache_key = f'course_{course_id}_popular_courses'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	popular_cached_course = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not popular_cached_course :
		course = CollegeCourse.objects.get(id=course_id)
		stream = course.degree_domain
		level = course.level
		branch = course.branch_id
		study_mode = course.study_mode
		degree = course.degree_id
		credential = course.credential

		if not study_mode:
			study_mode = CourseStudyMode.objects.filter(course_id=course_id).first().mode
		
		
		year_check = (datetime.now() - timedelta(weeks=52)).astimezone(pytz.utc)
		if credential != 2:
			colleges_new = CollegeCourse.objects.filter(status=1,published='published',branch_id=branch,degree_domain=stream,degree_id=degree,study_mode=study_mode,level=level,college__published='published',college__popular_stream = stream).annotate(course_id=F('id')).values("college_id","college__name","course_name","course_id").exclude(college_id=course.college_id)

			courses = CollegeCourse.objects.filter(college_id__in=colleges_new.values_list("college_id"),degree_domain=stream,published='published',status=1)


			course_downloads = CollegeExamCtaSlice.objects.filter(action='download-brochure', updated_on__gte=year_check,college_course__branch_id=branch,college_course__degree_domain=stream,college_course__degree_id=degree).exclude(college_course_id=0).values('college_course_id').annotate(downloads = Count('id')).order_by('-downloads')
			course_dict = {}
			for course_download in course_downloads:
				course_dict[course_download.get('college_course_id')] = course_download.get('downloads')
			
			top_course_list = []
			for course in courses:
				if course.id in course_dict:
					top_course_list.append({'course_id':course.id,'donload_brochure_count':course_dict.get(course.id)})
			
			top_course_list = sorted(top_course_list, key=lambda d: d['donload_brochure_count'],reverse=True) 
			if len(top_course_list)<3:
				for i in colleges_new:
					temp={}
					temp['course_id'] = i['course_id']
					top_course_list.append(temp)
		if credential ==2:
			colleges_new = CollegeCourse.objects.filter(status=1,published='published',branch_id=branch,degree_id=degree,college__published='published',credential=credential).annotate(course_id=F('id')).values("college_id","college__name","course_name","course_id").exclude(college_id=course.college_id)
			top_course_list = []
			for i in colleges_new:
					temp={}
					temp['course_id'] = i['course_id']
					top_course_list.append(temp)

		
		unique_colleges = []
		counter = 0
		for i_dict in top_course_list:
			college_id = CollegeCourse.objects.get(id=i_dict.get("course_id")).college_id
			if not college_id in unique_colleges:
				unique_colleges.append({"college_id":college_id,"course_id":i_dict.get("course_id")})
				counter = counter + 1
				if counter == 3:
					break
		
		popular_course_colleges = []
		for i in unique_colleges:
			temp = {}
			college = College.objects.get(id=i.get('college_id'))
			temp['id'] = college.id
			temp['name'] = college.name
			temp['college_url'] = f"https://www.careers360.com/{url_helper.college_url(temp['id']) }" if url_helper.college_url(temp['id']) else None
			temp['course_name'] = CollegeCourse.objects.get(id=i.get("course_id")).course_name
			temp['course_url'] = f"https://www.careers360.com/{url_helper.course_url(course_id=i.get('course_id'),college_id=temp['id'])}" if url_helper.course_url(course_id=i.get("course_id"),college_id=temp['id']) else None
			logo = SocialMediaGallary.objects.filter(college_id=temp['id'])
			temp['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
			popular_course_colleges.append(temp)
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,popular_course_colleges)
		return popular_course_colleges
	return popular_cached_course

def popular_college_course_helper_v1(course_id,**kwargs):
	cache_key = f'course_{course_id}_popular_courses'
	flag = kwargs.get('flag',0)
	college_detail_es_helper = CollegeDetailCachingHelper()
	popular_cached_course = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if popular_cached_course :
		return popular_cached_course
	course = CollegeCourse.objects.filter(id=course_id).values('id', 'college_id','degree_domain', 'level', 'branch_id', 'study_mode', 'degree_id', 'credential').first()
	stream = course['degree_domain']
	level = course['level']
	branch = course['branch_id']
	study_mode = course['study_mode']
	degree = course['degree_id']
	credential = course['credential']

	if not study_mode:
		study_mode = CourseStudyMode.objects.filter(course_id=course_id).first().mode
	
	year_check = (datetime.now() - timedelta(weeks=52)).astimezone(pytz.utc)
	if credential != 2:
		colleges_new = CollegeCourse.objects.filter(status=1,published='published',branch_id=branch,degree_domain=stream,degree_id=degree,study_mode=study_mode,level=level,college__published='published',college__popular_stream = stream).values('id','college_id').exclude(college_id=course['college_id'])
		college_ids = colleges_new.values_list('college_id',flat=True)
		course_dict = dict(CollegeExamCtaSlice.objects.filter(action='download-brochure', updated_on__gte=year_check,college_course__branch_id=branch,college_course__degree_domain=stream,college_course__degree_id=degree).exclude(college_course_id=0).values_list('college_course_id').annotate(downloads = Count('id')).order_by('-downloads'))
		course_ids = set(course_dict.keys())
		courses = dict(CollegeCourse.objects.filter(id__in=course_ids,college_id__in=college_ids,degree_domain=stream,published='published',status=1).values_list('id','college_id'))
		top_course_list = []
		counter = 0

		for course_id, _ in course_dict.items():
			if course_id in courses:
				top_course_list.append({'course_id':course_id,'donload_brochure_count':course_dict.get(course_id)})
				counter = counter + 1
				if counter == 3:
					break

		if len(top_course_list)<3:
			for i in colleges_new:
				temp={}
				temp['course_id'] = i['id']
				top_course_list.append(temp)
	if credential ==2:
		colleges_new = CollegeCourse.objects.filter(status=1,published='published',branch_id=branch,degree_id=degree,college__published='published',credential=credential).annotate(course_id=F('id')).values("college_id","college__name","course_name","course_id").exclude(college_id=course.college_id)
		top_course_list = []
		for i in colleges_new:
				temp={}
				temp['course_id'] = i['course_id']
				top_course_list.append(temp)

	
	unique_colleges = []
	counter = 0

	_college_ids = set()
	_course_ids = set()
	top_course_id_list =[course['course_id'] for course in top_course_list]
	top_college_ids = dict(CollegeCourse.objects.filter(id__in=top_course_id_list).values_list('id', 'college_id'))
	for i_dict in top_course_list:
		college_id = top_college_ids.get(i_dict.get("course_id"))
		if not college_id in unique_colleges:
			unique_colleges.append({"college_id":college_id,"course_id":i_dict.get("course_id")})
			_college_ids.add(college_id)
			_course_ids.add(i_dict.get("course_id"))
			counter = counter + 1
			if counter == 3:
				break

	college_data = dict(College.objects.filter(id__in=_college_ids).values_list('id','name'))
	course_data = dict(CollegeCourse.objects.filter(id__in=_course_ids).values_list('id','course_name'))
	url_aliases = dict(UrlAlias.objects.filter(
		source__in=[f'college/{college_id}' for college_id in _college_ids] + 
				[f'college/{college_id}/course/{course_id}' for course_id in _course_ids for college_id in _college_ids]
	).values_list('source', 'alias'))
	logos = dict(SocialMediaGallary.objects.filter(college_id__in=_college_ids).values_list('college_id', 'logo'))
	popular_course_colleges = []
	for i in unique_colleges:
		temp = {}
		college_id = i.get('college_id')
		temp['id'] = college_id
		temp['name'] = college_data.get(college_id)
		college_url = url_aliases.get(f'college/{temp["id"]}')
		temp['college_url'] = f"https://www.careers360.com/{college_url}" if college_url else None
		temp['course_name'] = course_data.get(i.get("course_id"))
		course_url = url_aliases.get(f'college/{temp["id"]}/course/{i.get("course_id")}')
		temp['course_url'] = f"https://www.careers360.com/{course_url}" if course_url else None
		temp['logo'] = f'{settings.CDN_MEDIA_DIR}{logos[college_id]}' if logos[college_id] else None
		popular_course_colleges.append(temp)
	college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,popular_course_colleges)
	return popular_course_colleges

def college_review_overview_helper(college_id=0, course_id=0,**kwargs):
	context = {}

	cache_key = f"institute_{college_id}_{course_id}_review_overview_helper"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cache_review_overview_helper = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	
	if not cache_review_overview_helper:
		review = CollegeReview.objects.filter(college_id=college_id, status=1)
	
		if review:
			clg_source = f"college/{college_id}/review-listing"
			link = UrlAlias.objects.filter(source=clg_source).values("alias")
			if link:
				url = f"https://www.careers360.com/{link[0].get('alias')}"
			else:
				url = None

			review_fields = review.values(
				"title",
				"uid",
				"college_course_id",
				"batch_graduation_year",
				"graduation_year",
				"overall_rating",
				"infra_rating",
				"placement_rating",
				"college_life_rating",
				"faculty_rating",
				"affordability_rating",
				"post_anonymously",
				"added_on",
				"college_infra",
				"academics",
				"placements",
				"value_for_money",
				"campus_life",
				"anything_else",
				"mark_status"
			)
			college_avg_parameter_rating = review.aggregate(Avg('infra_rating'),Avg('placement_rating'),Avg('faculty_rating'),Avg('affordability_rating'),Avg('college_life_rating'),Avg('overall_rating'))
			if course_id:
				serializer = serializers.CollegeReviewSerializer(review_fields.filter(college_course_id=course_id)[:3],many=True,context={'college_id':college_id})  
			else:
				serializer = serializers.CollegeReviewSerializer(review_fields[:3],many=True,context={'college_id':college_id})
			context = {
					'review_url' : url,
					'flag':int(0),
					'total_review_count':review.count(),
					'institute_review':serializer.data,
					'college_avg_parameter_rating':{ key:round(value/20,1) if value else None for key,value in college_avg_parameter_rating.items() }
			}
			cache_review_overview_helper = context
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,cache_review_overview_helper)
			return context
	return cache_review_overview_helper


def college_review_overview_helper_v2(college_id=0, course_id=0,**kwargs):
	context = {}

	cache_key = f"institute_{college_id}_{course_id}_review_overview_helper"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cache_review_overview_helper = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	
	if not cache_review_overview_helper:
		review = CollegeReview.objects.filter(college_id=college_id, status=1).values(
				"title",
				"uid",
				"college_course_id",
				"batch_graduation_year",
				"graduation_year",
				"overall_rating",
				"infra_rating",
				"placement_rating",
				"college_life_rating",
				"faculty_rating",
				"affordability_rating",
				"post_anonymously",
				"added_on",
				"college_infra",
				"academics",
				"placements",
				"value_for_money",
				"campus_life",
				"anything_else",
				"mark_status"
			)
	
		if review:
			clg_source = f"college/{college_id}/review-listing"
			link = UrlAlias.objects.filter(source=clg_source).values("alias")
			if link:
				url = f"https://www.careers360.com/{link[0].get('alias')}"
			else:
				url = None

			college_avg_parameter_rating = review.aggregate(Avg('infra_rating'),Avg('placement_rating'),Avg('faculty_rating'),Avg('affordability_rating'),Avg('college_life_rating'),Avg('overall_rating'))
			if course_id:
				serializer = serializers.InstituteReviewSerializer(review.filter(college_course_id=course_id)[:3], context={'college_id':college_id})  
			else:
				serializer = serializers.InstituteReviewSerializer(review[:3], context={'college_id':college_id})
			context = {
					'review_url' : url,
					'flag':int(0),
					'total_review_count':review.count(),
					'institute_review':serializer.serialize(),
					'college_avg_parameter_rating':{ key:round(value/20,1) if value else None for key,value in college_avg_parameter_rating.items() }
			}
			cache_review_overview_helper = context
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,cache_review_overview_helper)
			return context
	return cache_review_overview_helper



def college_header_helper(college_id, **kwargs):
    cache_key = f"institute_{college_id}_header_data"
    flag = kwargs.get('flag') if kwargs else 0
    slug = kwargs.get('slug')  # Get slug from kwargs
    if slug and 'compare' in slug:
        cache_key = f"institute_{college_id}_header_data_{slug}"
    
    college_detail_es_helper = CollegeDetailCachingHelper()
    cached_college_header = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)

    if not cached_college_header:
        college = College.objects.get(id=college_id, status=1, published='published')
        review = CollegeReview.objects.filter(college_id=college_id, status=1).order_by('-added_on')
        if review:
            overall_rating = review.aggregate(Avg('overall_rating'))['overall_rating__avg'] / 20
        else:
            overall_rating = None
        
        serializer = serializers.CollegeHeaderSerializer(college)
        college_keyword = Keywords.objects.filter(entity_id=college_id, entity_type='college').values_list('id', flat=True).first()

        try:
            questions_answers = list(QuestionAnswer.objects.raw(f'Select distinct qa.question_id,qa.id from question_answers qa left join questions q on q.id = qa.question_id where qa.status = "published" and q.status = "published" and qa.question_id in (Select q.id from questions q left join question_answers qa on q.id = qa.question_id where q.id in (select qk.question_id from question_keywords qk where qk.keyword_id = {college_keyword} and qk.tagged = 1) and q.answer_count > 0 ORDER BY qa.modified_on desc) order by qa.modified_on desc'))
            pk_list = [i.question_id for i in questions_answers]
            questions_vals = Question.objects.filter(id__in=pk_list, is_faq=0).count()
        except Exception as e:
            questions_answers = None
            questions_vals = None
        review_count = review.count()
        try:
            college_logo = f'{settings.CDN_MEDIA_DIR}{SocialMediaGallary.objects.get(college=college_id).logo}'
        except Exception as e:
            college_logo = None
        
        if college.popular_stream:
            stream = college.popular_stream
        else:
            course = CollegeCourse.objects.filter(college_id=college_id, published='published', status=1).values("degree_domain").annotate(count=Count(id))
            course = course.order_by('count').first()
            if course:
                stream = course['degree_domain']
            else:
                stream = None

        current_year = datetime.today().year
        rank_showing_year = [current_year, current_year - 1, current_year + 1]

        stream_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Stream Wise Colleges', ranking_stream=stream, year__in=rank_showing_year).order_by('-year')[:1]
        stream_rank_id = list(stream_rank_ids.values_list('id', flat=True))
        stream_rank = RankingUploadList.objects.filter(college_id=college_id, ranking_id__in=stream_rank_id).order_by('-ranking__year')

        overall_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Overall', ranking_stream=0, year__in=rank_showing_year).order_by('-year')[:1]
        overall_rank_id = list(overall_rank_ids.values_list('id', flat=True))
        overall_rank = RankingUploadList.objects.filter(college_id=college_id, ranking_id__in=overall_rank_id).order_by('-ranking__year')

        university_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Universities', ranking_stream=0, year__in=rank_showing_year).order_by('-year')[:1]
        university_rank_id = list(university_rank_ids.values_list('id', flat=True))
        university_rank = RankingUploadList.objects.filter(college_id=college_id, ranking_id__in=university_rank_id).order_by('-ranking__year')

        degree_colleges_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Degree Colleges', ranking_stream=0, year__in=rank_showing_year).order_by('-year')[:1]
        degree_colleges_rank_id = list(degree_colleges_rank_ids.values_list('id', flat=True))
        degree_rank = RankingUploadList.objects.filter(college_id=college_id, ranking_id__in=degree_colleges_rank_id).order_by('-ranking__year')

        rank = None
        
        if overall_rank:
            ranking_stream = 0
            ranking_entity = overall_rank_ids[0].ranking_entity
            rank = overall_rank
        elif university_rank:
            ranking_stream = 0
            ranking_entity = university_rank_ids[0].ranking_entity
            rank = university_rank
        elif degree_rank:
            ranking_stream = 0
            ranking_entity = degree_colleges_rank_ids[0].ranking_entity
            rank = degree_rank
        elif stream_rank:
            ranking_stream = stream
            ranking_entity = stream_rank_ids[0].ranking_entity
            rank = stream_rank

        ranking = {}
        if rank:
            ranking['rank'] = rank[0].overall_rank if rank[0].overall_rank else (rank[0].rank_band if rank[0].rank_band else None)
            ranking['stream'] = rank[0].ranking.nirf_stream
            if not ranking['stream']:
                if ranking_stream:
                    ranking['stream'] = Domain.objects.filter(id=ranking_stream).first().name
                else:
                    ranking['stream'] = ranking_entity
        else:
            ranking = None

        qna_url = url_helper.child_page_url(college_id, 'all-questions')
        review_url = url_helper.child_page_url(college_id, 'review-listing')

        inst_h1_tag = ""
        # Fetch h1_tag based on whether slug contains '/compare' or not
        if slug:
            if '/compare' in slug:
                # Fetch h1_tag for the compare URL
                tags_data = UrlAlias.objects.filter(Q(source=f"college/{college_id}/compare")).first()
            else:
                # Fetch h1_tag for the regular college URL
                tags_data = UrlAlias.objects.filter(Q(source=f"college/{college_id}") | Q(source=f"college/{college_id}/")).first()
        else:
            # If slug is not provided, fetch h1_tag for the regular college URL
            tags_data = UrlAlias.objects.filter(Q(source=f"college/{college_id}") | Q(source=f"college/{college_id}/")).first()
        
        if tags_data:
            inst_h1_tag = tags_data.h1_tag

        context = {
            'institution_data': serializer.data,
            'overall_rating': overall_rating,
            'qna_count': questions_vals,
            'qna_url': qna_url if questions_answers else None,
            'review_count': review_count,
            'review_url': review_url if review_count else None,
            'ranking': ranking,
            'institution_logo': college_logo,
            'h1_tag': inst_h1_tag
        }
        cached_college_header = context
        college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
    return cached_college_header

def college_overview_helper(college_id, **kwargs):
	context = {}
	flag = kwargs.get('flag') if kwargs else 0
	cache_key = f'institute_{college_id}_overview'
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_institute_overview = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_institute_overview:
		colleges = College.objects.filter(Q(entity_reference=college_id) | Q(id=college_id)).values('id')
		max_year = CollegePlacement.objects.filter(Q(college_id__in=colleges) & Q(published='published')).aggregate(Max('year'))['year__max']

		latest_year_placements_data = CollegePlacement.objects.filter(Q(college_id__in=colleges) & Q(published='published') & Q(year=max_year)) \
			.values('levels', 'programme', 'within_state',
					'outside_state', 'outside_country')

		button_list = []
		for pl in latest_year_placements_data:
			data_dict = {}
			if pl['levels'] == '1':
				data_dict['level_name'] = "UG"
			if pl['levels'] == '2':
				data_dict['level_name'] = "PG"
			if pl['levels'] == '3':
				data_dict['level_name'] = "Doctoral"
			if pl['levels'] == '4':
				data_dict['level_name'] = "Diploma"

			data_dict['level'] = pl['levels']
			data_dict['duration'] = pl['programme']
			button_list.append(data_dict)

		data_detail_list = []
		overall_total_students = 0
		overall_total_outside_students = 0
		for data in button_list:

			data_details = {}
			total_within_state = total_outside_state = total_outside_country = 0
			for value in latest_year_placements_data:
				if value.get('levels') == data.get('level') and value.get('programme') == data.get('duration'):

					total_within_state = int(value.get('within_state') or 0) + total_within_state
					total_outside_state = int(value.get('outside_state') or 0) + total_outside_state
					total_outside_country = int(value.get('outside_country') or 0) + total_outside_country

					demographic_total = total_within_state + total_outside_state + total_outside_country

					overall_total_students = overall_total_students + demographic_total
					overall_total_outside_students = overall_total_outside_students + total_outside_state

					data_details['level'] = int(value.get('levels') or 0)
					data_details['level_name'] = data.get('level_name')
					data_details['duration'] = value.get('programme')

					# data_details['male_students_precent'] = round((total_male / total_student) * 100) if total_student and total_male else 0
					# data_details['female_students_precent'] = round(100 - data_details['male_students_precent'])

					# data_details['within_state_precent'] = round((total_within_state / demographic_total) * 100) if demographic_total else 0
					data_details['outside_state_precent'] = round((total_outside_state / demographic_total) * 100) if demographic_total else 0
					# data_details['outside_country_precent'] = round((total_outside_country / demographic_total) * 100) if demographic_total else 0

					data_detail_list.append(data_details)
		college_gender = {}
		male_count = 0
		female_count = 0
		institute_gender = None
		institute_type = []
		approvals = [] 
		accreditations = []
		college = College.objects.get(id=college_id)
		serializer = custom_serializers.CustomCollegeOverviewSerializer(college, fields=['id','name','short_name','university_category',
																						'ownership','institute_type_1','institute_type_2',
																						'year_of_establishment','campus_size','total_student_intake',
																						'total_faculty','about_college','website_url',
																						'address_of_campus','zip_code','status','created_date','modified_date',
																						'seo_name','contact_number_1','contact_number_2','total_enrollments','email_1','email_2'])

		child_colleges = get_child_colleges(college_id).values_list('id',flat=True)
		college_courses = list(CollegeCourse.objects.filter(college_id__in=child_colleges, status=1, published='published').values_list('id',flat=True))
		college_exams = list(CollegeCourseExam.objects.filter(collegecourse_id__in=college_courses).distinct().values_list('exam_id',flat=True))
		college_exams_parents = list(Exam.objects.filter(id__in=college_exams).values_list('parent_exam_id', flat=True).distinct())
		exams = Exam.objects.filter(id__in=college_exams+college_exams_parents,status="published").exclude(type_of_exam='counselling').values('id').distinct()
		exams_ = list(exams.values_list('id',flat=True))
		college_exam_downloads = CollegeExamCtaEntitiesSlice.objects.filter(entity_id__in=exams_).values('entity_id').annotate(exam_count=Count("entity_id")).order_by('-exam_count').distinct()
		sorted_exam_list = []
		sorted_remaining_exams = []
		unsorted_exams = []

		sorted_exam_ids = [download['entity_id'] for download in college_exam_downloads]
		sorted_exams_ = list(Exam.objects.filter(id__in=sorted_exam_ids))

		exam_dict = {exam.id: exam for exam in sorted_exams_}

		sorted_exams = [exam_dict[exam_id] for exam_id in sorted_exam_ids if exam_id in exam_dict]

		remaining_exam_ids = set(exam['id'] for exam in exams) - set(sorted_exam_ids)

		if remaining_exam_ids:
			remaining_exams = (
				CollegeCourseExam.objects.filter(exam_id__in=remaining_exam_ids)
				.values('exam_id')
				.annotate(course_count=Count('collegecourse_id'))
				.order_by('-course_count')
			)
			sorted_remaining_exam_ids = [exam['exam_id'] for exam in remaining_exams]
			sorted_remaining_exams_ = list(Exam.objects.filter(id__in=sorted_remaining_exam_ids))

			remaining_exam_dict = {exam.id: exam for exam in sorted_remaining_exams_}

			sorted_remaining_exams = [remaining_exam_dict[exam_id] for exam_id in sorted_remaining_exam_ids if exam_id in remaining_exam_dict]

			unsorted_exam_ids = remaining_exam_ids - set(sorted_remaining_exam_ids)
			if unsorted_exam_ids:
				unsorted_exams = list(Exam.objects.filter(id__in=unsorted_exam_ids).order_by('exam_name')
		)

		sorted_exam_list = sorted_exams + sorted_remaining_exams + unsorted_exams

		exams_accepted = custom_serializers.CustomExamsSerializer(exams=sorted_exam_list, fields=['id','parent_exam_id','domain','exam_short_name','exam_name','type_of_exam']).data
		exams_accepted = [i for n, i in enumerate(exams_accepted['exam_redirection_link']) if i not in exams_accepted['exam_redirection_link'][n + 1:]]
		#gender ratio and overall gender stats
		gender = Gender.objects.filter(college_id = college_id, status=1).values_list('gender',flat=True)
		try:
			if len(gender)>1:
				institute_gender = 'Co-ed'
			elif gender[0]==1:
				institute_gender='Male'
			elif gender[0]==2:
				institute_gender='Female'
		except Exception as e:
			institute_gender = None
		
		max_year = CollegePlacement.objects.filter(college=college_id, published='published').aggregate(max_year=Max('year')).get('max_year')
		gender_ratio = CollegePlacement.objects.filter(college=college_id , year=max_year, published='published').aggregate(male_students_count = Sum('male_students'),female_students_count=Sum('female_students'))
		ratio = 0
		import math
		if gender_ratio.get('male_students_count', 6000) and gender_ratio.get('female_students_count',1000):
			ratio = math.ceil(gender_ratio.get('male_students_count', 6000)/gender_ratio.get('female_students_count',1000))
			
		college_gender = {
			'institute_gender':institute_gender,
			'male_count':gender_ratio.get('male_students_count', 6000),
			'female_count':gender_ratio.get('female_students_count',1000),
			'ratio':ratio,
		}
		
		college_accreditation_approvals = CollegeAccrediationApproval.objects.filter(college=college_id, status='published')

		if college_accreditation_approvals.filter(accrediation_approval_type='college_accrediation').exists():
			accreditation_ids = college_accreditation_approvals.filter(accrediation_approval_type='college_accrediation').values_list('value',flat=True)
			accreditations = list(ApprovalAccrediation.objects.filter(id__in=accreditation_ids).distinct().values('short_name','full_name').exclude(id=19))

		course_ids = CollegeCourse.objects.filter(college_id=college_id, status=True,published = 'published').values_list('id', flat=True)
		course_accreditation_approvals = CourseApprovalAccrediation.objects.filter(course_id__in=course_ids, status='published')
		course_accreditation = []
		if course_accreditation_approvals.filter(type='course_accrediation').exists():
			course_accreditation_ids = course_accreditation_approvals.filter(type='course_accrediation').values_list('value',flat=True)
			course_accreditation = list(ApprovalAccrediation.objects.filter(id__in=course_accreditation_ids).distinct().values('short_name','full_name').exclude(id=19))
		accreditations += course_accreditation

		approval_ids = college_accreditation_approvals.filter(Q(accrediation_approval_type='college_approvals', status='published') & ~Q(value__in =[3,4,5,6,7])).values_list('value',flat=True)
		colleges_approvals = ApprovalAccrediation.objects.filter(id__in=approval_ids).distinct().values('short_name','full_name').exclude(id=19)

		#courses approvals
		courses = CollegeCourse.objects.filter(college_id=college.id, published='published').values_list('id',flat=True)
		approval_id = CourseApprovalAccrediation.objects.filter(course_id__in=courses, status='published', type='course_approval').values_list('value',flat=True)
		courses_approvals = ApprovalAccrediation.objects.filter(id__in=approval_id).distinct().values('short_name','full_name').exclude(id=19)
		
		approvals = list(colleges_approvals.union(courses_approvals))
		if college.institute_type_1 == 4 or college.institute_type_2 == 4:
			approval = {"short_name":'', "full_name":'Institute of National Importance'}
			institute_type.append(approval)
		if college.institute_type_1 == 1 or college.institute_type_2 == 1:
			approval = {"short_name":'', "full_name":'Central Universities'}
			institute_type.append(approval)
		if college.institute_type_1 == 2 or college.institute_type_2 == 2:
			if college.ownership == 1:
				approval = {"short_name":'', "full_name":'State University'}
			else:
				approval = {"short_name":'', "full_name":'State Private University'}
			institute_type.append(approval)
		if college.institute_type_1 == 3 or college.institute_type_2 == 3:
			approval = {"short_name":'', "full_name":'Deemed to be University'}
			institute_type.append(approval)
		institute_ids = college_accreditation_approvals.filter(accrediation_approval_type='college_approvals', status='published', value__in=[3,4,5,6,7]).values_list('value',flat=True)
		institutes_type = list(ApprovalAccrediation.objects.filter(id__in=institute_ids).distinct().values('short_name','full_name').exclude(id=19))
		if len(institutes_type)>1:
			if institutes_type[1]["full_name"]=="Autonomous":
				institutes_type = sorted(institutes_type, key=lambda x: x['full_name'],reverse=False)

		
		if institutes_type:
			for i_type in institutes_type:
				if i_type.get('full_name') == 'Affiliated':
					i_type['full_name'] = 'Affiliated College'
				if i_type.get('full_name') == 'Constituent':
					i_type['full_name'] = 'Constituent College'
					
			institute_type = institute_type + institutes_type

		data_detail_list=[dict(t) for t in {tuple(d.items()) for d in data_detail_list}]
		data_detail_list =  sorted(data_detail_list, key=lambda d: d['level_name'] if d['level_name'] is not None else '', reverse=True)
		context = {
			'institute_data': serializer.data,
			'exams_accepted': exams_accepted,
			'college_gender_info': college_gender,
			'college_accreditations': accreditations,
			'institute_type':institute_type,
			'college_approvals': approvals,
			'college_percent' : data_detail_list,
			'overall_outside_student_percent' : round((overall_total_outside_students/overall_total_students)*100) if overall_total_students else None,
			'last_updated': college.last_updated if(college.adm_client or college.is_top) else None
		}
		
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
		return context
	return cached_institute_overview


def college_facility_overview_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_facility'
	college_detail_es_helper = CollegeDetailCachingHelper()
	flag = kwargs.get('flag') if kwargs else 0
	college_facility_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not college_facility_cached:
		facility = CollegeFacility.objects.filter(college_id=college_id)
		serializer = serializers.CollegeFacilitySerializer(facility, many=True)
		facility_detail = CollegeAdmissionDetails.objects.filter(college=college_id,flty_status = 1).values('facilities').first()
		facility_url = None
		facility_url_alias = UrlAlias.objects.filter(source=f'college/{college_id}/facilities').values_list('alias',flat=True)
		if facility_url_alias:
			facility_url = facility_url_alias[0]
   
		context = {
			'facility_detail': facility_detail if facility_detail else {'facilities':None},
			'facility_data':serializer.data,
			'facility_page_url':facility_url
		}

		college_facility_cached = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
	return college_facility_cached


def college_overview_helper_v2(college_id, **kwargs):
	context = {}
	flag = kwargs.get('flag') if kwargs else 0
	cache_key = f'institute_{college_id}_overview'
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_institute_overview = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_institute_overview:
		colleges = College.objects.filter(Q(entity_reference=college_id) | Q(id=college_id)).values('id')
		max_year = CollegePlacement.objects.filter(college_id__in=colleges, published='published').aggregate(Max('year'))['year__max']
		latest_year_placements_data = CollegePlacement.objects.filter(college_id__in=colleges, published='published',year=max_year).values('levels', 'programme', 'within_state',
					'outside_state', 'outside_country')

		button_list = []
		LEVEL_MAPPING = {'1': 'UG', '2': 'PG', '3': 'Doctoral', '4': 'Diploma'}
		for pl in latest_year_placements_data:
			data_dict = {}
			if LEVEL_MAPPING.get(pl['levels']):
				data_dict['level_name'] = LEVEL_MAPPING.get(pl['levels'])
			data_dict['level'] = pl['levels']
			data_dict['duration'] = pl['programme']
			button_list.append(data_dict)

		data_detail_list = []
		overall_total_students = 0
		overall_total_outside_students = 0
		for data in button_list:
			data_details = {}
			total_within_state = total_outside_state = total_outside_country = 0
			for value in latest_year_placements_data:
				if value.get('levels') == data.get('level') and value.get('programme') == data.get('duration'):

					total_within_state = int(value.get('within_state') or 0) + total_within_state
					total_outside_state = int(value.get('outside_state') or 0) + total_outside_state
					total_outside_country = int(value.get('outside_country') or 0) + total_outside_country

					demographic_total = total_within_state + total_outside_state + total_outside_country

					overall_total_students = overall_total_students + demographic_total
					overall_total_outside_students = overall_total_outside_students + total_outside_state

					data_details['level'] = int(value.get('levels') or 0)
					data_details['level_name'] = data.get('level_name')
					data_details['duration'] = value.get('programme')

					# data_details['male_students_precent'] = round((total_male / total_student) * 100) if total_student and total_male else 0
					# data_details['female_students_precent'] = round(100 - data_details['male_students_precent'])

					# data_details['within_state_precent'] = round((total_within_state / demographic_total) * 100) if demographic_total else 0
					data_details['outside_state_precent'] = round((total_outside_state / demographic_total) * 100) if demographic_total else 0
					# data_details['outside_country_precent'] = round((total_outside_country / demographic_total) * 100) if demographic_total else 0

					data_detail_list.append(data_details)
	 
		college_gender = {}
		institute_gender = None
		institute_type = []
		approvals = [] 
		accreditations = []
		college = College.objects.defer('google_json').get(id=college_id)
		serializer = custom_serializers.CustomCollegeOverviewSerializer(college, fields=['id','name','short_name','university_category',
																						'ownership','institute_type_1','institute_type_2',
																						'year_of_establishment','campus_size','total_student_intake',
																						'total_faculty','about_college','website_url',
																						'address_of_campus','zip_code','status','created_date','modified_date',
																						'seo_name','contact_number_1','contact_number_2','total_enrollments','email_1','email_2'])

		child_colleges = get_child_colleges_v2(college_id)
		college_courses = list(CollegeCourse.objects.filter(college_id__in=child_colleges, status=1, published='published').values_list('id',flat=True))
		college_exams = list(CollegeCourseExam.objects.filter(collegecourse_id__in=college_courses).distinct().values_list('exam_id',flat=True))
		exams = set(Exam.objects.filter(Q(id__in=college_exams) | Q(id__in=Exam.objects.filter(id__in=college_exams).values_list('parent_exam_id', flat=True))).filter(status='published'
				).exclude(type_of_exam='counselling').values_list('id', flat=True))
		college_exam_downloads = CollegeExamCtaEntitiesSlice.objects.filter(entity_id__in=exams).values('entity_id').annotate(exam_count=Count("entity_id")).order_by('-exam_count').distinct()

		sorted_exam_list = []
		sorted_remaining_exams = []
		unsorted_exams = []

		sorted_exam_ids = [download['entity_id'] for download in college_exam_downloads]
		sorted_exams_ = list(
			Exam.objects.filter(id__in=sorted_exam_ids)
			.values('id', 'parent_exam_id', 'domain', 'exam_short_name', 'exam_name', 'type_of_exam')
		)
		exam_dict = {exam['id']: exam for exam in sorted_exams_}
		sorted_exams = [exam_dict[exam_id] for exam_id in sorted_exam_ids if exam_id in exam_dict]
		remaining_exam_ids = exams - set(sorted_exam_ids)

		if remaining_exam_ids:
			remaining_exams = (
				CollegeCourseExam.objects.filter(exam_id__in=remaining_exam_ids)
				.values('exam_id')
				.annotate(course_count=Count('collegecourse_id'))
				.order_by('-course_count')
			)
			sorted_remaining_exam_ids = [exam['exam_id'] for exam in remaining_exams]
			sorted_remaining_exams_ = list(
				Exam.objects.filter(id__in=sorted_remaining_exam_ids)
				.values('id', 'parent_exam_id', 'domain', 'exam_short_name', 'exam_name', 'type_of_exam')
			)
			remaining_exam_dict = {exam['id']: exam for exam in sorted_remaining_exams_}
			sorted_remaining_exams = [exam_dict[exam_id] for exam_id in sorted_remaining_exam_ids if exam_id in remaining_exam_dict]

			unsorted_exam_ids = set(remaining_exam_ids) - set(sorted_remaining_exam_ids)
			if unsorted_exam_ids:
				unsorted_exams = list(
					Exam.objects.filter(id__in=unsorted_exam_ids)
					.values('id', 'parent_exam_id', 'domain', 'exam_short_name', 'exam_name', 'type_of_exam').order_by('exam_name')
				)

		sorted_exam_list = sorted_exams + sorted_remaining_exams + unsorted_exams
		exams_accepted = custom_serializers.CustomExamsDataSerializer(exams=sorted_exam_list, fields=['id','parent_exam_id','domain','exam_short_name','exam_name','type_of_exam']).data
	
		exams_accepted = [i for n, i in enumerate(exams_accepted['exam_redirection_link']) if i not in exams_accepted['exam_redirection_link'][n + 1:]]
		#gender ratio and overall gender stats
		gender = Gender.objects.filter(college_id = college_id, status=1).values_list('gender',flat=True)
		try:
			if len(gender)>1:
				institute_gender = 'Co-ed'
			elif gender[0]==1:
				institute_gender='Male'
			elif gender[0]==2:
				institute_gender='Female'
		except Exception as e:
			institute_gender = None


		# Get the latest year for the given college
		latest_year_subquery = CollegePlacement.objects.filter(
			college=college_id, published='published'
		).order_by('-year').values('year')[:1]

		# Compute gender ratio in a single query using Subquery
		gender_ratio = CollegePlacement.objects.filter(
			college=college_id, 
			year=Subquery(latest_year_subquery), 
			published='published'
		).aggregate(
			male_students_count=Sum('male_students'),
			female_students_count=Sum('female_students')
		)

		ratio = 0
		import math
		if gender_ratio.get('male_students_count', 6000) and gender_ratio.get('female_students_count',1000):
			ratio = math.ceil(gender_ratio.get('male_students_count', 6000)/gender_ratio.get('female_students_count',1000))

		college_gender = {
			'institute_gender':institute_gender,
			'male_count':gender_ratio.get('male_students_count', 6000),
			'female_count':gender_ratio.get('female_students_count',1000),
			'ratio':ratio,
		}
  

		college_accreditation_approvals = CollegeAccrediationApproval.objects.filter(college=college_id, status='published')
		accreditation_ids = list(college_accreditation_approvals.filter(accrediation_approval_type='college_accrediation').values_list('value',flat=True))
		if accreditation_ids:
			accreditations = list(ApprovalAccrediation.objects.filter(id__in=accreditation_ids).distinct().values('short_name','full_name').exclude(id=19))

		published_course_id = CollegeCourse.objects.filter(college_id=college_id, published='published').values_list('id',flat=True)
		published_course_id_ = published_course_id.filter(status=True).values_list('id', flat=True)

		course_accreditation_approvals = CourseApprovalAccrediation.objects.filter(course_id__in=list(published_course_id_), status='published')

		course_accreditation = []  
		course_accreditation_ids = list(course_accreditation_approvals.filter(type='course_accrediation').values_list('value',flat=True))
		if course_accreditation_ids:
			course_accreditation = list(ApprovalAccrediation.objects.filter(id__in=course_accreditation_ids).distinct().values('short_name','full_name').exclude(id=19))

		accreditations += course_accreditation

		approval_ids = college_accreditation_approvals.filter(Q(accrediation_approval_type='college_approvals', status='published') & ~Q(value__in =[3,4,5,6,7])).values_list('value',flat=True)
		colleges_approvals = ApprovalAccrediation.objects.filter(id__in=approval_ids).distinct().values('short_name','full_name').exclude(id=19)
		
		#courses approvals
		approval_id = CourseApprovalAccrediation.objects.filter(course_id__in=list(published_course_id), status='published', type='course_approval').values_list('value',flat=True)
		courses_approvals = ApprovalAccrediation.objects.filter(id__in=approval_id).distinct().values('short_name','full_name').exclude(id=19)
		
		# print('course_ids: ', len(course_ids))
		# print('courses', len(courses))
  
		approvals = list(colleges_approvals.union(courses_approvals))
		if college.institute_type_1 == 4 or college.institute_type_2 == 4:
			approval = {"short_name":'', "full_name":'Institute of National Importance'}
			institute_type.append(approval)
		if college.institute_type_1 == 1 or college.institute_type_2 == 1:
			approval = {"short_name":'', "full_name":'Central Universities'}
			institute_type.append(approval)
		if college.institute_type_1 == 2 or college.institute_type_2 == 2:
			if college.ownership == 1:
				approval = {"short_name":'', "full_name":'State University'}
			else:
				approval = {"short_name":'', "full_name":'State Private University'}
			institute_type.append(approval)
		if college.institute_type_1 == 3 or college.institute_type_2 == 3:
			approval = {"short_name":'', "full_name":'Deemed to be University'}
			institute_type.append(approval)
		institute_ids = college_accreditation_approvals.filter(accrediation_approval_type='college_approvals', status='published', value__in=[3,4,5,6,7]).values_list('value',flat=True)
		institutes_type = list(ApprovalAccrediation.objects.filter(id__in=institute_ids).distinct().values('short_name','full_name').exclude(id=19))
		if len(institutes_type)>1:
			if institutes_type[1]["full_name"]=="Autonomous":
				institutes_type = sorted(institutes_type, key=lambda x: x['full_name'],reverse=False)


		if institutes_type:
			for i_type in institutes_type:
				if i_type.get('full_name') == 'Affiliated':
					i_type['full_name'] = 'Affiliated College'
				if i_type.get('full_name') == 'Constituent':
					i_type['full_name'] = 'Constituent College'

			institute_type = institute_type + institutes_type

		data_detail_list=[dict(t) for t in {tuple(d.items()) for d in data_detail_list}]
		data_detail_list =  sorted(data_detail_list, key=lambda d: d['level_name'] if d['level_name'] is not None else '', reverse=True)
		context = {
			'institute_data': serializer.data,
			'exams_accepted': exams_accepted,
			'college_gender_info': college_gender,
			'college_accreditations': accreditations,
			'institute_type':institute_type,
			'college_approvals': approvals,
			'college_percent' : data_detail_list,
			'overall_outside_student_percent' : round((overall_total_outside_students/overall_total_students)*100) if overall_total_students else None,
			'last_updated': college.last_updated if(college.adm_client or college.is_top) else None
		}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
		return context
	return cached_institute_overview

def college_course_overview_serilized_data(college_course_data, college_id):
	master_institute_courses = []
	course_ids = [course_data['id'] for course_data in college_course_data]
	courses_alias = [f'college/{college_id}/course/{course_id}' for course_id in course_ids]
	STIDY_MODE_WIKI = {
		1 : "Part time",
		2 : "Full time",
		3 : "Distance",
		4 : "Online",
	}
 
	def get_url_source_and_alias_mapping(alias_sources):
		url_source_and_alias_mapping = dict(UrlAlias.objects.filter(source__in=alias_sources).values_list('source', 'alias'))
		return url_source_and_alias_mapping


	def get_course_duration(course_duration):
		duration = {}
		if course_duration >= 12:
			duration['duration'] = round(course_duration/12)
			duration['type'] = 'Years'
			if duration["duration"] == 1:
				duration['type'] = 'Year'
		else: 
			duration['duration'] = course_duration
			duration['type'] = 'Months'

		return duration

	def get_study_mode_definitions(study_mode):
		context = {
			'study_mode_id': study_mode,
			'study_mode_string': STIDY_MODE_WIKI[study_mode] if study_mode else None
		}
		return context

	def get_course_exam_ids_mapping(course_ids):
		course_exam_data = CollegeCourseExam.objects.filter(collegecourse_id__in=course_ids).values('collegecourse_id', 'exam_id')
		course_exam_dict = defaultdict(list)
		for entry in course_exam_data:
			course_exam_dict[entry['collegecourse_id']].append(entry['exam_id'])
		return dict(course_exam_dict)

	def get_course_fees_mapping(course_ids):
		course_fees = FeesBifurcation.objects.filter(college_course_id__in = course_ids, category = 'gn').values('college_course_id', 'total_fees').order_by("-id")
		course_fees_mapping = {}
		for fees_data in course_fees:
			if course_fees_mapping.get(fees_data['college_course_id']):
				continue
			course_fees_mapping[fees_data['college_course_id']] = fees_data.get('total_fees',0)
		return course_fees_mapping

	def get_course_exam_data(course_id:int, course_exam_ids_mapping:dict, exam_data_mapping:dict, parent_exams_data_mapping:dict, url_source_and_alias_mapping:dict):
		exams_accepted = course_exam_ids_mapping.get(course_id, []) 
		exams_to_be_shown = []
		context = []
		seen_exam_ids = set()  
		for exam_id in exams_accepted:
			exam_data = exam_data_mapping.get(exam_id)
			if not exam_data:  # Skip if exam_data is None
				continue
			
			if exam_data['type_of_exam'] == 'Exam' and exam_data['status'] == 'published':
				if exam_data['id'] not in seen_exam_ids:
					exams_to_be_shown.append(exam_data)
					seen_exam_ids.add(exam_data['id'])  # Track added exams
			elif exam_data['type_of_exam'] == '':
				parent_exam = parent_exams_data_mapping.get(exam_data.get('parent_exam_id'))  # Use .get() to avoid KeyError
				if parent_exam and parent_exam['id'] not in seen_exam_ids:
					exams_to_be_shown.append(parent_exam)
					seen_exam_ids.add(parent_exam['id'])

		for exam_data in exams_to_be_shown:
			exam_id = exam_data.get('id')
			domain_name = exam_data.get('domain__old_domain_name')
			exam_source = f'exam/{exam_id}'
			exam_url = url_source_and_alias_mapping.get(exam_source, None) 
			
			if domain_name and exam_url:
				exam_url = f"https://{domain_name}/{exam_url}"
		
			exam_specifications = {
				'redirection_link': exam_url,
				'exam_name':exam_data.get('exam_name'),
				'exam_short_name':exam_data.get('exam_short_name')
			}
			context.append(exam_specifications)
		return context

	course_exam_ids_mapping =  get_course_exam_ids_mapping(course_ids)
	course_fees_mapping = get_course_fees_mapping(course_ids)
	
	
	course_exam_ids = [exam_id for sublist in course_exam_ids_mapping.values() for exam_id in sublist]
	course_exam_data = Exam.objects.filter(id__in=course_exam_ids, status='published').values('id','parent_exam_id','exam_short_name','exam_name','type_of_exam','domain__old_domain_name','domain','status')
	exam_data_mapping = {exam['id']:exam for exam in course_exam_data}
	parent_exam_ids = [exam['parent_exam_id'] for exam in course_exam_data if exam['type_of_exam'] == '']
	parent_exams_data_mapping = {}
	if parent_exam_ids:
		course_parent_exams = Exam.objects.filter(id__in=parent_exam_ids, status='published').values('id','parent_exam_id','exam_short_name','exam_name','type_of_exam','domain__old_domain_name','domain','status')
		parent_exams_data_mapping = {exam['id']:exam for exam in course_parent_exams}
		course_exam_ids.extend(parent_exam_ids)
  
	exam_alias = [f'exam/{exam_id}' for exam_id in course_exam_ids]
	url_alias_list = courses_alias + exam_alias
	url_source_and_alias_mapping = get_url_source_and_alias_mapping(url_alias_list)
  
	for course_data in college_course_data:
		institute_course = {}
		course_id = course_data['id']
		course_url_source = f'college/{college_id}/course/{course_id}'
		course_alias = url_source_and_alias_mapping.get(course_url_source)
		course_name_url = {
			"course_url":  f'https://www.careers360.com/{course_alias}' if  'courses-certifications' in course_alias else course_alias,
			"course_name": course_data['course_name'] 
		}
		institute_course['id'] = course_id
		institute_course['course_duration'] = get_course_duration(course_data['course_duration'])
		institute_course['approved_intake'] = course_data['approved_intake']
		institute_course['brochure_pdf_path'] = course_data['brochure_pdf_path']
		institute_course['exam'] = course_exam_ids_mapping.get(course_id)
		institute_course['study_mode_definitions']  = get_study_mode_definitions(course_data['study_mode'])
		institute_course['fees_details'] = course_fees_mapping.get(course_id,0)
		institute_course['course_name_url'] = course_name_url
		institute_course['exam_name_link'] = get_course_exam_data(course_id, course_exam_ids_mapping, exam_data_mapping, parent_exams_data_mapping, url_source_and_alias_mapping)
		master_institute_courses.append(institute_course)
	return master_institute_courses
		
	

def college_course_overview_helper_v2(college_id, **kwargs):
	cache_key = f'institute_{college_id}_courses'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	institute_courses = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
 
	if not institute_courses:
		child_colleges = get_child_colleges_v2(college_id)
		college_data = CollegeCourse.objects.filter(college_id__in=child_colleges, published="published", status=1).exclude(credential=2).values("id", "college_id", "course_name", "course_duration","study_mode","degree_id", "brochure_pdf_path","approved_intake", "updated_on","flagship_course")

		course_and_degree_count = college_data.aggregate(
			courses_count=Count('id'),
			degree_count=Count('degree_id', distinct=True)
		)
		courses_count = course_and_degree_count['courses_count']
		degree_count = course_and_degree_count['degree_count']

		degree_count = college_data.values('degree_id').distinct().count()
		courses_count = college_data.count()
  
		order_fields = ['-approved_intake', '-updated_on']
		if college_data.filter(flagship_course=1).exists():
			order_fields.insert(0, '-flagship_course')
   
		# Apply ordering
		college_data = college_data.order_by(*order_fields)
  
		# Optimize filtering of main college courses
		filtered_college_data = college_data.filter(college_id=college_id)[:6]

		# If no matching data for main college, fallback to general courses
		college_course_data = filtered_college_data if filtered_college_data else college_data[:6]

		# serializer_data = college_course_overview_serilized_data(college_course_data, college_id)
		serializer_data = serializers.InstituteCourseOverviewSerializer(college_course_data, college_id)
		college_admin_detail = CollegeAdmissionDetails.objects.only('course_lists_detail').filter(college_id =college_id).first()
		context = {
			'courses_count': courses_count,
			'degree_count': degree_count,
			'institute_courses': serializer_data.serialize(),
			# 'institute_courses': serializer_data,
			'institute_admission_detail': remove_tags_from_string(college_admin_detail.course_lists_detail) if college_admin_detail and college_admin_detail.course_lists_detail else None
		}
		institute_courses = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
	return institute_courses


def college_course_overview_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_courses'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	institute_courses = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not institute_courses:
		child_colleges = get_child_colleges(college_id).values_list('id',flat=True)
		college_data = CollegeCourse.objects.filter(
			college_id__in=child_colleges, published="published", status=1
		).exclude(credential=2)
		if college_data.filter(flagship_course=1).exists():
			college_data = college_data.order_by('-flagship_course','-approved_intake','-updated_on')
		else:
			college_data = college_data.order_by('-approved_intake','-updated_on')
		
		degree_count = college_data.values_list('degree_id',flat=True).distinct().count()
		courses_count = college_data.count()

		if college_data.filter(college_id=college_id).exists():
			college_data = college_data.filter(college_id=college_id)[:6]
		else:
			college_data = college_data[:6]

		serializer = serializers.CollegeCourseoverviewSerializer(college_data, many=True,context=college_id)
		college_admin_detail = CollegeAdmissionDetails.objects.filter(college_id =college_id).first()
		context = {
			'courses_count':courses_count,
			'degree_count':degree_count,
			'institute_courses':serializer.data,
			# 'institute_admission_detail': remove_tags_from_string(college_admin_detail.admission_process) if college_admin_detail else None
			'institute_admission_detail': remove_tags_from_string(college_admin_detail.course_lists_detail) if college_admin_detail and college_admin_detail.course_lists_detail else None
		}
		institute_courses = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
	return institute_courses

def college_certificate_overview_helper(college_id, **kwargs):
	cache_key = f'institute_{college_id}_certificates'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	institute_certificates = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)

	if not institute_certificates:
		valid_courses_certification = CollegeCourse.objects.filter(
			Q(college=college_id) & Q(credential=2) & Q(published='published') & Q(status=1)).order_by(
			'-updated_on').values_list('id', flat=True)
		certificates_detail = ProgrammeCertificate.objects.filter(course__in=Subquery(valid_courses_certification))
		certification_count = certificates_detail.count()
		if certification_count > 4:
			certificates_sort = certificates_detail.filter(course_price__isnull=False,
														   program_duration_type__isnull=False).order_by(
				'-course__updated_on')
			count = certificates_sort.count()
			if count < 4:
				certificates_new = certificates_detail.filter(program_duration_type__isnull=False,
															  course_price__isnull=True).order_by(
					'-course__updated_on')
				certificates_sort = certificates_sort.union(certificates_new[:(4 - count)])

			count = certificates_sort.count()
			if count < 4:
				certificates_new = certificates_detail.filter(program_duration_type__isnull=True,
															  course_price__isnull=False).order_by(
					'-course__updated_on')
				certificates_sort = certificates_sort.union(certificates_new[:(4 - count)])

			count = certificates_sort.count()
			if count < 4:
				certificates_new = certificates_detail.filter(program_duration_type__isnull=True,
															  course_price__isnull=True).order_by(
					'-course__updated_on')
				certificates_sort = certificates_sort.union(certificates_new[:(4 - count)])

			serializer = serializers.ProgrammeCertificateOverviewSerializer(certificates_sort[:4], many=True, context=college_id)
		else:
			serializer = serializers.ProgrammeCertificateOverviewSerializer(certificates_detail.order_by('-course__updated_on'),
																many=True, context=college_id)

		context = {
			'certification_count': certification_count,
			'certification_data': serializer.data
		}
		institute_certificates = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
	return institute_certificates


def college_certificate_overview_helper_v1(college_id, **kwargs):
    cache_key = f'institute_{college_id}_certificates'
    flag = kwargs.get('flag') if kwargs else 0
    college_detail_es_helper = CollegeDetailCachingHelper()
    institute_certificates = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)

    if not institute_certificates:
        valid_courses_certification = list(CollegeCourse.objects.filter(
            college=college_id,credential=2,published='published',status=1
        ).order_by('-updated_on').values_list('id', flat=True))

        certificates_detail = ProgrammeCertificate.objects.filter(course__in=valid_courses_certification)
        # certification_count = certificates_detail.count()
        certification_count = len(certificates_detail)

        if certification_count > 4:
            certificates_sort = certificates_detail.filter(course_price__isnull=False, program_duration_type__isnull=False).order_by('-course__updated_on')
            # count = certificates_sort.count()
            count = len(certificates_sort)
            if count < 4:
                certificates_new = certificates_detail.filter(program_duration_type__isnull=False, course_price__isnull=True).order_by('-course__updated_on')
                certificates_sort = certificates_sort.union(certificates_new[:(4 - count)])

            # count = certificates_sort.count()
            count = len(certificates_sort)
            if count < 4:
                certificates_new = certificates_detail.filter(program_duration_type__isnull=True, course_price__isnull=False).order_by('-course__updated_on')
                certificates_sort = certificates_sort.union(certificates_new[:(4 - count)])

            # count = certificates_sort.count()
            count = len(certificates_sort)			
            if count < 4:
                certificates_new = certificates_detail.filter(program_duration_type__isnull=True, course_price__isnull=True).order_by('-course__updated_on')
                certificates_sort = certificates_sort.union(certificates_new[:(4 - count)])


			 # Use the custom serializer instead of the original one
            serializer = serializers.ProgrammeCertificateOverviewSerializerV1(certificates_sort[:4], many=True, context=college_id)
        else:
            # If there are less than 4, just return the sorted certificates
            serializer = serializers.ProgrammeCertificateOverviewSerializerV1(
                certificates_detail.order_by('-course__updated_on'), many=True, context=college_id
            )

        context = {
            'certification_count': certification_count,
            'certification_data': serializer.to_representation()
        }
        institute_certificates = context
        college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)

    return institute_certificates


def college_online_degrees_overview_helper(college_id, **kwargs):
	cache_key = f'institute_{college_id}_online_degrees'
	flag = kwargs.get('flag') if kwargs else 0

	college_detail_es_helper = CollegeDetailCachingHelper()
	institute_online_degrees = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	if not institute_online_degrees:
		context = {}
		course_ids = FeesBifurcation.objects.filter(college_course__college_id=college_id, category='gn').values_list('college_course_id', flat=True)
		online_degrees = CollegeCourse.objects.filter(id__in=course_ids, credential__in=[None, 0, 1], study_mode=4, published="published", status=1)
		serializer_data = serializers.OnlineDegreeSerializer(online_degrees, many=True).data
		context['online_degree_count'] = online_degrees.count()
		context['online_degree_data'] = serializer_data
		institute_online_degrees = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
	return institute_online_degrees


def college_online_degrees_overview_helper_v1(college_id, **kwargs):
    cache_key = f'institute_{college_id}_online_degrees'
    flag = kwargs.get('flag', 0)
    
    college_detail_es_helper = CollegeDetailCachingHelper()
    institute_online_degrees = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
    
    if not institute_online_degrees:
        course_ids = list(FeesBifurcation.objects.filter(
            college_course__college_id=college_id, category='gn'
        ).values_list('college_course_id', flat=True))
        
        courses = list(CollegeCourse.objects.filter(
            id__in=course_ids, credential__in=[None, 0, 1], study_mode=4, published="published", status=1
        ))

        course_ids = [course.id for course in courses]
        course_data = {course.id: course for course in CollegeCourse.objects.filter(id__in=course_ids)}
        certificates = {cert.course_id: cert for cert in ProgrammeCertificate.objects.filter(course_id__in=course_ids)}
        fees_data = {fee.college_course_id: fee.total_fees for fee in FeesBifurcation.objects.filter(college_course_id__in=course_ids, category="gn")}

        url_aliases = UrlAlias.objects.filter(source__in=[f'college/{college_id}/course/{course_id}' for course_id in course_ids])
        url_data = {int(alias.source.split('/')[-1]): f'https://www.careers360.com/{alias.alias}' if 'courses-certifications' in alias.alias else alias.alias for alias in url_aliases}
        
        result = [serializers.OnlineDegreeSerializerv1(course, college_id, fees_data, certificates, url_data).serialize() for course in courses]
        
        context = {
            'online_degree_count': len(result),
            'online_degree_data': result
        }
        college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
        institute_online_degrees = context
    
    return institute_online_degrees

def college_faq_helper(college_id,college_faq, **kwargs):
	faq_mappings = {
		1: 'college',
		2: 'college_course_listing',
		3: 'college_admission',
		4: 'college_placement',
		5: 'college_cut_off'
	}
	cache_key = f'institute_{college_id}_faq_{faq_mappings[college_faq]}'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_faq = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)

	if cached_faq:
		cached_faq = cached_faq.get('data')

	if not cached_faq:
		faq = Question.objects.filter(entity_id=college_id, is_faq=1, answer_count__gte=1, status='Published')
		faq = faq.filter(entity_type=faq_mappings[college_faq]).order_by('-created_on')[:10]
		serializer = serializers.FaqSerializer(faq, many=True)

		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, list(serializer.data))
		return serializer.data
	return cached_faq

		

def common_download_enquire_cta_pdf(college_id,course_id,popular_college_course):
	context_pdf = {}
	cache_key = f"download_enquire_cta_{college_id}_{course_id}_{popular_college_course}"
	cache_download_enquire_cta = cache.get(cache_key)
	if not cache_download_enquire_cta:
		course_detail = CollegeCourse.objects.filter(id=course_id).values('course_name','approved_intake','college__name','study_mode','course_duration','course_details','eligibility_criteria','admission_procedure','published').first()
		if int(course_detail['course_duration'])/12 <= 1:
			course_detail['actual_duration']=f"{int(course_detail['course_duration'])} Months"
		if int(course_detail['course_duration'])/12 >1:
			duration = round(int(course_detail['course_duration'])/12)
			course_detail['actual_duration']=f"{duration} Years"
		if course_detail['study_mode'] == 1:
			course_detail['study_mode'] = 'Part time'
		if course_detail['study_mode'] == 2:
			course_detail['study_mode'] = 'Full time'
		if course_detail['study_mode'] == 3:
			course_detail['study_mode'] = 'Distance'
		if course_detail['study_mode'] == 4:
			course_detail['study_mode'] = 'Online'
		context_pdf['course_detail']=course_detail
		college_data = college_overview_helper(college_id=college_id)
		# if type(college_data) in [dict]:
		# 	try:
		# 		college_data = college_data.get('data')
		# 	except Exception as e:
		# 		print(e)
		context_pdf['college_data'] = college_data
		
		facility_data = college_facility_overview_helper(college_id=college_id)
		# if type(facility_data) in [dict]:
		# 	try:
		# 		facility_data = facility_data.get('data')
		# 	except Exception as e:
		# 		print(e)
		if facility_data :
			facility_intro_block = CollegeAdmissionDetails.objects.filter(college_id=college_id).values('facilities') if CollegeAdmissionDetails.objects.filter(college_id=college_id).values('facilities') else None
			facility_data['facility_intro_block']=list(facility_intro_block)
			for i in facility_data['facility_data']:
				if i['facility_name']:
					if 'boys' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/boys-hostel.svg'
					if 'girls' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/girls-hostel.svg'
					if 'medical' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/hospital.svg'
					if 'gym' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/gym.svg'
					if 'library' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/library.svg'
					if 'sports' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/sports.svg'
					if 'i.t' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/it-infrastructure.svg'
					if 'cafeteria' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/cafeteria.svg'
					if 'auditorium' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/auditorium.svg'
					if 'alumni' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/alumni.svg'
					if 'wifi' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/wifi.svg'
					if 'swimming' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/swimming-pool.svg'
					if 'classroom' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/ac-classrooms.svg'
					if 'laboratories' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/laboratories.svg'
					if 'convenience' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/convenience-store.svg'
					if 'banks' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/banks-facilities.svg'
					if 'guest' in i['facility_name'].lower():
						i['facility_image_source'] = 'https://cache.careers360.mobi/images/frontend/desktop/facilities/guest-room.svg'
			context_pdf['facility_data']=facility_data
		context_pdf['notable_alumni_data'] = college_notable_alumni_helper(page_type="None",college_id=college_id,alumni_name=None)
		header_data = college_header_helper(college_id=college_id)
		context_pdf['header_block'] = header_data
		course_overview_data = college_course_overview_helper(college_id=college_id)
		context_pdf['course_overview_data'] = course_overview_data
		if CollegeCourse.objects.filter(college=college_id,published='published',status=1).exists():
			course_page_link = {'name':'Courses & Fees', 'url':UrlAlias.objects.filter(source=f'college/{college_id}/courses',alias__isnull=False).first().alias}
		else :
			course_page_link=None
		context_pdf['course_page_link']=course_page_link
		
		other_popular_colleges = popular_college_course
		context_pdf['popular_colleges']=other_popular_colleges
		cache.set(cache_key, context_pdf, 864000)
		return context_pdf
	return cache_download_enquire_cta


def college_affiliated_overview_helper_serializer_helper(college_data, host_domain):
			
	result = CollegeCourse.objects.filter(
		college=college_data.get('id'),
		published="published"
	).exclude(credential=2).aggregate(
		count_courses=Count('id'),
		degree_count=Count('degree_id', distinct=True)
	)

	count_courses = result['count_courses']
	degree_count = result['degree_count']

	
	# count_courses = CollegeCourse.objects.filter(college=college_data.get('id'),published="published").exclude(credential=2).values("college_id").annotate(total_courses=Count("college_id"))[0]['total_courses']
	# degree_count = CollegeCourse.objects.filter(college = college_data.get('id'),published= "published").exclude(credential=2).values_list("degree_id", flat=True).distinct().count()

 
	url_string_course = f'college/{college_data.get("id")}/courses'
	url_string_college = f'college/{college_data.get("id")}'
	url_sources = [url_string_course, url_string_college]
	url_alias_data =  dict(UrlAlias.objects.filter(source__in=url_sources).values_list('source', 'alias'))
	course_url = f"{host_domain}{url_alias_data.get(url_string_course)}"
	college_url = f"{host_domain}{url_alias_data.get(url_string_college)}"
	
	college_data['course_count'] = count_courses
	college_data['degree_count'] = degree_count
	college_data['course_url'] = course_url
	college_data['college_url'] = college_url

	return college_data


def college_affiliated_overview_helper(college_id, host_domain, **kwargs):
	cache_key = f'institute_{college_id}_affiliated'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_affiliated = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)

	if not cached_affiliated:
		college_data = College.objects.filter(id=college_id, published="published", status=1).values('name','id','short_name','type_of_entity','former_name','official_college_name','year_of_establishment','ownership','popular_stream','location_id','relate_to').first()
		cached_affiliated = college_affiliated_overview_helper_serializer_helper(college_data, host_domain)
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, cached_affiliated)
	return cached_affiliated


def branch_certification_helper(course_id, **kwargs):
	cache_key = f"course_{course_id}_branch_certification_course"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_branch_certification = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	if not cached_branch_certification:
		course = CollegeCourse.objects.filter(id = course_id,published='published',status=1)
		if not course:
			context = {'message':"courses/certification does not exists"}
			return context
		branch = course[0].branch_id
		level = course[0].level
		url = f'https://www.careers360.com/courses-certifications/all-courses?branch={branch}&credential=2'
		study_mode_wiki = {
			1 : "Part time",
			2 : "Full time",
			3 : "Distance",
			4 : "Online"
		}
		type_wiki = {
			0 : "Hours",
			1 : "Days",
			2 : "Weeks",
			3 : "Months"
		}
		certifications = CollegeCourse.objects.filter(published='published',status=1,credential=2,branch_id=branch).values('id','college_id','college__name','college__short_name','course_name','course_duration').order_by('-updated_on')
		if certifications.filter(level=level) and level:
			certifications = certifications.filter(level=level)
			url = f'https://www.careers360.com/courses-certifications/all-courses?branch={branch}&credential=2&level_id={level}'
		certifications = certifications[:3]
		for i in certifications:
			i['url'] = url_helper.certificate_url(i['id'],i['college_id'])
			type = ProgrammeCertificate.objects.filter(course_id=i['id']).values('program_duration_type','course_price').first()
			i['duration_type'] = type_wiki[type['program_duration_type']] if type['program_duration_type'] else None
			i['course_price'] = type['course_price'] if type['course_price'] else 'free'
			study_mode = CourseStudyMode.objects.values_list('mode').filter(course_id=i['id']).first()
			i['study_mode'] = study_mode_wiki[study_mode[0]] if study_mode and study_mode[0] else None
			content_provider = ProgrammeContentProvider.objects.filter(course_id=i['id']).values('college__id','college__name').first()
			service_provider = ProgrammeServiceProvider.objects.filter(course_id=i['id']).values('college__id','college__name').first()
			i['content_provider'] = content_provider if content_provider else None
			i['service_provider'] = service_provider if service_provider else None
		if not certifications:
			context = {'message':'No certifications present'}
			return context
		context = {
			'branch': course[0].branch.name,
			'certificate_courses' : list(certifications),
			'view_more_url' : url
		}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
		return context
	return cached_branch_certification


def branch_certification_helper_v2(course_id, **kwargs):
	cache_key = f"course_{course_id}_branch_certification_course"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_branch_certification = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	if not cached_branch_certification:
		course = CollegeCourse.objects.filter(id = course_id,published='published',status=1).values('id','branch_id','level','branch__name').first()
		if not course:
			context = {'message':"courses/certification does not exists"}
			return context
		branch = course['branch_id']
		level = course['level']
		url = f'https://www.careers360.com/courses-certifications/all-courses?branch={branch}&credential=2'
		study_mode_wiki = {
			1 : "Part time",
			2 : "Full time",
			3 : "Distance",
			4 : "Online"
		}
		type_wiki = {
			0 : "Hours",
			1 : "Days",
			2 : "Weeks",
			3 : "Months"
		}
		certifications = CollegeCourse.objects.filter(published='published',status=1,credential=2,branch_id=branch).select_related("college") .values('id','college_id','college__name','college__short_name','course_name','course_duration').order_by('-updated_on')
		if level:
			certifications_by_level = certifications.filter(level=level)
			if certifications_by_level:
				certifications = certifications_by_level
				url = f'https://www.careers360.com/courses-certifications/all-courses?branch={branch}&credential=2&level_id={level}'
		certifications = certifications[:3]
		courses_ids = [i['id'] for i in certifications]
		certificate_url_source = [f'college/{i["college_id"]}/certificate/{i["id"]}' for i in certifications]
		certificate_urlalias_mapping = dict(UrlAlias.objects.values_list('source','alias').filter(source__in=certificate_url_source))
		study_mode_mapping =  dict(CourseStudyMode.objects.values_list('course_id','mode').filter(course_id__in=courses_ids))
		programme_certificate_type = ProgrammeCertificate.objects.filter(course_id__in=courses_ids).values('course_id','program_duration_type','course_price')
		programme_certificate_type_mapping = {data['course_id']: data for data in programme_certificate_type}
		content_providers = ProgrammeContentProvider.objects.filter(course_id__in=courses_ids).values('course_id','college__id','college__name')
		service_providers = ProgrammeServiceProvider.objects.filter(course_id__in=courses_ids).values('course_id','college__id','college__name')
		content_provider_mapping = {}
		for data in content_providers:
			if data['course_id'] not in content_provider_mapping:
				content_provider_mapping[data['course_id']] = data
		service_provider_mapping = {}
		for data in service_providers:
			if data['course_id'] not in content_provider_mapping:
				service_provider_mapping[data['course_id']] = data
    
		for i in certifications:
			url_source = f'college/{i["college_id"]}/certificate/{i["id"]}' 
			i['url'] = certificate_urlalias_mapping.get(url_source)
			programme_certificate_type = programme_certificate_type_mapping.get(i['id'], {})
			i['duration_type'] = type_wiki[programme_certificate_type['program_duration_type']] if programme_certificate_type.get('program_duration_type') else None
			i['course_price'] = programme_certificate_type['course_price'] if programme_certificate_type.get('course_price') else 'free'
			study_mode = study_mode_mapping.get(i['id'])
			i['study_mode'] = study_mode_wiki[study_mode] if study_mode and study_mode else None
			content_provider = content_provider_mapping.get(i['id'])
			service_provider = service_provider_mapping.get(i['id'])
			i['content_provider'] = content_provider if content_provider else None
			i['service_provider'] = service_provider if service_provider else None
		if not certifications:
			context = {'message':'No certifications present'}
			return context
		context = {
			'branch': course['branch__name'],
			'certificate_courses' : list(certifications),
			'view_more_url' : url
		}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
		return context
	return cached_branch_certification


def college_qna_helper(college_id, filter_selected ,page_type, page, sorting_order,**kwargs):
	from django.db.models import Case, When
	MAX_CACHE_TIMEOUT_FOR_QNA = 60*60*24+(random.choice(range(1,25))*60*60)
	cache_key = f"institute_{college_id}_qna_fixed_set_{sorting_order}"
	cache_key_overall = f"institute_{college_id}_qna_data_cache_{page_type}_{sorting_order}"
	cache_key_filtered = f"institute_{college_id}_college_qna_cache_{filter_selected}_{page}_{page_type}_{sorting_order}"
	flag = kwargs.get('flag') if kwargs else 0
	if flag :
		cache.delete(cache_key)
		cache.delete(cache_key_overall)
		cache.delete(cache_key_filtered)
	cache_pre_fixed_qna = cache.get(cache_key)
	
	if not cache_pre_fixed_qna:
		questions_vals = None

		question_keyword = Keywords.objects.filter(entity_id=college_id, entity_type='college').first()
		try:

			questions_answers = list(QuestionAnswer.objects.raw(f'Select distinct qa.question_id,qa.id from question_answers qa left join questions q on q.id = qa.question_id where qa.status = "published" and q.status = "published" and qa.question_id in (Select q.id from questions q left join question_answers qa on q.id = qa.question_id where q.id in (select qk.question_id from question_keywords qk where qk.keyword_id = {question_keyword.id} and qk.tagged = 1) and q.answer_count > 0 ORDER BY qa.modified_on desc) order by qa.modified_on desc'))
			pk_list = [i.question_id for i in questions_answers]
			preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(pk_list)])
			questions_vals = Question.objects.filter(id__in=pk_list, is_faq=0).order_by(preserved)
			question_filter = QuestionFilter.objects.filter(question__in=questions_vals, filter__entity_type='college').values('filter__id','filter__name').annotate(filter_count=Count('filter')).order_by('-filter_count')
		except Exception as e:
			question_filter = None
			questions_vals = None
		initial_context_qna = {'questions_vals':questions_vals,'question_filter':question_filter}
		cache_pre_fixed_qna = initial_context_qna
   
	if int(page_type) == 1:
		if cache_pre_fixed_qna:
			questions_vals = cache_pre_fixed_qna.get('questions_vals')
		
		qna_page_overview_cached = cache.get(cache_key_overall)
		if not qna_page_overview_cached:
			if questions_vals:
				final = serializers.QuestionSerializer(questions_vals[:3],many=True)
				cache.set(cache_key_overall, final.data, MAX_CACHE_TIMEOUT_FOR_QNA)
				return final.data
		return qna_page_overview_cached
	
	if  int(page_type) == 2:
		request = kwargs.get('request')
		page = page
		questions_vals = cache_pre_fixed_qna.get('questions_vals')
		filter_selected=filter_selected
		sorting_order=sorting_order
		page_size=kwargs.get('page_size',0)
		qna_cache_get = cache.get(cache_key_filtered)
		if not qna_cache_get:
			
			if filter_selected:
				new_qf = QuestionFilter.objects.filter(filter=filter_selected).values('question_id')
				questions_vals=questions_vals.filter(id__in=new_qf)
			
			if sorting_order == 'popularity':
				questions_vals = questions_vals.order_by('-view_count')
			
			if sorting_order == 'unanswered_first':
				questions_vals = questions_vals.order_by('answer_count')

			paginator = CustomPaginator()
			paginator.page_size = page_size

			if questions_vals:
				institution_qna_detail = paginator.paginate_queryset(questions_vals, request)
				serializer = serializers.QuestionSerializer(institution_qna_detail,many=True)

				row_per_page = paginator.page_size
				if len(questions_vals)//row_per_page < len(questions_vals)/row_per_page:
					total_page = (len(questions_vals)//row_per_page) +1
				else:
					total_page = len(questions_vals)/row_per_page 

				if serializer:
					serializer_response = paginator.get_paginated_response(serializer.data,total_page=total_page)
				else:
					serializer_response = None
				context = {'data':serializer_response,'filters':cache_pre_fixed_qna.get('question_filter')}
				cache.set(cache_key_filtered, context, MAX_CACHE_TIMEOUT_FOR_QNA)
				return context
			else :
				context = None
				cache.set(cache_key_filtered, context, MAX_CACHE_TIMEOUT_FOR_QNA)
				return context
		return qna_cache_get


def similar_courses_helper(course):
	courses = CollegeCourse.objects.filter(credential=course.credential,published='published',status=1).annotate(course_id=F('id')).values("course_id","course_name","college_id","college__name", "level", "course_duration", "study_mode").exclude(course_id=course.id)
	similar_courses = []
	if (course.credential in [0,1]):
		courses = courses.filter(study_mode=4)
	category = ProgrammeCourseCategory.objects.filter(status=1,course_id=course.id).values_list('category_id',flat=True).first()
	branch_course = courses.filter(branch_id=course.branch_id).order_by('-updated_on')
	level_course = branch_course.filter(level=course.level).order_by('-updated_on')
	if level_course:
		similar_courses = level_course[:10]
	elif branch_course:
		similar_courses = branch_course[:10]
	if len(similar_courses) < 2 :
		total = 10-len(similar_courses)
		if category:
			similar_courses += list(ProgrammeCourseCategory.objects.filter(category_id=category,course__credential=course.credential,course__published='published',course__status=1).annotate(course_name=F('course__course_name'),college_id=F('course__college_id'),college__name=F('course__college__name'), study_mode=F('course__study_mode'), course_duration=F('course__course_duration'),level=F('course__level')).values('course_id','course_name','college_id','college__name', 'study_mode', 'level', 'course_duration').exclude(course_id=course.id).order_by('-course__updated_on')[:total])
		else:
			similar_courses += list(ProgrammeCourseCategory.objects.filter(course__credential=course.credential,course__published='published',course__status=1).annotate(course_name=F('course__course_name'),college_id=F('course__college_id'),college__name=F('course__college__name'), study_mode=F('course__study_mode'), course_duration=F('course__course_duration'),level=F('course__level')).values('course_id','course_name','college_id','college__name', 'study_mode', 'level', 'course_duration').exclude(course_id=course.id).order_by('-course__updated_on')[:total])
	for i in similar_courses:
		if course.credential==2:
			course_total_fees = ProgrammeCertificate.objects.only('course_price','discount').filter(course_id=i['course_id']).first()
			i['total_fees'] = course_total_fees.course_price if course_total_fees.course_price else None
			i['discount'] = course_total_fees.discount if course_total_fees.discount else None
			i['url'] = url_helper.certificate_url(i['course_id'],i['college_id'])
			i['providers'] = get_providers(i['course_id'],i['college_id'])
		else:
			course_total_fees = FeesBifurcation.objects.filter(college_course=i['course_id']).first()
			i['total_fees'] = course_total_fees.total_fees if course_total_fees else None
			i['url'] = url_helper.course_url(i['course_id'],i['college_id'])
		try:
			i['college_logo'] = f"{settings.CDN_MEDIA_DIR}{SocialMediaGallary.objects.get(college_id=i['college_id']).logo}"
		except Exception as e:
			i['college_logo']=None
	return list(similar_courses)


def similar_courses_helper_v2(course):
	courses = CollegeCourse.objects.filter(credential=course.credential,published='published',status=1).annotate(course_id=F('id')).values("course_id","course_name","college_id","college__name", "level", "course_duration", "study_mode").exclude(course_id=course.id)
	similar_courses = []
	if (course.credential in [0,1]):
		courses = courses.filter(study_mode=4)
	category = ProgrammeCourseCategory.objects.filter(status=1,course_id=course.id).values_list('category_id',flat=True).first()
	branch_course = courses.filter(branch_id=course.branch_id).order_by('-updated_on')
	level_course = branch_course.filter(level=course.level).order_by('-updated_on')
	if level_course:
		similar_courses = level_course[:10]
	elif branch_course:
		similar_courses = branch_course[:10]
	if len(similar_courses) < 2 :
		total = 10-len(similar_courses)
		if category:
			similar_courses += list(ProgrammeCourseCategory.objects.filter(category_id=category,course__credential=course.credential,course__published='published',course__status=1).annotate(course_name=F('course__course_name'),college_id=F('course__college_id'),college__name=F('course__college__name'), study_mode=F('course__study_mode'), course_duration=F('course__course_duration'),level=F('course__level')).values('course_id','course_name','college_id','college__name', 'study_mode', 'level', 'course_duration').exclude(course_id=course.id).order_by('-course__updated_on')[:total])
		else:
			similar_courses += list(ProgrammeCourseCategory.objects.filter(course__credential=course.credential,course__published='published',course__status=1).annotate(course_name=F('course__course_name'),college_id=F('course__college_id'),college__name=F('course__college__name'), study_mode=F('course__study_mode'), course_duration=F('course__course_duration'),level=F('course__level')).values('course_id','course_name','college_id','college__name', 'study_mode', 'level', 'course_duration').exclude(course_id=course.id).order_by('-course__updated_on')[:total])
	
	# Fetch fees and logo in bulk, using dictionaries for quick lookup
	course_ids = [sc['course_id'] for sc in similar_courses]
	college_ids = [sc['college_id'] for sc in similar_courses]
	course_fees = ProgrammeCertificate.objects.filter(course_id__in=course_ids).values('course_id', 'course_price', 'discount')
	course_fees_dict = {}
	for fee in course_fees:
		if fee['course_id'] not in course_fees_dict:
			course_fees_dict[fee['course_id']] = fee

	fees_bifurcation = FeesBifurcation.objects.filter(college_course__in=course_ids).values('college_course', 'total_fees')
	fees_bifurcation_dict = {}
	for fee in fees_bifurcation:
		course_id = fee['college_course']
		if course_id not in fees_bifurcation_dict:
			fees_bifurcation_dict[course_id] = {'total_fees': fee['total_fees']}

	course_url_aliases = UrlAlias.objects.filter(source__in=[f'college/{college_id}/course/{course_id}' for course_id in course_ids for college_id in college_ids]).values('alias', 'source')
	certificate_url_aliases = UrlAlias.objects.filter(source__in=[f'college/{college_id}/certificate/{course_id}' for course_id in course_ids for college_id in college_ids]).values('alias', 'source')
	
	url_alias_dict = {}
	for alias in course_url_aliases:
		url_alias_dict[alias['source']] = f'https://www.careers360.com/{alias["alias"]}' if 'courses-certifications' in alias['alias'] else alias['alias']

	for alias in certificate_url_aliases:
		url_alias_dict[alias['source']] = alias['alias']
	
	# Fetch logos in bulk
	logo_map = {logo.college_id: f"{settings.CDN_MEDIA_DIR}{logo.logo}" for logo in SocialMediaGallary.objects.filter(college_id__in=[sc['college_id'] for sc in similar_courses])}
	content_providers_dict, service_providers_dict = get_providers_v2(course_ids, college_ids)
	
	for i in similar_courses:
		if course.credential==2:
			course_total_fees = course_fees_dict.get(i['course_id'])
			i['total_fees'] = course_total_fees['course_price'] if course_total_fees else None
			i['discount'] = course_total_fees['discount'] if course_total_fees else None
			i['url'] = url_alias_dict.get(f"college/{i['college_id']}/certificate/{i['course_id']}")
			i['providers'] = {
								'content_providers': content_providers_dict.get(i['course_id'], None),
								'service_providers': service_providers_dict.get(i['course_id'], None),
							}
		else:
			course_total_fees = fees_bifurcation_dict.get(i['course_id'])
			i['total_fees'] = course_total_fees['total_fees'] if course_total_fees else None
			i['url'] = url_alias_dict.get(f"college/{i['college_id']}/course/{i['course_id']}")

		i['college_logo'] = logo_map.get(i['college_id'], None)
	return list(similar_courses)


def same_provider_courses_helper(course):
	course_list = []
	courses = CollegeCourse.objects.filter(credential=course.credential,college_id=course.college_id,published='published',status=1).exclude(id=course.id).values('course_name','id', "level", "course_duration", "study_mode",'credential').order_by('-updated_on')
	if (course.credential in [0,1]):
		courses = courses.filter(study_mode=4)
	if courses.count() < 10:
		course_list.extend(courses)
		courses = CollegeCourse.objects.filter(college_id=course.college_id,published='published',status=1,study_mode=4).exclude(id=course.id).values('course_name','id', "level", "course_duration", "study_mode","credential").order_by('-updated_on')
		offset = 10 - len(course_list) 
		if courses.count() < offset :
			courses = CollegeCourse.objects.filter(college_id=course.college_id,published='published',status=1).exclude(id=course.id).values('course_name','id', "level", "course_duration", "study_mode",'credential').order_by('-updated_on')
			course_list.extend(courses[:offset])
		else:
			course_list.extend(courses[:offset])
	
	else:
		course_list = courses.order_by('-updated_on').values('course_name','id', "level", "course_duration", "study_mode", "credential")[:10]
	for i in course_list:
		# if not course.credential==2:
		if not i['credential'] ==2:
			course_total_fees = FeesBifurcation.objects.filter(college_course=i['id']).first()
			i['total_fees'] = course_total_fees.total_fees if course_total_fees else None
			i['providers'] = get_providers(i['id'],course.college_id)
			i['url'] = url_helper.course_url(i['id'],course.college_id)
		else:
			course_total_fees = ProgrammeCertificate.objects.only('course_price','discount').filter(course_id=i['id']).first()
			i['total_fees'] = course_total_fees.course_price if course_total_fees else None
			i['discount'] = course_total_fees.discount if course_total_fees else None
			i['url'] = url_helper.certificate_url(i['id'],course.college_id)
			i['providers'] = get_providers(i['id'],course.college_id)
			
		try:
			i['college_logo'] = f"{settings.CDN_MEDIA_DIR}{SocialMediaGallary.objects.get(college_id=course.college_id).logo}"
		except Exception as e:
			i['college_logo']=None
	context = {
		'main_provider_name' : course.college.name,
		'provider_short_name' : course.college.short_name,
		'courses' : list(course_list)
	}
	if not course_list:
		return None
	return context


def same_provider_courses_helper_v2(course):
	course_list = []
	courses = CollegeCourse.objects.filter(credential=course.credential,college_id=course.college_id,published='published',status=1).exclude(id=course.id).values('course_name','id', "level", "course_duration", "study_mode",'credential').order_by('-updated_on')
	if (course.credential in [0,1]):
		courses = courses.filter(study_mode=4)
	if courses.count() < 10:
		course_list.extend(courses)
		courses = CollegeCourse.objects.filter(college_id=course.college_id,published='published',status=1,study_mode=4).exclude(id=course.id).values('course_name','id', "level", "course_duration", "study_mode","credential").order_by('-updated_on')
		offset = 10 - len(course_list) 
		if courses.count() < offset :
			courses = CollegeCourse.objects.filter(college_id=course.college_id,published='published',status=1).exclude(id=course.id).values('course_name','id', "level", "course_duration", "study_mode",'credential').order_by('-updated_on')
			course_list.extend(courses[:offset])
		else:
			course_list.extend(courses[:offset])
	
	else:
		course_list = courses.order_by('-updated_on').values('course_name','id', "level", "course_duration", "study_mode", "credential")[:10]

	course_ids = [course['id'] for course in course_list]
	fees_bifurcations = FeesBifurcation.objects.filter(college_course__in=course_ids).values('college_course', 'total_fees')
	programme_certificates = ProgrammeCertificate.objects.filter(course_id__in=course_ids).values('course_id', 'course_price', 'discount')
	course_url_aliases = UrlAlias.objects.filter(source__in=[f'college/{course.college_id}/course/{course_id}' for course_id in course_ids]).values('alias', 'source')
	certificate_url_aliases = UrlAlias.objects.filter(source__in=[f'college/{course.college_id}/certificate/{course_id}' for course_id in course_ids]).values('alias', 'source')

	# Create dictionaries for fast lookup
	programme_certificate_dict = {}
	for fee in programme_certificates:
		if fee['course_id'] not in programme_certificate_dict:
			programme_certificate_dict[fee['course_id']] = fee

	fees_bifurcation_dict = {}
	for fee in fees_bifurcations:
		course_id = fee['college_course']
		if course_id not in fees_bifurcation_dict:
			fees_bifurcation_dict[course_id] = {'total_fees': fee['total_fees']}

	# fees_bifurcation_dict = {fee['college_course']: fee for fee in fees_bifurcations}
	# programme_certificate_dict = {pc['course_id']: pc for pc in programme_certificates}
	url_alias_dict = {}
	for alias in course_url_aliases:
		url_alias_dict[alias['source']] = f'https://www.careers360.com/{alias["alias"]}' if 'courses-certifications' in alias['alias'] else alias['alias']

	for alias in certificate_url_aliases:
		url_alias_dict[alias['source']] = alias['alias']
		
	# Pre-fetch providers and college logos
	content_providers_dict, service_providers_dict = get_providers_v2(course_ids, [course.college_id])

	college_logo_dict = {}
	try:
		college_logo = SocialMediaGallary.objects.get(college_id=course.college_id).logo
		college_logo_dict = {course['id']: f"{settings.CDN_MEDIA_DIR}{college_logo}" for course in course_list}
	except SocialMediaGallary.DoesNotExist:
		college_logo_dict = {course['id']: None for course in course_list}

	for course_item in course_list:
		course_id = course_item['id']

		# Set fees and URLs for non-certificate courses
		if course_item['credential'] != 2:
			course_total_fees = fees_bifurcation_dict.get(course_id)
			course_item['total_fees'] = course_total_fees['total_fees'] if course_total_fees else None
			course_item['url'] = url_alias_dict.get(f'college/{course.college_id}/course/{course_id}')
		else:
			course_total_fees = programme_certificate_dict.get(course_id)
			course_item['total_fees'] = course_total_fees['course_price'] if course_total_fees else None
			course_item['discount'] = course_total_fees['discount'] if course_total_fees else None
			course_item['url'] = url_alias_dict.get(f'college/{course.college_id}/certificate/{course_id}')

		course_item['providers'] = {
								'content_providers': content_providers_dict.get(course_id, None),
								'service_providers': service_providers_dict.get(course_id, None),
							}
		
		course_item['college_logo'] = college_logo_dict.get(course_id, None)
	context = {
		'main_provider_name' : course.college.name,
		'provider_short_name' : course.college.short_name,
		'courses' : list(course_list)
	}
	if not course_list:
		return None
	return context
	 

def online_offline_college_course_header(course):

	try:
		college_logo = f'{settings.CDN_MEDIA_DIR}{SocialMediaGallary.objects.get(college_id=course.college_id).logo}'
	except Exception as e:
		college_logo=None
	college_keyword = Keywords.objects.filter(entity_id=course.college_id,entity_type = 'college').values_list('id',flat=True)
	question_keyword = QuestionKeyword.objects.filter(keyword__in=college_keyword).values_list('question',flat=True)
	question_vals_count = Question.objects.filter(id__in=question_keyword,status='Published',answer_count__gte=1).count()
	review = CollegeReview.objects.filter(college_id=course.college_id,status=1).order_by('-added_on').aggregate(Avg('overall_rating'),Count('id'))

	header_context = {
			'course_name': course.course_name,
			'college_name': course.college.name,
			'country_id':course.college.location.country.id,
			'college_short_name': course.college.short_name,
			'college_url':url_helper.college_url(course.college_id),
			'location': course.college.location.loc_string,
			'qna_count':question_vals_count,
			'overall_rating':round(review.get('overall_rating__avg',0),1) if review.get('overall_rating__avg') else 0,
			'review_count':review.get('id__count'),
			'college_logo' : college_logo,
			'entity_data':{'entity_id':course.college_id}
	}
	return header_context

def offline_college_course_quick_facts(course):
	context = {}
	try:
		fees = FeesBifurcation.objects.filter(college_course_id=course.id,category="gn").last().total_fees if FeesBifurcation.objects.filter(college_course_id=course.id,category="gn") else None
	except FeesBifurcation.DoesNotExist:
		fees = None
	exam_college = CollegeCourseExam.objects.filter(collegecourse_id = course.id).values('exam_id')
	exam_name = Exam.objects.filter(id__in=Subquery(exam_college)).values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
	exam_final = []
	for exam in exam_name:
		if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
			exam_final.append(exam)
		elif exam['type_of_exam'] == "":
			parent_exam = Exam.objects.filter(id=exam['parent_exam_id'],status='published').values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
			if parent_exam and parent_exam[0] not in exam_final:
				exam_final.append(parent_exam[0])
	exam_accepted = []
	for i in exam_final:
		temp = {}
		temp["exam_id"] = i['id']
		temp["exam_short_name"] = i['exam_short_name']
		temp["exam_full_name"] = i['exam_name']
		if i['exam_short_name']=="":
			temp["exam_short_name"]=None
		exam_accepted.append(temp)
	approved = CourseApprovalAccrediation.objects.filter(course_id=course.id,status='published').values('value')
	if approved:
		approved_by = ApprovalAccrediation.objects.filter(id__in=Subquery(approved)).values("short_name","full_name").exclude(id=19)
	else:
		approved_by=None
	context = {
		"total_fees" : fees,
		"exams" : exam_accepted,
		"seats" : course.approved_intake,
		"approval": list(approved_by) if approved_by else None,
		'mangement_quota_seats':course.management_quota_seats,
		'nri_quota_seats': course.nri_quota_seats
	}
	return context



def offline_college_course_quick_facts_v2(course):
	context = {}
	fees = FeesBifurcation.objects.filter(college_course_id=course.id,category="gn").last()
	fees = fees.total_fees if fees else None
	exam_college = CollegeCourseExam.objects.filter(collegecourse_id = course.id).values_list('exam_id',flat=True)
	exam_name = Exam.objects.filter(id__in=exam_college).values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
	parent_exam_ids = (exam['parent_exam_id'] for exam in exam_name if exam['parent_exam_id'])
	
	if parent_exam_ids:
		parent_exams = Exam.objects.filter(id__in=parent_exam_ids,status='published').values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
		parent_exam_mapping = {exam['id']:exam for exam in parent_exams}
	
	exam_final = []
	for exam in exam_name:
		if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
			exam_final.append(exam)
		elif exam['type_of_exam'] == "":
			parent_exam = parent_exam_mapping.get(exam['parent_exam_id'])
			if parent_exam and parent_exam not in exam_final:
				exam_final.append(parent_exam)
	exam_accepted = []
	for i in exam_final:
		temp = {}
		temp["exam_id"] = i['id']
		temp["exam_short_name"] = i['exam_short_name']
		temp["exam_full_name"] = i['exam_name']
		if i['exam_short_name']=="":
			temp["exam_short_name"]=None
		exam_accepted.append(temp)
	approved = CourseApprovalAccrediation.objects.filter(course_id=course.id,status='published').values('value')
	if approved:
		approved_by = ApprovalAccrediation.objects.filter(id__in=Subquery(approved)).values("short_name","full_name").exclude(id=19)
	else:
		approved_by=None
	context = {
		"total_fees" : fees,
		"exams" : exam_accepted,
		"seats" : course.approved_intake,
		"approval": list(approved_by) if approved_by else None,
		'mangement_quota_seats':course.management_quota_seats,
		'nri_quota_seats': course.nri_quota_seats
	}
	return context

def online_offline_college_course_fees_details(course):
    category_wiki = {
        'gn': "General",
        'obc': "OBC",
        'oc': "OC",
        'st': "ST",
        'sc': "SC",
        'mq': "MQ",
        'nq': "NQ",
        'ints': "International Students",
        'ls': "Local Students"
    }
    fees = FeesBifurcation.objects.filter(
        college_course_id=course.id
    ).values('total_fees', 'category')
    result = []
    for fee in fees:
        category_key = fee.get("category")
        total_fees = fee.get("total_fees")
        if not category_key and not total_fees:
            continue
        result.append({
            "total_fees": total_fees if total_fees is not None else 0,
            "category": category_wiki.get(category_key, category_key or "Unknown")
        })

    return result

def college_exam_details_helper(exams):
	exam_details = []
	for exam in exams:
		url=None
		domain = exam.domain.old_domain_name
		context = Exam.objects.filter(id=exam.id).values("exam_name","exam_short_name","id").first()
		if domain !=None:
			url = url_helper.exam_url(exam.id,domain)
			context['url']=url
		
		exam_super = Exam.objects.filter(super_parent_id=exam.id,type_of_exam='exam',closing_status=0).exclude(instance_id=0).order_by('-instance_id').values_list('id',flat=True)
		if exam_super:
			articles_mapped = list(ExamArticleMapping.objects.filter(exam_id=exam_super.first()).exclude(article_mapped=None).order_by('attop').values('details_about__name','article_mapped'))
		else:
			articles_mapped = []
		context['exam_links'] = articles_mapped
		
		exam_date = ExamDates.objects.filter(exam_id__in=Subquery(exam_super)).values("date_type","start_date","end_date","mode")
		latest = []
		actual = []
		for i in exam_date:
			if i['end_date']:
				diff = (i['end_date'] - datetime.now(timezone.utc)).days
				diff_1 = (i['start_date'] - datetime.now(timezone.utc)).days
				if diff_1 >= 0:
					diff = min(diff,diff_1)
			elif i['start_date']:
				diff = (i['start_date'] - datetime.now(timezone.utc)).days
			else:
				diff = sys.maxsize
			actual.append(diff)
			if diff < 0:
				diff = sys.maxsize
			latest.append(diff)
		if latest:
			mini = latest.index(min(latest))
			exam_date = exam_date[mini]
			if actual[mini] < 0:
				exam_date = None
			if not exam_date:       
				exam_date = None
			context['exam_date'] = exam_date
			
			if not exam_date:
				diff = sys.maxsize
			elif exam_date['end_date']:
				diff = (exam_date['end_date'] - datetime.now(timezone.utc)).days
				diff_1 = (exam_date['start_date'] - datetime.now(timezone.utc)).days
				if diff_1 >= 0:
					diff = min(diff,diff_1)
			else:
				diff = (exam_date['start_date'] - datetime.now(timezone.utc)).days 
		else:
			diff = None
		context['latest_dated_exam'] = diff
		exam_details.append(context)
	return exam_details


def offline_college_course_exam_acceped(course):
	exam_data = CollegeCourseExam.objects.filter(collegecourse_id=course.id).values_list('exam_id').distinct()
	exam_data = Exam.objects.filter(id__in=exam_data)
	exams_to_be_shown = []
	for i in exam_data:
		if i.type_of_exam == 'Exam' and i.status == 'published':
			exams_to_be_shown.append(i)
		elif i.type_of_exam == '':
			parent_exam = Exam.objects.filter(id=i.parent_exam_id,status='published')
			if parent_exam and parent_exam not in exams_to_be_shown:
				exams_to_be_shown.append(parent_exam)
	serializer = college_exam_details_helper(exams_to_be_shown)		
	return serializer


def offline_college_course_exam_acceped_v2(course):
	exam_data = CollegeCourseExam.objects.filter(collegecourse_id=course.id).values_list('exam_id',flat=True)
	exam_data = Exam.objects.filter(id__in=exam_data).values('id','domain__old_domain_name','type_of_exam','status','parent_exam_id','exam_name','exam_short_name')
	parent_exam_ids = (exam['parent_exam_id'] for exam in exam_data if exam['parent_exam_id'])
	if parent_exam_ids:
		parent_exams = Exam.objects.filter(id__in=parent_exam_ids, status='published').values('id','domain__old_domain_name','type_of_exam','status','parent_exam_id','exam_name','exam_short_name')
		parent_exam_mapping = {exam['id']:exam for exam in parent_exams}
	exams_to_be_shown = []
	for i in exam_data:
		if i['type_of_exam'] == 'Exam' and i['status'] == 'published':
			exams_to_be_shown.append(i)
		elif i['type_of_exam'] == '':
			# parent_exam = Exam.objects.filter(id=i['parent_exam_id'],status='published')
			parent_exam = parent_exam_mapping.get(i['parent_exam_id'])
			if parent_exam and parent_exam not in exams_to_be_shown:
				exams_to_be_shown.append(parent_exam)
	serializer = college_exam_details_helper_v2(exams_to_be_shown)
	for i in serializer:
		i.pop('domain__old_domain_name')
		if i.get('exam_date') is not None:
			i['exam_date'].pop('date_name', None)
		i.pop("parent_exam_id")
		i.pop("status")
		i.pop("type_of_exam")	
	return serializer


def college_exam_details_helper_v2(exams):
	exam_details = []
	exam_ids = [exam['id'] for exam in exams]
	super_exam_queryset = Exam.objects.filter(super_parent_id__in=exam_ids,type_of_exam='exam',closing_status=0).exclude(instance_id=0).order_by('-instance_id').values('id','super_parent_id')
	super_exam_queryset_ids = set()
	super_exam_mapping = {}
	latest_exam_and_super_parent_exam_mapping = defaultdict(list)
	for super_exam in super_exam_queryset:
		if super_exam['super_parent_id'] not in super_exam_mapping:
			super_exam_mapping[super_exam['super_parent_id']] = super_exam['id']
		super_exam_queryset_ids.add(super_exam['id'])
		latest_exam_and_super_parent_exam_mapping[super_exam['super_parent_id']].append(super_exam['id'])

	articles_mapping_queryset = ExamArticleMapping.objects.filter(exam_id__in=super_exam_queryset_ids).exclude(article_mapped=None).order_by('attop').values('exam_id', 'details_about__name','article_mapped')
	articles_queryset_mapping = defaultdict(list)
	for exam_article in articles_mapping_queryset:
		article_data = {
            "details_about__name": exam_article.get("details_about__name"),
            "article_mapped": exam_article.get("article_mapped")
        }
		articles_queryset_mapping[exam_article['exam_id']].append(article_data)
  
	exam_dates_data = ExamDates.objects.filter(exam_id__in=super_exam_queryset_ids).values("exam_id","date_type","start_date","end_date","mode","date_name")
	temp_latest_exam_and_dates_data_mapping = {}
	for exam in exam_dates_data:
		exam_id = exam['exam_id']
		temp_latest_exam_and_dates_data_mapping.setdefault(exam_id, []).append(exam)
	
	latest_exam_and_dates_data_mapping = {}
	for parent_exam_id, latest_exam_ids in latest_exam_and_super_parent_exam_mapping.items():
		for exam_id in latest_exam_ids:
			exam_dates_data = temp_latest_exam_and_dates_data_mapping.get(exam_id)
			if exam_dates_data:
				latest_exam_and_dates_data_mapping.setdefault(parent_exam_id, []).extend(exam_dates_data)


	alias_sources = [f'exam/{exam_id}' for exam_id in exam_ids]
	url_dict = dict(UrlAlias.objects.filter(source__in=alias_sources).values_list('source', 'alias'))
  
	for exam in exams:
		url=None
		
		domain = exam['domain__old_domain_name']
		context = exam
		if domain is not None:
			url_key = f'exam/{exam["id"]}'
			if url_key in url_dict:
				url = f"https://{domain}/{url_dict[url_key]}"
			context['url'] = url
		
		super_exam = super_exam_mapping.get(exam['id'])
		if super_exam:
			articles_mapped = articles_queryset_mapping.get(super_exam,[])
		else:
			articles_mapped = []
		context['exam_links'] = articles_mapped
		
		def _get_exam_dates(exam_id):
			exam_date = latest_exam_and_dates_data_mapping.get(exam_id, [])
			now = datetime.now(timezone.utc)
			best_exam_date = None
			best_diff = sys.maxsize

			for record in exam_date:
				start_date = record.get("start_date")
				end_date = record.get("end_date")
				
				if end_date:
					diff_end = (end_date - now).days
					if start_date:
						diff_start = (start_date - now).days
						# If the start date is in the future, consider the closer date.
						candidate_diff = min(diff_end, diff_start) if diff_start >= 0 else diff_end
					else:
						candidate_diff = diff_end
				elif start_date:
					candidate_diff = (start_date - now).days
				else:
					candidate_diff = sys.maxsize

				# Use the raw candidate_diff for selection; we ignore past dates by ensuring a candidate must be in the future.
				if candidate_diff < 0:
					continue  # Skip expired dates
				
				if candidate_diff < best_diff:
					best_diff = candidate_diff
					best_exam_date = record
			if best_exam_date:
				best_exam_date.pop('exam_id')
			
			return best_exam_date

		def _get_latest_dated_exam(exam_date):
			if not exam_date:
				diff = sys.maxsize
			elif exam_date['end_date']:
				diff = (exam_date['end_date'] - datetime.now(timezone.utc)).days
				diff_1 = (exam_date['start_date'] - datetime.now(timezone.utc)).days
				if diff_1 >= 0:
					diff = min(diff,diff_1)
			else:
				diff = (exam_date['start_date'] - datetime.now(timezone.utc)).days 
			return diff

		exam_date_data =  _get_exam_dates(exam['id'])
		context['exam_date'] = exam_date_data
		context['latest_dated_exam'] = _get_latest_dated_exam(exam_date_data)
		exam_details.append(context)

	return exam_details


def online_offline_college_course_details(course):
	study_mode_wiki = {
			1 : "Part time",
			2 : "Full time",
			3 : "Distance",
			4 : "Online",
		}
	duration = {}
	if course.course_duration and course.course_duration >= 12:
		course_duration_float_year = round(course.course_duration/12, 2)
		count_after_decimal = str(course_duration_float_year)[::-1].find('.')
		if count_after_decimal == 1:
			duration['duration'] = course_duration_float_year
			duration['type'] = 'Years'
		else:
			duration['duration'] = course.course_duration
			duration['type'] = 'Months'
	else:
		duration['duration'] = course.course_duration
		duration['type'] = 'Months'

	offered = course.degree_offered_college_id
	if offered:
		college_details = College.objects.get(id=offered)
		offered = college_details.name
	approved = CourseApprovalAccrediation.objects.filter(course_id=course.id,status='published').values('value')
	if approved:
		approved_by = ApprovalAccrediation.objects.filter(id__in=Subquery(approved)).values("short_name","full_name").exclude(id=19)
	else:
		approved_by=None
	
	# offering = ProgrammeOffering.objects.filter(course_id=course.id,status=1).values("offerings_id","offerings__name").distinct() if ProgrammeOffering.objects.filter(course_id=course.id,status=1) else None
	
	# all_offerings = list(offering) if offering else None

	offerings_query = ProgrammeOffering.objects.filter(course_id=course.id, status=1)

	all_offerings = list(offerings_query.values("offerings_id", "offerings__name").distinct()) if offerings_query.exists() else None


	page_description = ProgrammeCertificate.objects.filter(course_id=course.id).values_list('page_description', flat=True).first()

	course_credits = course.course_credits
	
	context={
		'study_mode_id':course.study_mode,
		'study_mode_string':study_mode_wiki[course.study_mode],
		'duration' : duration['duration'],
		'duration_type' : duration['type'],
		'offered_by' : offered,
		'course_details' : course.course_details,
		'approved_by':list(approved_by) if approved_by else None,
		'programme_offering':all_offerings,
		'course_credits':course_credits,
		'page_description':page_description if page_description else None
	}
	return context

def college_gallery_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_college_gallery'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_gallery_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not college_gallery_cached:

		video_link = CollegeAdmissionDetails.objects.filter(college_id=college_id)
		if not video_link:
			context = {'message':"false"}
			return context

		video_link = video_link.values('video_dtl_status', 'video_detail')
		image_link = CollegeMedia.objects.filter(college_id=college_id, status=1).values('id', 'media_path', 'caption',
																				 'is_best', 'catagory')

		video_path = SocialVideoUrl.objects.filter(college_id=college_id).values('id', 'video_url', 'caption',
																		 'social_media_name')
		featured = None
		context = {}

		for i in video_link:
			if i['video_dtl_status'] != 0:
				featured = i['video_detail']

		if not featured:
			for i in image_link:
				if i['is_best']:
					if re.search('^/static/media/', str(i['media_path'])):
						featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path']).replace('/static/media/', '', 1)}"
					else:
						featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path'])}"
					break
		if not featured:
			for i in image_link:
				if i['catagory'] == "campus-view":
					if re.search('^/static/media/', str(i['media_path'])):
						featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path']).replace('/static/media/', '', 1)}"
					else:
						featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path'])}"
					break

		context['featured'] = featured

		serializer1 = serializers.CollegeGallerySerializer(image_link, many=True)
		serializer2 = serializers.SocialVideoUrlSerializer(video_path, many=True)
		context['gallery_data'] = (serializer1.data)
		context['gallery_data'].extend(serializer2.data)
		college_gallery_cached = context

		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_gallery_cached)
	return college_gallery_cached



def college_gallery_helper_v2(college_id,**kwargs):
	cache_key = f'institute_{college_id}_college_gallery'
	flag = kwargs.get('flag', 0)
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_gallery_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if college_gallery_cached:
		return college_gallery_cached

	video_link = CollegeAdmissionDetails.objects.filter(college_id=college_id).values('video_dtl_status', 'video_detail')
	if not video_link:
		context = {'message':"false"}
		return context

	image_link = CollegeMedia.objects.filter(college_id=college_id, status=1).values('id', 'media_path', 'caption','is_best', 'catagory')
	video_path = SocialVideoUrl.objects.filter(college_id=college_id).values('id', 'video_url', 'caption','social_media_name')
	featured = None
	context = {}

	for i in video_link:
		if i['video_dtl_status'] != 0:
			featured = i['video_detail']

	if not featured:
		for i in image_link:
			if i['is_best']:
				if re.search('^/static/media/', str(i['media_path'])):
					featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path']).replace('/static/media/', '', 1)}"
				else:
					featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path'])}"
				break
	if not featured:
		for i in image_link:
			if i['catagory'] == "campus-view":
				if re.search('^/static/media/', str(i['media_path'])):
					featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path']).replace('/static/media/', '', 1)}"
				else:
					featured = f"{settings.CDN_MEDIA_DIR}{str(i['media_path'])}"
				break

	context['featured'] = featured

	image_serializer = serializers.CollegeGallerySerializer(image_link, many=True)
	video_serializer = serializers.SocialVideoUrlSerializer(video_path, many=True)
	context['gallery_data'] = image_serializer.data + video_serializer.data
	college_gallery_cached = context

	college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_gallery_cached)
	return college_gallery_cached

def college_admission_block_helper(college_id, **kwargs):
	cache_key = f"institute_{college_id}_admission_block"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_college_admission_block = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	if not cached_college_admission_block:
		response_dict = {}

		parent_name = College.objects.filter(id=college_id, published="published").first()

		# child_values = [row['id'] for row in parent_name if row['id'] != None]
		super_child = College.objects.filter(entity_reference=college_id, published="published")

		courses_data_parent = CollegeCourse.objects.filter(college=parent_name.id, published="published",credential__in=[0, 1]).order_by("-flagship_course","-approved_intake")
		child_courses = list(CollegeCourse.objects.filter(
			college__in=super_child, published="published", credential__in=[0, 1]
		).values("course_name", "id", "admission_procedure", "approved_intake","college_id"))
		url_list = []
		for course in child_courses:
			url_list.append(f"college/{course['college_id']}/course/{course['id']}")
		url_dict = dict(UrlAlias.objects.filter(source__in=url_list).values_list("source","alias"))
		del url_list
		response_dict["parent_name"] = parent_name.name
		response_dict['courses_data_parent'] = serializers.CollegeAndChildSerializer(courses_data_parent,many=True).data
		response_dict["super_child"] = serializers.ChildSerializer(super_child,child_courses=child_courses,url_dict=url_dict, many=True).data
		cached_college_admission_block = response_dict
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,response_dict)
		return cached_college_admission_block
	return cached_college_admission_block


def college_admission_block_helper_v1(college_id, **kwargs):
	cache_key = f"institute_{college_id}_admission_block"
	flag = kwargs.get('flag', 0)
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_college_admission_block = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	if cached_college_admission_block:
		return cached_college_admission_block
	response_dict = {}

	parent_name = College.objects.filter(id=college_id, published="published").only('id', 'name').first()
	super_child = College.objects.filter(entity_reference=college_id, published="published").only("name", "id", "short_name", "entity_reference")
	courses_data_parent = CollegeCourse.objects.filter(college=parent_name.id, published="published",credential__in=[0, 1]).values("course_name","admission_procedure","id","college_id","approved_intake","flagship_course").order_by("-flagship_course","-approved_intake")
	
	parent_url_list = [f"college/{parent_course['college_id']}/course/{parent_course['id']}" for parent_course in courses_data_parent]
	parent_url_dict = dict(UrlAlias.objects.filter(source__in=parent_url_list).values_list("source", "alias"))
	del parent_url_list
	
	child_courses = list(CollegeCourse.objects.filter(college__in=super_child, published="published", credential__in=[0, 1]).values("course_name", "id", "admission_procedure", "approved_intake","college_id"))
	child_url_list = [f"college/{course['college_id']}/course/{course['id']}" for course in child_courses]
	url_dict = dict(UrlAlias.objects.filter(source__in=child_url_list).values_list("source","alias"))
	del child_url_list
	
	response_dict["parent_name"] = parent_name.name
	response_dict['courses_data_parent'] = serializers.CollegeAndChildSerializer_v1(courses_data_parent,parent_url_dict=parent_url_dict, many=True).data
	response_dict["super_child"] = serializers.ChildSerializer(super_child,child_courses=child_courses,url_dict=url_dict, many=True).data
	
	cached_college_admission_block = response_dict
	college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,response_dict)
	return cached_college_admission_block
	

# def college_listing_header_helper(url, request_data, page_type):
#     response = list(FacetRankingContent.objects.filter(url=url).values("title", "description"))

#     alias = url.split('/colleges')[1]
#     alias = f"colleges{alias}"
#     h1Ttile = list(UrlAlias.objects.filter(alias=alias).values_list("h1_tag", flat=True))
#     h1Ttile = h1Ttile[0] if h1Ttile else []


#     if not h1Ttile:
#         commonObj = CommonHelper()
#         if page_type and page_type == "university":
#             metaDetails = commonObj.createUniversityMetaDetails(request_data)
#         elif page_type and page_type == "degree_college":
#             metaDetails = commonObj.createDegreeCollegeMetaDetails(request_data)
#         elif page_type and page_type == "facets":
#             metaDetails = commonObj.createListingMetaDetails(request_data)
#         else:
#             metaDetails = commonObj.createRootMetaDetails(request_data)

#         h1Ttile = metaDetails['h1_tag']

#     if h1Ttile:
#         meta_desc = f"{h1Ttile} Check the college admission criteria, courses, cut-off, fees, placement, ranking, reviews, articles and news"
#         domainName = request_data.get('stream')
#         domainId = Domain.objects.filter(name=request_data.get('stream')).values_list('id', flat=True)
#         context = {
#             "h1": h1Ttile,
#             "meta_tital": h1Ttile,
#             "meta_description": meta_desc,
#             "url": url,
#             "description": response[0]['description'] if response else "",
#             'domain_id': domainId[0] if domainId else None,
#             'page_type': page_type
#         }
#     return context

def college_diversity_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_diversity'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_college_diversity_block = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not cached_college_diversity_block:
		colleges = College.objects.filter(Q(entity_reference=college_id) | Q(id=college_id)).values('id')
		final_data = {}
		current_year = date.today().year
		year_in = [current_year, current_year - 1, current_year - 2]
		max_year = CollegePlacement.objects.filter(Q(college_id__in=colleges) & Q(published='published')).aggregate(Max('year'))['year__max']
		if not max_year in year_in:
			final_data['graph_data'] = []
			return final_data
		else:
			latest_year_placements_data = CollegePlacement.objects.filter(Q(college_id__in=colleges) & Q(published='published') & Q(year = max_year)) \
				.values('levels', 'programme', 'male_students', 'female_students', 'total_students', 'within_state',
						'outside_state', 'outside_country')
			button_list = []
			#  Adding extra key for overall data
			#  level = -1
			#  level_name = Overall
			if latest_year_placements_data:
				button_list.append({
					'level_name':'Overall',
					'level':-1,
					'duration':0
				})
			else:
				final_data['graph_data'] = []
				return final_data

			for pl in latest_year_placements_data:
				data_dict = {}
				if pl['levels'] == '1':
					data_dict['level_name'] = "UG"
				if pl['levels'] == '2':
					data_dict['level_name'] = "PG"
				# if pl['levels'] == '3':
				# 	data_dict['level_name'] = "Doctoral"
				# if pl['levels'] == '4':
				# 	data_dict['level_name'] = "Diploma"

				data_dict['level'] = pl['levels']
				data_dict['duration'] = pl['programme']
				button_list.append(data_dict)

			data_detail_list = []
			for data in button_list:

				data_details = {}
				total_male = total_female = total_student = total_within_state = total_outside_state = total_outside_country = 0
				ug_students = pg_students = doctoral_students = diploma_students = total_male_overall = total_female_overall = \
					total_within_state_overall = total_outside_state_overall = total_outside_country_overall = 0
				for value in latest_year_placements_data:
					if value.get('levels') == data.get('level') and value.get('programme') == data.get('duration'):
						if not value.get('total_students') in [None, 0] :
							total_male = int(value.get('male_students') or 0) + total_male
							total_female = int(value.get('female_students') or 0) + total_female
							total_student = int(value.get('total_students') or 0) + total_student

						if not None in [value.get('within_state'),value.get('outside_state'), value.get('outside_country') ]:
							total_within_state = int(value.get('within_state') or 0) + total_within_state
							total_outside_state = int(value.get('outside_state') or 0) + total_outside_state
							total_outside_country = int(value.get('outside_country') or 0) + total_outside_country

							demographic_total = total_within_state + total_outside_state + total_outside_country
						
						data_details['level'] = int(value.get('levels') or 0)
						data_details['level_name'] = data.get('level_name')
						data_details['duration'] = value.get('programme')
						data_details['total_students'] = total_student
						data_details['total_male_students'] = total_male
						data_details['total_female_students'] = total_female
						data_details['total_students_within_state'] = total_within_state
						data_details['total_students_outside_state'] = total_outside_state
						data_details['total_students_outside_country'] = total_outside_country
						data_details['male_students_precent'] = round((total_male / total_student) * 100) if total_student and total_male else 0
						data_details['female_students_precent'] = round(100 - data_details['male_students_precent'])
						data_details['within_state_precent'] = round((total_within_state / demographic_total) * 100) if demographic_total else 0
						data_details['outside_state_precent'] = round((total_outside_state / demographic_total) * 100) if demographic_total else 0
						data_details['outside_country_precent'] = round((total_outside_country / demographic_total) * 100) if demographic_total else 0

						data_detail_list.append(data_details)
					
					# count overall data
					else:
						level = int(value.get('levels'))
						if level == 1:
							ug_students = int(value.get('total_students')) + ug_students
						elif level == 2 or level == 3:
							pg_students = int(value.get('total_students')) + pg_students

						total_male_overall = int(value.get('male_students') or 0) + total_male_overall
						total_female_overall = int(value.get('female_students') or 0) + total_female_overall

						total_within_state_overall = int(value.get('within_state') or 0) + total_within_state_overall
						total_outside_state_overall = int(value.get('outside_state') or 0) + total_outside_state_overall
						total_outside_country_overall = int(value.get('outside_country') or 0) + total_outside_country_overall

						demographic_total = total_within_state_overall + total_outside_state_overall + total_outside_country_overall
				
				if int(data.get('level')) == -1:
					total_students_overall = ug_students + pg_students
					data_details['level'] = -1
					data_details['duration'] = 0
					data_details['level_name'] = 'Overall'
					data_details['total_students'] = total_students_overall
					data_details['ug_students'] = ug_students
					data_details['pg_students'] = pg_students
					data_details['total_students_within_state'] = total_within_state_overall
					data_details['total_students_outside_state'] = total_outside_state_overall
					data_details['total_students_outside_country'] = total_outside_country_overall
					data_details['ug_student_precent'] = round((ug_students / total_students_overall) * 100) if total_students_overall and ug_students else 0
					data_details['pg_student_precent'] = round((pg_students / total_students_overall) * 100) if total_students_overall and pg_students else 0
					data_details['within_state_precent'] = round((total_within_state_overall / demographic_total) * 100) if demographic_total else 0
					data_details['outside_state_precent'] = round((total_outside_state_overall / demographic_total) * 100) if demographic_total else 0
					data_details['outside_country_precent'] = round((total_outside_country_overall / demographic_total) * 100) if demographic_total else 0


					data_detail_list.append(data_details)

			data_detail_list = list({v['duration']: v for v in data_detail_list}.values())
			final_data['graph_data'] = data_detail_list
			
			nirf_source = "NIRF " + str(max_year)

			final_data['nirf_source'] = nirf_source
			final_data['data_source_year'] = max_year
			cached_college_diversity_block = final_data
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, final_data)
	return cached_college_diversity_block

def college_browse_degree_helper(college_id,**kwargs):

	cache_key = f'institute_{college_id}_browse_degree'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_college_browse_degree = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not cached_college_browse_degree:
		response_dict = {}
		study_mode_choices = {
			1: 'Part time',
			2: 'Full time',
			3: 'Distance',
			4: 'Online',
		}

		degrees_ids_temp = CollegeCourse.objects.filter(college=college_id, published="published",status=1,degree_id__isnull=False,credential__in=[0, 1]).values("degree_id").annotate(degree_count=Count('degree_id')).order_by('-degree_count')[:5]
		degree_ids = [i['degree_id'] for i in degrees_ids_temp]
		degrees = Degrees.objects.filter(id__in=degree_ids)

		browse_stream = CollegeCourse.objects.filter(college=college_id, published="published", credential__in=[0, 1]).values("degree_domain")
		streams = [row['degree_domain'] for row in browse_stream]
		domain_name = Domain.objects.filter(id__in=streams)
		context = {}
		context["college_id"] = college_id

		browse_study_mode = CollegeCourse.objects.filter(college=college_id, published="published").values_list('study_mode',flat=True).annotate(count_study_mode=Count('study_mode')).order_by('-study_mode')
		context_study_mode = []
		
		for i in browse_study_mode:
			if i:
				temp_context = {}
				source = f"college/{college_id}/courses/stream=&degree=&study_mode={i}"
				if UrlAlias.objects.filter(source=source).exists():
					link = UrlAlias.objects.get(source=source).alias
					temp_context['url']=link
					temp_context['value']=study_mode_choices[i]
					context_study_mode.append(temp_context)

		response_dict["browse_by_degree"] = serializers.DegreesSerializer(degrees, context=context, many=True).data
		response_dict["browse_by_domain"] = serializers.DomainSerializer(domain_name, context=context, many=True).data
		response_dict["browse_by_study_mode"] = context_study_mode
		cached_college_browse_degree = response_dict
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,cached_college_browse_degree)

	return cached_college_browse_degree


def college_browse_degree_helper_v2(college_id,**kwargs):

	cache_key = f'institute_{college_id}_browse_degree'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_college_browse_degree = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not cached_college_browse_degree:
		response_dict = {}
		study_mode_choices = {
			1: 'Part time',
			2: 'Full time',
			3: 'Distance',
			4: 'Online',
		}

		degrees_ids_temp = CollegeCourse.objects.filter(college=college_id, published="published",status=1,degree_id__isnull=False,credential__in=[0, 1]).values("degree_id").annotate(degree_count=Count('degree_id')).order_by('-degree_count')[:5]
		degree_ids = [i['degree_id'] for i in degrees_ids_temp]
		degrees = Degrees.objects.filter(id__in=degree_ids).values('id','name','full_name')

		browse_stream = CollegeCourse.objects.filter(college=college_id, published="published", credential__in=[0, 1]).values_list("degree_domain",flat=True)
		domain_name = Domain.objects.filter(id__in=browse_stream).values('id','name')
		context = {}
		context["college_id"] = college_id

		browse_study_mode = CollegeCourse.objects.filter(college=college_id, published="published").values_list('study_mode',flat=True).annotate(count_study_mode=Count('study_mode')).order_by('-study_mode')
		context_study_mode = []
		source_list = [ f"college/{college_id}/courses/stream=&degree=&study_mode={i}" for i in browse_study_mode if i]
		url_source_queryset = dict(UrlAlias.objects.filter(source__in=source_list).values_list('source','alias'))
		for i in browse_study_mode:
			if i:
				temp_context = {}
				source = f"college/{college_id}/courses/stream=&degree=&study_mode={i}"
				alias = url_source_queryset.get(source, None)
				if alias:
					temp_context['url'] = alias
					temp_context['value'] = study_mode_choices[i]
					context_study_mode.append(temp_context)

		degree_data_list, domain_data_list = get_degree_and_domain_serialized_data(degrees, domain_name, context)

		response_dict["browse_by_degree"] = degree_data_list
		response_dict["browse_by_domain"] = domain_data_list
		response_dict["browse_by_study_mode"] = context_study_mode
		cached_college_browse_degree = response_dict
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,cached_college_browse_degree)

	return cached_college_browse_degree


def get_degree_and_domain_serialized_data(degrees, domains, context):
	degree_data_list = []
	domain_data_list = []
	temp_domain_id = ''
	temp_degree_id = ''
	college_id = context.get("college_id")
	degree_url_sources = [ f"college/{college_id}/courses/stream={temp_domain_id}&degree={degree['id']}&study_mode=" for degree in degrees]
	domain_url_source = [f"college/{college_id}/courses/stream={domain['id']}&degree={temp_degree_id}&study_mode=" for domain in domains]
	combine_sources = degree_url_sources + domain_url_source + [f'college/{college_id}']
	url_source_queryset = dict(UrlAlias.objects.filter(source__in=combine_sources).values_list('source','alias'))
	fallback_url_alias = url_source_queryset.get(f'college/{college_id}')
 
	for degree in degrees:
		degree_data = {}
		degree_id = degree['id']
		source_string = f"college/{college_id}/courses/stream={temp_domain_id}&degree={degree_id}&study_mode=" 
		url_source = url_source_queryset.get(source_string)
		degree_data['id'] = degree_id
		degree_data['value'] = degree['name']
		degree_data['full_name'] = degree['full_name']
		degree_data['url'] = url_source if url_source else f"{fallback_url_alias}/courses?degree={degree_id}"
		degree_data_list.append(degree_data)
  
	for domain in domains:
		domain_data = {}
		domain_id = domain['id']
		source_string = f"college/{college_id}/courses/stream={domain_id}&degree={temp_degree_id}&study_mode="
		url_source = url_source_queryset.get(source_string)
		domain_data['id'] = domain_id
		domain_data['value'] = domain['name']
		domain_data['url'] = url_source if url_source else f"{fallback_url_alias}/courses?stream={domain_id}"
		domain_data_list.append(domain_data)
	return degree_data_list, domain_data_list

	

def get_dates( exam_obj):
	exam = Exam.objects.filter(super_parent_id=exam_obj.id,closing_status=0).exclude(instance_id=0).order_by('-instance_id').values_list('id',flat=True)
	exam_date = ExamDates.objects.filter(exam_id__in=Subquery(exam),start_date__isnull=False).values("date_type",'date_name',"start_date","end_date","mode")
	dates = []
	for i in exam_date:
		temp = {}
		if i['end_date']:
			diff = (i['end_date'] - datetime.now(timezone.utc)).days
			diff_1 = (i['start_date'] - datetime.now(timezone.utc)).days
			if diff_1 >= 0:
				diff = min(diff,diff_1)
		elif i['start_date']:
			diff = (i['start_date'] - datetime.now(timezone.utc)).days
		
		if diff >= 0:
			temp['end_date'] = i['end_date']
			temp['start_date'] = i['start_date']
			temp['date_type'] = i['date_type']
			temp['date_name'] = i['date_name']
			temp['mode'] = i['mode']
			temp['latest_stamp'] = diff
			dates.append(temp)
	context = {}
	if dates:
		context['exam_name']=exam_obj.exam_name
		context['exam_short_name']=exam_obj.exam_short_name
		context['dates'] = sorted(dates, key=lambda k: k['latest_stamp'])
	else:
		context = None
	return context


def get_dates_v2(exam_obj, exam_date_mapping):
	exam_id = exam_obj['id']
	exam_dates = exam_date_mapping.get(exam_id, [])
	dates = []
	for i in exam_dates:
		temp = {}		
		if i['end_date']:
			diff = (i['end_date'] - datetime.now(timezone.utc)).days
			diff_1 = (i['start_date'] - datetime.now(timezone.utc)).days
			if diff_1 >= 0:
				diff = min(diff, diff_1)
		elif i['start_date']:
			diff = (i['start_date'] - datetime.now(timezone.utc)).days

		if diff >= 0:
			temp['end_date'] = i['end_date']
			temp['start_date'] = i['start_date']
			temp['date_type'] = i['date_type']
			temp['date_name'] = i['date_name']
			temp['mode'] = i['mode']
			temp['latest_stamp'] = diff
			dates.append(temp)

	context = None
	if dates:
		context = {
			'exam_name': exam_obj['exam_name'],
			'exam_short_name': exam_obj['exam_short_name'],
			'dates': sorted(dates, key=lambda k: k['latest_stamp'])
		}

	return context


def offline_college_course_important_dates(course):

	exam_data = CollegeCourseExam.objects.filter(collegecourse_id=course.id).values_list('exam_id').distinct()
	exam_data = Exam.objects.filter(id__in=exam_data)
	exams_to_be_shown = []
	for i in exam_data:
		if i.type_of_exam == 'Exam' and i.status == 'published':
			exams_to_be_shown.append(i)
		else:
			parent_exam = Exam.objects.filter(id=i.parent_exam_id,status='published').first()
			if parent_exam not in exams_to_be_shown:
				exams_to_be_shown.append(parent_exam)
	important_dates = []
	for i in exams_to_be_shown:
		if i:
			dates = get_dates(i)
			important_dates.append(dates)

	return important_dates


def offline_college_course_important_dates_v2(course):

	exam_data = CollegeCourseExam.objects.filter(collegecourse_id=course.id).values_list('exam_id',flat=True)
	exam_data = Exam.objects.filter(id__in=exam_data).values('id','type_of_exam','status','parent_exam_id','exam_name','exam_short_name')
	parent_exam_ids = (exam['parent_exam_id'] for exam in exam_data if exam['parent_exam_id'])
	if parent_exam_ids:
		parent_exams = Exam.objects.filter(id__in=parent_exam_ids, status='published').values('id','parent_exam_id', 'exam_name','exam_short_name')
		parent_exam_mapping = {exam['id']:exam for exam in parent_exams}
	exams_to_be_shown = []
	for i in exam_data:
		if i['type_of_exam'] == 'Exam' and i['status'] == 'published':
			exams_to_be_shown.append(i)
		else:
			parent_exam = parent_exam_mapping.get(i['parent_exam_id'])
			if parent_exam and parent_exam not in exams_to_be_shown:
				exams_to_be_shown.append(parent_exam)
	important_dates = []

	super_exam_queryset_ids = set()
	for m in exams_to_be_shown:
		super_exam_queryset_ids.add(m['id'])
	
	super_exam_queryset = Exam.objects.filter(super_parent_id__in=super_exam_queryset_ids,closing_status=0).exclude(instance_id=0).order_by('-instance_id').values('id','super_parent_id')
	exam_and_super_parent_exam_mapping = defaultdict(list)
	all_exam_ids = set()
	for super_exam in super_exam_queryset:
		all_exam_ids.add(super_exam['id'])
		exam_and_super_parent_exam_mapping[super_exam['super_parent_id']].append(super_exam['id'])


	exam_dates_data = ExamDates.objects.filter(exam_id__in=all_exam_ids).values("exam_id","date_type","start_date","end_date","mode","date_name")
	temp_latest_exam_and_dates_data_mapping = {}
	for exam in exam_dates_data:
		exam_id = exam['exam_id']
		temp_latest_exam_and_dates_data_mapping.setdefault(exam_id, []).append(exam)
	
	latest_exam_and_dates_data_mapping = {}
	for parent_exam_id, latest_exam_ids in exam_and_super_parent_exam_mapping.items():
		for exam_id in latest_exam_ids:
			exam_dates_data = temp_latest_exam_and_dates_data_mapping.get(exam_id)
			if exam_dates_data:
				latest_exam_and_dates_data_mapping.setdefault(parent_exam_id, []).extend(exam_dates_data)

	for i in exams_to_be_shown:
		if i:
			dates = get_dates_v2(i, latest_exam_and_dates_data_mapping)
			
			important_dates.append(dates)

	return important_dates


def offline_college_course_detail(course):
	context = {}
	page_description = ProgrammeCertificate.objects.filter(course_id=course.id).values('page_description').first()
	course = course
	context['id']=course.id
	context['course_name']=course.course_name
	context['course_credential'] = course.credential
	context['admission_procedure']=course.admission_procedure
	context['eligibility_criteria']=course.eligibility_criteria
	context['header']=online_offline_college_course_header(course)
	context['header']['main_provider']={
		'college_id' : course.college_id,
		'college__name': course.college.name,
		'college_short_name':course.college.short_name,
		'url': url_helper.college_url(course.college_id) if course.college.country_id == 1 else None
	}
	context['header']['page_description']=page_description.get('page_description') if page_description else None
	context['course_overview'] = course.course_details
	context['quick_facts'] = offline_college_course_quick_facts(course) 
	context['fees_details'] = online_offline_college_course_fees_details(course)
	context['exam_acceped'] = offline_college_course_exam_acceped(course)
	context['course_details'] = online_offline_college_course_details(course)
	context['important_dates'] = offline_college_course_important_dates(course)
	return context



def offline_college_course_detail_v2(course):
	context = {}
	page_description = ProgrammeCertificate.objects.filter(course_id=course.id).values('page_description').first()
	course = course
	context['id']=course.id
	context['course_name']=course.course_name
	context['course_credential'] = course.credential
	context['admission_procedure']=course.admission_procedure
	context['eligibility_criteria']=course.eligibility_criteria
	context['header']=online_offline_college_course_header(course)
	context['header']['main_provider']={
		'college_id' : course.college_id,
		'college__name': course.college.name,
		'college_short_name':course.college.short_name,
		'url': url_helper.college_url(course.college_id) if course.college.country_id == 1 else None
	}
	context['header']['page_description']=page_description.get('page_description') if page_description else None
	context['course_overview'] = course.course_details
	context['quick_facts'] = offline_college_course_quick_facts_v2(course) 
	context['fees_details'] = online_offline_college_course_fees_details(course)
	context['exam_acceped'] = offline_college_course_exam_acceped_v2(course)
	context['course_details'] = online_offline_college_course_details(course)
	context['important_dates'] = offline_college_course_important_dates_v2(course)
	return context


def online_college_course_syllabus_and_evaluation(course):
	details = ProgrammeCertificate.objects.get(course_id=course.id)
	general_sylabus_detail = details.syllabus_gn_details
	evaluation = None
	if general_sylabus_detail== "":
		general_sylabus_detail = None

	syllabus_details = get_title_wise_program_curriculum(course.id)
	if details.exam_details:
		evaluation = details.exam_details
	context = {
		'gen_details' : general_sylabus_detail,
		'syllabus_details' : list(syllabus_details),
		'evaluation':evaluation
	}
	return context

def get_title_wise_program_curriculum(course_id):
	"""This method retrieves the curriculum data for a specified course ID and organizes it by title,
	returning the syllabus details in a structured format.

	Args:
		course_id (int): The unique identifier for the course for which the curriculum data is requested.

	Returns:	
	syllabus_details (list of dictionaries): A list containing dictionaries, each representing a title
		and its associated curriculum details.
		'title' (str): The title of the curriculum section.
		'values' (list of dictionaries): A list containing dictionaries representing the curriculum topics
			and details for the corresponding title. Each dictionary in this list has two keys:
			'topic' (str): The topic of the curriculum.
			'details' (str): The details or description of the curriculum topic.
	"""
	curriculum_data = ProgrammeCurriculum.objects.filter(course_id=course_id).values('title', 'topic', 'details')

	# Organize the data by title
	data_by_title = defaultdict(list)
	for item in curriculum_data:
		data_by_title[item['title']].append({'topic': item['topic'], 'details': item['details']})

	# Create syllabus details structure
	syllabus_details = [{'title': title, 'values': data_by_title[title]} for title in data_by_title]
	return syllabus_details


def online_college_course_admission(course):
	form = CourseApplication.objects.filter(course_id=course.id).values('application_detail').first()
	details = course.admission_procedure
	if details == "":
		details = None
	if form:
		form = form.get('application_detail',None)
	context = {
		'procedure' : details,
		'application_form' : form
	}
	return context

def online_college_course_expert_review(course):
	article = ArticleEntities.objects.filter(entity_id=course.id,relate_to='institute',sub_entity_type='course').first()
	if article:
		details = Article.objects.filter(id=article.id,alias_type='courses-certifications',status='published').first()
		if details:
			context= {
				'details' : details.get('story'),
				'url' : url_helper.article_url(article.get('article_id'))
			}
		else:
			return None
	else:
		return None
	return context

def online_college_course_quick_facts(course):
	
	language = ProgrammeInstructionMedium.objects.filter(course_id=course.id,status=1).values('language_id','language__name')
	mode_learn = []
	mode_delivery = []
	learning_mode_wiki = {
		1 : "Self Study",
		2 : "Virtual Classroom",
		3 : "Campus Based/Physical Classroom"
	}
	delivery_mode_wiki = {
		1 : 'Video Based',
		2 : 'Text Based',
		3 : 'Video and Text Based'
	}
	frequency_wiki = {
		'1' : "Weekdays",
		'2' : "Weekends",
		'3' : "Weekdays, Weekends"
	}
	learning_mode = CourseLearningMode.objects.values_list('mode',flat=True).filter(course_id=course.id,status=1)
	delivery_mode = ProgrammeModeOfDelivery.objects.values_list('mode',flat=True).filter(course_id=course.id,status=1)
	for i in learning_mode:
		temp = {}
		temp['learning_mode_id'] = i
		temp['learning_mode_value'] = learning_mode_wiki[i]
		mode_learn.append(temp)
	for i in delivery_mode:
		temp = {}
		temp['delivery_mode_id'] = i
		temp['delivery_mode_value'] = delivery_mode_wiki[i]
		mode_delivery.append(temp) 
	
	certificate_programme = ProgrammeCertificate.objects.filter(course=course.id).first()
	if certificate_programme:
		if certificate_programme.class_frequency:
			frequency = frequency_wiki[certificate_programme.class_frequency]
		else:
			frequency = None
	if course.learning_efforts_type:
		l = 'Hours per week'
	else:
		l = None
	
	context = {
		'medium_of_instruction' : list(language),
		'learning_mode' : mode_learn,
		'delivery_mode' : mode_delivery,
		'course_credits' : certificate_programme.course.course_credits if certificate_programme else None,
		'class_frequency' : certificate_programme.class_frequency if certificate_programme else None,
		'frequency_value' : frequency if certificate_programme else None,
		'learning_efforts_type': l,
		'learning_efforts_start':certificate_programme.course.efforts_start if certificate_programme else None,
		'learning_efforts_end':certificate_programme.course.efforts_end if certificate_programme else None,
	}
	return context



def online_college_course_detail(course):
	context = {}
	page_description = ProgrammeCertificate.objects.filter(course_id=course.id).values('page_description').first()
	context['header']=online_offline_college_course_header(course)
	context['header']['main_provider']={
		'college_id' : course.college_id,
		'college__name': course.college.name,
		'college_short_name':course.college.short_name,
		'url': url_helper.college_url(course.college_id) if course.college.country_id == 1 else None
	}
	provider = get_providers(course.id,course.college_id)
	context['header']['content_providers'] = provider["content_providers"]
	context['header']['service_providers'] = provider["service_providers"]
	context['header']['page_description'] = "" if page_description['page_description'] == None  else page_description.get('page_description')
	context['course_overview'] = course.course_details
	context['course_details']=online_offline_college_course_details(course)
	context['fees_details'] = online_offline_college_course_fees_details(course)
	context['syllabus_evaluation'] = online_college_course_syllabus_and_evaluation(course)
	context['admission'] = online_college_course_admission(course)
	context['expert_review'] = online_college_course_expert_review(course)
	context['quick_facts'] = online_college_course_quick_facts(course)
	context['id']=course.id
	context['course_name']=course.course_name
	context['course_credential'] = course.credential
	context['admission_procedure']=course.admission_procedure
	context['eligibility_criteria']=course.eligibility_criteria
	return context




def online_college_course_detail_v2(course):
	context = {}
	page_description = ProgrammeCertificate.objects.filter(course_id=course.id).values('page_description').first()
	context['header']=online_offline_college_course_header(course)
	context['header']['main_provider']={
		'college_id' : course.college_id,
		'college__name': course.college.name,
		'college_short_name':course.college.short_name,
		'url': url_helper.college_url(course.college_id) if course.college.country_id == 1 else None
	}

	course_ids = [course.id]
	college_ids = [course.college_id]  
	content_providers_dict, service_providers_dict = get_providers_v2(course_ids, college_ids)
	# provider = get_providers(course.id,course.college_id)
	context['header']['content_providers'] = content_providers_dict.get(course.id, None)
	context['header']['service_providers'] = service_providers_dict.get(course.id, None)
	context['header']['page_description'] = "" if page_description['page_description'] == None  else page_description.get('page_description')
	context['course_overview'] = course.course_details
	context['course_details']=online_offline_college_course_details(course)
	context['fees_details'] = online_offline_college_course_fees_details(course)
	context['syllabus_evaluation'] = online_college_course_syllabus_and_evaluation(course)
	context['admission'] = online_college_course_admission(course)
	context['expert_review'] = online_college_course_expert_review(course)
	context['quick_facts'] = online_college_course_quick_facts(course)
	context['id']=course.id
	context['course_name']=course.course_name
	context['course_credential'] = course.credential
	context['admission_procedure']=course.admission_procedure
	context['eligibility_criteria']=course.eligibility_criteria
	return context


def certificate_college_course_header(course,certificate_programme):
	context = {}
	content_providers = ProgrammeContentProvider.objects.filter(course_id=course.id,status=1).values('college_id','college__name').exclude(college_id=course.college_id)
	provider_service = ProgrammeServiceProvider.objects.filter(course_id=course.id,status=1).values('college_id','college__name').exclude(college_id=course.college_id)
	
	main_provider = {
		'college_id' : course.college_id,
		'college__name': course.college.name,
		'college_short_name':course.college.short_name,
		'url': url_helper.college_url(course.college_id) if course.college.country_id == 1 else None
	}
	for i in content_providers:
		i['url'] = url_helper.college_url(i['college_id'])
	for i in provider_service:
		source_78 = f"provider/provider={i['college_id']}&branch=&course_type=&study_mode=&credential=&category=&duration=&level_id="
		source_66 = f"courses-certifications/study_mode=&credential=&branch=&category=&provider={i['college_id']}&duration=&course_type=&level_id="
		i['url'] = None
		if UrlAlias.objects.filter(source=source_78).first():
			url = UrlAlias.objects.filter(source=source_78).first().alias
			if url:
				i['url'] = 'https://www.careers360.com/'+url
		else :
			if UrlAlias.objects.filter(source=source_66).first():
				url = UrlAlias.objects.filter(source=source_66).first().alias
				if url:
					i['url'] = 'https://www.careers360.com/'+url

	level_wiki = {
		1 : "Beginner",
		2 : "Intermediate",
		3 : "Expert"
	}
	if not certificate_programme.programme_level:
		level = None
	else:
		level = level_wiki[certificate_programme.programme_level]
	
	mode = []
	study_mode_wiki = {
		1 : "Part time",
		2 : "Full time",
		3 : "Distance",
		4 : "Online",
	}
	study_mode = CourseStudyMode.objects.values_list('mode',flat=True).filter(course_id=course.id,status=1,mode__isnull=False)
	for i in study_mode:
		temp = {}
		temp['study_mode_id'] = i
		temp['study_mode_value'] = study_mode_wiki[i]
		mode.append(temp) 
	
	type_wiki = {
		0 : "Hours",
		1 : "Days",
		2 : "Weeks",
		3 : "Months"
	}
	if not course.course_duration:
		duration = None
	else:
		duration = {
			'duration':course.course_duration,
			'duration_type':type_wiki[certificate_programme.program_duration_type]
		}
	context = {
		'course_name': certificate_programme.page_title,
		'main_provider': main_provider,
		'content_providers' : list(content_providers) if content_providers else None,
		'service_providers' : list(provider_service) if provider_service else None,
		'page_description' : certificate_programme.page_description if certificate_programme.page_description else None,
		'level' : level,
		'study_mode' : mode,
		'duration' : duration,
		'course_type': certificate_programme.course_type,
		'course_price': certificate_programme.course_price,
		'course_currency': certificate_programme.course_currency,
		'excluding_gst':True if certificate_programme.including_gst == 2 else False
	}
	return context

def certificate_college_course_who_details(course,certificate_programme):

	career_tags = ProgrammeCareers.objects.filter(status=1,course_id=course.id).values('career_id','career__name')
	if career_tags:
		for i in career_tags:
			i['career_url'] = url_helper.career_url(i['career_id']) if career_tags else None
	details = certificate_programme.job_details if certificate_programme.job_details else None
	context = {
		'career_tags':career_tags,
		'job_details': details
	}
	return context

def certificate_college_course_learning_details(course,certificate_programme):
	skill_tags = ProgrammeSkills.objects.filter(status=1,course_id=course.id).values('skill_id','skill__name')
	details = certificate_programme.learning_term_details if certificate_programme.learning_term_details else None

	context = {
		'skill_tags':list(skill_tags),
		'learning_term_details': details
	}
	return context

def certificate_college_course_programme_offering(course):
	offering = ProgrammeOffering.objects.filter(course_id=course.id,status=1).values("offerings_id","offerings__name").distinct() if ProgrammeOffering.objects.filter(course_id=course.id,status=1) else None
	return list(offering) if offering else None

def certificate_college_course_certificate_details(course,certificate_programme):
	
	authority = CertificateProvidingAuthority.objects.filter(course_id=course.id,status=1).values('college_id','college__name','college__short_name')
	for i in authority:
		i['url'] = url_helper.college_url(i['college_id'])
	course_credits = course.course_credits
	context = {
		'certificate_fee_details' : certificate_programme.fee_detail,
		'availability' : certificate_programme.availability,
		'certificate_providing_authority' : list(authority),
		'certificate_fee' : certificate_programme.fee,
		'certificate_currency': certificate_programme.currency,
		'certificate_availability_detail': certificate_programme.availability_detail if certificate_programme.availability_detail else None,
		'course_credits':course_credits
	}
	return context

def certificate_college_course_quick_facts(course,certificate_programme):
	
	language = ProgrammeInstructionMedium.objects.filter(course_id=course.id,status=1).values('language_id','language__name')
	mode_learn = []
	mode_delivery = []
	learning_mode_wiki = {
		1 : "Self Study",
		2 : "Virtual Classroom",
		3 : "Campus Based/Physical Classroom"
	}
	delivery_mode_wiki = {
		1 : 'Video Based',
		2 : 'Text Based',
		3 : 'Video and Text Based'
	}
	frequency_wiki = {
		'1' : "Weekdays",
		'2' : "Weekends",
		'3' : "Weekdays, Weekends"
	}
	learning_mode = CourseLearningMode.objects.values_list('mode',flat=True).filter(course_id=course.id,status=1)
	delivery_mode = ProgrammeModeOfDelivery.objects.values_list('mode',flat=True).filter(course_id=course.id,status=1)
	for i in learning_mode:
		temp = {}
		temp['learning_mode_id'] = i
		temp['learning_mode_value'] = learning_mode_wiki[i]
		mode_learn.append(temp)
	for i in delivery_mode:
		temp = {}
		temp['delivery_mode_id'] = i
		temp['delivery_mode_value'] = delivery_mode_wiki[i]
		mode_delivery.append(temp) 
	
	if certificate_programme.class_frequency:
		frequency = frequency_wiki[certificate_programme.class_frequency]
	else:
		frequency = None
	if course.learning_efforts_type:
		l = 'Hours per week'
	else:
		l = None
	
	context = {
		'medium_of_instruction' : list(language),
		'learning_mode' : mode_learn,
		'delivery_mode' : mode_delivery,
		'course_credits' : certificate_programme.course.course_credits,
		'class_frequency' : certificate_programme.class_frequency,
		'frequency_value' : frequency,
		'learning_efforts_type': l,
		'learning_efforts_start':certificate_programme.course.efforts_start,
		'learning_efforts_end':certificate_programme.course.efforts_end,
	}
	return context

def certificate_college_course_syllabus(certificate_programme):
	gen_details = certificate_programme.syllabus_gn_details if certificate_programme.syllabus_gn_details else None
	syllabus_details = get_title_wise_program_curriculum(certificate_programme.course_id)
	context = {
		'gen_details' : gen_details,
		'syllabus_details' : list(syllabus_details)
	}
	return context

def certificate_college_course_instructors(course,certificate_programme):
	context = []
	instructors = CourseJob.objects.filter(course_id=certificate_programme.course_id).values("college_id","college__name")
	ids = instructors.values('college_id')
	occupation = Instructor.objects.filter(college_id__in=Subquery(ids)).values('title','organization_id','organization_type','occupation')
	degrees = JobQualification.objects.filter(college_id__in=Subquery(ids)).values("degree_id","degree__name")
	images = SocialMediaGallary.objects.filter(college_id__in=Subquery(ids))
	for i in instructors:
		temp = {}
		temp['id'] = i['college_id']
		temp['name'] = i['college__name']
		details = occupation.filter(college_id=i['college_id']).first()
		temp['title'] = details['title']
		temp['occupation'] = details['occupation']
		if details['organization_type'] == 3:
			temp['organization'] = "Freelancer"
		elif details['organization_type'] == 1:
			temp['organization'] = College.objects.filter(id=details['organization_id']).first().short_name
			if not temp['organization']:
				temp['organization'] = College.objects.filter(id=details['organization_id']).first().name
		elif details['organization_type'] == 2:
			temp['organization'] = Company.objects.filter(id=details['organization_id']).first().name
		degree = degrees.filter(college_id=i['college_id'])
		if degree:
			temp['degree'] = []
			for j in degree:
				temp['degree'].append(j['degree__name'])
		else:
			temp['degree'] = None
		img = images.filter(college_id=i['college_id'])
		if img:
			temp['image'] = f'{settings.CDN_MEDIA_DIR}{img.first().logo}'
		else:
			temp['image'] = None
		context.append(temp)
	return context


def certificate_college_course_detail(course):
	context = {}
	certificate_programme = ProgrammeCertificate.objects.filter(course=course.id).first()
	context['id']=certificate_programme.course_id
	context['course_credential'] = course.credential
	context['course_name']=certificate_programme.course.course_name
	context['admission_procedure']=certificate_programme.course.admission_procedure
	context['eligibility_criteria']=certificate_programme.course.eligibility_criteria
	context['header']=certificate_college_course_header(course,certificate_programme)
	context['scholarship_details'] = certificate_programme.scholarship_details
	context['exam_details'] = certificate_programme.exam_details
	context['course_highlight'] = certificate_programme.course_highlight
	context['benefits'] = certificate_programme.benefits
	context['course_overview'] = course.course_details
	context['admission'] = online_college_course_admission(course)
	context['for_who_details'] = certificate_college_course_who_details(course,certificate_programme)
	context['learning_details'] = certificate_college_course_learning_details(course,certificate_programme)
	context['programme_offering'] = certificate_college_course_programme_offering(course)
	context['certificate_details'] = certificate_college_course_certificate_details(course,certificate_programme)
	context['quick_facts'] = certificate_college_course_quick_facts(course,certificate_programme)
	context['syllabus'] = certificate_college_course_syllabus(certificate_programme)
	context['instructors'] = certificate_college_course_instructors(course,certificate_programme)
	context['expert_review'] = online_college_course_expert_review(course)
	return context

def get_similar_courses_view_all_url(course):
	category_ids = list(ProgrammeCourseCategory.objects.filter(course_id=course.id).values_list('category_id', flat=True))
	base_url =f'https://www{settings.SESSION_DOMAIN_NAME}/courses-certifications/all-courses'

	def count_courses(**filters):
		return CollegeCourse.objects.filter(**filters).count()

	if course.credential == 2:
		if count_courses(branch=course.branch) >= 2:
			return f"{base_url}?branch={course.branch_id}"

		if count_courses(programmecoursecategory__category_id__in=category_ids, programmecoursecategory__status=1) >= 2:
			category_query = '&'.join(f'category={id}' for id in category_ids)
			return f"{base_url}?{category_query}"

	else:
		if count_courses(degree=course.degree, branch=course.branch) >= 2:
			return f"{base_url}?degree={course.degree_id}&branch={course.branch_id}"

		if count_courses(degree=course.degree, programmecoursecategory__category_id__in=category_ids, programmecoursecategory__status=1) >= 2:
			category_query = '&'.join(f'category={id}' for id in category_ids)
			return f"{base_url}?degree={course.degree_id}&{category_query}"

		if count_courses(degree=course.degree) >= 2:
			return f"{base_url}?degree={course.degree_id}"

	return None

def college_course_detail_helper(course_id,**kwargs):
	cache_key = f"course_{course_id}_detail_page"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_course_detail_page = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	course = CollegeCourse.objects.filter(id=course_id, published='published',status=1).first()
	if not cached_course_detail_page:
		faqs = ProgrammeFAQs.objects.filter(course_id=course_id).exclude(question = None).values('question','answer')
		if course.study_mode:
			if (course.credential != 2) and (course.study_mode in [1,2,3]):
				serializer = offline_college_course_detail(course)
				faqs = None
				flag = 1
				similar_courses = None
				same_provider_courses = None
			elif (course.credential != 2) and (course.study_mode == 4):
				serializer = online_college_course_detail(course)
				similar_courses = similar_courses_helper(course)
				same_provider_courses = same_provider_courses_helper(course)
				flag = 2
		elif (course.credential == 2):
			similar_courses = similar_courses_helper(course)
			same_provider_courses = same_provider_courses_helper(course)
			serializer = certificate_college_course_detail(course)
			flag = 3
		else:
			context={'message':"No change"}
			return context

		similar_courses_view_all_url = get_similar_courses_view_all_url(course)
		course_reviews = course_detail_review(course_id=course_id)
		context = {
			'flag' : flag,
			'course_data' : serializer,
			'similar_courses': similar_courses if similar_courses else None,
			'similar_courses_view_all_url': similar_courses_view_all_url,
			'same_provider_courses' : same_provider_courses if same_provider_courses else None,
			'faqs' : list(faqs) if faqs else [],
			"course_reviews" :course_reviews
		}
		cached_course_detail_page = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,cached_course_detail_page)
		return cached_course_detail_page
	return cached_course_detail_page




def college_course_detail_helper_v2(course_id,**kwargs):
	cache_key = f"course_{course_id}_detail_page"
	flag = kwargs.get('flag',0)
	course = kwargs.get('course')
	
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_course_detail_page = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if cached_course_detail_page:
		return cached_course_detail_page
	faqs = ProgrammeFAQs.objects.filter(course_id=course_id).exclude(question = None).values('question','answer')
	if course.study_mode:
		if (course.credential != 2) and (course.study_mode in [1,2,3]):
			serializer = offline_college_course_detail_v2(course)
			faqs = None
			flag = 1
			similar_courses = None
			same_provider_courses = None
		elif (course.credential != 2) and (course.study_mode == 4):
			serializer = online_college_course_detail_v2(course)
			similar_courses = similar_courses_helper_v2(course)
			same_provider_courses = same_provider_courses_helper_v2(course)
			flag = 2
	elif (course.credential == 2):
		similar_courses = similar_courses_helper_v2(course)
		same_provider_courses = same_provider_courses_helper_v2(course)
		serializer = certificate_college_course_detail(course)
		flag = 3
	else:
		context={'message':"No change"}
		return context

	similar_courses_view_all_url = get_similar_courses_view_all_url(course)
	course_reviews = course_detail_review(course_id=course_id)
	context = {
		'flag' : flag,
		'course_data' : serializer,
		'similar_courses': similar_courses if similar_courses else None,
		'similar_courses_view_all_url': similar_courses_view_all_url,
		'same_provider_courses' : same_provider_courses if same_provider_courses else None,
		'faqs' : list(faqs) if faqs else [],
		"course_reviews" :course_reviews
	}
	cached_course_detail_page = context
	college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,cached_course_detail_page)
	return cached_course_detail_page


def get_providers(course_id,college_id):
	content_providers = list(ProgrammeContentProvider.objects.filter(course_id=course_id,status=1).values('college_id','college__name').exclude(college_id=college_id))
	provider_service = list(ProgrammeServiceProvider.objects.filter(course_id=course_id,status=1).values('college_id','college__name').exclude(college_id=college_id))
	context = {
		'content_providers' : content_providers if content_providers else None,
		'service_providers' : provider_service if provider_service else None,
	}
	return context        

# def get_providers_v2(course_ids, college_ids):
# 	# Fetch content providers for all course_ids in one query
# 	content_providers = ProgrammeContentProvider.objects.filter(course_id__in=course_ids, status=1).exclude(college_id__in=college_ids).values('course_id', 'college_id', "college__name")
# 	content_providers_dict = {}
# 	for provider in content_providers:
# 		if provider.course_id not in content_providers_dict:
# 			content_providers_dict[provider.course_id] = []
# 		content_providers_dict[provider.course_id].append({
# 			'college_id': provider.college_id,
# 			'college__name': provider.college.name,
# 		})

# 	# Fetch service providers for all course_ids in one query
# 	service_providers = ProgrammeServiceProvider.objects.filter(course_id__in=course_ids, status=1).exclude(college_id__in=college_ids).values('course_id', 'college_id', "college__name")
# 	service_providers_dict = {}
# 	for provider in service_providers:
# 		if provider['course_id'] not in service_providers_dict:
# 			service_providers_dict[provider['course_id']] = []
# 		service_providers_dict[provider['course_id']].append({
# 			'college_id': provider['college_id'],
# 			'college__name': provider['college__name'],
# 		})

# 	return content_providers_dict, service_providers_dict

def get_providers_v2(course_ids, college_ids):
    # Fetch content providers for all course_ids in one query
    content_providers = ProgrammeContentProvider.objects.filter(
        course_id__in=course_ids, 
        status=1
    ).exclude(
        college_id__in=college_ids
    ).values('course_id', 'college_id', "college__name")
    
    
    
    content_providers_dict = {}
    for provider in content_providers:
      
        # FIX: Use dictionary access with brackets instead of dot notation
        if provider['course_id'] not in content_providers_dict:
            content_providers_dict[provider['course_id']] = []
            
        content_providers_dict[provider['course_id']].append({
            'college_id': provider['college_id'],
            'college__name': provider['college__name'],  # FIX: Use dictionary access here too
        })
    
   
    
    # Fetch service providers for all course_ids in one query
    service_providers = ProgrammeServiceProvider.objects.filter(
        course_id__in=course_ids, 
        status=1
    ).exclude(
        college_id__in=college_ids
    ).values('course_id', 'college_id', "college__name")
 
    
    service_providers_dict = {}
    for provider in service_providers:
        if provider['course_id'] not in service_providers_dict:
            service_providers_dict[provider['course_id']] = []
            
        service_providers_dict[provider['course_id']].append({
            'college_id': provider['college_id'],
            'college__name': provider['college__name'],
        })
    
    return content_providers_dict, service_providers_dict

def colleges_you_may_be_interested_in_helper(college_id,child_page,**kwargs):
	cache_key = f"institute_{college_id}_you_may_be_interested_{child_page}"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_colleges_you_may_be_interested = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if cached_colleges_you_may_be_interested:
		cached_colleges_you_may_be_interested = cached_colleges_you_may_be_interested.get('data')

	if not cached_colleges_you_may_be_interested:
		position =-1
		try:
			college = College.objects.get(id=college_id,published='published')
		except:
			context = {'message':f'college not present with the id {college_id}'}
			return context
		if college.popular_stream:
			stream = college.popular_stream
		else:
			course = CollegeCourse.objects.filter(college_id=college_id,published='published',status=1).values("degree_domain").annotate(count=Count(id))
			course = course.order_by('count').first()
			if course:
				stream = course['degree_domain']
			else:
				stream = None
		if stream:
			rank_id = Ranking.objects.filter(ranking_authority='NIRF',ranking_entity='Stream Wise Colleges',ranking_stream=stream)\
				.values_list('id',flat=True)
			ranks = RankingUploadList.objects.filter( ranking_id__in = Subquery(rank_id),overall_rank__isnull=False,college_id__isnull=False ).order_by('-ranking__year')
			college_rank = ranks.filter(college_id=college_id)
			if not college_rank:
				rank = []
				colleges = College.objects.filter(popular_stream = stream,published='published').exclude(id=college_id)
				courses = CollegeCourse.objects.filter(college_id__in=colleges.values_list('id',flat=True),degree_domain=stream,published='published',status=1).values_list('id',flat=True)
				ctas = CollegeExamCtaSlice.objects.filter(action='download-brochure',college_course_id__in=courses).values_list('id',flat=True)
				counts = CollegeExamCtaEntitiesSlice.objects.only('entity_type','entity_id').filter(entity_type = 'College',college_exam_cta_id__in=ctas).values('entity_id').exclude(entity_id=college_id).annotate(count = Count('entity_id')).order_by('-count')[:5]
				for i in counts:
					temp = {}
					college = colleges.filter(id=i['entity_id'])[0]
					temp['overall_rank'] = None
					temp['college__name'] = college.name
					temp['college_id'] = college.id
					rank.append(temp)
			else:
				rank = ranks.filter(ranking__year=college_rank[0].ranking.year).values('overall_rank','college__name','college_id')
				position = [i for i,_ in enumerate(rank) if _['college_id']==int(college_id)][0]
				if position-4 < 0:
					start = 0
					end = position+(9-position)
				else :
					end = position + 5
					start =  position-4
			if college_rank:
				rank = rank[start:position] + rank[position+1:end]
			rank =rank[:5]
			child_page = child_page
			if child_page == 1:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					menu_urls = CollegeData.objects.filter(college_id=i['college_id'],courses__isnull=False)
					if CollegeCourse.objects.filter(college=i['college_id']).exists() and menu_urls.exists():
						i['college_url'] =  menu_urls.first().courses
					else:
						i['college_url'] = None
			
			if child_page == 2:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					menu_urls = CollegeData.objects.filter(college_id=i['college_id'],cut_off=1)
					if CPCutoffFinal.objects.filter(college_id=i['college_id']).exists() and menu_urls.exists():
						i['college_url'] =  UrlAlias.objects.filter(source='college/'+ str(i['college_id']) +'/cutoff', alias__isnull=False).first().alias
					else:
						i['college_url'] = None
			if child_page==3:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					# menu_urls = CollegeData.objects.filter(college_id=i['college_id'],adm_process__isnull=False)
					if CollegeAdmissionDetails.objects.filter(college_id=i['college_id']).exists():
						if UrlAlias.objects.filter(source = f"college/{i['college_id']}/admission").exists():
							i['college_url'] =  UrlAlias.objects.filter(source = f"college/{i['college_id']}/admission").first().alias
						else:
							i['college_url'] = None
					else:
						i['college_url'] = None
			# if child_page==4:
			# 	for i in rank:
			# 		logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
			# 		i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo.url}' if logo else None
			# 		menu_urls = CollegeData.objects.filter(college_id=i['college_id'],placements__isnull=False)
			# 		if CollegePlacement.objects.filter(college_id=i['college_id']).exists() and menu_urls.exists():
			# 			i['college_url'] =  menu_urls.first().placements
			# 		else:
			# 			i['college_url'] = None
			if child_page==4:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					urls = UrlAlias.objects.filter(source = f"college/{i['college_id']}/placement")
					if CollegeAdmissionDetails.objects.exclude(placements__exact='').filter(college_id=i['college_id'],placements__isnull=False).exists():
					# if CollegeAdmissionDetails.objects.filter(college_id=i['college_id'],placements__isnull=False).exists():
						if urls.exists():
							i['college_url'] =  urls.first().alias
						else:
							i['college_url'] = None
					else:
						i['college_url'] = None
			if child_page==5:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					menu_urls = CollegeData.objects.filter(college_id=i['college_id'],total_review__isnull=False)
					if CollegeReview.objects.filter(college_id=i['college_id']).exists() and menu_urls.exists():
						i['college_url'] =  menu_urls.first().review
					else:
						i['college_url'] = None
			if child_page==6:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					menu_urls = UrlAlias.objects.filter(source='college/'+ str(i['college_id']) +'/facilities', alias__isnull=False)
					if CollegeFacility.objects.filter(college_id=i['college_id']).exists() and menu_urls.exists():
						i['college_url'] =  menu_urls.first().alias
					else:
						i['college_url'] = None
			if child_page==7:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					menu_urls = UrlAlias.objects.filter(source='college/'+ str(i['college_id']) +'/affiliated-colleges', alias__isnull=False)
					if menu_urls.exists(): #College.objects.filter(entity_reference=i['college_id']).exists() and
						i['college_url'] =  menu_urls.first().alias
					else:
						i['college_url'] = None
			if child_page==8:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					menu_urls = CollegeData.objects.filter(college_id=i['college_id']).exclude(qna_answered='0')
					if Question.objects.filter(entity_type='college', entity_id=i['college_id']).exists() and menu_urls.exists():
						i['college_url'] =  UrlAlias.objects.filter(source='college/'+ str(i['college_id']) +'/all-questions', alias__isnull=False).first().alias
					else:
						i['college_url'] = None
			if child_page==9:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					menu_urls = UrlAlias.objects.filter(source='college/'+ str(i['college_id']) +'/alumni', alias__isnull=False)
					if NotableAlumniLevelMapping.objects.filter(college_id=i['college_id']).exists() and menu_urls.exists():
						i['college_url'] =  menu_urls.first().alias
					else:
						i['college_url'] = None
			if child_page==10:
				for i in rank:
					logo = SocialMediaGallary.objects.filter(college_id=i['college_id'])
					i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo[0].logo}' if logo else None
					i['college_url'] =  url_helper.college_url(i['college_id'])
			you_may_be_interested_colleges = [i for i in rank if i['college_url']]
		else:
			you_may_be_interested_colleges = None

		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,you_may_be_interested_colleges)
		cached_colleges_you_may_be_interested = you_may_be_interested_colleges
	#We return the data key value when we have a list of objects
	return cached_colleges_you_may_be_interested

def get_college_recommendations(college_id, child_page, **kwargs):
	cache_key = f"institute_{college_id}_you_may_be_interested_{child_page}"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_colleges_you_may_be_interested = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if cached_colleges_you_may_be_interested:
		cached_colleges_you_may_be_interested = cached_colleges_you_may_be_interested.get('data')

	if not cached_colleges_you_may_be_interested:
		position = -1
		try:
			college = College.objects.filter(id=college_id, published='published').values('id','popular_stream').first()
			college_id = college.get('id')
		except:
			return {'message':f'college not present with the id {college_id}'}

		stream = None
		if college.get('popular_stream'):
			stream = college.get('popular_stream')
		else:
			course = CollegeCourse.objects.filter(college_id=college_id,published='published',status=1).values("degree_domain").annotate(count=Count(id)).order_by('count').first()
			if course:
				stream = course['degree_domain']

		if not stream:
			return None
   
		rank_id = Ranking.objects.filter(ranking_authority='NIRF',ranking_entity='Stream Wise Colleges',ranking_stream=stream).values_list('id',flat=True)
		ranks = RankingUploadList.objects.filter(ranking_id__in = Subquery(rank_id), overall_rank__isnull=False,college_id__isnull=False).order_by('-ranking__year')
		college_rank = ranks.filter(college_id=college_id)
		if not college_rank:
			rank = []
			colleges_queryset = College.objects.filter(popular_stream = stream,published='published').exclude(id=college_id).values_list('id','name')
			college_ids = colleges_queryset.values_list('id',flat=True)
			courses = CollegeCourse.objects.filter(college_id__in=college_ids,degree_domain=stream,published='published',status=1).values_list('id',flat=True)
			ctas = CollegeExamCtaSlice.objects.filter(action='download-brochure',college_course_id__in=courses).values_list('id',flat=True)
			counts = CollegeExamCtaEntitiesSlice.objects.only('entity_type','entity_id').filter(entity_type = 'College',college_exam_cta_id__in=ctas).values('entity_id').exclude(entity_id=college_id).annotate(count = Count('entity_id')).order_by('-count')[:5]
			college_ids = [i['entity_id'] for i in counts]
			colleges_queryset_mapping = dict(colleges_queryset.filter(id__in=college_ids))
			for i in counts:
				temp = {}
				temp['overall_rank'] = None
				temp['college__name'] = colleges_queryset_mapping.get(i['entity_id'])
				temp['college_id'] = i['entity_id']
				rank.append(temp)
		else:
			rank = ranks.filter(ranking__year=college_rank[0].ranking.year).values('overall_rank','college__name','college_id')
			position = next((i for i, r in enumerate(rank) if r['college_id'] == int(college_id)), None)
			if position-4 < 0:
				start = 0
				end = position+(9-position)
			else :
				end = position + 5
				start =  position-4
    
		if college_rank:
			rank = rank[start:position] + rank[position+1:end]
		rank = rank[:5]
		child_page = child_page
		ranked_college_ids = [i['college_id'] for i in rank]
		college_logo_mapping = dict(SocialMediaGallary.objects.filter(college_id__in=ranked_college_ids).values_list('college_id', 'logo'))
		
		if child_page == 1:
			course_exists_set = set(CollegeCourse.objects.filter(college_id__in=ranked_college_ids).values_list('college_id',flat=True))
			menu_urls = dict(CollegeData.objects.filter(college_id__in=course_exists_set, courses__isnull=False).values_list('college_id', 'courses'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] =  menu_urls.get(i['college_id'], None)

		if child_page == 2:
			menu_urls_exists_set = set(CollegeData.objects.filter(college_id__in=ranked_college_ids, cut_off=1).values_list('college_id', flat=True))
			cutoff_exists_set = set(CPCutoffFinal.objects.filter(college_id__in=menu_urls_exists_set).values_list('college_id', flat=True))
			cutoff_url_aliases = ['college/'+ str(college_id) +'/cutoff' for college_id in cutoff_exists_set]
			url_mapping = dict(UrlAlias.objects.filter(source__in=cutoff_url_aliases).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] =  url_mapping.get('college/'+ str(i['college_id']) +'/cutoff', None)

		if child_page==3:
			admission_detail_exists_set = set(CollegeAdmissionDetails.objects.filter(college_id__in=ranked_college_ids).values_list('college_id', flat=True))
			admission_detail_url_sources = [f"college/{college_id}/admission" for college_id in admission_detail_exists_set]
			url_mapping = dict(UrlAlias.objects.filter(source__in = admission_detail_url_sources).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] = url_mapping.get(f"college/{i['college_id']}/admission", None)
         
		if child_page==4:
			placement_detail_exists_set = set(CollegeAdmissionDetails.objects.filter(college_id__in=ranked_college_ids, placements__isnull=False).exclude(placements__exact='').values_list('college_id', flat=True))
			placement_detail_url_sources = [f"college/{college_id}/placement" for college_id in placement_detail_exists_set]
			url_mapping = dict(UrlAlias.objects.filter(source__in = placement_detail_url_sources).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] =  url_mapping.get(f"college/{i['college_id']}/placement", None)

		if child_page==5:
			college_review_exists_set = set(CollegeReview.objects.filter(college_id__in=ranked_college_ids).values_list('college_id', flat=True))
			menu_urls = dict(CollegeData.objects.filter(college_id__in=college_review_exists_set, total_review__isnull=False).values_list('college_id', 'review'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] =  menu_urls.get(i['college_id']) if menu_urls.get(i['college_id']) else None

		if child_page==6:
			college_facility_exists_set = set(CollegeFacility.objects.filter(college_id__in=ranked_college_ids).values_list('college_id', flat=True))
			facility_url_source = [ f'college/{college_id}/facilities' for college_id in college_facility_exists_set ]
			url_mapping = dict(UrlAlias.objects.filter(source__in = facility_url_source).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] = url_mapping.get('college/'+ str(i['college_id']) +'/facilities', None)

		if child_page==7:
			affiliated_college_url_source = [ f'college/{college_id}/affiliated-colleges' for college_id in ranked_college_ids ]
			url_mapping = dict(UrlAlias.objects.filter(source__in = affiliated_college_url_source).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] = url_mapping.get('college/'+ str(i['college_id']) +'/affiliated-colleges')
     
		if child_page==8:
			menu_url_exists_set = set(CollegeData.objects.filter(college_id__in=ranked_college_ids).exclude(qna_answered='0').values_list('college_id', flat=True))
			questions_exists_set = set(Question.objects.filter(entity_type='college', entity_id__in=menu_url_exists_set).values_list('entity_id',flat=True))
			question_url_source = [f'college/{college_id}/all-questions' for college_id in questions_exists_set]
			url_mapping = dict(UrlAlias.objects.filter(source__in = question_url_source).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] = url_mapping.get('college/'+ str(i['college_id']) +'/all-questions')

		if child_page==9:
			notable_alumini_exists_set = set(NotableAlumniLevelMapping.objects.filter(college_id__in=ranked_college_ids).values_list('college_id', flat=True))
			alumini_url_source = [f'college/{college_id}/alumni' for college_id in notable_alumini_exists_set]
			url_mapping = dict(UrlAlias.objects.filter(source__in = alumini_url_source).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] = url_mapping.get(f'college/{i["college_id"]}/alumni', None)
     
		if child_page==10:
			college_url_source = [f'college/{college_id}' for college_id in ranked_college_ids]
			url_mapping = dict(UrlAlias.objects.filter(source__in = college_url_source).values_list('source', 'alias'))
			for i in rank:
				logo = college_logo_mapping.get(i['college_id'])
				i['logo'] = f'{settings.CDN_MEDIA_DIR}{logo}' if logo else None
				i['college_url'] = url_mapping.get(f'college/{i["college_id"]}')
    
		you_may_be_interested_colleges = [i for i in rank if i['college_url']]
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,you_may_be_interested_colleges)
		cached_colleges_you_may_be_interested = you_may_be_interested_colleges

	return cached_colleges_you_may_be_interested


def college_exam_articles_submenu_helper(page_type, entity_id, slug, **kwargs):
	cache_burst = kwargs.get('flag')
	submenu = []
	
	if page_type == 'college':
		slug = slug
		
		
	if page_type == 'article':
		slug = slug
		article_source = UrlAlias.objects.filter(alias='articles/'+slug, source__isnull=False).first().source
		article_id = article_source.replace('article/','')
		article = Article.objects.get(id=article_id)
		if article and article.relate_to == 'exam':
			page_type = 'exam'
			entity_id = ArticleEntities.objects.filter(article_id=article_id, relate_to='exam').first().entity_id
		if article and article.relate_to == 'college':
			page_type = 'college'
			entity_id = ArticleEntities.objects.filter(article_id=article_id, relate_to='college').first().entity_id
		return submenu
	
	if page_type == 'college':
		college = College.objects.filter(id=entity_id, published='published').only('id', 'country_id','is_top','push_to_google','adm_client').first()

		possible_aliases = {
			'college': f'college/{entity_id}',
			'courses': f'college/{entity_id}/courses',
			'cutoff': f'college/{entity_id}/cutoff',
			'admission': f'college/{entity_id}/admission',
			'placement':f'college/{entity_id}/placement',
			'reviews':f'college/{entity_id}/review-listing',
			'facilities':f'college/{entity_id}/facilities',
			'qna':f'college/{entity_id}/all-questions',
			'alumni':f'college/{entity_id}/alumni',
			'affiliated':f'college/{entity_id}/affiliated-colleges',
			'compare': f'college/{entity_id}/compare',
		}

		possible_aliases_map = {}

		url_aliases = UrlAlias.objects.filter(source__in=possible_aliases.values(), alias__isnull=False, status=1).only('source','alias').exclude(status=0)

		def get_key_by_value(possible_aliases, input_value):
			for k, v in possible_aliases.items():
				if v == input_value:
					return k

		for url_alias in url_aliases:
			url_key = get_key_by_value(possible_aliases, url_alias.source)
			possible_aliases_map[url_key] = url_alias.alias

		college_url = possible_aliases_map.get('college')
		certification_listing_url = ''
		if college.country_id != 1:
			course_provider_url = f'provider/provider={entity_id}&branch=&course_type=&study_mode=&credential=&category=&duration=&level_id='
			if UrlAlias.objects.filter(source=course_provider_url).exists():
				alias = UrlAlias.objects.filter(source=course_provider_url).last().alias
				certification_listing_url = alias

		menu_urls = CollegeAdmissionDetails.objects.filter(college_id=entity_id).only('cutoffs','ctf_status','admission_process','placements','adm_status','plc_status', 'cutoff_data_status', 'cutoffs')

		show_author = False
		if college.push_to_google or college.adm_client:
			show_author = True
		submenu_updated_data = {}
		submenu_updated_data = get_college_submenu_updates(college_id=entity_id,cache_burst=cache_burst, show_author=show_author)

		submenu_dict = {
			'name':'Overview', 
			'url':college_url if college.country_id == 1 else certification_listing_url,
			}
		if submenu_updated_data:
			submenu_dict.update(submenu_updated_data.get('overview'))
		submenu.append(submenu_dict)

		child_college_list = [child_college.id for child_college in get_child_colleges(entity_id)]
		child_college_list.remove(int(entity_id))		
		if possible_aliases_map.get('courses'):

			if CollegeCourse.objects.filter(college_id=entity_id, published='published', status=1).exists() or len(child_college_list) != 0:
				url = possible_aliases_map.get('courses')

				submenu_dict = {
					'name':'Courses & Fees', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('courses'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('cutoff'):
			# if menu_urls.filter(Q(cutoff_data_status=1)|~Q(cutoffs__in=[None, ''])).exists() and UrlAlias.objects.filter(alias=possible_aliases_map.get('cutoff'), status=1).exists():
			if menu_urls.filter((Q(cutoffs__isnull=False) & ~Q(cutoffs='')) & Q(ctf_status=1)) or CPCutoffFinal.objects.filter(college_id=entity_id).exists():
				url = possible_aliases_map.get('cutoff')

				submenu_dict = {
					'name':'Cut-offs', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('cutoff'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('admission'):
			if menu_urls.filter((Q(admission_process__isnull=False) & ~Q(admission_process='')) & Q(adm_status=1)).exists() :
				url = possible_aliases_map.get('admission')

				submenu_dict = {
					'name':'Admissions', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('admission'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('placement'):
			if menu_urls.filter((Q(placements__isnull=False) & ~Q(placements='')) & Q(plc_status=1)).exists():
				url = possible_aliases_map.get('placement')

				submenu_dict = {
					'name':'Placements', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('placement'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('reviews'):
			if CollegeReview.objects.filter(college_id=entity_id, status=1).exists():
				url = possible_aliases_map.get('reviews')

				submenu_dict = {
					'name':'Reviews', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('review'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('facilities'):
			if CollegeFacility.objects.filter(college_id=entity_id).exists():
				url = possible_aliases_map.get('facilities')

				submenu_dict = {
					'name':'Facilities', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('facility'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('qna'):
			if Question.objects.filter(question_keyword__keyword__entity_type='college', question_keyword__keyword__entity_id=entity_id, question_keyword__tagged=1,  status='published', answer_count__gt=0).exclude(is_faq=1).exists():
				url = possible_aliases_map.get('qna')

				submenu_dict = {
					'name':'Ques. & Ans', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('qna'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('alumni'):
			if NotableAlumniLevelMapping.objects.filter(college=entity_id).exists():
				url = possible_aliases_map.get('alumni')

				submenu_dict = {
					'name':'Notable Alumni', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('alumni'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('affiliated'):
			if College.objects.filter(entity_reference=entity_id).exists():
				url = possible_aliases_map.get('affiliated')

				submenu_dict = {
					'name':'Colleges and Departments', 
					'url':url,
					}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('affiliated'))
				submenu.append(submenu_dict)
				# submenu.append({'name': 'Colleges and Departments', 'url': url})

		if possible_aliases_map.get('compare'):
			# Define the API URL
			
			api_url = f"{settings.BASE_URL}api/1/institution/institution-college-compare?slug={slug}&flag=1"
			

			# Define the headers with the API key
			headers = {
				'x-api-key': os.getenv('WEB_API_KEY')
			}

			try:
				# Make the API call with the headers
				response = requests.get(api_url, headers=headers)
				response.raise_for_status()  # Raise an error for HTTP errors
				api_response = response.json()  # Parse the JSON response
				

				# Ensure the API response structure is valid
				if api_response.get("result") and api_response.get("data"):
					colleges = api_response["data"].get("colleges", [])
					

					# Check if there are at least 5 colleges
					if len(colleges) >= 5:
						url = possible_aliases_map.get('compare')
						submenu_dict = {
							'name':'Compare', 
							'url':url,
							}
						if submenu_updated_data:
							submenu_dict.update(submenu_updated_data.get('compare'))
						submenu.append(submenu_dict)
						# submenu.append({'name': 'Compare', 'url': url})
					else:
						print("Not enough colleges to show the 'Compare' option.")
				else:
					print("Invalid or empty API response structure.")
			except requests.RequestException as e:
				print(f"Failed to fetch data from API: {e}")



		return submenu
	

	if page_type == 'exam' and entity_id:
		exam = Exam.objects.filter(super_parent_id=entity_id,type_of_exam='exam',closing_status=0).exclude(instance_id=0).order_by('-instance_id').values_list('id',flat=True)
		article_mapped = ExamArticleMapping.objects.filter(exam_id=exam[0]).exclude(article_mapped=None).order_by('attop').values('details_about__name','article_mapped')
		for article in article_mapped:
			d = dict()
			d['name'] = article['details_about__name']
			d['url'] = article['article_mapped']
			submenu.append(d)
			return submenu
		
  
def college_exam_articles_submenu_helper_v2(page_type, entity_id, slug, **kwargs):
	cache_burst = kwargs.get('flag', None)
	submenu = []
			
	if page_type == 'article':
		return submenu
	
	if page_type == 'college':
		slug = slug
		flag = kwargs.get('flag', 0)
		college = College.objects.filter(id=entity_id, published='published').values('id', 'country_id', 'is_top','push_to_google','adm_client').first()

		if not college:
			return submenu
		
		possible_aliases = {
			'college': f'college/{entity_id}',
			'courses': f'college/{entity_id}/courses',
			'cutoff': f'college/{entity_id}/cutoff',
			'admission': f'college/{entity_id}/admission',
			'placement':f'college/{entity_id}/placement',
			'reviews':f'college/{entity_id}/review-listing',
			'facilities':f'college/{entity_id}/facilities',
			'qna':f'college/{entity_id}/all-questions',
			'alumni':f'college/{entity_id}/alumni',
			'affiliated':f'college/{entity_id}/affiliated-colleges',
			'compare': f'college/{entity_id}/compare',
		}

		possible_aliases_map = {}

		url_aliases = dict(UrlAlias.objects.filter(source__in=possible_aliases.values(), alias__isnull=False, status=1).values_list('source','alias').exclude(status=0))
		for url_key, possible_aliase in possible_aliases.items():
			url_alias = url_aliases.get(possible_aliase)
			if url_alias:
				possible_aliases_map[url_key] = url_alias

		college_url = possible_aliases_map.get('college')
		certification_listing_url = ''
		if college['country_id'] != 1:
			course_provider_url = f'provider/provider={entity_id}&branch=&course_type=&study_mode=&credential=&category=&duration=&level_id='
			course_provider_url_alias  = UrlAlias.objects.filter(source=course_provider_url).values('alias').last()
			if course_provider_url_alias:
				certification_listing_url = course_provider_url_alias['alias']

		menu_url = CollegeAdmissionDetails.objects.filter(college_id=entity_id).values('cutoffs','ctf_status','admission_process','placements','adm_status','plc_status', 'cutoff_data_status', 'cutoffs')[0]
		
		show_author = False
		if college['push_to_google'] or college['adm_client']:
			show_author = True
		submenu_updated_data = get_college_submenu_author_data(college_id=entity_id, cache_burst=cache_burst, show_author=show_author)

		submenu_dict = {
			'name':'Overview', 
			'url': college_url if college['country_id'] == 1 else certification_listing_url,
		}
		
		if submenu_updated_data:
			submenu_dict.update(submenu_updated_data.get('overview'))

		submenu.append(submenu_dict)

		child_college_ids = get_child_colleges_v2(entity_id)
		child_college_ids.remove(int(entity_id))

		if possible_aliases_map.get('courses'):
			if CollegeCourse.objects.filter(college_id=entity_id, published='published', status=1).exists() or child_college_ids:
				url = possible_aliases_map.get('courses')
				submenu_dict = {'name':'Courses & Fees', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('courses'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('cutoff'):
			if (menu_url and menu_url['cutoffs'] and menu_url['ctf_status'] == 1) or CPCutoffFinal.objects.filter(college_id=entity_id).exists():
				url = possible_aliases_map.get('cutoff')
				submenu_dict = {'name':'Cut-offs', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('cutoff'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('admission') and menu_url:
			if menu_url['admission_process'] and menu_url['adm_status'] == 1:
				url = possible_aliases_map.get('admission')
				submenu_dict = {'name':'Admissions', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('admission'))
				submenu.append(submenu_dict)
		
		if possible_aliases_map.get('placement') and menu_url:
			if menu_url['placements'] and menu_url['plc_status'] == 1:
				url = possible_aliases_map.get('placement')
				submenu_dict = {'name':'Placements', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('placement'))
				submenu.append(submenu_dict)
		
		if possible_aliases_map.get('reviews'):
			if CollegeReview.objects.filter(college_id=entity_id, status=1).exists():
				url = possible_aliases_map.get('reviews')
				submenu_dict = {'name':'Reviews', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('review'))
				submenu.append(submenu_dict)
		
		if possible_aliases_map.get('facilities'):
			if CollegeFacility.objects.filter(college_id=entity_id).exists():
				url = possible_aliases_map.get('facilities')
				submenu_dict = {'name':'Facilities', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('facility'))
				submenu.append(submenu_dict)
		

		if possible_aliases_map.get('qna'):
			if Question.objects.filter(question_keyword__keyword__entity_type='college', question_keyword__keyword__entity_id=entity_id, question_keyword__tagged=1,  status='published', answer_count__gt=0).exclude(is_faq=1).exists():
				url = possible_aliases_map.get('qna')
				submenu_dict = {'name':'Ques. & Ans', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('qna'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('alumni'):
			if NotableAlumniLevelMapping.objects.filter(college=entity_id).exists():
				url = possible_aliases_map.get('alumni')
				submenu_dict = {'name':'Notable Alumni', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('alumni'))
				submenu.append(submenu_dict)
		
		if possible_aliases_map.get('affiliated'):
			if College.objects.filter(entity_reference=entity_id,published='published').exists():
				url = possible_aliases_map.get('affiliated')
				submenu_dict = {'name':'Colleges and Departments', 'url':url}
				if submenu_updated_data:
					submenu_dict.update(submenu_updated_data.get('affiliated'))
				submenu.append(submenu_dict)

		if possible_aliases_map.get('compare'):
			try:
				data = college_compare_helper_v2(college['id'],flag=flag)
				if len(data.get('colleges', [])) >= 5:
					url = possible_aliases_map.get('compare')
					submenu_dict = {'name': 'Compare', 'url': url}
					if submenu_updated_data:
						submenu_dict.update(submenu_updated_data.get('compare'))
					submenu.append(submenu_dict)			
			except Exception as e:
				print(f"Failed to fetch data from API: {e}")

		return submenu
	

	if page_type == 'exam' and entity_id:
		exam = Exam.objects.filter(super_parent_id=entity_id,type_of_exam='exam',closing_status=0).exclude(instance_id=0).order_by('-instance_id').values_list('id',flat=True)
		article_mapped = ExamArticleMapping.objects.filter(exam_id=exam[0]).exclude(article_mapped=None).order_by('attop').values('details_about__name','article_mapped')
		for article in article_mapped:
			d = dict()
			d['name'] = article['details_about__name']
			d['url'] = article['article_mapped']
			submenu.append(d)
			return 
		

	return submenu


def college_breadcrumb_helper(college_id, page_domain, course_id):
	
	try:
		colleges_in_india = []
		colleges_in_location = []
		root_domain = 18
		college_data = College.objects.filter(id=college_id).values("type_of_entity", "name", "country_id").first()
		host_domain = f'https://www{settings.SESSION_DOMAIN_NAME}/'
		if page_domain:
			host_domain = f'https://{page_domain}/'
		breadcrumb_list = {}
		college_dic=[]
		home_context = {
				"label": "Home",
				"url": host_domain
				}
		if int(college_id) in [587,1195,1545,1196,25468,54775]:
			college_url = url_helper.college_url(college_id=college_id)
			college_dic.append(home_context)
			temp = {
				"label":f"{College.objects.filter(id=college_id).first().name}",
				"url":college_url
			}
			college_dic.append(temp)
			breadcrumb_list['college']=college_dic
		else:
			if college_id:
				college_location = College.objects.filter(id=college_id).values('location__city', 'location__city__name',
																				'location__state__name',
																				'location__state').first()
				root_domain_link = f'colleges/stream={root_domain}&state=&city=&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type='
				
				
				if college_data.get('type_of_entity') == 2:
					college_in_city_link = f'colleges/stream={root_domain}&state=&city={college_location.get("location__city")}&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type='
					url =  UrlAlias.objects.filter(source=college_in_city_link).values(
							'alias').first()
					if url:
						colleges_in_location = {
							"label": f"Colleges in {college_location.get('location__city__name')}",
							"url": host_domain + url.get('alias')
						} 
					else:
						colleges_in_location = {
							"label": f"Colleges in {college_location.get('location__city__name')}",
							"url": ''
						} 
					colleges_in_india = {
						"label": "Colleges in India",
						"url": host_domain + UrlAlias.objects.filter(source=root_domain_link).values(
							'alias').first().get('alias'),
					}
				if college_data.get('type_of_entity') == 1:
					pass
					# college_in_city_link = f'colleges/stream=&state={college_location.get("location__state")}&city=&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type=1'
					# college_city_listing_url_alias = UrlAlias.objects.filter(source=college_in_city_link)
					# if college_city_listing_url_alias.exists():
					# 	college_city_listing_url_alias = f'https://university{settings.SESSION_DOMAIN_NAME}/' + college_city_listing_url_alias.first().alias
					# else:
					# 	college_city_listing_url_alias = ''
					# colleges_in_location = {
					# 	"label": f"Universities in {college_location.get('location__state__name')}",
					# 	"url": college_city_listing_url_alias
					# }
					# colleges_in_india = {
					# 	"label": "Universities in India",
					# 	"url": f'https://university{settings.SESSION_DOMAIN_NAME}/colleges/list-of-universities-in-india'
					# }
				try:
					college_url =  url_helper.college_url(college_id=college_id)
					if college_url:
						college_url = host_domain + college_url
					else:
						college_url = ''
				except Exception as e:
					print('in here exception')
					college_url = ''
				
				college_attributes = {
					"label": college_data.get("name"),
					"url": college_url
				}
				
				college_dic.append(home_context)
				if colleges_in_india and colleges_in_location:
					college_dic.append(colleges_in_india)
					college_dic.append(colleges_in_location)
				college_dic.append(college_attributes)
				
				breadcrumb_list.update({"college":college_dic})
		courses_dic = []
		
		if course_id:
			courses_dic.append(home_context)
			course_data = CollegeCourse.objects.filter(id=course_id).annotate(college_name=F('college__name'),college_short_name=F('college__short_name'), country=F('college__country_id')).values('course_name', 'college_name', 'college_id', 'country', 'study_mode', 'credential','college_short_name').first()
			if course_data :
				college_id = course_data['college_id']
				college_link = url_helper.college_url(college_id)
				course_source = f'college/{college_id}/courses'
				course_provider_link = f'provider/provider={college_id}&branch=&course_type=&study_mode=&credential=&category=&duration=&level_id='
				course_url = UrlAlias.objects.filter(source=course_source).values('alias').first()
				#Handle Case when there is a foreign university and college has no url
				if college_link:
					college_data = {
						"label": course_data['college_short_name'] if course_data['college_short_name'] else course_data['college_name'],
						"url": f'{host_domain}{college_link}' if course_data.get('country') == 1 else None
					}
				else:
					college_data = {
						"label": course_data['college_short_name'] if course_data['college_short_name'] else course_data['college_name'],
						"url": ''
					}
				courses_dic.append(college_data)
				
				if UrlAlias.objects.filter(source=course_provider_link, alias__isnull=False).exists():
					url = UrlAlias.objects.filter(source=course_provider_link).values('alias').first().get('alias')
					college_course_url = {
						"label": "Courses",
						"url": f'{host_domain}{url}'
					}
				elif course_url and course_url.get('alias'):
					college_course_url = {
						"label": "Courses",
						"url": f'{host_domain}{course_url.get("alias")}'
					}
				else:
					college_course_url = {
						"label": "Courses",
						"url": ''
					}
				college_course_name = {
						"label": course_data['course_name'],
						"url": ''
				}
				courses_dic.append(college_course_url)
				courses_dic.append(college_course_name) 
					
				breadcrumb_list.update({"courses":courses_dic})

		return breadcrumb_list
	except Exception as e:
		print(e)
		message = {'error':'check the college_id or course_id passed for forming a breadcrumb'}
		return message

	
def college_course_list_pdf_helper(college_id,list_pdf, **kwargs):
	cache_key = f"institute_{college_id}_college_course_list"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_college_course_list_pdf = college_detail_es_helper._get_college_from_redis_by_key(cache_key)
	if not cached_college_course_list_pdf:
		if list_pdf:
			child_colleges = get_child_colleges(college_id).values_list('id',flat=True)
			college_course = CollegeCourse.objects.filter(college_id__in=child_colleges).filter(published='published',status=1)
			college_course = college_course.order_by('-approved_intake')
			serializer = serializers.CollegeCourseListingSerializer(college_course,many=True)
			serializer_data = serializer.data
			context = {
						"count_course":college_course.count(),
						"courses":serializer_data
					}
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
			cached_college_course_list_pdf = context
	return cached_college_course_list_pdf

def college_affiliate_helper(college_id, page_domain, host_domain, **kwargs):
	cache_key = f"institute_{college_id}_affiliated_college"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_affiliated_colleges = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_affiliated_colleges:
		
		all_colleges = get_child_colleges(college_id).exclude(id=college_id).order_by('sub_entity')
		filtered_colleges_dept_campus = []
		affiliated_colleges_block = []
		response_dict = {}

		department_colleges = all_colleges.filter(sub_entity__in=[1,2,3,4,5,7]).values_list('id',flat=True)
		
		campus_college = all_colleges.filter(sub_entity=6).values_list('id',flat=True)

		accreditation_colleges = CollegeAccrediationApproval.objects.filter(college__in=all_colleges,value__in=[3,4,5],status='published')
		
		affiliated_college = accreditation_colleges.filter(value=3).values_list('college_id',flat=True)

		constituent_colleges = accreditation_colleges.filter(value = 5).values_list('college_id',flat=True)

		filtered_colleges_dept_campus = list(department_colleges) + list(campus_college) + list(constituent_colleges)

		autonomous_college = accreditation_colleges.filter(value=4).values_list('college_id',flat=True)

		affiliated_colleges_block = list(autonomous_college) + list(affiliated_college)

		departments_and_constituent_block = affiliated_detail_serializer_helper(filtered_colleges_dept_campus[:4],college_status=None)
		affiliated_colleges_block = affiliated_detail_serializer_helper(affiliated_colleges_block[:4],college_status=None)

		response_dict['departments_and_constituent_block'] = departments_and_constituent_block[:4]
		response_dict["affiliated_colleges_block"] = affiliated_colleges_block[:4]
		cached_affiliated_colleges = response_dict
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,response_dict)
		return cached_affiliated_colleges
	return cached_affiliated_colleges


def college_affiliate_helper_v2(college_id, page_domain, host_domain, **kwargs):
	cache_key = f"institute_{college_id}_affiliated_college"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_affiliated_colleges = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_affiliated_colleges:
		def get_child_colleges_v2(college_id) -> set:
			"""Fetch all child colleges, including nested children, in an optimized way using set."""
			college_id = int(college_id)
			# Fetch direct child college IDs (Uses entity_reference_published index)
			child_ids = set(College.objects.filter(
				entity_reference=college_id, published='published'
			).values_list('id', flat=True))  # Convert to set early

			# Fetch nested child college IDs (Uses entity_reference_published index)
			nested_child_ids = set(College.objects.filter(
				entity_reference__in=child_ids, published='published'
			).values_list('id', flat=True))

			# Combine all IDs using set union (fastest way)
			all_child = child_ids | nested_child_ids | {college_id}

			return all_child

		all_colleges = get_child_colleges(college_id).exclude(id=college_id).order_by('sub_entity')
		filtered_colleges_dept_campus = []
		affiliated_colleges_block = []
		response_dict = {}

		accreditation_colleges = CollegeAccrediationApproval.objects.filter(college__in=all_colleges,value__in=[3,4,5],status='published')
  
		department_colleges = list(all_colleges.filter(sub_entity__in=[1,2,3,4,5,7]).values_list('id',flat=True))
		filtered_colleges_dept_campus.extend(department_colleges)
		if len(filtered_colleges_dept_campus) < 4:
			campus_college = list(all_colleges.filter(sub_entity=6).values_list('id',flat=True))
			filtered_colleges_dept_campus.extend(campus_college)
			if len(filtered_colleges_dept_campus) < 4:
				constituent_colleges = list(accreditation_colleges.filter(value = 5).values_list('college_id',flat=True))
				filtered_colleges_dept_campus.extend(constituent_colleges)
    
		autonomous_college = list(accreditation_colleges.filter(value=4).values_list('college_id',flat=True))
		affiliated_colleges_block.extend(autonomous_college)
		if len(affiliated_colleges_block) < 4:
			affiliated_college = list(accreditation_colleges.filter(value=3).values_list('college_id',flat=True))
			affiliated_colleges_block.extend(affiliated_college)
		
		departments_and_constituent_block = affiliated_detail_serializer_helper_v2(filtered_colleges_dept_campus[:4],college_status=None)
		affiliated_colleges_block = affiliated_detail_serializer_helper_v2(affiliated_colleges_block[:4],college_status=None)

		response_dict['departments_and_constituent_block'] = departments_and_constituent_block[:4]
		response_dict["affiliated_colleges_block"] = affiliated_colleges_block[:4]
		cached_affiliated_colleges = response_dict
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,response_dict)
		return cached_affiliated_colleges
	return cached_affiliated_colleges


def college_affiliated_detail_helper(college_id, college_status=0, ownership=0, stream=0, list_pdf=0,**kwargs ):
	
	cache_key_list = f'institute_{college_id}_affiliated_colleges_list_pdf'
	cache_key_affiliated = f'institute_{college_id}_affiliated_colleges_{stream}_{ownership}_{college_status}'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_affiliated_colleges = college_detail_es_helper._get_college_from_redis_by_key(cache_key_affiliated,flag=flag)
	list_pdf = college_detail_es_helper._get_college_from_redis_by_key(cache_key_list,flag=flag)
	if list_pdf:
		affiliated_colleges = college_detail_es_helper._get_college_from_redis_by_key(cache_key_list,flag=flag)
		if not affiliated_colleges:
			child_colleges = get_child_colleges(college_id).exclude(id=college_id).order_by('sub_entity')
			serializer = serializers.AffiliatedCollegeDetailSerializer(child_colleges, many=True)
			serializer_data = serializer.data
			
			context = {
				'count_college': child_colleges.count(),
				'college': serializer_data
				}
			affiliated_colleges = context
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key_list,context)
			return affiliated_colleges
	else:
		if not cached_affiliated_colleges:
			all_colleges = get_child_colleges(college_id).exclude(id=college_id).order_by('sub_entity')
			college_course = CollegeCourse.objects.filter(college_id__in=all_colleges.values_list('id', flat=True)).filter(published='published', status=1)
			filtered_colleges_dept_campus = []
			stream_filtered_colleges = []
			total_colleges = []
			if ownership or college_status or stream:
				if ownership:
					all_colleges = all_colleges.filter(ownership__in=ownership).values_list('id',flat=True)
					# ownership_colleges = all_colleges.filter(ownership__in=ownership).values_list('id',flat=True)
					# filtered_colleges_dept_campus += ownership_colleges
				if college_status:
					if college_status:
						if 2 in college_status:
							department_colleges = all_colleges.filter(sub_entity__in=[1,2,3,4,5,7]).values_list('id',flat=True)
							total_colleges += department_colleges
							

						if 6 in college_status:
							campus_college = all_colleges.filter(sub_entity=6).values_list('id',flat=True)
							total_colleges += campus_college
						
						if 8 in college_status:
							offshore_campus = all_colleges.filter(sub_entity=8).values_list('id',flat=True)
							total_colleges += offshore_campus
				
					accreditation_colleges = CollegeAccrediationApproval.objects.filter(college__in=all_colleges,value__in=[3,4,5],accrediation_approval_type='college_approvals',status='published').exclude(college__sub_entity__in = [1,2,3,4,5,6,7])

					if college_status:
						if 5 in college_status:
							constituent_colleges = accreditation_colleges.filter(value = 5).values_list('college_id',flat=True)
							total_colleges += constituent_colleges
						if 3 in college_status:
							affiliated_college = accreditation_colleges.filter(value=3).values_list('college_id',flat=True)
							total_colleges += affiliated_college
						if 4 in college_status:
							autonomous_college = accreditation_colleges.filter(value=4).values_list('college_id',flat=True)
							total_colleges += autonomous_college
					preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(total_colleges)])
					all_colleges = all_colleges.filter(id__in=total_colleges).order_by(preserved)
				if stream:
					stream_filtered_colleges = college_course.filter(degree_domain__in=stream).values_list('college_id', flat=True)
					all_colleges = all_colleges.filter(id__in=stream_filtered_colleges)

				college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key_affiliated,all_colleges.values_list('id',flat=True))
				return all_colleges.values_list('id',flat=True)
			else:
				department_colleges = all_colleges.filter(sub_entity__in=[1,2,3,4,5,7]).values_list('id',flat=True)
				campus_college = all_colleges.filter(sub_entity=6).values_list('id',flat=True)
				offshore_college = all_colleges.filter(sub_entity=8).values_list('id',flat=True)
				accreditation_colleges = CollegeAccrediationApproval.objects.filter(college__in=all_colleges,value__in=[3,4,5],status='published').exclude(college__sub_entity__in = [1,2,3,4,5,6,7])

				affiliated_college = accreditation_colleges.filter(value=3).values_list('college_id',flat=True)
				autonomous_college = accreditation_colleges.filter(value=4).values_list('college_id',flat=True)
				constituent_colleges = accreditation_colleges.filter(value = 5).values_list('college_id',flat=True)
				total_colleges=list(department_colleges)+list(campus_college)+list(constituent_colleges)+list(affiliated_college)+list(autonomous_college)+list(offshore_college)
				college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key_affiliated,total_colleges)
				return total_colleges
		return cached_affiliated_colleges['data']


def placement_block_helper(college_id):
	placement_detail = CollegeAdmissionDetails.objects.filter(college = college_id,plc_status=1).values('placements')
	if not placement_detail:
		context = {'message':f'placement details not present for the corresponding college id {college_id}'}
		return context
	else:
		context = {
			"placement_detail" : list(placement_detail)
		}
		return context

def download_enquire_c360pdf_checker(course_id=None, college_id=None):
	college_brochure = AdmissionDomainStream.objects.filter(college=college_id).first()
	flag = 0
	if course_id:
		course = CollegeCourse.objects.get(id=course_id)
		domain_course = course.degree_domain
		
		if college_brochure:
			if college_brochure.domain =='all':
				flag=1
			else:
				domain = int(college_brochure.domain)
				if domain_course == domain:
					if (college_brochure.degree == ' ') or (college_brochure.degree == None) or (college_brochure.degree == course.degree):
						flag=1
	if flag:
		value = ['C360','Official']
	else:
		value=['C360']
	
	context = {
		"brochure_types":value
	}
	return context

def fat_footer_url(data,**kwargs):
	count = 7
	new_data = []
	for i in data:
		if count>0:
			root_url = i.get('domain_link','www.careers360.com')+'/'
			if UrlAlias.objects.filter(source=i['source']).exists():
				alias_url = f"{root_url}{UrlAlias.objects.filter(source=i['source']).last().alias}"
				if 'list-of-management' in alias_url:
					alias_url = alias_url.replace('list-of-management', 'list-of-mba')

				i['url']=alias_url
				alias_h1_test = UrlAlias.objects.filter(source=i['source']).last().h1_tag if UrlAlias.objects.filter(source=i['source']) else None
				i['h1_text'] = alias_h1_test
				count-=1
				new_data.append(i)
			else:
				i['url']=None
		else: break
	context = [i for i in new_data if i['url'] ]
	return context

def fat_footer_url_v2(data, **kwargs):
	count = 7
	url_alias_mapping = kwargs.get('url_alias_mapping')
	new_data = []
	for i in data:
		if count>0:
			root_url = i.get('domain_link','www.careers360.com')+'/'
			url_source = i['source']
			url_alias_data = url_alias_mapping.get(url_source)
			if url_alias_data:
				alias = url_alias_data.get('alias')
				h1_tag = url_alias_data.get('h1_tag')
				alias_url = f"{root_url}{alias}"
				if 'list-of-management' in alias_url:
					alias_url = alias_url.replace('list-of-management', 'list-of-mba')

				i['url']=alias_url
				alias_h1_test = h1_tag
				i['h1_text'] = alias_h1_test
				count-=1
				new_data.append(i)
			else:
				i['url']=None
		else: break
	context = [i for i in new_data if i['url'] ]
	return context


def college_serializer_helper(popular_colleges, stream, show_counts = False):
	context = []
	for college in popular_colleges:
		ctx = {}
		urls = {}
		ctx['id'] = college.id
		ctx['name'] = college.name
		urls['cut-off'] = None
		urls['placements'] = None
		urls['admissions'] = None
		urls['courses_fees'] = None
		urls['reviews'] = None

		#flags
		
		menu_urls = CollegeAdmissionDetails.objects.filter(college=college.id)
		
		urls['overview'] = url_helper.college_url(college.id)
		if menu_urls.filter((Q(cutoffs__isnull=False) & ~Q(cutoffs='')) & Q(ctf_status=1)) or CPCutoffFinal.objects.filter(college_id=college.id).exists():
			urls['cut-off'] = UrlAlias.objects.filter(source='college/'+ str(college.id) +'/cutoff', alias__isnull=False).first().alias
		if menu_urls.filter((Q(placements__isnull=False) & ~Q(placements='')) & Q(plc_status=1)).exists():
			urls['placements'] = UrlAlias.objects.filter(source=f'college/{college.id}/placement',alias__isnull=False).first().alias
		if menu_urls.filter((Q(admission_process__isnull=False) & ~Q(admission_process='')) & Q(adm_status=1)).exists() :
			urls['admissions'] =  UrlAlias.objects.filter(source=f'college/{college.id}/admission',alias__isnull=False).first().alias
		if CollegeCourse.objects.filter(college=college.id,published='published',status=1).exists():
			college_courses = CollegeCourse.objects.filter(college=college.id)
			if college_courses.exists():
				urls['courses_fees'] = UrlAlias.objects.filter(source=f'college/{college.id}/courses',alias__isnull=False).first().alias
		if CollegeReview.objects.filter(college_id=college.id,status=1).exists():
			urls['reviews'] =  UrlAlias.objects.filter(source=f'college/{college.id}/review-listing',alias__isnull=False).first().alias
		
		ctx['urls'] = urls
		#Pass this as true to get counts of brochure with serializer
		if show_counts:
			courses = CollegeCourse.objects.filter(college_id=college.id,degree_domain=stream,published='published',status=1).values('id')
			ctas = CollegeExamCtaSlice.objects.filter(action='download-brochure',college_course_id__in=Subquery(courses)).values('id')
			counts = CollegeExamCtaEntitiesSlice.objects.only('entity_id','entity_type').filter(entity_type = 'college',college_exam_cta__in=Subquery(ctas)).values('entity_id').annotate(count = Count('entity_id'))
			if counts:
				counts[0]['count']
			ctx['brochure_count'] = counts[0]['count'] if counts else 0

		college_logo = SocialMediaGallary.objects.filter(college_id=college.id).first()
		ctx['logo'] = f"{settings.CDN_MEDIA_DIR}{college_logo.logo}" if college_logo else None
		context.append(ctx)
	return context


def college_serializer_helper_v2(popular_colleges):
	context = []

	college_ids = [college['id'] for college in popular_colleges]
	college_admission_queryset = CollegeAdmissionDetails.objects.filter(college__in=college_ids).values('id','college_id','cutoffs','ctf_status','placements', 'plc_status', 'admission_process', 'adm_status')
	cp_cutoff_college_ids = set(CPCutoffFinal.objects.filter(college_id__in=college_ids).values_list('college_id',flat=True))
	college_id_from_college_course = set(CollegeCourse.objects.filter(college__in=college_ids,published='published',status=1).values_list('college_id', flat=True))
	college_id_from_college_review = set(CollegeReview.objects.filter(college_id__in=college_ids,status=1).values_list('college_id', flat=True))
	college_logo_queryset = SocialMediaGallary.objects.filter(college_id__in=college_ids).values('college_id','logo')
	college_logo_mapping = {}
	for college_logo in college_logo_queryset:
		if college_logo['college_id'] not in college_logo_mapping:
			college_logo_mapping[college_logo['college_id']] = college_logo['logo']
	
	url_alias_source_set = set()
	college_cuttoff_mapping = set()
	college_placements_mapping = set()
	college_admission_process_mapping = set()
	for college_admission in college_admission_queryset:
		college_id = college_admission['college_id']
		cutoffs = college_admission['cutoffs']
		admission_process = college_admission['admission_process']
		placements = college_admission['placements']
		adm_status = college_admission['adm_status']
		ctf_status = college_admission['ctf_status']
		plc_status = college_admission['plc_status']
		if cutoffs and ctf_status == 1:
			college_cuttoff_mapping.add(college_id)
		if placements and plc_status == 1:
			college_placements_mapping.add(college_id)
		if admission_process and adm_status == 1:
			college_admission_process_mapping.add(college_id)

	for college in popular_colleges:
		ctx = {}
		urls = {}
		college_id = college['id']
		ctx['id'] = college_id
		ctx['name'] = college['name']

		url_alias_source_set.add(f'college/{college_id}')
		if college_id in college_cuttoff_mapping or college_id in cp_cutoff_college_ids:
			url_alias_source_set.add('college/'+ str(college_id) +'/cutoff')
			# urls['cut-off'] = UrlAlias.objects.filter(source='college/'+ str(college_id) +'/cutoff', alias__isnull=False).first().alias
		if college_id in college_placements_mapping:
			url_alias_source_set.add(f'college/{college_id}/placement')
			# urls['placements'] = UrlAlias.objects.filter(source=f'college/{college_id}/placement',alias__isnull=False).first().alias
		if college_id in college_admission_process_mapping:
			url_alias_source_set.add(f'college/{college_id}/admission')
			# urls['admissions'] =  UrlAlias.objects.filter(source=f'college/{college_id}/admission',alias__isnull=False).first().alias
		if college_id in college_id_from_college_course:
			url_alias_source_set.add(f'college/{college_id}/courses')
			# urls['courses_fees'] = UrlAlias.objects.filter(source=f'college/{college_id}/courses',alias__isnull=False).first().alias
		if college_id in college_id_from_college_review:
			url_alias_source_set.add(f'college/{college_id}/review-listing')
			# urls['reviews'] =  UrlAlias.objects.filter(source=f'college/{college_id}/review-listing',alias__isnull=False).first().alias
		
		# ctx['urls'] = urls
		college_logo = college_logo_mapping.get(college_id)
		ctx['logo'] = f"{settings.CDN_MEDIA_DIR}{college_logo}" if college_logo else None
		context.append(ctx)
	
	master_urlalias_queryset = dict(UrlAlias.objects.filter(source__in=url_alias_source_set).values_list('source','alias'))
	for college_data in context:
		college_id = college_data['id']
		urls = {}
		urls['cut-off'] = None
		urls['placements'] = None
		urls['admissions'] = None
		urls['courses_fees'] = None
		urls['reviews'] = None

		urls['overview'] = master_urlalias_queryset.get(f'college/{college_id}', None)
		college_cutoff_url = master_urlalias_queryset.get('college/'+ str(college_id) +'/cutoff')
		college_placements_url = master_urlalias_queryset.get(f'college/{college_id}/placement')
		college_admissions_url = master_urlalias_queryset.get(f'college/{college_id}/admission')
		college_courses_fees_url = master_urlalias_queryset.get(f'college/{college_id}/courses')
		college_reviews_url = master_urlalias_queryset.get(f'college/{college_id}/review-listing')
		if college_cutoff_url:
			urls['cut-off'] = college_cutoff_url
		if college_placements_url:
			urls['placements'] = college_placements_url
		if college_admissions_url:
			urls['admissions'] = college_admissions_url
		if college_courses_fees_url:
			urls['courses_fees'] = college_courses_fees_url
		if college_reviews_url:
			urls['reviews'] = college_reviews_url
		college_data['urls'] = urls
		college_data['url'] = urls['overview']
	return context

def no_use_college_admission_helper(college_id,**kwargs):
	flag = kwargs.get('flag') if kwargs else 0
	is_overview = kwargs.get('is_overview') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cache_key = f"institute_{college_id}_college_admission"
	college_admission = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if is_overview:
		college_admission_details = CollegeAdmissionDetails.objects.get(college_id=college_id)
		heading_list = []
		admission_text = college_admission_details.admission_process
		soup = BeautifulSoup(admission_text, 'html.parser')
		tags = soup.find_all(['h2', 'h3'])
		for tag in tags:
			# heading_list.append(tag.get_text())
			updated_id = tag.get_text().replace(' ', '_')
			tag['id'] = updated_id
			heading_list.append({
			'tag': tag.name,
			'id': tag.get_text()
			})
		college_admission = {'id':college_admission_details.id, 'admission_process': str(soup),'header_list':heading_list}
		return college_admission

	if not college_admission and not is_overview:
		college_admission_details = CollegeAdmissionDetails.objects.get(college_id=college_id)
		heading_list = []
		admission_text = college_admission_details.admission_process
		soup = BeautifulSoup(admission_text, 'html.parser')
		tags = soup.find_all(['h2', 'h3'])
		for tag in tags:
			updated_id = tag.get_text().replace(' ', '_')
			tag['id'] = updated_id
			heading_list.append({
			'tag': tag.name,
			'id': tag.get_text()
			})

		context = {'id':college_admission_details.id, 'admission_process': str(soup),'header_list':heading_list}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
		college_admission = context
	return college_admission
def get_college_overview(college_id):
	"""Fetch and structure the overview admission details."""
	college_admission_details = CollegeAdmissionDetails.objects.get(college_id=college_id)
	heading_list = []
	admission_text = college_admission_details.admission_process
	soup = BeautifulSoup(admission_text, 'html.parser')
	tags = soup.find_all(['h2', 'h3'])
	for tag in tags:
		if tag.get_text(strip=True):  # Checks if text is empty or just whitespace
			# heading_list.append(tag.get_text())
			updated_id = tag.get_text().replace(' ', '_')
			tag['id'] = updated_id
			heading_list.append({
			'tag': tag.name,
			'id': tag.get_text()
			})
	college_admission = {'id':college_admission_details.id, 'admission_process': str(soup),'heading_list':heading_list}
	return college_admission
	



def extract_h2_sections_content(html_data, faq_heading_title):
    """Extracts H2 sections and their respective content from the admission process."""
    soup = BeautifulSoup(html_data, 'html.parser')
    heading_list = []
    result = []
    card_content = []

    # Remove empty h2 and h3 tags
    for tag in soup.find_all(['h2', 'h3']):
        if not tag.get_text(strip=True):  # Checks if text is empty or just whitespace
            tag.decompose()  # Removes the tag

    # Extract FAQ sections
    h2_elements = soup.find_all('h2')
    first_h2 = h2_elements[0] if h2_elements else None
    
    # Handle content before first H2
    if first_h2:
        content_before_first_h2 = []
        current_element = first_h2.previous_sibling
        
        # Collect all content before the first H2
        while current_element:
            if hasattr(current_element, 'name') and current_element.name:
                # It's a tag, not text
                if current_element.name not in ['h2']:
                    content_before_first_h2.insert(0, str(current_element))
            elif current_element.strip():  # It's text content and not just whitespace
                content_before_first_h2.insert(0, str(current_element))
            current_element = current_element.previous_sibling
        
        # Add content before first H2 if it exists
        if content_before_first_h2:
            card_content.append({
                "faq_heading_title": faq_heading_title,
                "faq_heading_id": faq_heading_title.replace(' ', '_'),
                "content": "".join(content_before_first_h2).strip()
            })

    # Assign IDs to headings and build heading list
    tags = soup.find_all(['h2', 'h3'])
    for tag in tags:
        updated_id = tag.get_text().replace(' ', '_')
        tag['id'] = updated_id
        heading_list.append({
            'tag': tag.name,
            'id': tag.get_text()
        })

        # Process H2 sections
        if tag.name == 'h2':
            if tag.text.strip():
                content = []
                next_tag = tag.find_next_sibling()

                # Collect content until next H2
                while next_tag and next_tag.name != "h2":
                    content.append(str(next_tag))
                    next_tag = next_tag.find_next_sibling()

                card_content.append({
                    "faq_heading_id": tag.get_text().replace(' ', '_'),
                    "faq_heading_title": tag.text.strip(),
                    "content": "".join(content).strip()
                })

    result = {"card_content": card_content, "heading_list": heading_list, "content": str(soup)}
    return result



def college_admission_helper(college_id, **kwargs):
	flag = kwargs.get('flag', 0)
	is_overview = kwargs.get('is_overview', 0)

	college_detail_es_helper = CollegeDetailCachingHelper()
	cache_key = f"institute_{college_id}_college_admission"

	college_admission = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)

	if is_overview:
		return get_college_overview(college_id)

	if not college_admission:
		college_admission = get_full_college_admission(college_id)
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_admission)

	return college_admission

def get_full_college_admission(college_id):
	"""Fetch and process the full admission details, using caching where possible."""
	college_admission_details = CollegeAdmissionDetails.objects.select_related('college')\
			.filter(college_id=college_id)\
			.values('id','admission_process','college__short_name','college__name').first()

	heading_college_short_name = college_admission_details.get('college__short_name')
	heading_college_full_name = college_admission_details.get('college__name')
	heading_college_name = heading_college_short_name.strip() if heading_college_short_name and heading_college_short_name.strip() else (heading_college_full_name.strip() if heading_college_full_name and heading_college_full_name.strip() else "")
	faq_heading_title = f"{heading_college_name} Admission Process"


	data = extract_h2_sections_content(college_admission_details.get('admission_process'), faq_heading_title)



	context = {
		'id': college_admission_details.get('id'),
		'admission_process': data.get('content'),  # remove later
		'header_list': data.get('heading_list'),
		'data': data.get('card_content'),
	}

	return context

def popular_college_state_helper(cta_check=None, college_id=None,**kwargs):
	cache_key = f"institute_{college_id}_popular_college_state"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_popular_college_state = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_popular_college_state:
		
		college = College.objects.get(id=college_id)
		college_ids = [college.id]
		
		if college.type_of_entity==1:
			college_ids = get_child_colleges(college_id=college.id)
		popular_stream = None
		context = {}

		if CollegeCourse.objects.filter(college__in=college_ids, published='published', status=1).values("degree_domain").annotate(count=Count(id)).order_by('-count').first():
			if college.popular_stream:
				popular_stream = college.popular_stream
			if not popular_stream:
				course = CollegeCourse.objects.filter(college_id__in=college_ids, published='published', status=1).values("degree_domain").annotate(count=Count('id')).order_by('-count').first()
				popular_stream = course['degree_domain']
		
			state = college.location.state_id
			entity = college.type_of_entity
			state_name = college.location.state.name
			if entity == 1:
				type = 'University'
			else:
				type = 'College'
		
		
			if popular_stream:
				popular_colleges = College.objects.filter(popular_stream=popular_stream, type_of_entity=entity, published='published').exclude(id=college_id)
			
				if not cta_check:
					popular_colleges = popular_colleges.filter(location__state_id=state)
				
				popular_college_ids = []
				popular_college_courses = CollegeCourse.objects.filter(college__in=popular_colleges)
				popular_course_brochure_downloads = CollegeExamCtaSlice.objects.filter(action='download-brochure', college_course__in=popular_college_courses).values('college_course__college_id').annotate(brochure_count=Count('id')).order_by('-brochure_count')
				popular_course_brochure_downloads = popular_course_brochure_downloads[:5]

				for d in popular_course_brochure_downloads:
					popular_college_ids.append(d.get('college_course__college_id'))
				
				popular_colleges = College.objects.filter(id__in=popular_college_ids)

				
				serializer_data = college_serializer_helper(popular_colleges, popular_stream)
				for college_data in serializer_data:
					college_data['url'] = url_helper.college_url(college_data['id'])
				
				context = {
					'state_name': state_name,
					'type': type,
					'popular_colleges': serializer_data
				}
				college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
				return context
		context = {'message':'no course present for college and child colleges'}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
		return context
	return cached_popular_college_state

def popular_college_state_helper_v2(cta_check=None, college_id=None,**kwargs):
	cache_key = f"institute_{college_id}_popular_college_state"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_popular_college_state = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_popular_college_state:
		
		college = College.objects.values('id','type_of_entity','popular_stream', 'location__state', 'location__state__name').filter(id=college_id).first()
		college_ids = [college['id']]
		
		if college['type_of_entity']==1:
			college_ids = get_child_colleges_v2(college_id=college['id'])
		popular_stream = None
		context = {}
		top_degree_domian_with_count = CollegeCourse.objects.filter(college_id__in=college_ids, published='published', status=1).values("degree_domain").annotate(count=Count('id')).order_by('-count').first()
		if top_degree_domian_with_count:
			if college['popular_stream']:
				popular_stream = college['popular_stream']
			if not popular_stream:
				course = top_degree_domian_with_count
				popular_stream = course['degree_domain']
		
			state = college['location__state']
			entity = college['type_of_entity']
			state_name = college['location__state__name']
			if entity == 1:
				type = 'University'
			else:
				type = 'College'

			if popular_stream:
				popular_colleges = College.objects.filter(popular_stream=popular_stream, type_of_entity=entity, published='published').exclude(id=college_id).values_list('id', flat=True)
			
				if not cta_check:
					popular_colleges = popular_colleges.filter(location__state_id=state)
				
				popular_college_courses = CollegeCourse.objects.filter(college__in=popular_colleges).values_list('id', flat=True)

				popular_course_brochure_downloads = (
					CollegeExamCtaSlice.objects
					.filter(action='download-brochure', college_course__in=popular_college_courses)
					.values('college_course__college_id')
					.annotate(brochure_count=Count('id'))
					.order_by('-brochure_count')
				)[:5]
				popular_college_ids = [d['college_course__college_id'] for d in popular_course_brochure_downloads]
				
				popular_colleges = College.objects.filter(id__in=popular_college_ids).values('id', 'name')
				serializer_data = college_serializer_helper_v2(popular_colleges)
				context = {
					'state_name': state_name,
					'type': type,
					'popular_colleges': serializer_data
				}
				college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
				return context
		context = {'message':'no course present for college and child colleges'}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
		return context
	return cached_popular_college_state

def college_popular_courses_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_popular_courses'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	institute_popular_courses = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	
	if not institute_popular_courses:
		courses = CollegeCourse.objects.filter(Q(college_id=college_id) & Q(published='published') & Q(status=1)).exclude(
			credential=2).values('id', 'course_name', 'approved_intake', 'college__name', 'college__short_name')
		popular_courses = courses.filter(Q(flagship_course=1)).order_by(F('approved_intake').desc(nulls_last=True))
		if popular_courses.count() < 4:
			extra = courses.filter(~Q(flagship_course=1)).order_by('-approved_intake')
			extra = extra.order_by('-flagship_course')
			popular_courses = list(chain(popular_courses, extra[:4 - popular_courses.count()]))
		course_links = []
		college_name = ""
		college_short_name = ""
		for i in popular_courses:
			college_name = i['college__name']
			college_short_name = i['college__short_name']
			temp = {}
			temp['course_name'] = i['course_name']
			temp['seats'] = i['approved_intake']
			try:
				temp['url'] = url_helper.course_url(i['id'], college_id)
			except:
				temp['url'] = None
			course_links.append(temp)
		context = {
			'college_name': college_name,
			'college_short_name': college_short_name,
			'course_links': course_links
		}
		institute_popular_courses = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,institute_popular_courses)
	return institute_popular_courses

def college_scholarship_helper(college_id, **kwargs):
	cache_key = f"institute_{college_id}_scholarship"

	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_scholarship_data = college_detail_es_helper._get_college_from_redis_by_key(cache_key, **kwargs)

	if not college_scholarship_data:

		scholarship = CollegeAdmissionDetails.objects.values_list("scholarship_detail", flat=True).get(college_id=college_id)
		context = {}
		context["scholarship_detail"] = scholarship
		context["graph_data"] = []

		scholarship_data = CollegePlacement.objects.filter(college_id=college_id, published='published').values('levels',
																										'programme',
																										'reimbursement_gov',
																										'reimbursement_institution',
																										'reimbursement_private_bodies',
																										'total_students','year').order_by(
			'levels','year')

		reimburse_gov = defaultdict(lambda: 0)
		reimburse_institue = defaultdict(lambda: 0)
		reimburse_private = defaultdict(lambda: 0)
		level = {}
		duration = {}

		graph_data_year = scholarship_data.aggregate(max_year=Max('year'))['max_year']

		context['data_source_year'] = graph_data_year
		total = defaultdict(lambda: 0)
		for i in scholarship_data:
			if i['levels'] == "1":
				key = "UG(" + str(i['programme']) + " Years)"
				level[key] = "UG"
				duration[key] = i['programme']
				reimburse_gov[key] = int(i['reimbursement_gov'] or 0)
				reimburse_institue[key] = int(i['reimbursement_institution'] or 0)
				reimburse_private[key] = int(i['reimbursement_private_bodies'] or 0)
				total[key] = int(i['total_students'] or 0)
			if i['levels'] == "2":
				key = "PG(" + str(i['programme']) + " Years)"
				level[key] = "PG"
				duration[key] = i['programme']
				reimburse_gov[key] = int(i['reimbursement_gov'] or 0)
				reimburse_institue[key] = int(i['reimbursement_institution'] or 0)
				reimburse_private[key] = int(i['reimbursement_private_bodies'] or 0)
				total[key] = int(i['total_students'] or 0)
			if i['levels'] == "3":
				key = "Doctoral(" + str(i['programme']) + " Years)"
				level[key] = "Doctoral"
				duration[key] = i['programme']
				reimburse_gov[key] = int(i['reimbursement_gov'] or 0)
				reimburse_institue[key] = int(i['reimbursement_institution'] or 0)
				reimburse_private[key] = int(i['reimbursement_private_bodies'] or 0)
				total[key] = int(i['total_students'] or 0)
			if i['levels'] == "4":
				key = "Diploma(" + str(i['programme']) + " Years)"
				level[key] = "Diploma"
				duration[key] = i['programme']
				reimburse_gov[key] = int(i['reimbursement_gov'] or 0)
				reimburse_institue[key] = int(i['reimbursement_institution'] or 0)
				reimburse_private[key] = int(i['reimbursement_private_bodies'] or 0)
				total[key] =int(i['total_students'] or 0)

		for k in total.keys():
			temp = {}
			temp['level'] = level[k]
			temp['duration'] = duration[k]
			temp['reimbursed'] = reimburse_gov[k] + reimburse_institue[k] + reimburse_private[k]
			temp['total_students'] = total[k]
			context["graph_data_year"] = graph_data_year
			context["graph_data"].append(temp)


		if context['graph_data'] == []:
			context['graph_data'] = None
			
		college_scholarship_data = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_scholarship_data, **kwargs)

	return college_scholarship_data



def college_compare_helper_v2(college_id, **kwargs):
	flag = kwargs.get('flag', 0)
	compare = kwargs.get('compare', False)  # New parameter, defaults to False
	cache_key = f"institute_{college_id}_compare_{compare}"
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_college_compare = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	
	if not cached_college_compare:
		colleges_compared = CollegeCompare.objects.filter(college_1=college_id)
		colleges_q2 = colleges_compared.filter(college_2__isnull=False).values("college_2").annotate(count=Count("college_2"))
		colleges_q3 = colleges_compared.filter(college_3__isnull=False).values("college_3").annotate(count=Count("college_3"))
		colleges_q4 = colleges_compared.filter(college_4__isnull=False).values("college_4").annotate(count=Count("college_4"))
		
		all_colleges = colleges_q2.union(colleges_q3).union(colleges_q4)
		final_list = list(all_colleges.values_list('college_2', 'count'))
		final_list = sorted(final_list, key=lambda k: k[0])

		key_group = lambda x: x[0]
		colleges = []
		for key, group in groupby(final_list, key_group):
			group = sum(r[1] for r in group)
			colleges.append((key, group))

		published_college_ids = set(
			College.objects.filter(id__in=[c[0] for c in colleges], published="published")
			.values_list("id", flat=True)
		)
		colleges = [c for c in colleges if c[0] in published_college_ids]
		colleges = sorted(colleges, key=lambda k: k[1], reverse=True)
		
		courses = colleges_compared.filter(course_1__isnull=False).values_list('course_1').annotate(total=Count('course_1'))
		
		if courses:
			intake = CollegeCourse.objects.filter(id__in=list(zip(*courses))[0]).values_list('approved_intake', flat=True)
			final = []
			for i, j in zip(courses, list(intake)):
				i = list(i)
				i.append(int(j or 0))
				final.append(i)
			final = sorted(final, key=lambda x: (x[1], x[2]), reverse=True)[0]
			course_id = final[0]
			
			detail = list(CollegeCourse.objects.values_list('course_name', 'branch_id', 'degree_domain', 'degree_id',
															'study_mode', 'level').get(id=course_id))
			
			temp_colleges_ids = [i[0] for i in colleges]
			college_course_filter = {
				'published':'published', 
				'branch_id':detail[1], 
				'degree_domain':detail[2],													
				'degree_id':detail[3],
				'study_mode':detail[4],
				'level':detail[5],
				'college_id__in':temp_colleges_ids
			}
			
			college_course_queryset = CollegeCourse.objects.filter(**college_course_filter).values_list('id','course_name', 'college_id')
			college_course_queryset_mapping = {}
			for college_course in college_course_queryset:
				if college_course[2] not in college_course_queryset_mapping:
					college_course_queryset_mapping[college_course[2]] = [college_course]
					
			count = 0
			college_ids = []
			limit = 10 if compare else 5  # Set limit based on compare parameter
			for i in colleges:
				try:
					course = college_course_queryset_mapping.get(i[0])
					college_ids.append((i[0], course[0][0], course[0][1]))
					count += 1
				except Exception as e:
					continue
				if count == limit:  # Break loop based on limit
					break
			
			context = {}

			all_college_ids = {college_id}

			if college_ids:
				all_college_ids.update(college_id for college_id, *_ in college_ids)
    
			college_names_queryset = College.objects.filter(id__in=all_college_ids).values('id','name', 'short_name')
			college_names_mapping = {college['id']: college for college in college_names_queryset}
			college_logo_mapping = dict(SocialMediaGallary.objects.filter(college_id__in=all_college_ids).values_list('college_id', 'logo'))
			
			# Fetch main college name and short name
			main_college_data = college_names_mapping.get(int(college_id), {})
			context['main_college_name'] = main_college_data.get('name')
			context['main_college_short_name'] = main_college_data.get('short_name')
			
			# Fetch main college logo
			main_college_logo = college_logo_mapping.get(int(college_id),None)
			
			context['main_college_logo'] = f"{settings.CDN_MEDIA_DIR}{main_college_logo}" if main_college_logo else None
			context['course_name'] = detail[0]
			context['colleges'] = []
			college_count = 0
			for i in college_ids:
				if int(i[0]) != int(college_id):
					compared_college = college_names_mapping.get(i[0])
					temp = {
						'college_id': i[0],
						'college_name': compared_college['name'],
						'college_short_name': compared_college['short_name'],
						'course_name': i[2],
						'url': f'https://www.careers360.com/compare-colleges?college={college_id}-{i[0]}-course={course_id}-{i[1]}'
					}
					
					# Fetch logo for compared colleges
					logo_url = college_logo_mapping.get(i[0], None)                    
					temp['logo_url'] = f"{settings.CDN_MEDIA_DIR}{logo_url}" if logo_url else None
					context['colleges'].append(temp)
					college_count = college_count+1
			if compare and college_count < 5:
				context = None
		else:
			context = None
		
		cached_college_compare = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
	
	return cached_college_compare

def college_compare_helper(college_id, **kwargs):
    flag = kwargs.get('flag', 0)
    compare = kwargs.get('compare', False)  # New parameter, defaults to False
    cache_key = f"institute_{college_id}_compare_{compare}"
    college_detail_es_helper = CollegeDetailCachingHelper()
    cached_college_compare = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
    
    if not cached_college_compare:
        colleges_compared = CollegeCompare.objects.filter(college_1=college_id)
        list_1 = colleges_compared.filter(college_2__isnull=False).values("college_2").annotate(count=Count("college_2"))
        list_2 = colleges_compared.filter(college_3__isnull=False).values("college_3").annotate(count=Count("college_3"))
        list_3 = colleges_compared.filter(college_4__isnull=False).values("college_4").annotate(count=Count("college_4"))
        
        final_list = list_1.union(list_2, list_3, all=True)
        final_list = list(final_list.values_list('college_2', 'count'))
        final_list = sorted(final_list, key=lambda k: k[0])
        
        key_group = lambda x: x[0]
        colleges = []
        for key, group in groupby(final_list, key_group):
            group = sum(r[1] for r in group)
            colleges.append((key, group))
        published_college_ids = set(
            College.objects.filter(id__in=[c[0] for c in colleges], published="published")
            .values_list("id", flat=True)
        )
        colleges = [c for c in colleges if c[0] in published_college_ids]
        colleges = sorted(colleges, key=lambda k: k[1], reverse=True)
        
        courses = colleges_compared.filter(course_1__isnull=False).values_list('course_1').annotate(total=Count('course_1'))
        
        if courses:
            intake = CollegeCourse.objects.filter(id__in=list(zip(*courses))[0]).values_list('approved_intake', flat=True)
            final = []
            for i, j in zip(courses, list(intake)):
                i = list(i)
                i.append(int(j or 0))
                final.append(i)
            final = sorted(final, key=lambda x: (x[1], x[2]), reverse=True)[0]
            course_id = final[0]
            
            detail = list(CollegeCourse.objects.values_list('course_name', 'branch_id', 'degree_domain', 'degree_id',
                                                            'study_mode', 'level').get(id=course_id))
            count = 0
            college_ids = []
            limit = 10 if compare else 5  # Set limit based on compare parameter
            for i in colleges:
                try:
                    course = list(CollegeCourse.objects.values_list('id', 'course_name')
                                  .filter(college_id=i[0], status=1, published='published',
                                          branch_id=detail[1], degree_domain=detail[2],
                                          degree_id=detail[3], study_mode=detail[4], level=detail[5]))
                    college_ids.append((i[0], course[0][0], course[0][1]))
                    count += 1
                except:
                    continue
                if count == limit:  # Break loop based on limit
                    break
            
            context = {}
            if college_ids:
                names = College.objects.filter(Q(id__in=list(zip(*college_ids))[0]) | Q(id=college_id))
            else:
                names = College.objects.filter(id=college_id)
            
            # Fetch main college name and short name
            main_college = names.filter(id=college_id).values('name', 'short_name').first()
            context['main_college_name'] = main_college['name']
            context['main_college_short_name'] = main_college['short_name']
            
            # Fetch main college logo
            main_college_logo = None
            main_college_gallery = SocialMediaGallary.objects.filter(college_id=college_id).first()
            if main_college_gallery and main_college_gallery.logo:
                main_college_logo = f"{settings.CDN_MEDIA_DIR}{main_college_gallery.logo}"
            
            context['main_college_logo'] = main_college_logo  # Add main college logo
            context['course_name'] = detail[0]
            context['colleges'] = []
            college_count = 0
            for i in college_ids:
                if int(i[0]) != int(college_id):
                    compared_college = names.filter(id=i[0]).values('name', 'short_name').first()
                    temp = {
                        'college_id': i[0],
                        'college_name': compared_college['name'],
                        'college_short_name': compared_college['short_name'],
                        'course_name': i[2],
                        'url': f'https://www.careers360.com/compare-colleges?college={college_id}-{i[0]}-course={course_id}-{i[1]}'
                    }
                    
                    # Fetch logo for compared colleges
                    social_media_gallery = SocialMediaGallary.objects.filter(college_id=i[0]).first()
                    logo_url = None
                    if social_media_gallery and social_media_gallery.logo:
                        logo_url = f"{settings.CDN_MEDIA_DIR}{social_media_gallery.logo}"
                    
                    temp['logo_url'] = logo_url  # Add logo to response
                    
                    context['colleges'].append(temp)
                    college_count = college_count+1
            if compare and college_count < 5:
                context = None
        else:
            context = None
        
        cached_college_compare = context
        college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
    
    return cached_college_compare

def college_other_exam_helper(domain, **kwargs):
	cache_key = f'other_exams_{domain}'
	flag = kwargs.get('flag') if kwargs else 0
	currentYear = str(date.today().year)
	currentDate = date.today()
	context = {}
	otherExamList = []
	hash_links = {
		1: "#eligibility",
		3: "#pattern",
		5: "#date_blocks",
		6: "#admitCard",
		7: "#preparationtips",
		8: "#result",
		10: "#cutOff",
		11: "#counselling",

	}

	college_detail_es_helper = CollegeDetailCachingHelper()
	fetch_other_exams = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	if not fetch_other_exams:
		details = ExamDetails.objects.values()
		detailsAbout = {}
		for detail in details:
			detailsAbout.update({int(detail['id']): detail['name']})

		examLatestId = Exam.objects.raw("select e.id, e.exam_short_name from exams e, exam_streams es where e.id = es.exam_id and es.move_to_top = 1 and es.stream_id = %s order by es.move_to_top_order asc limit 7",[int(domain)])

		if not examLatestId:
			message = {"exception": "Exams Not Found"}
			return message

		for latestId in examLatestId:
			exam = None

			latestInstanceId = Exam.objects.raw("Select id, exam_name, exam_short_name, instance_id, instance_month , instance_year, super_parent_id, type_of_exam, domain_id from exams e where e.super_parent_id = %s and domain_id in %s",[latestId.id,[int(domain),18]])

			for instanceId in latestInstanceId:
				internalLinks = ExamArticleMapping.objects.filter(exam_id=instanceId.id)
				if internalLinks:
					break

			examDates = ExamDates.objects.raw(
				"select ed.id,ed.exam_id,e.exam_name, e.exam_short_name, ed.date_type, ed.date_name, ed.mode, ed.start_date, ed.end_date, d.name from exam_dates ed right join exams e on e.id = ed.exam_id join domain d on e.domain_id = d.id where ed.exam_id in %s and ed.end_date >= now() order by ed.start_date asc, end_date asc limit 1",
				[[x.id for x in latestInstanceId]]
			)

			for ex in examDates:
				exam = ex

			links = []
			for link in internalLinks:
				if link.article_mapped:
					links.append({
						"url": link.article_mapped,
						"label": detailsAbout[link.details_about_id]
					})
				else:
					exam_old_domain = Exam.objects.get(id=latestId.id).domain.old_domain_name
					if hash_links.__contains__(link.details_about_id):
						links.append({
							"url" : "https://" + exam_old_domain + "/exams/" + latestId.exam_short_name.replace(" ", "-") + hash_links[link.details_about_id],
							"lable" : detailsAbout[link.details_about_id]
						})

			slug = UrlAlias.objects.filter(source=f"exam/{latestId.id}").values('alias')
			if slug:
				url = f"{slug[0]['alias']}"
			else:
				url = None

			context = {
				"exam_id": latestId.id,
				"exam_name": latestId.exam_name,
				"exam_short_name": latestId.exam_short_name,
				"url": url,
				"date_type": exam.date_type if exam else None,
				"date_name": exam.date_name if exam else None,
				"mode": exam.mode if exam else None,
				"start_date": exam.start_date if exam else None,
				"end_date": exam.end_date if exam else None,
				"linkes": links
			}
			otherExamList.append(context)

			fetch_other_exams = context
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,fetch_other_exams)
			return fetch_other_exams
	return fetch_other_exams


def know_your_chances_cta_helper(college_id,**kwargs):
	data_response = {}
	cache_key = f"insitute_{college_id}_know_your_chances_college_cta"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_know_your_chances = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)


	if not cached_know_your_chances:
		exams_data = Exam.objects.all().values('id', 'exam_name', 'exam_short_name', 'domain_id', 'domain__name',
											'domain__old_domain_name', 'parent_exam_id', 'super_parent_id')
		max_year = CPCutoffFinal.objects.filter(college_id=college_id).aggregate(Max("year"))['year__max']
		cta_result = CPCutoffFinal.objects.filter(college_id=college_id, year=max_year) \
			.values('exam_sub_exam_id', 'counselling_id', 'year').distinct()
		exam_list = []
		counselling_list = []
		for e in cta_result:
			counselling_list.append(e.get('counselling_id'))
			exam_list.append(e.get('exam_sub_exam_id'))
		exam_product = CPProductCampaignItems.objects.filter(exam_id__in=exam_list,
															counselling_id__in=counselling_list).values('product_id',
																										'exam_id',
																										'counselling_id')
		cta_list = []
		for cta in exam_product:
			cta_list.append(cta.get('product_id'))
		cta_products = CPProductMapping.objects.filter(pid__in=cta_list).values('pid')
		exclude_list = []
		for e in cta_products:
			exclude_list.append(e.get('pid'))
		product_list = list(CPProductCampaign.objects.filter(id__in=cta_list, published="published",
														type="college_predictor").filter(
			~Q(id__in=exclude_list)).values('id', 'alias', 'name').order_by('alias'))
		
		college_short_name = College.objects.filter(id=college_id).values('id', 'short_name', 'name').first()
		if college_short_name.get('short_name',None):
			ici = college_short_name['short_name'].replace(" ", "-")
		else:
			ici = college_short_name['name'].replace(" ", "-")
		exam_domain = exams_data.filter(id__in=exam_list).values('id', 'exam_name', 'exam_short_name', 'domain_id',
																'domain__name', 'domain__old_domain_name',
																'parent_exam_id', 'super_parent_id')
		for index, val in enumerate(product_list):
			if val.get('name'):
				icn = val.get('name').replace(" ", "-")
			ici = ici + '-Know-Your-Chance'
			alias = UrlAlias.objects.filter(source='college-predictors/' + str(val.get('id'))).values('alias')[0][
				'alias']
			for ed in exam_domain:
				product_list[index]["domain_id"] = ed.get('domain_id')
				product_list[index]["domain_name"] = ed.get('domain__name')
				domain_count = exams_data.filter(id=ed.get('id')).values('id', 'exam_name', 'exam_short_name',
																		'domain_id', 'domain__name',
																		'domain__old_domain_name', 'parent_exam_id',
																		'super_parent_id')
				if len(domain_count) == 1:
					if ed.get('parent_id') == 0 or ed.get('parent_id') == None:
						domain = ed.get('domain__old_domain_name')
						product_list[index]["link"] = 'https://' + domain + '/' + alias + '?icn=' + icn + '&ici=' + ici
					else:
						eds = exams_data.filter(id=ed.get('parent_id')).values('id', 'exam_name', 'exam_short_name',
																			'domain_id', 'domain__name',
																			'domain__old_domain_name',
																			'parent_exam_id', 'super_parent_id')
						for d in eds:
							domain = d.get('domain__old_domain_name')
							product_list[index][
								"link"] = 'https://' + domain + '/' + alias + '?icn=' + icn + '&ici=' + ici
				elif len(domain_count) > 1:
					product_list[index]["link"] = 'https://www.careers360.com/' + alias
				else:
					product_list[index]["link"] = ""
		if len(product_list) > 0:
			data_response['product_list'] = product_list
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,data_response)
			return data_response
		
		data_response = {'message': "no data"}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,data_response)
		return data_response
	return cached_know_your_chances

def college_exam_accepted_helper_v2(college_id,**kwargs):
	cache_key = f'institute_{college_id}_exam_accepted'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_institution_exam_accepted = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if cached_institution_exam_accepted:
		cached_institution_exam_accepted = cached_institution_exam_accepted.get('data')

	if not cached_institution_exam_accepted: 
		child_colleges = get_child_colleges_v2(college_id)
		courses = list(CollegeCourse.objects.filter(college_id__in=child_colleges, published='published', status=1).values_list('id', flat=True))
		college_course_exam_ids = set(CollegeCourseExam.objects.filter(collegecourse_id__in=courses).values_list('exam_id', flat=True))
		exam_data = Exam.objects.filter(id__in=college_course_exam_ids).values('id',"exam_name","exam_short_name",'type_of_exam', 'status', 'parent_exam_id','domain__old_domain_name','closing_status','super_parent_id')
		exam_mapping = {exam['id'] : exam for exam in exam_data}
		parent_exam_ids = [exam['parent_exam_id'] for exam in exam_data if exam['type_of_exam']=='']
		parent_exam_mapping = {}
		if parent_exam_ids:
			parent_exam_data = Exam.objects.filter(id__in=parent_exam_ids, status='published').values('id',"exam_name","exam_short_name",'type_of_exam', 'status', 'parent_exam_id','domain__old_domain_name','closing_status','super_parent_id')
			parent_exam_mapping = {exam['id'] : exam for exam in parent_exam_data}
  
		seen_exam_ids, exams_to_be_shown = set(), []
		for exam in exam_data:
			exam_data = exam_mapping.get(exam['id'])
			if not exam_data:
				continue

			if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
				exams_to_be_shown.append(exam_data)
				seen_exam_ids.add(exam['id'])
			elif exam['type_of_exam'] == '':
				parent_exam = parent_exam_mapping.get(exam.get('parent_exam_id'))
				if parent_exam and parent_exam['id'] not in seen_exam_ids:
					exams_to_be_shown.append(parent_exam)
					seen_exam_ids.add(parent_exam['id'])
	
		serializer = serializers.InstituteExamSerializer(exams_to_be_shown, college_id)	
		serializer_data = serializer.serialize()
  
		serializer_data = sorted(serializer_data, key=lambda k: k['latest_dated_exam'])

		cached_institution_exam_accepted = serializer_data
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, serializer_data)
		return serializer_data
	return cached_institution_exam_accepted

def college_exam_accepted_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_exam_accepted'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_institution_exam_accepted = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if cached_institution_exam_accepted:
		cached_institution_exam_accepted = cached_institution_exam_accepted.get('data')

	if not cached_institution_exam_accepted: 
		child_colleges = list(get_child_colleges(college_id).values_list('id', flat=True))
		courses = list(CollegeCourse.objects.filter(college_id__in=child_colleges, published='published', status=1).values_list('id', flat=True))
		exam_data = list(CollegeCourseExam.objects.filter(collegecourse_id__in=courses).values_list('exam_id', flat=True).distinct())
		exam_data = Exam.objects.filter(id__in=exam_data)
		exams_to_be_shown = []
		for i in exam_data:
			if i.type_of_exam == 'Exam' and i.status == 'published':
				exams_to_be_shown.append(i)
			elif i.type_of_exam == '':
				parent_exam = Exam.objects.filter(id=i.parent_exam_id, status='published')
				if parent_exam and parent_exam[0] not in exams_to_be_shown:
					exams_to_be_shown.append(parent_exam[0])
		serializer = serializers.CollegeExamSerializer(exams_to_be_shown, many=True)
		serializer_data = sorted(serializer.data, key=lambda k: k['latest_dated_exam'])
		cached_institution_exam_accepted = serializer_data
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, serializer_data)
		return serializer_data
	return cached_institution_exam_accepted



def affiliated_count_streams(colleges):
	college_course = CollegeCourse.objects.filter(
		college_id__in=Subquery(colleges.values_list('id', flat=True))).filter(published='published', status=1)
	domain_ids = college_course.values_list('degree_domain', flat=True).distinct().exclude(
		degree_domain__isnull=True).order_by("degree_domain")
	domains = list(Domain.objects.filter(id__in=Subquery(domain_ids)).values_list("name", flat=True).order_by("id"))

	streams_filter = []
	
	degree_domain_ids = college_course.values('degree_domain').distinct().exclude(degree_domain__isnull=True)

	for i in degree_domain_ids:
		temp = {}
		domain_name = Domain.objects.filter(id=i['degree_domain']).first()
		i['domain_id'] = domain_name.id
		i['domain_name'] = domain_name.name
		temp['id'] = i['degree_domain']
		temp['label'] = i['domain_name']
		temp['value'] = i['domain_name']
		temp['total_count'] = college_course.filter(degree_domain=i['degree_domain']).values('college_id').distinct().count()
		streams_filter.append(temp)

	return streams_filter


def affiliated_count_status(all_child):

	all_colleges = all_child
	college_status = CollegeAccrediationApproval.objects.filter(value__in=[3,4,5],accrediation_approval_type='college_approvals',status='published',college_id__in=all_colleges.values_list('id',flat=True)).exclude(college__sub_entity__in = [1,2,3,4,5,6,7,8])
	statuses = college_status.values_list("value", flat=True).distinct()
	
	status_wiki = {
		'3': "Affiliated Colleges",
		'4': "Autonomous Colleges",
		'5': "Constituent Colleges"
	}

	departments = all_colleges.filter(sub_entity__in=[1,2,3,4,5,7]).count()

	campus_colleges = all_colleges.filter(sub_entity__in=[6]).count()

	offshore_colleges = all_colleges.filter(sub_entity__in=[8]).count()

	college_status_filter = []
	for i in statuses:
		temp = {}
		temp['id'] = i
		temp['label'] = status_wiki[i]
		temp['value'] = status_wiki[i]
		temp['total_count'] = college_status.filter(value=i).values('college_id').distinct().count()
		college_status_filter.append(temp)

	departments_filter = {
		'id':'2',
		'label':'Department',
		'value':'Department',
		'total_count':departments
	}

	campus_colleges_filter = {
			'id':'6',
			'label':'Campus College',
			'value':'Campus College',
			'total_count':campus_colleges
	}

	offshore_colleges_filter = {
			'id':'8',
			'label':'Offshore Campus',
			'value':'Offshore Campus',
			'total_count':offshore_colleges
	}
	college_status_filter.extend([campus_colleges_filter,departments_filter,offshore_colleges_filter])
	return college_status_filter


def affiliated_count_ownership(colleges, college_id):
	ownership_wiki = {
		1: "Public/Government",
		2: "Private"
	}
	ownership = colleges.values_list("ownership", flat=True).distinct().exclude(ownership__isnull=True)
	ownership_filter = []
	for i in list(ownership):
		temp = {}
		temp['id'] = i
		temp['label'] = ownership_wiki[i]
		temp['value'] = ownership_wiki[i]
		temp['total_count'] = colleges.filter(ownership=i).exclude(id=college_id).count()
		ownership_filter.append(temp)
	return ownership_filter


def college_affiliated_filter_helper(college_id, college_status,ownership,stream,**kwargs):
	cache_key = f"institute_{college_id}_affiliated_college_filter_{college_status}_{ownership}_{stream}"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_affiliated_filter_cache = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not college_affiliated_filter_cache:
		all_child = get_child_colleges(college_id).exclude(id=college_id)
		college_course = CollegeCourse.objects.filter(college_id__in=all_child.values_list('id', flat=True)).filter(published='published', status=1)

		filters_applied = []

		if ownership:
			all_child = all_child.filter(ownership__in=ownership)
			ownership_filter = {
				'ownership_applied':ownership
			}
			filters_applied.append(ownership_filter)
		
		if college_status:
			department_campus_colleges_id = []
			accreditation_colleges_ids = []
			total_colleges = []
			
			if set(college_status) & set([1,2]):
				if 1 in college_status:
					colleges_ids = all_child.filter(sub_entity__in=[1,2,3,4,5]).values_list('id',flat=True)
					department_campus_colleges_id += colleges_ids
				if 2 in college_status:
					colleges_ids = all_child.filter(sub_entity__in=[6]).values_list('id',flat=True)
					department_campus_colleges_id +=colleges_ids
				
			
			if set(college_status) & set([3,4,5]):
				colleges_ids = CollegeAccrediationApproval.objects.filter(value__in=college_status,status='published',accrediation_approval_type='college_approvals',college_id__in=all_child.values_list('id', flat=True)).values_list("college_id", flat=True).exclude(college__sub_entity__in = [1,2,3,4,5,6,7]).distinct()
				accreditation_colleges_ids += colleges_ids
			total_colleges = accreditation_colleges_ids+department_campus_colleges_id
			all_child = all_child.filter(id__in=total_colleges)
			college_status_filter = {
				'college_status_applied':college_status
			}
			filters_applied.append(college_status_filter)
		if stream:
			stream_filtered_colleges = college_course.filter(degree_domain__in=stream).values_list('college_id', flat=True)
			all_child = all_child.filter(id__in=stream_filtered_colleges)
			stream_filter = {
				'stream_applied':stream
			}
			filters_applied.append(stream_filter)


		college_status_filter = affiliated_count_status(all_child)
		ownership_filter = affiliated_count_ownership(all_child,college_id)
		streams_filter = affiliated_count_streams(all_child)

		context = {
			"college_status": sorted(college_status_filter, key=lambda k: k['total_count'], reverse=True),
			"stream": sorted(streams_filter, key=lambda k: k['total_count'], reverse=True),
			"ownership": sorted(ownership_filter, key=lambda k: k['total_count'], reverse=True),
			'filters_applied':filters_applied
		}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
		return context
	return college_affiliated_filter_cache

from django.db.models import Count, Case, When, IntegerField

def affiliated_count_status_v2(all_child):

	status_wiki = {
		'3': "Affiliated Colleges",
		'4': "Autonomous Colleges",
		'5': "Constituent Colleges"
	}

	counts = College.objects.filter(id__in=all_child).aggregate(
		departments=Count(Case(When(sub_entity__in=[1,2,3,4,5,7], then=1), output_field=IntegerField())),
		campus_colleges=Count(Case(When(sub_entity=6, then=1), output_field=IntegerField())),
		offshore_colleges=Count(Case(When(sub_entity=8, then=1), output_field=IntegerField()))
	)

	departments = counts["departments"]
	campus_colleges = counts["campus_colleges"]
	offshore_colleges = counts["offshore_colleges"]
  
	college_status_counts = (
		CollegeAccrediationApproval.objects
		.filter(
			value__in=[3, 4, 5],
			accrediation_approval_type='college_approvals',
			status='published',
			college_id__in=all_child
		)
		.exclude(college__sub_entity__in=[1, 2, 3, 4, 5, 6, 7, 8])
		.values("value")
		.annotate(total_count=Count("college_id", distinct=True))  # Optimized count per value
	)

	# Prepare the final list
	college_status_filter = [
		{
			"id": item["value"],
			"label": status_wiki[item["value"]],
			"value": status_wiki[item["value"]],
			"total_count": item["total_count"]
		}
		for item in college_status_counts
	]

	departments_filter = {
		'id':'2',
		'label':'Department',
		'value':'Department',
		'total_count':departments
	}

	campus_colleges_filter = {
			'id':'6',
			'label':'Campus College',
			'value':'Campus College',
			'total_count':campus_colleges
	}

	offshore_colleges_filter = {
			'id':'8',
			'label':'Offshore Campus',
			'value':'Offshore Campus',
			'total_count':offshore_colleges
	}
	college_status_filter.extend([campus_colleges_filter,departments_filter,offshore_colleges_filter])
	return college_status_filter


def affiliated_count_ownership_v2(colleges, college_id):
    ownership_wiki = {
        1: "Public/Government",
        2: "Private"
    }

    # Fetch ownership counts in a single query
    ownership_counts = (
        College.objects
        .filter(id__in=colleges)
        .exclude(ownership__isnull=True)  # Filter out NULL values early
        .values("ownership")
        .annotate(total_count=Count("id", distinct=True, filter=~Q(id=college_id)))  # Count while excluding `college_id`
    )

    # Construct the final ownership filter list
    ownership_filter = [
        {
            "id": item["ownership"],
            "label": ownership_wiki[item["ownership"]],
            "value": ownership_wiki[item["ownership"]],
            "total_count": item["total_count"]
        }
        for item in ownership_counts if item["ownership"] in ownership_wiki  # Ensure valid mapping
    ]

    return ownership_filter


def affiliated_count_streams_v2(colleges):
    
    degree_domain_counts = CollegeCourse.objects.filter(
        college_id__in=colleges, published='published', status=1
    ).exclude(degree_domain__isnull=True).values("degree_domain").annotate(total_count=Count("college_id", distinct=True))

    # Fetch all domain names in a single query
    domain_ids = [item["degree_domain"] for item in degree_domain_counts]
    domain_map = dict(Domain.objects.filter(id__in=domain_ids).values_list('id', 'name'))

    # Construct the final list
    streams_filter = [
        {
            "id": item["degree_domain"],
            "label": domain_map.get(item["degree_domain"], None),  # Handle missing domains gracefully
            "value": domain_map.get(item["degree_domain"], None),
            "total_count": item["total_count"]
        }
        for item in degree_domain_counts
	]
    return streams_filter

def college_affiliated_filter_helper_v2(college_id, college_status,ownership,stream,**kwargs):
	cache_key = f"institute_{college_id}_affiliated_college_filter_{college_status}_{ownership}_{stream}"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_affiliated_filter_cache = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not college_affiliated_filter_cache:

		def get_child_colleges_v2(college_id, **kwargs) -> set:
			"""Fetch all child colleges, including nested children, in an optimized way using set."""
			college_id = int(college_id)
			ownership = kwargs.get('ownership', None)
			sub_entity = kwargs.get('sub_entity', None)
			filter_dict_one = {
				'entity_reference':college_id, 'published':'published'
			}
			if ownership:
				filter_dict_one['ownership__in'] = ownership
			if sub_entity:
				filter_dict_one['sub_entity__in'] = sub_entity
			# Fetch direct child college IDs (Uses entity_reference_published index)
			child_ids = set(College.objects.filter(
				**filter_dict_one
			).values_list('id', flat=True))  # Convert to set early

			filter_dict_two = {
				'entity_reference__in':child_ids, 'published':'published'
			}
			if ownership:
				filter_dict_two['ownership__in'] = ownership
			if sub_entity:
				filter_dict_two['sub_entity__in'] = sub_entity
			# Fetch nested child college IDs (Uses entity_reference_published index)
			nested_child_ids = set(College.objects.filter(
				**filter_dict_two
			).values_list('id', flat=True))

			# Combine all IDs using set union (fastest way)
			all_child = child_ids | nested_child_ids | {college_id}
			return all_child

		child_college_filter = {}  
		if ownership:
			child_college_filter['ownership'] = ownership 
   
		all_child = get_child_colleges_v2(college_id, **child_college_filter)
		all_child.remove(int(college_id))
		if stream:
			stream_filtered_colleges = set(CollegeCourse.objects.filter(college_id__in=all_child, published='published', status=1, degree_domain__in=stream).values_list('college_id', flat=True))
    
		filters_applied = []
		if ownership:
			ownership_filter = {
				'ownership_applied':ownership
			}
			filters_applied.append(ownership_filter)
		
		if college_status:
			department_campus_colleges_id = set()
			accreditation_colleges_ids = set()
			total_colleges = set()
			
			if set(college_status) & set([1,2]):
				if 1 in college_status:
					child_college_filter['sub_entity'] = [1,2,3,4,5]
				if 2 in college_status:
					child_college_filter['sub_entity'] = [1,2,3,4,5,6]
				department_campus_colleges_id = get_child_colleges_v2(college_id, **child_college_filter).remove(int(college_id))
			
			if set(college_status) & set([3,4,5]):
				accreditation_colleges_ids = set(CollegeAccrediationApproval.objects.filter(value__in=college_status,status='published',accrediation_approval_type='college_approvals',college_id__in=all_child).values_list("college_id", flat=True).exclude(college__sub_entity__in = [1,2,3,4,5,6,7]))
			total_colleges = accreditation_colleges_ids | department_campus_colleges_id
			all_child = all_child & total_colleges
			college_status_filter = {
				'college_status_applied':college_status
			}
			filters_applied.append(college_status_filter)
		if stream:
			all_child = all_child & stream_filtered_colleges
			stream_filter = {
				'stream_applied':stream
			}
			filters_applied.append(stream_filter)

		college_status_filter = affiliated_count_status_v2(all_child)
		ownership_filter = affiliated_count_ownership_v2(all_child,college_id)
		streams_filter = affiliated_count_streams_v2(all_child)

		context = {
			"college_status": sorted(college_status_filter, key=lambda k: k['total_count'], reverse=True),
			"stream": sorted(streams_filter, key=lambda k: k['total_count'], reverse=True),
			"ownership": sorted(ownership_filter, key=lambda k: k['total_count'], reverse=True),
			'filters_applied':filters_applied
		}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
		return context
	return college_affiliated_filter_cache


def get_user_name_review( obj):
	if not obj['post_anonymously']:
		if obj['uid']:
			name = User.objects.filter(id=obj['uid']).first()
			try:
				if name.profile_picture:
					profile_picture = get_profile_picture_url(name.profile_picture)
				else:
					profile_picture = None
			except Exception as e:
				profile_picture = None
			context = {
				'name': name.name if name else None,
				'user_url': url_helper.url_from_user_id(name.id) if name else None,
				'profile_picture': profile_picture
			}
			return context
	return {'name': 'Anonymous'}

def get_course_name_review( obj):
	context = None
	if obj['college_course_id']:
		name = CollegeCourse.objects.filter(id=obj['college_course_id']).values('course_name', 'college_id', 'published', 'status')
		if name[0]['published'] == 'published' and name[0]['status']==1:
			url = url_helper.course_url(obj['college_course_id'], name[0]['college_id'])
			context = {
				'name': name[0]['course_name'],
				'url': url,
				'published':1
			}
		else:
			context = {
				'name': name[0]['course_name'],
				'url': None,
				'published':0
			}
	return context

def get_indivisual_review_rating_review(obj):
	indivisual = {}
	indivisual['infra_rating'] = round(int(obj['infra_rating']) / 20, 1)
	indivisual['placement_rating'] = round(int(obj['placement_rating']) / 20, 1)
	indivisual['faculty_rating'] = round(int(obj['faculty_rating']) / 20, 1)
	indivisual['affordability_rating'] = round(int(obj['affordability_rating']) / 20, 1)
	indivisual['college_life_rating'] = round(int(obj['college_life_rating']) / 20, 1)
	indivisual['overall_rating'] = round(int(obj['overall_rating']) / 20, 1)
	return indivisual

def get_review_media_review(obj):
	media = CollegeReviewMedia.objects.filter(review_id=obj['id'], status=1)
	paths = []
	for i in media:
		temp = {}
		temp['media_path'] = f'{settings.CDN_MEDIA_DIR}{i.media_path}' if i.media_type!='auth_image' else None
		paths.append(temp)
	return paths

def get_object_review(pk):
	try:
		return CollegeReview.objects.filter(college_id=pk, status=1).order_by('-added_on')
	except CollegeReview.DoesNotExist:
		
		return 

def college_review_detail_helper(college_id, verified, rating, sort_by, review_category, study_mode, degree_id, branch_id,**kwargs):
	cache_key = f"institute_{college_id}_review_detail_helper_{verified}_{rating}_{sort_by}_{review_category}_{study_mode}_{degree_id}_{branch_id}"
	flag = kwargs.get('flag') if kwargs and 'flag' in kwargs else 0
	if flag:
		cache.delete(cache_key)
	cached_review_detail_helper = cache.get(cache_key)
	if not cached_review_detail_helper:
		review_detail = get_object_review(college_id)
		count_review = review_detail.count()
		review_detail_fields = review_detail
		college_avg_parameter_rating = review_detail_fields.aggregate(Avg('infra_rating'), Avg('placement_rating'),
																	Avg('faculty_rating'),
																	Avg('affordability_rating'),
																	Avg('college_life_rating'), Avg('overall_rating'))
		if verified:
			review_detail_fields = review_detail_fields.filter(mark_status='pv')
		if isinstance(rating, list) and len(rating) and isinstance(rating[0], int):
			review_detail_fields = review_detail_fields.filter(overall_rating__lte=int(rating[0]) * 20,
															overall_rating__gte=(int(rating[0]) - 1) * 20)
		if degree_id:
			review_detail_fields = review_detail_fields.filter(college_course__degree_id__in=degree_id)
		if branch_id:
			review_detail_fields = review_detail_fields.filter(college_course__branch_id__in=branch_id)
		if study_mode:
			review_detail_fields = review_detail_fields.filter(college_course__study_mode__in=study_mode)
		degrees = review_detail_fields.annotate(degree_id=F('college_course__degree_id'),
												degree_name=F('college_course__degree__name')).filter(
			degree_id__isnull=False).values('degree_id', 'degree_name').distinct().order_by('degree_id')
		formatted_degrees = []
		formatted_branches = []
		for obj in degrees:
			formatted_degrees.append(
				{'id': obj.get('degree_id'), 'label': obj.get('degree_name'), 'value': obj.get('degree_name')})
		branches = review_detail_fields.annotate(branch_id=F('college_course__branch_id'),
												branch_name=F('college_course__branch__name')).filter(
			branch_id__isnull=False).values('branch_id', 'branch_name').distinct().order_by('branch_id')
		for obj in branches:
			formatted_branches.append(
				{'id': obj.get('branch_id'), 'label': obj.get('branch_name'), 'value': obj.get('branch_name')})
		study_mode_wiki = {
			1: "Part time",
			2: "Full time",
			3: "Distance",
			4: "Online"
		}
		study_mode_formatted = []
		study_mode_ = review_detail_fields.annotate(study_mode=F('college_course__study_mode')).filter(
			study_mode__isnull=False).values('study_mode').distinct().order_by('study_mode')
		for i in study_mode_:
			ctx = {}
			ctx['value'] = study_mode_wiki[i['study_mode']]
			ctx['label'] = study_mode_wiki[i['study_mode']]
			ctx['id'] = i['study_mode']
			study_mode_formatted.append(ctx)
		review_detail_fields = review_detail_fields.values("id", "uid", "title", "college_id", "college_course_id",
														"batch_graduation_year", "graduation_year",
														"post_anonymously", "added_on", "college_infra", "academics",
														"placements", "value_for_money", "campus_life",
														"anything_else", "mark_status", "overall_rating",
														"infra_rating", "placement_rating", "college_life_rating",
														"faculty_rating", "affordability_rating", )
		if review_category == 1:
			review_detail_fields = review_detail_fields.values("id", "uid", "title", "college_id", "college_course_id",
															"batch_graduation_year", "graduation_year",
															"post_anonymously", "added_on", "college_infra",
															"anything_else", "mark_status", "overall_rating",
															"infra_rating", "placement_rating",
															"college_life_rating", "faculty_rating",
															"affordability_rating", )
		elif review_category == 2:
			review_detail_fields = review_detail_fields.values("id", "uid", "title", "college_id", "college_course_id",
															"batch_graduation_year", "graduation_year",
															"post_anonymously", "added_on", "academics",
															"anything_else", "mark_status", "overall_rating",
															"infra_rating", "placement_rating",
															"college_life_rating", "faculty_rating",
															"affordability_rating", )
		elif review_category == 3:
			review_detail_fields = review_detail_fields.values("id", "uid", "title", "college_id", "college_course_id",
															"batch_graduation_year", "graduation_year",
															"post_anonymously", "added_on", "placements",
															"anything_else", "mark_status", "overall_rating",
															"infra_rating", "placement_rating",
															"college_life_rating", "faculty_rating",
															"affordability_rating", )
		elif review_category == 4:
			review_detail_fields = review_detail_fields.values("id", "uid", "title", "college_id", "college_course_id",
															"batch_graduation_year", "graduation_year",
															"post_anonymously", "added_on", "value_for_money",
															"anything_else", "mark_status", "overall_rating",
															"infra_rating", "placement_rating",
															"college_life_rating", "faculty_rating",
															"affordability_rating", )
		elif review_category == 5:
			review_detail_fields = review_detail_fields.values("id", "uid", "title", "college_id", "college_course_id",
															"batch_graduation_year", "graduation_year",
															"post_anonymously", "added_on", "campus_life",
															"anything_else", "mark_status", "overall_rating",
															"infra_rating", "placement_rating",
															"college_life_rating", "faculty_rating",
															"affordability_rating", )
		if sort_by == 1:
			review_detail_fields = review_detail_fields.order_by('-added_on')
		elif sort_by == 2:
			detailed_reviews = review_detail_fields.filter(college_infra__isnull=False, academics__isnull=False,
														placements__isnull=False, value_for_money__isnull=False,
														campus_life__isnull=False).exclude(
				Q(college_infra="") | Q(academics="") | Q(placements="") | Q(value_for_money="") | Q(
					campus_life="") | Q(anything_else="")).order_by('-added_on')
			# remaining_reviews = list(
			# 	review_detail_fields.exclude(id__in=detailed_reviews.values('id')).order_by('-added_on'))
			# detailed_reviews = list(detailed_reviews)
			# detailed_reviews.extend(remaining_reviews)
			review_detail_fields = detailed_reviews
		elif sort_by == 4:
			non_verified = list(review_detail_fields.exclude(mark_status='pv').order_by('-added_on').values_list('id', flat=True))
			verified = list(review_detail_fields.filter(mark_status='pv').order_by('-added_on').values_list('id', flat=True))
			verified.extend(non_verified)
   
			pk_list = [i for i in verified]
			preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(pk_list)])
			verified = review_detail_fields.filter(id__in=pk_list).order_by(preserved)
			
			review_detail_fields = verified
		
		elif sort_by == 3:
			# review_detail_fields = list(
			# 	sorted(review_detail_fields, key=lambda k: (k['vote_count'], k['added_on']), reverse=True))
			review_detail_fields = review_detail_fields.order_by('-added_on')
		
		for i in review_detail_fields:
			i['user_name'] = get_user_name_review(i)
			i['course_name'] = get_course_name_review(i)
			i['review_media'] = get_review_media_review(i)
			i['vote_count'] = CollegeReviewUserVote.objects.filter(value='1', review_id=i['id']).count()
			i['indivisual_review_rating'] = get_indivisual_review_rating_review(i)
			i.pop("overall_rating")
			i.pop("affordability_rating")
			i.pop("infra_rating")
			i.pop("placement_rating")
			i.pop("college_life_rating")
			i.pop("faculty_rating")
		

		context = {
			'review_detail_fields':review_detail_fields,
			'college_avg_parameter_rating':college_avg_parameter_rating,
			'formatted_degrees':formatted_degrees,
			'formatted_branches':formatted_branches,
			'study_mode_formatted':study_mode_formatted,
			'count_review':count_review
			}
		cache.set(cache_key,context, 1800)
		return context
	return cached_review_detail_helper

def get_placement_percentage(p_data):
		total_no_placed = total_graduating_students = 0
		try:
			for pd in p_data:
				total_no_placed = total_no_placed + int(pd['no_placed'] or 0)
				total_graduating_students = total_graduating_students + int(pd['graduating_students'] or 0)
				try:
					placement_percentage = (total_no_placed / total_graduating_students) * 100
				except ZeroDivisionError:
					placement_percentage = 0
			# placement_percentage = round(placement_percentage)
			return placement_percentage
		except Exception as e:
			return None

def get_avg_median_salary(ms_data):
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

def get_insights_data(college_id, ranking_id, year, stream_id, duration, overall_rank):
	placement_data = CollegePlacement.objects.filter(
		Q(published='published') & Q(stream=stream_id) & Q(programme=duration) & Q(year=year)).values(
		'median_salary', 'no_placed', 'graduating_students', 'college_id')
	ms_data = p_data = placement_data.filter(college_id=college_id)
	college_median_salary = get_avg_median_salary(ms_data=ms_data)
	college_placement = get_placement_percentage(p_data=p_data)
	ms_count = pp_count = count = 0
	if overall_rank:
		better_colleges = RankingUploadList.objects.filter(ranking__id=ranking_id, overall_rank__in=[str(i) for i in range(1, int(overall_rank))]).values_list(
				'college_id', flat=True)
		placement_data = placement_data.filter(college_id__in=better_colleges)
		result_set = {}
		for item in placement_data:
			if item['college_id'] in result_set:
				result_set[item['college_id']].append(item)
			else:
				result_set[item['college_id']] = [item]
		for better_college in better_colleges:
			filter = result_set[better_college] if better_college in result_set else []
			ms = get_avg_median_salary(ms_data=filter)
			if ms and ms < college_median_salary:
				ms_count += 1
			pp = get_placement_percentage(p_data=filter)
			if pp and pp < college_placement:
				pp_count += 1
			count += 1
	return [count, pp_count, ms_count]

def order_filter_list(filter_list, college):
	"""
		This method is for ordering filter_list values on the basis of course count or adm_client.
		Args:
			filter_list (list): list of placementDegree data
			college_id (str): Id to fetch college info
		Returns:
			list: filter_list
	"""
	# fetching college information from College table using college_id
	stream = None
	if college['adm_client']:
		# If college.adm_client is True
		stream = college['popular_stream']
	if stream is None:
		# If college.adm_client is False or college.adm_client is True but popular_stream column is None
		course = CollegeCourse.objects.filter(college_id=college['id'], published='published',status=1).values("degree_domain").annotate(count=Count(id)).order_by('-count').first()
		if course:
			stream = course['degree_domain']
	if stream:
		# Getting no of linked courses_id with their duration in desc order for maintaing order in filter_list
		courses_id_with_duration = CollegeCourse.objects.filter(college_id=college['id'], published='published',status=1, degree_domain=stream).values("course_duration").annotate(count=Count(id)).order_by('-count')
		index_count = 0
		for item in courses_id_with_duration:
			for i, domain in enumerate(filter_list):
				# if stream_id and duration matched with courses_id_with_duration, then swaping are performed.
				if domain['stream_id'] == stream and domain['duration'] == (item['course_duration']/12):
					if i != index_count:
						filter_list[index_count], filter_list[i] = filter_list[i], filter_list[index_count]
					index_count += 1
	return filter_list

def college_placement_overview_helper(college_id, global_stream_id, duration, graph_filter, ranking_authority,**kwargs):
	try:
		level_id_filter = kwargs.get('level_id')
		cache_key = f"institute_{college_id}_placement_overview_cache_{global_stream_id}_{duration}_{graph_filter}_{ranking_authority}"
		if level_id_filter is not None:
			cache_key = f"institute_{college_id}_placement_overview_cache_{global_stream_id}_{duration}_{graph_filter}_{ranking_authority}_{level_id_filter}"

		flag = kwargs.get('flag') if kwargs else 0
		college_detail_es_helper = CollegeDetailCachingHelper()
		cached_placement_overview_helper = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
		data_response = {}
		duration_internal = duration
		internal_stream_id=global_stream_id
		#### old and new logic for stream duration filter
		if not cached_placement_overview_helper:
			filter_list = []
			a_list = []
			data_list = PlacementDegrees.objects.filter(college_placement__college_id=college_id,college_placement__published='published').values('degree_id',
																								'degree__domain__id',
																								'degree__domain__name',
																								'college_placement__levels',
																								'college_placement__programme').annotate(
				Count('degree'))

			for li in data_list:
				if li.get('degree_id') not in a_list:
					if li.get('degree__domain__id') and li.get('college_placement__programme'):
						data_set = {
							"stream_name": li.get('degree__domain__name'),
							"stream_id": li.get('degree__domain__id'),
							"duration": li.get('college_placement__programme'),
							"level_id": li.get('college_placement__levels')
						}
						filter_list.append(data_set)
						a_list.append(li.get('degree_id'))
			filter_list = list({(v.get('stream_id'), v.get('duration')): v for v in filter_list}.values())
			college_obj = College.objects.filter(id=college_id).values('id', 'adm_client', 'popular_stream').first()
			if filter_list:
				filter_list = order_filter_list(filter_list=filter_list, college=college_obj)
			level_id_mapper = {'1':'UG', '2':'PG', '3':'Doctoral', '4':'Diploma'}
			for data in filter_list:
				if data['level_id'] in level_id_mapper:
					data['level_name']=level_id_mapper[data['level_id']]
				data['level_id'] = int(data['level_id'])
			if filter_list:
				if not duration_internal:
					duration_internal = filter_list[0].get('duration')

				if not internal_stream_id:
					internal_stream_id = filter_list[0].get('stream_id')

			current_year = datetime.today().year
			year_duration = [current_year, current_year-1, current_year-2]
			if level_id_filter is not None:
				college_placement_data = CollegePlacement.objects.filter(Q(college_id=college_id) & Q(published='published')& Q(levels=level_id_filter), year__in = year_duration)
			else:
				college_placement_data = CollegePlacement.objects.filter(Q(college_id=college_id) & Q(published='published'), year__in = year_duration)
			if college_placement_data:
				college_placement_data = CollegePlacement.objects.filter(Q(college_id=college_id) & Q(published='published'))
			placement_data = college_placement_data.values('year', 'stream', 'stream__name', 'programme', 'no_placed',
														'max_salary_dom', 'median_salary',
														'intake_students', 'student_count_hs', 'admitted_students',
														'graduating_students', 'college_id', 'levels').order_by('year')

			#### for placement description section
			placement_detail = CollegeAdmissionDetails.objects.filter(college=college_id,plc_status=1).values('placements')
			if placement_detail and placement_detail[0]['placements']:
				heading_list = []
				placement_text = placement_detail[0]['placements']
				soup = BeautifulSoup(placement_text, 'html.parser')
				tags = soup.find_all(['h2', 'h3'])
				for tag in tags:
					updated_id = tag.get_text().replace(' ', '_')
					tag['id'] = updated_id
					heading_list.append({
					'tag': tag.name,
					'id': tag.get_text()
					})
				data_response['placements'] = str(soup)
				data_response['header_list'] = heading_list
			else:
				data_response['placements'] = ""

			##### for placement stats section
			distinct_placement_table_data = college_placement_data.distinct().values('stream', 'programme')

			if not internal_stream_id:
				internal_stream_id = college_obj['popular_stream']

				distinct_placement_table_datas = None
				if internal_stream_id:
					distinct_placement_table_datas = distinct_placement_table_data.filter(stream=internal_stream_id)

				if distinct_placement_table_datas is None:
					course = CollegeCourse.objects.filter(college_id=college_id, published='published', status=1).values("degree_domain").annotate(count=Count(id)).order_by('-count')
					for item in course:
						domain = DegreeDomain.objects.filter(id = item['degree_domain']).values('domain_id').first()
						if domain:
							distinct_placement_table_datas = distinct_placement_table_data.filter(stream=domain['domain_id']).first()

							if distinct_placement_table_datas:
								internal_stream_id = distinct_placement_table_datas['stream']
								break

				duration_internal = college_placement_data.filter(stream_id=internal_stream_id).values("programme").annotate(count=Count(id)).order_by('-count').first() if internal_stream_id else None
				duration_internal = duration_internal['programme'] if duration_internal and duration_internal['programme'] else None

				distinct_placement_table_datas = distinct_placement_table_data.filter(programme=duration_internal)

			else:
				if internal_stream_id:
					distinct_placement_table_data = distinct_placement_table_data.filter(stream=internal_stream_id)

					if duration_internal:
						distinct_placement_table_data = distinct_placement_table_data.filter(programme=duration_internal)
	  
   			#####  for placemet stats section
			stats_details = []
			data_stats = {}
			for table_data in filter_list:
				if table_data.get('stream_id') is not None:
					intake_students = admitted_students = graduating_students = no_placed = student_count_hs = median_salary = max_salary_dom = avg = 0
					for data in placement_data:
						if table_data.get('duration') == data.get('programme') and data.get('stream') == table_data.get(
								'stream_id') and data.get('programme') and data.get('stream'):
							if data.get('no_placed') or data.get('median_salary') or data.get('intake_students') or data.get('student_count_hs') or data.get('admitted_students') or data.get('graduating_students'):
								college_courses_count = CollegeCourse.objects.filter(college_id=data.get("college_id"), degree_domain=data.get("stream"), published='published', status=1, credential__in=[None, 0, 1]).count()
								try:
									placement_percent_row = round(((int(data.get('no_placed') or 0))/((int(data.get('graduating_students') or 0)) - (int(data.get('student_count_hs') or 0) )))*100,2)
								except:
									placement_percent_row = 0
								level_id = data['levels']
								if level_id in level_id_mapper:
									level_name = level_id_mapper[level_id]
								data_stats = {
									'stream_id': data.get('stream'),
									'stream_name': data.get('stream__name'),
									'duration': data.get('programme'),
									'level_id': int(level_id),
									'level_name': level_name,
									'no_placed': int(data.get('no_placed') or 0) + no_placed,
									'median_salary': int(data.get('median_salary') or 0) + median_salary,
									'intake_students': int(data.get('intake_students') or 0) + intake_students,
									'student_count_hs': int(data.get('student_count_hs') or 0) + student_count_hs,
									'admitted_students': int(data.get('admitted_students') or 0) + admitted_students,
									'graduating_students': int(data.get('graduating_students') or 0) + graduating_students,
									'placement_percentage': placement_percent_row,
									# 'placement_percentage': round(((int(data.get('no_placed') or 0))/((int(data.get('graduating_students') or 0)) - (int(data.get('student_count_hs') or 0) )))*100,2),
									'college_courses_count':college_courses_count
								}
								stats_details.append(data_stats)
								
			if college_obj['popular_stream']:
				stats_details1 = []
				stats_details_popular = list(filter(lambda obj : obj.get('stream_id') == college_obj['popular_stream'], stats_details))
				stats_details_not_popular = list(filter(lambda obj : obj.get('stream_id') != college_obj['popular_stream'], stats_details))
				for i in stats_details_popular:
					stats_details1.append(i)
				for j in stats_details_not_popular:
					stats_details1.append(j)
				stats_details = stats_details1
			else:
				stats_details = sorted(stats_details, key=lambda x: x.get('college_courses_count'), reverse=True)
			
			data_response['placement_table_data'] = list(
				{(v.get('stream_id'), v.get('duration')): v for v in stats_details}.values())
			data_response['placement_table_data'] = list(filter(None,data_response['placement_table_data']))
			#####  for placemet graph section
			if duration_internal and internal_stream_id:
				total_fees_avg = FeesBifurcation.objects.filter(college_course__degree_domain=internal_stream_id,
																college_course__course_duration=int(duration_internal) * 12,
																college_course__college_id=college_id, college_course__status=1,
																college_course__published='published', category='gn') \
					.aggregate(Avg('total_fees'))['total_fees__avg']
			else:
				total_fees_avg = None
			if level_id_filter is not None:
				college_placement_data = college_placement_data.filter(levels=level_id_filter)
			placement_graph_data = college_placement_data.values('year', 'median_salary', 'no_placed',
																'graduating_students', 'max_salary_dom','student_count_hs').order_by('year')

			dis_year =list(placement_graph_data.distinct().values_list('year',flat=True))
			dis_year.reverse()
			dis_year = dis_year[:5]
			dis_year.reverse()

			if internal_stream_id:
				placement_graph_data = placement_graph_data.filter(stream=internal_stream_id)

				if duration_internal:
					placement_graph_data = placement_graph_data.filter(programme=duration_internal)

			# todays_date = date.today()
			# currentYear = todays_date.year
			# yearList = [currentYear -1, currentYear, currentYear + 1]
			graphDataList = []
			graph_filter_list = []
			# if len(dis_year) > 2 and dis_year[-1] in yearList:
			data_dict = { 0:[],1:[],2:[],3:[] }
			if len(dis_year) > 2 :	
				
				for year in dis_year:
					median_salary = max_salary_dom = total_no_placed = total_graduating_students = avg = 0
					
					for data in placement_graph_data:
						if data['year'] == year:

						#### placement_percentage graph data
							# total_no_placed = total_no_placed + int(data.get('no_placed') or 0)
							# total_graduating_students = total_graduating_students + int(data.get('graduating_students') or 0) - int(data.get('student_count_hs') or 0)
							try:
								# placement_percentage = (total_no_placed / total_graduating_students) * 100
								placement_percentage = round(((int(data.get('no_placed') or 0))/((int(data.get('graduating_students') or 0)) - (int(data.get('student_count_hs') or 0) )))*100,2)
							except ZeroDivisionError:
								placement_percentage = 0

						#### median_salary_avg graph data
							if data['median_salary'] != None:
								median_salary = median_salary + int(data['median_salary'] or 0)
								avg += 1
							try:
								median_salary_avg= round(median_salary / avg)
							except ZeroDivisionError:
								median_salary_avg = 0

						#### roi graph data
							try:
								roi = int(total_fees_avg or 0) / (round(median_salary / avg) - ((40 / 100) * median_salary_avg))
							except ZeroDivisionError:
								roi = 0

						#### max_salary_dom graph data
							temp = int(data['max_salary_dom'] or 0)
							if max_salary_dom < temp:
								max_salary_dom = temp
							else:
								max_salary_dom = max_salary_dom

						#### append data to dict
							data_dict[0].append(
								{'year':data['year'],'placement_graph_value':round(placement_percentage)}
								)
							data_dict[1].append(
								{'year':data['year'],'placement_graph_value':median_salary_avg}
								)
							data_dict[2].append(
								{'year':data['year'],'placement_graph_value':roi}
								)
							data_dict[3].append(
								{'year':data['year'],'placement_graph_value':max_salary_dom}
								)

			filterToShow = [0,1,2,3]
			for value in filterToShow:
				graph_data_value = data_dict.get(value)

				while len(graph_data_value) > 0:
					if round(graph_data_value[0]['placement_graph_value']) == int(0):
						graph_data_value.remove(graph_data_value[0])
					else:
						break

				while len(graph_data_value) > 0:
					if round(graph_data_value[-1]['placement_graph_value']) == int(0):
						graph_data_value.pop()
					else:
						break

				if len(graph_data_value) >= 3:
					graph_filter_list.append(value)

			graph_filter_list = list(set(graph_filter_list))

			if graph_filter in  ['null',None] and len(graph_filter_list):
				graph_filter = graph_filter_list[0]        

			if graph_filter in [0,1,2,3,'0','1','2','3','4']:
				graph_data_value = data_dict.get(int(graph_filter))

				# while len(graph_data_value) > 0:
				#     if round(graph_data_value[0]['placement_graph_value']) == int(0):
				#         graph_data_value.remove(graph_data_value[0])
				#     else:
				#         break

				# while len(graph_data_value) > 0:
				#     if graph_data_value[-1]['placement_graph_value'] == int(0):
				#         graph_data_value.pop()
				#     else:
				#         break

				if len(graph_data_value) < 3:
					graph_data_value = []

			graphDataList = list({v.get('year'): v for v in graph_data_value}.values())
			graph_filter_list = list(set(graph_filter_list))

			data_response['graph_filter_list'] = graph_filter_list if len(graphDataList) >= 3 else []
			data_response['placement_graph_data'] = graphDataList if len(graphDataList) >= 3 else []
		
		####    old logic   ####
			# dis_year = placement_graph_data.distinct().values('year')
			# if internal_stream_id:
			#     placement_graph_data = placement_graph_data.filter(stream=internal_stream_id)

			#     if duration_internal:
			#         placement_graph_data = placement_graph_data.filter(programme=duration_internal)

			# graph_filter_list = []
			# data_dict = { 0:[],1:[],2:[],3:[] }
			# if len(dis_year) >2:
			#     for years in dis_year:
			#         median_salary = max_salary_dom = total_no_placed = total_graduating_students = avg = 0
			#         for pd in placement_graph_data:
			#             if years.get('year') == pd['year']:
			#                 total_no_placed = total_no_placed + int(pd['no_placed'] or 0)
			#                 total_graduating_students = total_graduating_students + int(pd['graduating_students'] or 0)

			#                 try:
			#                     placement_percentage = (total_no_placed / total_graduating_students) * 100
			#                 except ZeroDivisionError:
			#                     placement_percentage = 0

			#                 temp = int(pd['max_salary_dom'] or 0)
			#                 if max_salary_dom < temp:
			#                     max_salary_dom = temp
			#                 else:
			#                     max_salary_dom = max_salary_dom

			#                 if pd['median_salary'] != None:
			#                     median_salary = median_salary + int(pd['median_salary'] or 0)
			#                     avg += 1
			#                 try:
			#                     median_salary_avg= round(median_salary / avg)
			#                 except ZeroDivisionError:
			#                     median_salary_avg = 0
			#                 try:
			#                     roi = int(total_fees_avg or 0) / (round(median_salary / avg) - ((40 / 100) * median_salary_avg))
			#                 except ZeroDivisionError:
			#                     roi = 0
							
			#                 if round(placement_percentage) not in [0,0.0,'',None,'null']:
			#                     graph_filter_list.append(0)
							
			#                 if round(median_salary / avg) not in [0,0.0,'',None,'null']:
			#                     graph_filter_list.append(1)
							
			#                 if roi not in [0,0.0,'',None,'null']:
			#                     graph_filter_list.append(2)
							
			#                 if max_salary_dom not in [0,0.0,'',None,'null']:
			#                     graph_filter_list.append(3)

			#                 if graph_filter in [0,1,2,3,None]:
			#                     data_dict[0].append({'year':pd['year'],'placement_graph_value':round(placement_percentage)})
			#                     data_dict[1].append({'year':pd['year'],'placement_graph_value':median_salary_avg})
			#                     data_dict[2].append({'year':pd['year'],'placement_graph_value':roi})
			#                     data_dict[3].append({'year':pd['year'],'placement_graph_value':max_salary_dom})
			#                 else:
			#                     context = {'filter_error': "No such filter"}
			#                     return context

			# data_response['graph_filter_list'] = list(set(graph_filter_list))
			# if graph_filter and len(dis_year):
			#     data_response['placement_graph_data'] = data_dict.get(graph_filter)
			# elif len(graph_filter_list):
			#     data_response['placement_graph_data'] = data_dict.get(list(set(graph_filter_list))[0])
			# else:
			#     data_response['placement_graph_data'] = None                               

			#####  for placemet_percentage insight
			insight_data_response = {}
			college_placement = college_placement_data.filter(stream=internal_stream_id, programme=duration_internal)
			max_year = college_placement.aggregate(Max('year'))['year__max']
			insight_data_response['insight_1'] = {}
			insight_data_response['insight_2'] = {}
			if college_placement.filter(year=max_year).exists():
				placement_insight_latest = get_placement_percentage(
					p_data=college_placement.filter(year=max_year).values('no_placed', 'graduating_students'))
				median_salary_insight_latest = get_avg_median_salary(
					ms_data=college_placement.filter(year=max_year).values('median_salary'))

				if college_placement.filter(year=max_year - 1).exists():
					placement_insight_old = get_placement_percentage(
						p_data=college_placement.filter(year=max_year - 1).values('no_placed', 'graduating_students'))
					median_salary_insight_old = get_avg_median_salary(
						ms_data=college_placement.filter(year=max_year - 1).values('median_salary'))

					placement_percentage_diff = placement_insight_latest - placement_insight_old
					median_salary_diff = median_salary_insight_latest - median_salary_insight_old

					if median_salary_diff > 0:
						median_salary_status = 'increased'
					elif median_salary_diff < 0:
						median_salary_status = 'decreased'
					else:
						median_salary_status = 'no_changes'
					try:
						ms_diff_in_percentage = round((abs(median_salary_insight_old - median_salary_insight_latest) / median_salary_insight_latest) * 100,2)
					except ZeroDivisionError:
						ms_diff_in_percentage = 0

					if placement_percentage_diff > 0:
						percentage_status = 'increased'
					elif placement_percentage_diff < 0:
						percentage_status = 'decreased'
					else:
						percentage_status = 'no_changes'
					try:
						pp_diff_in_percentage = (abs(placement_insight_old - placement_insight_latest) / placement_insight_latest) * 100
					except ZeroDivisionError:
						pp_diff_in_percentage = 0

					insight_data_response['insight_1'] = {
						"percentage_status": percentage_status,
						"placement_percentage_diff": abs(placement_percentage_diff),
						"diff_in_percentage": str(round(pp_diff_in_percentage, 2)) + " %",
					}
					insight_data_response['insight_2'] = {
						"median_salary_status": median_salary_status,
						"median_salary_diff": abs(median_salary_diff),
						"diff_in_percentage": str(ms_diff_in_percentage) + " %",
					}

			#####  for median_salary insight
			rankikg_upload_data = RankingUploadList.objects.filter(college=college_id)
			rank_id = rankikg_upload_data.filter(ranking__ranking_authority=ranking_authority).values('ranking__id',
																									'ranking__ranking_authority',
																									'ranking__ranking_stream',
																									'ranking__ranking_entity').annotate(
				Max('ranking__year')).annotate(Max('ranking__id'))
			overall_ranks = dict(RankingUploadList.objects.filter(college=college_id, ranking__id__in=[ i.get('ranking__id__max') for i in rank_id],
																ranking__ranking_stream=internal_stream_id).values_list('ranking__id', 'overall_rank'))
			rank_id = rank_id.order_by("ranking__id")
			for i in rank_id:
				# overall_rank = RankingUploadList.objects.filter(college=college_id, ranking__id=i.get('ranking__id__max'),
																# ranking__ranking_stream=internal_stream_id).values('overall_rank')

				if i.get('ranking__id__max') in overall_ranks:
					overall_rank = overall_ranks[i.get('ranking__id__max')]
				else:
					overall_rank = None

				placement_insight = get_insights_data(college_id=college_id, ranking_id=i.get('ranking__id__max'),
														year=max_year, stream_id=internal_stream_id, duration=duration_internal,
														overall_rank=overall_rank)
				insight_data_response['insight_3'] = {
					"better_college_count": placement_insight[0],
					"placement_better_from": placement_insight[1]
				}
				insight_data_response['insight_4'] = {
					"better_college_count": placement_insight[0],
					"median_salary_better_from": placement_insight[2]
				}

				try:
					domain = Domain.objects.filter(id=i.get('ranking__ranking_stream')).values('name', 'id')
				except:
					domain = None
				insight_data_response['insight_domain'] = list(domain.values('name','id'))

				college_ranking = rankikg_upload_data.filter(ranking_id=i.get('ranking__id')).values('id',
																									'ranking__id',
																									'ranking__year',
																									'overall_rank',
																									'ranking__ranking_authority',
																									'ranking__nirf_stream',
																									'ranking__ranking_stream')
				insight_data_response['college_ranking'] = college_ranking[0]
			data_response['insights'] = insight_data_response
			context = {
				'data_response':data_response,
				'filter_list':filter_list,
				'latest_year':max_year
				}
			college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
			return context
		return cached_placement_overview_helper
	except Exception as e:
		print(f'{e}')


def client_college_helper(domain_id,**kwargs):
	cache_key = f"client_college_domain_{domain_id}"
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_client_colleges = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	
	if cached_client_colleges:
		cached_client_colleges = cached_client_colleges.get('data')

	if not cached_client_colleges:
		ownership_wiki = {
			1: "Public/Government",
			2: "Private"
			}
		fetch_colleges_on_domain = ClientCollegeBrochure.objects.filter(domain=domain_id).values('college__name',
																								 'college',
																								 'microsite_link',
																								 'college__ownership',
																								 'college__location__loc_string',
																								 'college__location__state__name')
		college_ids = [i['college'] for i in fetch_colleges_on_domain]
		college_course_count = CollegeCourse.objects.filter(college_id__in=college_ids).values('college_id').annotate(course_count=Count('id'))
		for i in fetch_colleges_on_domain:
			i['ownershi_name'] = ownership_wiki[i["college__ownership"]]
			for j in college_course_count:
				if j['college_id']==i['college']:
					i['course_count']=j['course_count']

		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,fetch_colleges_on_domain)
		return fetch_colleges_on_domain
	return cached_client_colleges


def course_detail_articles_helper(course_id,**kwargs):
	cache_key = f'course_{course_id}_articles'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	course_detail_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	
	if not course_detail_cached:
		course = CollegeCourse.objects.filter(id=course_id, published='published', status=1)
		context = {}
		branch = course[0].branch_id
		article_ids = ArticleEntities.objects.filter(relate_to='branch', entity_id=branch).values('article_id')
		articles = Article.objects.filter(alias_type='courses-certifications', status='published').values('id',
																										  'page_title',
																										  'article_image',
																										  'updated').order_by(
			'-updated')

		featured_articles = articles.filter(featured=1)
		articles = articles[:10]
		featured_articles = featured_articles[:10]
		
		for i in articles:
			i['article_url'] = url_helper.article_url(i['id'])
			i['article_image'] = f"{settings.CDN_MEDIA_DIR}{i['article_image']}"
		context['important_articles'] = list(articles)
		context['latest_articles'] = list(articles)
		
		for i in featured_articles:
			i['article_url'] = url_helper.article_url(i['id'])
			i['article_image'] = f"{settings.CDN_MEDIA_DIR}{i['article_image']}"
		context['popular_articles'] = list(featured_articles)
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
		return context
	return course_detail_cached

def course_detail_articles_helper_v2(course_id,**kwargs):
	cache_key = f'course_{course_id}_articles'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	course_detail_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	
	if not course_detail_cached:
		branch_id = CollegeCourse.objects.filter(id=course_id, published='published', status=1).values_list('branch_id', flat=True).first()
		context = {}
		if not branch_id:
			return context
		article_queryset = ArticleEntities.objects.filter(relate_to='branch', entity_id=branch_id, article__alias_type='courses-certifications', article__status='published').select_related('article').values('article_id', 'article__page_title',
																										  'article__article_image', 'article__featured',
																										  'article__updated').order_by('-article__updated')
		# article_queryset = Article.objects.filter(alias_type='courses-certifications', status='published').values('id',
		# 																								  'page_title',
		# 																								  'article_image',
		# 																								  'updated').order_by(
		# 	'-updated')
  
		featured_articles = []
		latest_articles = []
		featured_count = 0
		latest_count = 0

		for article in article_queryset:
			if article['article__featured'] and featured_count < 10:
				featured_articles.append(article)
				featured_count += 1
			if latest_count < 10:
				latest_articles.append(article)
				latest_count += 1
			if featured_count >= 10 and latest_count >= 10:
				break

		# featured_articles = article_queryset.filter(featured=1)
		# latest_articles = article_queryset[:10]
		# featured_articles = featured_articles[:10]
  
		all_articles = list(latest_articles) + list(featured_articles)
		article_source = [f'article/{article["article_id"]}' for article in all_articles]
		# article_source = [f'article/{article["id"]}' for article in all_articles]
		article_url_source = dict(UrlAlias.objects.filter(source__in=article_source).values_list('source', 'alias'))
		temp_latest_articles = copy.deepcopy(latest_articles)
		for article in temp_latest_articles:
			article_id = article.pop('article_id')
			article_image = article.pop('article__article_image')
			article_alias = article_url_source.get(f"article/{article_id}")
			article['id'] = article_id
			article['page_title'] = article.pop('article__page_title')
			article['updated'] = article.pop('article__updated')
			article['article_url'] = f'https://www.careers360.com/{article_alias}' if article_alias else None
			article['article_image'] =  f"{settings.CDN_MEDIA_DIR}{article_image}"
			article.pop('article__featured')
			# article_image = article.pop('article_image')
			# article_alias = article_url_source.get(f"article/{article['id']}")
			# article['article_url'] = f'https://www.careers360.com/{article_alias}' if article_alias else None
			# article['article_image'] =  f"{settings.CDN_MEDIA_DIR}{article_image}"
			
		temp_featured_articles = copy.deepcopy(featured_articles)
		for article in temp_featured_articles:
			article_id = article.pop('article_id')
			article_image = article.pop('article__article_image')
			article_alias = article_url_source.get(f"article/{article_id}")
			article['id'] = article_id
			article['page_title'] = article.pop('article__page_title')
			article['updated'] = article.pop('article__updated')
			article['article_url'] = f'https://www.careers360.com/{article_alias}' if article_alias else None
			article['article_image'] =  f"{settings.CDN_MEDIA_DIR}{article_image}"
			article.pop('article__featured')
			# article_image = article.pop('article_image')
			# article_alias = article_url_source.get(f"article/{article['id']}")
			# article['article_url'] = f'https://www.careers360.com/{article_alias}' if article_alias else None
			# article['article_image'] =  f"{settings.CDN_MEDIA_DIR}{article_image}"
   
		context['important_articles'] = list(temp_latest_articles)
		context['latest_articles'] = list(temp_latest_articles)
		context['popular_articles'] = list(temp_featured_articles)

		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
		return context
	return course_detail_cached

def cutoff_filter_helper(request_data,college_id,page_domain='www.careers360.com',**kwargs):
	context = {}
	cached_category_of_admission_id = request_data.get('category_of_admission_id', '0')
	cached_caste_id = request_data.get('caste_id', '0')
	cached_counselling_id = request_data.get('counselling_id', '0')
	cached_exam_id = request_data.get('exam_sub_exam_id', '0')
	cached_gender = request_data.get('gender_id', '0')
	cache_key = f"institute_{college_id}_cutoff_filter_{cached_category_of_admission_id}_{cached_caste_id}_{cached_counselling_id}_{cached_exam_id}_{cached_gender}"
	flag = kwargs.get('flag') if kwargs else 0
	if flag:
		cache.delete(cache_key)
	cutoff_filter_cached = cache.get(cache_key)
	if not cutoff_filter_cached:
		type_of_entity = list(College.objects.filter(id=college_id).values("type_of_entity", "sub_entity", "name", "short_name", "published"))
		context['college_name'] = type_of_entity[0]["name"]
		context['published'] = type_of_entity[0]["published"]
		
		if type_of_entity[0]["short_name"]:
			context['college_short_name'] = type_of_entity[0]["short_name"]

		filtered_college_id = request_data.get('college_id') if request_data.get('college_id') else college_id
		filtered_college = College.objects.filter(id=filtered_college_id).values("name", "short_name")

		exam_count = CPCutoffFinal.objects.filter(college_id=college_id).exclude(exam_sub_exam_id=48).values_list('exam_sub_exam_id').distinct().count()
		
		if exam_count == 0:
			message = {'message':"Cutoff does not exists 3"}
			return message


		if len(filtered_college) > 0:
			context['filtered_college_id'] = filtered_college_id
			context['filtered_college_name'] = filtered_college[0]["short_name"] if filtered_college[0]["short_name"] else \
			filtered_college[0]["name"]
		else:
			message = {'message':"Cutoff does not exists 4"}
			return message


		while True:
			try:
				form = CollegeCutoffForm(initial=request_data, c_id=college_id)
			except Exception as e:
				print("Exception", e)
				message = {'message':"Cutoff does not exists 5"}
				return message
			
			append_get_params = False
			
			for field in form:
				if field.initial and str(field.initial) != request_data.get(field.name, ''):
					append_get_params = True
					request_data[field.name] = str(field.initial)
			
			if not append_get_params:
				break

		filter_data = dict(filter(lambda key_val: key_val[0] in ('college_id', 'exam_sub_exam_id', 'counselling_id','category_of_admission_id', 'caste_id') and key_val[1], request_data.items()))
		filter_data['year'] = form.max_year
		course_choices = list(CollegeCourse.objects.filter(id__in=CPCutoffFinal.objects.filter(**filter_data).values_list('college_course_id', flat=True).distinct(), published="published").values('id', 'course_name').order_by('course_name'))
		for i in course_choices:
			course_url = url_helper.course_url(i['id'],college_id=college_id)
			if course_url and page_domain:
				i['course_url'] = 'https://' + page_domain + '/' + course_url
			else:
				i['course_url'] = ''
		context['preferred_courses'] = [{'id':'', 'course_name':'Select Preferred Course','course_url':None},] + course_choices


		category_of_admission_id = request_data.get('category_of_admission_id', '')
		caste_id = request_data.get('caste_id', '')
		counselling_id = request_data.get('counselling_id', '0')
		exam_id = request_data.get('exam_sub_exam_id', '0')

		extra_and_query = """ WHERE (pastoral_group_id = 5 OR pastoral_group_id IS NULL OR pastoral_group_id = "") 
		AND (sub_caste_id = 23 OR sub_caste_id IS NULL OR sub_caste_id = "")
		AND (geography_migrant_id = 2 OR geography_migrant_id IS NULL OR geography_migrant_id = "")
		AND (disability_id = 2 OR disability_id IS NULL OR disability_id = "")"""
		for field in form:
			if field.initial and field.name != 'category_of_admission_id':
				extra_and_query = extra_and_query + ' AND ' + field.name + ' = ' + str(field.initial)
		
		cutoff_data = {}
		final_list_of_tuples = []
		course_data_query = """SELECT college_course_id, GROUP_CONCAT(
				DISTINCT Concat_Ws('=',
				COALESCE(
					CASE 
						WHEN category_of_admission_id='1' THEN '1'
						WHEN category_of_admission_id='2' THEN '2'
						WHEN category_of_admission_id='3' THEN '3'
						ELSE ''
					END, ''), 
				COALESCE(
					CASE 
						WHEN caste_id='2' THEN '2'
						WHEN caste_id='3' THEN '3'
						WHEN caste_id='4' THEN '4'
						WHEN caste_id='5' THEN '5'
						ELSE ''
					END, ''), 
				COALESCE(round_wise_opening_cutoff, ''), 
				COALESCE(final_cutoff, ''), 
				COALESCE(year, ''), 
				COALESCE(process_type, ''), 
				COALESCE(rank_type, ''),
				COALESCE(
					CASE 
						WHEN gender_id='1' THEN '1'
						WHEN gender_id='2' THEN '2'
						ELSE ''
					END, ''))
				) group_concat 
				FROM `cp_cutoff_final` 
				{} 
				group by college_course_id"""
		context['year_wise_rank_process_type_scale'] = {}
		max_scale = '0'
		max_scale_2 = '0'
		total_years = []
		extra_queries = []

		if category_of_admission_id:
			category_of_admission_choices = sorted(form.fields['category_of_admission_id'].choices,
												   key=lambda x: -1 if x[0] == int(category_of_admission_id) else 0)
			filter_data = dict(filter(
				lambda key_val: key_val[0] in ('college_id', 'exam_sub_exam_id', 'counselling_id') and key_val[1], request_data.items()))
			for admission_category in category_of_admission_choices:
				if not admission_category or not admission_category[0]:
					continue
				caste_ids = tuple(CPCutoffFinal.objects.filter(
					caste_id__in=('2', '3', '4', '5'), category_of_admission_id=admission_category[0],
					**filter_data).values_list('caste_id', flat=True).distinct())
				query = extra_and_query + F" AND category_of_admission_id = {admission_category[0]}"
				if caste_ids:
					query = query + F" AND caste_id IN ({', '.join(caste_ids)})"
				extra_queries.append(query)
		else:
			extra_queries.append(extra_and_query)


		while extra_queries:
			course_wise_data = get_data_from_django(course_data_query.format(extra_queries.pop(0)), [])
			course_wise_data = list(filter(lambda course: CollegeCourse.objects.filter(id=course.get('college_course_id'), published="published").exists(), course_wise_data))
			for row in course_wise_data:
				values_tuple_list = [tuple(val.split('=')) for val in row['group_concat'].split(',')]
				last_two_years = list(sorted(set(val[4] for val in values_tuple_list if len(val)>4), reverse=True))[:2]
				category_of_admissions = list(set(val[0] for val in values_tuple_list))
				course = CollegeCourse.objects.get(pk=row['college_course_id']).course_name if CollegeCourse.objects.filter(pk=row['college_course_id']).exists() else ''
				for i, year in enumerate(last_two_years):
					rows_for_year = list(val for val in values_tuple_list if len(val)>4 and val[4] == year)
					if len(rows_for_year) > 0:
						# if process type is different for years, max_value will be also different
						if len(total_years) > 0 and rows_for_year[0][5].lower() != \
								context['year_wise_rank_process_type_scale'][total_years[0]][0]:
							max_scale_2 = max(rows_for_year, default=('', '', '', '', ''), key=lambda x: x[3])[3] if \
								max(rows_for_year, default=('', '', '', '', ''), key=lambda x: x[3])[3] and float(
									max(rows_for_year, default=('', '', '', '', ''), key=lambda x: x[3])[3]) > float(
									max_scale_2) else max_scale_2

							context['year_wise_rank_process_type_scale'][year] = [rows_for_year[0][5].lower(),
																				  rows_for_year[0][6],
																				  float(max_scale_2) * 1.75 if
																				  rows_for_year[0][
																					  5].lower() != 'rank' else max_scale_2]
						else:
							max_scale = max(rows_for_year, default=('', '', '', '', ''), key=lambda x: x[3])[3] if \
								max(rows_for_year, default=('', '', '', '', ''), key=lambda x: x[3])[3] and float(
									max(rows_for_year, default=('', '', '', '', ''), key=lambda x: x[3])[3]) > float(
									max_scale) else max_scale
							context['year_wise_rank_process_type_scale'][year] = [rows_for_year[0][5].lower(),
																				  rows_for_year[0][6],
																				  float(max_scale) * 1.75 if
																				  rows_for_year[0][
																					  5].lower() != 'rank' else max_scale]

						if year not in total_years:
							total_years.append(year)

					rows_for_year = list(val for val in values_tuple_list if len(val) > 4 and val[4] == year)
					
					if i != 0:
						#FIXED : Major Bug , Sending None instead of [''] when we dont have category_of_admission_id
						#Refactor the entire code TODO
						if category_of_admission_id:
							temp_category_of_admissions = [category_of_admission_id]
						else:
							temp_category_of_admissions = ['']
					else:
						temp_category_of_admissions = category_of_admissions
					

					for category_of_admission in temp_category_of_admissions:
						rows_for_category_of_admission = list(
							val for val in rows_for_year if val[0] == category_of_admission)
						if rows_for_category_of_admission:
							adm_category = rows_for_category_of_admission[0][5]
							category_wise_data = {}
							count=1
							for t in rows_for_category_of_admission:
								if len(t)>=8:
									category_wise_data.setdefault(F"{t[0]}-{t[1]}-{t[7]}", []).append(t)
							for k, values in category_wise_data.items():
								if not values:
									continue
								min_cutoff = list(
									min(values, key=lambda tup: float(tup[3]))) if \
									adm_category and values[0][5].lower() in ('rank', 'percentage') else list(
									max(values, key=lambda tup: float(tup[3])))
								opening_min_cutoff1 = list(
									min(values, key=lambda tup: float(tup[2]))) if \
									adm_category and values[0][5].lower() in ('rank', 'percentage') else list(
									max(values, key=lambda tup: float(tup[2])))
								min_cutoff[2] = round(float(opening_min_cutoff1[2]), 2) if not (
									float(opening_min_cutoff1[2])).is_integer() else opening_min_cutoff1[2]
								min_cutoff[3] = round(float(min_cutoff[3]), 2) if not (
									float(min_cutoff[2])).is_integer() else min_cutoff[3]
								min_cutoff[0] = CPAdmissionCategory.objects.get(pk=min_cutoff[0]).description if min_cutoff[0] and CPAdmissionCategory.objects.filter(
									pk=min_cutoff[0]).exists() else min_cutoff[0]
								min_cutoff[1] = CPCaste.objects.get(pk=min_cutoff[1]).name if min_cutoff[1] and CPCaste.objects.filter(
									pk=min_cutoff[1]).exists() else min_cutoff[1]
								if min_cutoff[7] and CPGender.objects.filter(id=min_cutoff[7]).exists():
									min_cutoff[7] = CPGender.objects.get(id=min_cutoff[7]).name
								min_cutoff.append(bool(len(last_two_years) == 1))
								min_cutoff.append(row['college_course_id'])
								cutoff_data.setdefault(course, []).append(tuple(min_cutoff))
								final_list_of_tuples.append(tuple(min_cutoff))

		year_wise_process_type = context['year_wise_rank_process_type_scale']
		years = list(year_wise_process_type.keys())
		exam_choices = form.fields['exam_sub_exam_id'].choices
		exam_name = list(filter(lambda x: x[0] == int(exam_id), exam_choices))[0][1]
		context['exam_name'] = exam_name
		context['counselling_name'] = dict(form.fields['counselling_id'].choices).get(int(counselling_id))
		show_category_text = ' '
		if (exam_id == '2' and counselling_id == '548') or (exam_id == '3' and counselling_id == '548') or (
				exam_id == '36' and counselling_id == '548'):
			show_category_text = ' Category '

		if year_wise_process_type:
			process_type1, rank_type1 = year_wise_process_type[years[0]][0].lower(), year_wise_process_type[years[0]][1]
			yln = len(years)
			if yln > 1:
				process_type2, rank_type2 = year_wise_process_type[years[1]][0].lower(), year_wise_process_type[years[1]][1]
			if yln == 1 or (process_type1 == process_type2 and rank_type1 == rank_type2):
				if process_type1 == 'rank':
					graph_heading = rank_type1 + show_category_text + process_type1
				else:
					graph_heading = exam_name + ' ' + process_type1
			elif process_type1 != process_type2 or rank_type1 != rank_type2:
				if process_type1 == 'rank':
					graph_heading = years[0] + ' ' + rank_type1 + show_category_text + process_type1
				else:
					graph_heading = years[0] + ' ' + exam_name + ' ' + process_type1
				graph_heading = graph_heading + ' . '
				if process_type2 == 'rank':
					graph_heading = graph_heading + years[1] + ' ' + rank_type2 + show_category_text + process_type2
				else:
					graph_heading = graph_heading + years[1] + ' ' + exam_name + ' ' + process_type2
			context['graph_heading'] = graph_heading
			context['show_category_text'] = show_category_text

			if len(years) > 1 and process_type1 == process_type2:
				for year, tup in context['year_wise_rank_process_type_scale'].items():
					context['year_wise_rank_process_type_scale'][year][2] = max(max_scale_2, max_scale)

		max_year = max(final_list_of_tuples, default=('', '', '', '', ''), key=lambda x: x[4])[4]
		context['max_year'] = max_year
		context['suitable_product'] = get_data_from_django("""
															SELECT cp_product_campaign.id, name, alias, type, cp_product_campaign.college_count FROM `cp_product_campaign` 
															INNER JOIN cp_product_campaign_items ON cp_product_campaign.id=product_id 
															WHERE published='published' and type='college_predictor' and counselling_id={} AND exam_id={} LIMIT 1
															""".format(counselling_id, exam_id), [])
		if context['suitable_product']:
			exam_ids = [x[1] if x[0] == 3898 else x[0] for x in CPProductCampaignItems.objects.filter(product_id=context['suitable_product'][0]['id']).values_list('exam_id', 'counselling_id').distinct()]
			exam_ids = [x[1] or x[0] for x in Exam.objects.filter(id__in=exam_ids).values_list('id', 'parent_exam_id')]
			exam_domainid = Exam.objects.filter(id__in=exam_ids).values_list('domain_id', flat=True)
			exam_domainid = exam_domainid[0] if len(set(exam_domainid)) == 1 else 18
			context['product_domain'] = Domain.objects.filter(id=exam_domainid).values_list(
				'old_domain_name', flat=True)[0]
			for product in context['suitable_product']:
				link = UrlAlias.objects.filter(source=f'college-predictors/{product["id"]}').first().alias
				product['link']=context['product_domain'] + '/' + link

			try:
				context['product_round'] = \
				CPCutoffFinal.objects.filter(exam_sub_exam_id=exam_id, counselling_id=counselling_id,
											 year=context['max_year']).values('round')[0]['round']
			except:
				context['max_year'] = CPCutoffFinal.objects.values('year').filter(exam_sub_exam_id=exam_id,
																				  counselling_id=counselling_id).order_by(
					'-year').values('year')[0]['year']
				context['product_round'] = \
				CPCutoffFinal.objects.filter(exam_sub_exam_id=exam_id, counselling_id=counselling_id,
											 year=context['max_year']).values('round')[0]['round']

			all_colleges = []
			items = CPProductCampaignItems.objects.filter(product_id=context['suitable_product'][0]['id']).values('exam_id',
																												  'counselling_id').distinct()
			for item in items:
				combo_max_year = CPCutoffFinal.objects.filter(exam_sub_exam_id=item['exam_id'],
															  counselling_id=item['counselling_id']).aggregate(Max('year')).get('year__max', 0)
				if combo_max_year:
					college_ids = CPCutoffFinal.objects.filter(exam_sub_exam_id=item['exam_id'],
															   counselling_id=item['counselling_id'],
															   year=combo_max_year).values_list('college_id',
																								flat=True).distinct()
					all_colleges.extend(list(college_ids))

			context['product_colleges'] = len(set(all_colleges)) - 1

		context['category_of_admission'] = CPAdmissionCategory.objects.get(pk=category_of_admission_id).description if category_of_admission_id and CPAdmissionCategory.objects.filter(pk=category_of_admission_id).exists() else ''
		context['gender'] = CPGender.objects.get(pk=request_data.get('gender_id',0)).name if CPGender.objects.filter(pk=request_data.get('gender_id',0)).exists() else ''
		context['cutoff_data'] = {k: v for k, v in sorted(cutoff_data.items(), key=lambda item: item[0])}

		cutoff_data_copy = {}
		for k, values in context['cutoff_data'].items():
			cutoff_data_copy[k] = list(filter(lambda x: x[4] == max_year, values))
		
		
		cutoff_data_graph = []
		cutoff_data_table = []
		course_id_list = {i['id']:i['course_url'] for i in context['preferred_courses']}
		for course_name_cutoff_data, course_name_cutoff_values in context['cutoff_data'].items():
			for inner_cutoff_data in course_name_cutoff_values:
				inner_cutoff_data = inner_cutoff_data
				course_url = None
				try:
					if course_id_list.get(inner_cutoff_data[9],None):
						course_url = course_id_list.get(inner_cutoff_data[9])
					else:
						if not page_domain:
							page_domain = 'www.careers360.com'
						course_url = 'https://' + page_domain + '/' + url_helper.course_url(inner_cutoff_data[9],college_id)
				except Exception as e:
					pass
				cutoff_data_new_dict = {}
				cutoff_data_new_dict['course_name'] = course_name_cutoff_data
				cutoff_data_new_dict['course_url'] = course_url
				cutoff_data_new_dict['description'] = inner_cutoff_data[0] if inner_cutoff_data else None
				cutoff_data_new_dict['caste'] = inner_cutoff_data[1] if inner_cutoff_data else None
				cutoff_data_new_dict['opening_rank'] = inner_cutoff_data[2] if inner_cutoff_data else None
				cutoff_data_new_dict['closing_rank'] = inner_cutoff_data[3] if inner_cutoff_data else None
				cutoff_data_new_dict['year'] = int(inner_cutoff_data[4]) if inner_cutoff_data else None
				cutoff_data_new_dict['category'] = inner_cutoff_data[5] if inner_cutoff_data else None
				cutoff_data_new_dict['category_type'] = inner_cutoff_data[6] if inner_cutoff_data else None
				cutoff_data_new_dict['gender'] = inner_cutoff_data[7] if inner_cutoff_data else None
				cutoff_data_graph.append(cutoff_data_new_dict)

		#We are using cutoff_data_copy because we want to show max value of each course for current or maximum possible year
		#Cutoff Data copy is created above
		for course_name_cutoff_data, course_name_cutoff_values in cutoff_data_copy.items():
			for inner_cutoff_data in course_name_cutoff_values:
				course_url = None
				if course_id_list.get(inner_cutoff_data[9],None):
					course_url = course_id_list.get(inner_cutoff_data[9])
				else:
					partial_url = url_helper.course_url(inner_cutoff_data[9],college_id) if url_helper.course_url(inner_cutoff_data[9],college_id) else ''
					if not page_domain:
						page_domain = 'www.careers360.com'
					course_url = 'https://' + page_domain + '/' + partial_url
				cutoff_data_new_dict = {}
				cutoff_data_new_dict['course_name'] = course_name_cutoff_data
				cutoff_data_new_dict['course_url'] = course_url
				cutoff_data_new_dict['description'] = inner_cutoff_data[0] if inner_cutoff_data else None
				cutoff_data_new_dict['caste'] = inner_cutoff_data[1] if inner_cutoff_data else None
				cutoff_data_new_dict['opening_rank'] = inner_cutoff_data[2] if inner_cutoff_data else None
				cutoff_data_new_dict['closing_rank'] = inner_cutoff_data[3] if inner_cutoff_data else None
				cutoff_data_new_dict['year'] = int(inner_cutoff_data[4]) if inner_cutoff_data else None
				cutoff_data_new_dict['category'] = inner_cutoff_data[5] if inner_cutoff_data else None
				cutoff_data_new_dict['category_type'] = inner_cutoff_data[6] if inner_cutoff_data else None
				cutoff_data_new_dict['gender'] = inner_cutoff_data[7] if inner_cutoff_data else None
				cutoff_data_table.append(cutoff_data_new_dict)
		

		context['cutoff_data_graph'] = cutoff_data_graph
		context['cutoff_data_table'] = cutoff_data_table
		courses_for_graph = 0
		for key, value in context['cutoff_data'].items():

			categories = []
			for c in value:
				categories.append(c[0])
			
			if context['category_of_admission'] in categories:
				show_course =  True
			else:
				show_course =  False

			if show_course:
				courses_for_graph += 1
		
		context['total_records'] = courses_for_graph
		context['cutoff_details'] = CollegeAdmissionDetails.objects.filter(college_id=college_id, ctf_status=1).values_list(
			'cutoffs', flat=True).first()
		
		context['filters'] = {
			'college_id': filter_structure_(form_field=form.fields.get('college_id').choices) if form.fields.get(
				'college_id').choices else None,
			'exam_sub_exam_id': filter_structure_(
				form_field=form.fields.get('exam_sub_exam_id').choices) if form.fields.get(
				'exam_sub_exam_id').choices else None,
			'counselling_id': filter_structure_(
				form_field=form.fields.get('counselling_id').choices) if form.fields.get(
				'counselling_id').choices else None,
			'category_of_admission_id': filter_structure_(
				form_field=form.fields.get('category_of_admission_id').choices) if form.fields.get(
				'category_of_admission_id').choices else None,
			'caste_id': filter_structure_(form_field=form.fields.get('caste_id').choices) if form.fields.get(
				'caste_id').choices else None,
			'gender_id': filter_structure_(form_field=form.fields.get('gender_id').choices) if form.fields.get(
				'gender_id').choices else None
		}
		cache.set(cache_key, context, settings.MAX_CACHE_TIMEOUT)
		return context
	return cutoff_filter_cached
	
def filter_structure_( **kwagrs):
	field = kwagrs.get('form_field')
	structured_data = []
	for i in field:
		inner_ctx_college = {
			'id': i[0], 'label': i[1]
		}
		structured_data.append(inner_ctx_college)
	return structured_data


def fat_footer_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_fat_footer'
	flag = kwargs.get('flag') if kwargs else 0 
	college_detail_es_helper = CollegeDetailCachingHelper()
	fat_footer_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not fat_footer_cached:
		
		college = College.objects.get(id=college_id)
		
		location_state_id = college.location.state.id
		location_state_name = college.location.state.name
		location_city_id = college.location.city.id
		location_city_name = college.location.city.name
		
		college_course = CollegeCourse.objects.filter(college=college_id,status=1,published='published')
		popular_stream = college.popular_stream
		if not popular_stream:
			temp_popular_stream = CollegeCourse.objects.filter(college_id=college_id).values('degree_domain').annotate(popular_domain=Count("degree_domain")).order_by('-popular_domain')[:1]
			
			try:
				temp_popular_stream = int(temp_popular_stream[0]['degree_domain']) if temp_popular_stream[0]['degree_domain'] else 1
			except IndexError:
				temp_popular_stream = 1 #Engineering is default when we dont have any college courses
			stream = DegreeDomain.objects.get(id=temp_popular_stream)
			popular_stream = stream.domain_id
		old_domain_name = Domain.objects.get(id=popular_stream).old_domain_name
		
		final_univ_list = []
		city_related_colleges = College.objects.filter(location__city_id=college.location.city_id,popular_stream=popular_stream)
		sorted_final_univ_list = []
		#university_card
		if college.type_of_entity==1:
			#browse_by_state_card_degrees
			university_course_state_city_course =college_course.values('degree','degree__name').annotate(count_degree=Count('degree')).order_by('-count_degree')
			university_state_degree_list = []
			temp_state_degree = []
			for obj_degree in university_course_state_city_course:
				ctx = {}
				source = f"colleges/stream=&state={location_state_id}&city=&ownership=&exam=&degree={obj_degree['degree']}&branch=&mode=&relate_to=&entity_type={college.type_of_entity}"
				degree_name = obj_degree['degree__name']
				ctx['source']=source
				ctx['degree_name']=degree_name
				ctx['label']=f"{degree_name} Universities in {location_state_name}"
				ctx['tab_type']='Degree'
				ctx['domain_link'] = 'university.careers360.com'
				temp_state_degree.append(ctx)
			university_state_degree_list = fat_footer_url(temp_state_degree)
			university_course_state_city_domain = college_course.values('degree_domain').annotate(count_domain=Count('degree_domain')).order_by('-count_domain')
			
			#state_domain_card
			temp_state_domain = []
			for obj_degree in university_course_state_city_domain:
				ctx={}
				if obj_degree['degree_domain']:
					degree_domain_name = Domain.objects.filter(id=obj_degree['degree_domain']).values('name','old_domain_name').first()
					source = f"colleges/stream={obj_degree['degree_domain']}&state={location_state_id}&city=&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type="
					ctx['source']=source
					ctx['domain_name']=degree_domain_name.get('name')
					ctx['label'] = f"{ctx['domain_name']} Universities in {location_state_name}"
					ctx['tab_type']='Stream'
					ctx['domain_link'] = degree_domain_name.get('old_domain_name')
					temp_state_domain.append(ctx)
			university_state_domain_list=fat_footer_url(temp_state_domain)
			final_univ_list = {'university_state_degree_list':university_state_degree_list,'university_state_domain_list':university_state_domain_list}
			sorted_final_univ_list = dict(sorted(final_univ_list.items(), key=lambda kv: (len(kv[1]), kv[0]),reverse=True))
			#college_card
		if college.type_of_entity==2 or college.type_of_entity==1:

			#browse_by_state_card_degree	
			college_course_state_city_course =college_course.values('degree','degree__name').annotate(count_degree=Count('degree')).order_by('-count_degree')
			context_state_degree_list = []
			temp_state_degree = []
			for obj_degree in college_course_state_city_course:
				ctx = {}
				if DegreesDomainCount.objects.filter(degree_id=obj_degree['degree']):
					source_domain = DegreesDomainCount.objects.filter(degree_id=obj_degree['degree']).order_by('-domain_count').first().domain.id
					domain = DegreesDomainCount.objects.filter(degree_id=obj_degree['degree']).order_by('-domain_count').first().domain.old_domain_name
					source = f"colleges/stream={source_domain}&state={location_state_id}&city=&ownership=&exam=&degree={obj_degree['degree']}&branch=&mode=&relate_to=&entity_type="
					if 'university' in domain:
						source = f"colleges/stream=&state={location_state_id}&city=&ownership=&exam=&degree={obj_degree['degree']}&branch=&mode=&relate_to=&entity_type=2"
					degree_name = obj_degree['degree__name']
					ctx['source']=source
					ctx['degree_name']=degree_name
					ctx['label']=f"{degree_name} Colleges in {location_state_name}"
					ctx['tab_type']='Degree'
					ctx['domain_link'] = domain
					temp_state_degree.append(ctx)
			context_state_degree_list = fat_footer_url(temp_state_degree)
			
			#city_degree_card
			temp_city_degree = []
			for obj_degree in college_course_state_city_course:
				ctx = {}
				if DegreesDomainCount.objects.filter(degree_id=obj_degree['degree']):
					domain = DegreesDomainCount.objects.filter(degree_id=obj_degree['degree']).order_by('-domain_count').first().domain.old_domain_name
					source_domain = DegreesDomainCount.objects.filter(degree_id=obj_degree['degree']).order_by('-domain_count').first().domain.id
					source = f"colleges/stream={source_domain}&state=&city={location_city_id}&ownership=&exam=&degree={obj_degree['degree']}&branch=&mode=&relate_to=&entity_type="
					if 'university' in domain:
						source = f"colleges/stream=&state=&city={location_city_id}&ownership=&exam=&degree={obj_degree['degree']}&branch=&mode=&relate_to=&entity_type=2"
					degree_name = obj_degree['degree__name']
					ctx['source']=source
					ctx['degree_name']=degree_name
					ctx['label']=f"{degree_name} Colleges in {location_city_name}"
					ctx['tab_type']='Degree'
					ctx['domain_link'] = domain
					temp_city_degree.append(ctx)
			context_city_degree_list = fat_footer_url(temp_city_degree)
			
			college_course_state_city_domain = college_course.values('degree_domain').annotate(count_domain=Count('degree_domain')).order_by('-count_domain')
			
			#state_domain_card
			temp_state_domain = []
			for obj_degree in college_course_state_city_domain:
				ctx={}
				if obj_degree['degree_domain']:
					degree_domain_name = Domain.objects.filter(id=obj_degree['degree_domain']).values('name','old_domain_name').first()
					source = f"colleges/stream={obj_degree['degree_domain']}&state={location_state_id}&city=&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type="
					ctx['source']=source
					ctx['domain_name']=degree_domain_name['name']
					ctx['label'] = f"{degree_domain_name['name']} Colleges in {location_state_name}"
					ctx['tab_type']='Stream'
					ctx['domain_link'] = degree_domain_name['old_domain_name']
					temp_state_domain.append(ctx)
			context_state_domain_list=fat_footer_url(temp_state_domain)
			
			#city_domain_card
			temp_city_domain = []
			for obj_degree in college_course_state_city_domain:
				ctx={}
				if obj_degree['degree_domain']:
					degree_domain_name = Domain.objects.filter(id=obj_degree['degree_domain']).values('name','old_domain_name').first()
					source = f"colleges/stream={obj_degree['degree_domain']}&state=&city={location_city_id}&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type="
					ctx['source']=source
					ctx['domain_name']=degree_domain_name.get('name')
					ctx['label'] = f"{degree_domain_name.get('name')} Colleges in {location_city_name}"
					ctx['tab_type']='Stream'
					ctx['domain_link'] = degree_domain_name['old_domain_name']
					temp_city_domain.append(ctx)
			context_city_domain_list=fat_footer_url(temp_city_domain)
			
			#state_exam_card
			popular_stream = college.popular_stream
			if not popular_stream:
				temp_popular_stream=CollegeCourse.objects.filter(college_id=college_id).values('degree_domain').annotate(popular_domain=Count("degree_domain")).order_by('-popular_domain')[:1]
				try:
					popular_stream = int(temp_popular_stream[0]['degree_domain']) if temp_popular_stream[0]['degree_domain'] else 1
				except IndexError:
					popular_stream = 1 #Engineering is popular stream as default

			# exams = Exam.objects.filter(Q(domain_id=popular_stream) & Q(type_of_exam='Exam') & Q(parent_exam_id=0)).values('id','exam_short_name','exam_name','state_of_exam','domain__name','domain').order_by('id')
			exams = college_exam_accepted_helper(college_id=college_id)
			if type(exams) in [dict]:
				exams = exams['data']
			temp_state_accepting_exam = []
			for exam in exams:
				ctx = {}
				stream_name = Domain.objects.filter(id=popular_stream).values('name','old_domain_name').first()
				source = f"colleges/stream={popular_stream}&state={location_state_id}&city=&ownership=&exam={exam['id']}&degree=&branch=&mode=&relate_to=&entity_type="
				ctx['source']=source
				ctx['stream_name']=stream_name.get('name')
				ctx['exam_name']=exam['exam_short_name'] if exam['exam_short_name'] else exam['exam_name']
				ctx['label']=f"{ctx['stream_name']} Colleges in {location_state_name} Accepting {ctx['exam_name']}"
				ctx['tab_type']='Exam'
				ctx['domain_link'] = stream_name['old_domain_name']
				temp_state_accepting_exam.append(ctx)
			context_state_exam_list = fat_footer_url(temp_state_accepting_exam)
			
			#city_exam_card
			temp_city_accepting_exam = []
			for exam in exams:
				ctx = {}
				stream_name = Domain.objects.filter(id=popular_stream).values('name','old_domain_name').first()
				source = f"colleges/stream={popular_stream}&state=&city={location_city_id}&ownership=&exam={exam['id']}&degree=&branch=&mode=&relate_to=&entity_type="
				ctx['source']=source
				ctx['stream_name']=stream_name.get('name')
				ctx['exam_name']=exam['exam_short_name'] if exam['exam_short_name'] else exam['exam_name']
				ctx['label']=f"{ctx['stream_name']} Colleges in {location_city_name} Accepting {ctx['exam_name']}"
				ctx['tab_type']='Exam'
				ctx['domain_link'] = stream_name['old_domain_name']
				temp_city_accepting_exam.append(ctx)
			context_city_exam_list = fat_footer_url(temp_city_accepting_exam)
			
			#specialization card
			colege_branch_specialization = BranchStream.objects.filter(domain_id=popular_stream).values('branch_id','branch_id__name').annotate(count_branch=Count('branch_id')).order_by('-count_branch')
			temp_specialisation_city_domain = []
			degree_domain_name = Domain.objects.filter(id=popular_stream).values('name','old_domain_name').first()
			for obj_degree in colege_branch_specialization:
				ctx={}
				if obj_degree['branch_id']:
					source = f"colleges/stream={popular_stream}&state=&city={location_city_id}&ownership=&exam=&degree=&branch={obj_degree['branch_id']}&mode=&relate_to=&entity_type="
					ctx['source']=source
					ctx['branch_name']=obj_degree['branch_id__name']
					ctx['label'] = f"{ctx['branch_name']} Colleges in {location_city_name}"
					ctx['tab_type']='Specialization'
					ctx['domain_link'] = degree_domain_name['old_domain_name']
					temp_specialisation_city_domain.append(ctx)
			context_city_specialization_domain_list=fat_footer_url(temp_specialisation_city_domain)
		final_state_list={"context_state_degree_list":context_state_degree_list,"context_state_domain_list":context_state_domain_list,'context_state_exam_list':context_state_exam_list}
		sorted_final_state_list = dict(sorted(final_state_list.items(), key=lambda kv: (len(kv[1]), kv[0]),reverse=True))
		final_city_list = {'context_city_degree_list':context_city_degree_list,'context_city_domain_list':context_city_domain_list,'context_city_exam_list':context_city_exam_list,'context_city_specialization_domain_list':context_city_specialization_domain_list}
		sorted_final_city_list = dict(sorted(final_city_list.items(), key=lambda kv: (len(kv[1]), kv[0]),reverse=True))
		

		#Study Abroad University Card
		# study_abroad_colleges_ids = College.objects.exclude(country_id=1).filter(published='published').values_list('id',flat=True)

		# if popular_stream < 10:
		# 	if StudyAbroadStream.objects.filter(careers_es_id=popular_stream).exists():
		# 		study_abroad_stream_ids = StudyAbroadStream.objects.filter(careers_es_id=popular_stream).values_list('id', flat=True)
		# 	else:
		# 		study_abroad_stream_ids = StudyAbroadStream.objects.values_list('id', flat=True)

		# 	degree_domain_stream_map_ids = DegreeDomainSaStreamMap.objects.filter(study_abroad_stream__in=study_abroad_stream_ids).values_list('id',flat=True)
		# 	college_courses = CollegeCourse.objects.filter(credential__in=[None, 0, 1], study_mode__in=[1, 2, 3], degree_domain_sa_stream_map_id__in=degree_domain_stream_map_ids, college_id__in=study_abroad_colleges_ids, published='published', status=1)
		# else:
		# 	college_courses = CollegeCourse.objects.filter(credential__in=[None, 0, 1], study_mode__in=[1, 2, 3], college_id__in=study_abroad_colleges_ids, published='published', status=1)

		# study_abroad_domain_name = Domain.objects.get(id=16).old_domain_name
		# college_ids = college_courses.values_list('college_id',flat=True).annotate(count=Count('college_id')).order_by('-count')
		study_abroad_colleges_list = []
		# for college_id in college_ids:
		# 	if len(study_abroad_colleges_list) > 5:
		# 		break
		# 	ctx = {}
		# 	source = f"college/{college_id}"
		# 	url_base_alias = UrlAlias.objects.filter(source=source)
		# 	college_name = College.objects.get(id=college_id).name
		# 	if url_base_alias.exists():
		# 		ctx['label'] = college_name
		# 		ctx['h1_text'] = college_name
		# 		ctx['tab_type']='Colleges'
		# 		ctx['url'] = f"{study_abroad_domain_name}/{url_base_alias.first().alias}"
		# 		study_abroad_colleges_list.append(ctx)

		# Study Abroad Degrees
		# college_courses_degrees = college_courses.values_list('degree_id',flat=True).annotate(count=Count('degree_id')).order_by('-count')
		study_abroad_degrees_list = []
		# for degree_id in college_courses_degrees:
		# 	if len(study_abroad_degrees_list) > 5:
		# 		break
		# 	ctx = {}
		# 	source = f'study_abroad/stream=&state=&country=&city=&exam=&degree={degree_id}&branch=&mode=&level='
		# 	url_base_alias = UrlAlias.objects.filter(source=source)
		# 	degree_name = Degrees.objects.get(id=degree_id).name
		# 	if url_base_alias.exists():
		# 		ctx['label'] = degree_name
		# 		ctx['h1_text'] = degree_name
		# 		ctx['tab_type']='Degree'
		# 		ctx['url'] = f"{study_abroad_domain_name}/{url_base_alias.first().alias}"
		# 		study_abroad_degrees_list.append(ctx)

		# Study Abroad Branches
		# college_courses_branches = college_courses.values_list('branch_id',flat=True).annotate(count=Count('branch_id')).order_by('-count')
		study_abroad_branches_list = []
		# for branch_id in college_courses_branches:
		# 	if len(study_abroad_branches_list) > 5:
		# 		break
		# 	ctx = {}
		# 	source = f'study_abroad/stream=&state=&country=&city=&exam=&degree=&branch={branch_id}&mode=&level='
		# 	url_base_alias = UrlAlias.objects.filter(source=source)
		# 	branch_name = Branches.objects.get(id=branch_id).name
		# 	if url_base_alias.exists():
		# 		ctx['label'] = branch_name
		# 		ctx['h1_text'] = branch_name
		# 		ctx['url'] = f"{study_abroad_domain_name}/{url_base_alias.first().alias}"
		# 		ctx['tab_type'] = "branches"
		# 		study_abroad_branches_list.append(ctx)

		# Study Abroad Articles
		# study_abroad_articles_card = Article.objects.filter(domain=16, type='articles', status='published', published__isnull=False).order_by('-last_updated') #Studyabroad
		study_abroad_articles_card_list = []
		# for obj in study_abroad_articles_card:
		# 	if len(study_abroad_articles_card_list) > 5:
		# 		break
		# 	ctx = {}
		# 	source = f"article/{obj.id}"
		# 	url_base_alias = UrlAlias.objects.filter(source=source)
		# 	if url_base_alias.exists():
		# 		ctx['label'] = obj.title
		# 		ctx['url'] = f"{study_abroad_domain_name}/{url_base_alias.first().alias}"
		# 		ctx['tab_type']='Articles'
		# 		ctx['h1_text']= obj.title
		# 		study_abroad_articles_card_list.append(ctx)

		card_study_abroad = {
			'context_university_list':study_abroad_colleges_list,
			'context_degree_list':study_abroad_degrees_list,
			'context_majors_list':study_abroad_branches_list,
			'context_popular_article_list':study_abroad_articles_card_list
		}
		
		context = {'card_state_college':sorted_final_state_list,'card_city_college':sorted_final_city_list,'card_state_university':sorted_final_univ_list, 'card_study_abroad':card_study_abroad, 'flag':flag}
		
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
		return context
	return fat_footer_cached


def fat_footer_helper_v2(college_id,**kwargs):
	cache_key = f'institute_{college_id}_fat_footer'
	flag = kwargs.get('flag') if kwargs else 0 
	college_detail_es_helper = CollegeDetailCachingHelper()
	fat_footer_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not fat_footer_cached:
		degree_domain_data = Domain.objects.values('id', 'name', 'old_domain_name')
		degree_domain_data_mapping = {data['id'] : data for data in degree_domain_data}
		college_values_tuple = ('type_of_entity', 'location__state', 'location__state__name', 'location__city', 'location__city__name',
						'popular_stream'
					)
		college = College.objects.filter(id=college_id).values(*college_values_tuple).first()
		
		location_state_id = college['location__state']
		location_state_name = college['location__state__name']
		location_city_id = college['location__city']
		location_city_name = college['location__city__name']
		master_url_sources = set()
		# college_course = CollegeCourse.objects.filter(college=college_id,status=1,published='published')
		college_course = CollegeCourse.objects.filter(college=college_id, status=1, published='published').values("id") 
		popular_stream = college['popular_stream']
		if not popular_stream:
			temp_popular_stream = CollegeCourse.objects.filter(college_id=college_id).values('degree_domain').annotate(popular_domain=Count("degree_domain")).order_by('-popular_domain').first()
			temp_popular_stream = int(temp_popular_stream['degree_domain']) if temp_popular_stream else 1
			stream = DegreeDomain.objects.get(id=temp_popular_stream)
			popular_stream = stream.domain_id
		
		final_univ_list = []
		sorted_final_univ_list = []
		#university_card
		if college['type_of_entity'] == 1:
			#browse_by_state_card_degrees
			university_course_state_city_course = college_course.values('degree','degree__name').annotate(count_degree=Count('degree')).order_by('-count_degree')
			university_state_degree_list = []
			university_temp_state_degree = []
			for obj_degree in university_course_state_city_course:
				ctx = {}
				source = f"colleges/stream=&state={location_state_id}&city=&ownership=&exam=&degree={obj_degree['degree']}&branch=&mode=&relate_to=&entity_type={college['type_of_entity']}"
				degree_name = obj_degree['degree__name']
				ctx['source']=source
				ctx['degree_name']=degree_name
				ctx['label']=f"{degree_name} Universities in {location_state_name}"
				ctx['tab_type']='Degree'
				ctx['domain_link'] = 'university.careers360.com'
				university_temp_state_degree.append(ctx)
				master_url_sources.add(source)
			# university_state_degree_list = fat_footer_url_v2(university_temp_state_degree)
			university_course_state_city_domain = college_course.values('degree_domain').annotate(count_domain=Count('degree_domain')).order_by('-count_domain')
			
			#state_domain_card
			university_temp_state_domain = []
			for obj_degree in university_course_state_city_domain:
				ctx={}
				if obj_degree['degree_domain']:
					degree_domain_name = degree_domain_data_mapping.get(obj_degree['degree_domain'],{})
					source = f"colleges/stream={obj_degree['degree_domain']}&state={location_state_id}&city=&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type="
					ctx['source']=source
					ctx['domain_name']=degree_domain_name.get('name')
					ctx['label'] = f"{ctx['domain_name']} Universities in {location_state_name}"
					ctx['tab_type']='Stream'
					ctx['domain_link'] = degree_domain_name.get('old_domain_name')
					university_temp_state_domain.append(ctx)
					master_url_sources.add(source)

			# university_state_domain_list=fat_footer_url(university_temp_state_domain)
			# final_univ_list = {'university_state_degree_list':university_state_degree_list,'university_state_domain_list':university_state_domain_list}
			# sorted_final_univ_list = dict(sorted(final_univ_list.items(), key=lambda kv: (len(kv[1]), kv[0]),reverse=True))
		
  		#college_card
		if college['type_of_entity'] == 2 or college['type_of_entity'] == 1:

			#browse_by_state_card_degree	
			college_course_state_city_course =college_course.values('degree','degree__name').annotate(count_degree=Count('degree')).order_by('-count_degree')
			degree_ids = [obj['degree'] for obj in college_course_state_city_course]
			degree_domain_counts = (DegreesDomainCount.objects.filter(degree_id__in=degree_ids).order_by('-domain_count').values('degree_id', 'domain_id'))
			degree_domain_counts_mapping = {}
			for degree_domain in degree_domain_counts:
				degree_id = degree_domain['degree_id']
				if degree_id not in degree_domain_counts_mapping:
					degree_domain_counts_mapping[degree_id] = degree_domain['domain_id']

			context_state_degree_list = []
			temp_state_degree = []
			temp_city_degree = []

			for obj_degree in college_course_state_city_course:
				ctx_state = {}
				ctx_city = {}

				degree_id = obj_degree['degree']
				domain_id = degree_domain_counts_mapping.get(degree_id)
				
				if domain_id:
					domain_info = degree_domain_data_mapping.get(domain_id, {})
					domain_name = domain_info.get('old_domain_name', '')

					# Construct state source URL
					source_state = f"colleges/stream={domain_id}&state={location_state_id}&city=&ownership=&exam=&degree={degree_id}&branch=&mode=&relate_to=&entity_type="
					source_city = f"colleges/stream={domain_id}&state=&city={location_city_id}&ownership=&exam=&degree={degree_id}&branch=&mode=&relate_to=&entity_type="

					if 'university' in domain_name:
						source_state = f"colleges/stream=&state={location_state_id}&city=&ownership=&exam=&degree={degree_id}&branch=&mode=&relate_to=&entity_type=2"
						source_city = f"colleges/stream=&state=&city={location_city_id}&ownership=&exam=&degree={degree_id}&branch=&mode=&relate_to=&entity_type=2"

					degree_name = obj_degree['degree__name']

					# State context
					ctx_state['source'] = source_state
					ctx_state['degree_name'] = degree_name
					ctx_state['label'] = f"{degree_name} Colleges in {location_state_name}"
					ctx_state['tab_type'] = 'Degree'
					ctx_state['domain_link'] = domain_name
					temp_state_degree.append(ctx_state)
					master_url_sources.add(source_state)

					# City context
					ctx_city['source'] = source_city
					ctx_city['degree_name'] = degree_name
					ctx_city['label'] = f"{degree_name} Colleges in {location_city_name}"
					ctx_city['tab_type'] = 'Degree'
					ctx_city['domain_link'] = domain_name
					temp_city_degree.append(ctx_city)
					master_url_sources.add(source_city)

			# Process the final lists
			# context_state_degree_list = fat_footer_url(temp_state_degree)
			# context_city_degree_list = fat_footer_url(temp_city_degree)
			
			college_course_state_city_domain = college_course.values('degree_domain').annotate(count_domain=Count('degree_domain')).order_by('-count_domain')
			
			#state_domain_card and city_domain_card
			temp_state_domain = []
			temp_city_domain = []

			for obj_degree in college_course_state_city_domain:
				degree_domain_id = obj_degree['degree_domain']
				if degree_domain_id:
					ctx_state = {}
					ctx_city = {}

					degree_domain_name = degree_domain_data_mapping.get(degree_domain_id, {})
					domain_name = degree_domain_name.get('name', '')
					domain_link = degree_domain_name.get('old_domain_name', '')

					# Construct URLs for state & city
					source_state = f"colleges/stream={degree_domain_id}&state={location_state_id}&city=&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type="
					source_city = f"colleges/stream={degree_domain_id}&state=&city={location_city_id}&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type="

					# State context
					ctx_state['source'] = source_state
					ctx_state['domain_name'] = domain_name
					ctx_state['label'] = f"{domain_name} Colleges in {location_state_name}"
					ctx_state['tab_type'] = 'Stream'
					ctx_state['domain_link'] = domain_link
					temp_state_domain.append(ctx_state)
					master_url_sources.add(source_state)

					# City context
					ctx_city['source'] = source_city
					ctx_city['domain_name'] = domain_name
					ctx_city['label'] = f"{domain_name} Colleges in {location_city_name}"
					ctx_city['tab_type'] = 'Stream'
					ctx_city['domain_link'] = domain_link
					temp_city_domain.append(ctx_city)
					master_url_sources.add(source_city)

			# Process the final lists
			# context_state_domain_list = fat_footer_url(temp_state_domain)
			# context_city_domain_list = fat_footer_url(temp_city_domain)


			# exams = Exam.objects.filter(Q(domain_id=popular_stream) & Q(type_of_exam='Exam') & Q(parent_exam_id=0)).values('id','exam_short_name','exam_name','state_of_exam','domain__name','domain').order_by('id')
			exams = college_exam_accepted_helper_v2(college_id=college_id)
			if isinstance(exams, dict):
				exams = exams.get('data', [])

			stream_name_data = degree_domain_data_mapping.get(popular_stream, {})
			stream_name = stream_name_data.get('name', '')
			domain_link = stream_name_data.get('old_domain_name', '')

			temp_state_accepting_exam = []
			temp_city_accepting_exam = []

			for exam in exams:
				exam_name = exam.get('exam_short_name') or exam.get('exam_name', '')

				# Construct state and city URLs
				source_state = f"colleges/stream={popular_stream}&state={location_state_id}&city=&ownership=&exam={exam['id']}&degree=&branch=&mode=&relate_to=&entity_type="
				source_city = f"colleges/stream={popular_stream}&state=&city={location_city_id}&ownership=&exam={exam['id']}&degree=&branch=&mode=&relate_to=&entity_type="

				# State context
				ctx_state = {
					'source': source_state,
					'stream_name': stream_name,
					'exam_name': exam_name,
					'label': f"{stream_name} Colleges in {location_state_name} Accepting {exam_name}",
					'tab_type': 'Exam',
					'domain_link': domain_link,
				}
				temp_state_accepting_exam.append(ctx_state)
				master_url_sources.add(source_state)

				# City context
				ctx_city = {
					'source': source_city,
					'stream_name': stream_name,
					'exam_name': exam_name,
					'label': f"{stream_name} Colleges in {location_city_name} Accepting {exam_name}",
					'tab_type': 'Exam',
					'domain_link': domain_link,
				}
				temp_city_accepting_exam.append(ctx_city)
				master_url_sources.add(source_city)

			# Process the final lists
			# context_state_exam_list = fat_footer_url(temp_state_accepting_exam)
			# context_city_exam_list = fat_footer_url(temp_city_accepting_exam)

			
			#specialization card
			colege_branch_specialization = BranchStream.objects.filter(domain_id=popular_stream).values('branch_id','branch_id__name').annotate(count_branch=Count('branch_id')).order_by('-count_branch')
			temp_specialisation_city_domain = []
			degree_domain_name = degree_domain_data_mapping.get(popular_stream,{})
			for obj_degree in colege_branch_specialization:
				ctx={}
				if obj_degree['branch_id']:
					source = f"colleges/stream={popular_stream}&state=&city={location_city_id}&ownership=&exam=&degree=&branch={obj_degree['branch_id']}&mode=&relate_to=&entity_type="
					ctx['source']=source
					ctx['branch_name']=obj_degree['branch_id__name']
					ctx['label'] = f"{ctx['branch_name']} Colleges in {location_city_name}"
					ctx['tab_type']='Specialization'
					ctx['domain_link'] = degree_domain_name['old_domain_name']
					temp_specialisation_city_domain.append(ctx)
					master_url_sources.add(source)
			# context_city_specialization_domain_list=fat_footer_url(temp_specialisation_city_domain)
   
		master_url_alias_queryset = UrlAlias.objects.filter(source__in=master_url_sources).values('source','alias','h1_tag')
		master_url_alias_mapping = {url_alias['source']:url_alias for url_alias in master_url_alias_queryset}
  
		if college['type_of_entity'] == 1:
			university_state_degree_list = fat_footer_url_v2(university_temp_state_degree, url_alias_mapping = master_url_alias_mapping)
			university_state_domain_list = fat_footer_url_v2(university_temp_state_domain, url_alias_mapping =master_url_alias_mapping)
			final_univ_list = {'university_state_degree_list':university_state_degree_list,'university_state_domain_list':university_state_domain_list}
			sorted_final_univ_list = dict(sorted(final_univ_list.items(), key=lambda kv: (len(kv[1]), kv[0]),reverse=True))

		if college['type_of_entity'] == 1 or college['type_of_entity'] == 2:
			context_state_degree_list = fat_footer_url_v2(temp_state_degree, url_alias_mapping = master_url_alias_mapping)
			context_city_degree_list = fat_footer_url_v2(temp_city_degree, url_alias_mapping = master_url_alias_mapping)
	
			context_state_domain_list = fat_footer_url_v2(temp_state_domain, url_alias_mapping = master_url_alias_mapping)
			context_city_domain_list = fat_footer_url_v2(temp_city_domain, url_alias_mapping = master_url_alias_mapping)
	
			context_state_exam_list = fat_footer_url_v2(temp_state_accepting_exam, url_alias_mapping = master_url_alias_mapping)
			context_city_exam_list = fat_footer_url_v2(temp_city_accepting_exam, url_alias_mapping = master_url_alias_mapping)
	
			context_city_specialization_domain_list = fat_footer_url_v2(temp_specialisation_city_domain, url_alias_mapping = master_url_alias_mapping)

		final_state_list={"context_state_degree_list":context_state_degree_list,"context_state_domain_list":context_state_domain_list,'context_state_exam_list':context_state_exam_list}
		sorted_final_state_list = dict(sorted(final_state_list.items(), key=lambda kv: (len(kv[1]), kv[0]),reverse=True))
		final_city_list = {'context_city_degree_list':context_city_degree_list,'context_city_domain_list':context_city_domain_list,'context_city_exam_list':context_city_exam_list,'context_city_specialization_domain_list':context_city_specialization_domain_list}
		sorted_final_city_list = dict(sorted(final_city_list.items(), key=lambda kv: (len(kv[1]), kv[0]),reverse=True))
		
		study_abroad_colleges_list = []
		study_abroad_degrees_list = []
		study_abroad_branches_list = []
		study_abroad_articles_card_list = []

		card_study_abroad = {
			'context_university_list':study_abroad_colleges_list,
			'context_degree_list':study_abroad_degrees_list,
			'context_majors_list':study_abroad_branches_list,
			'context_popular_article_list':study_abroad_articles_card_list
		}
		
		context = {'card_state_college':sorted_final_state_list,'card_city_college':sorted_final_city_list,'card_state_university':sorted_final_univ_list, 'card_study_abroad':card_study_abroad, 'flag':flag}
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
		return context
	return fat_footer_cached
		
def course_detail_review(course_id=None, course_slug=None):
	college_id = None
	
	if course_slug and not course_id:
		course_id = course_id_from_slug(course_slug)
	
	if course_id:
		course_reviews = CollegeReview.objects.filter(college_course_id=course_id,status=1).order_by('-added_on')[:3]
		if course_reviews:
			review_fields = course_reviews.values(
					"title",
					"uid",
					"college_course_id",
					"batch_graduation_year",
					"graduation_year",
					"overall_rating",
					"infra_rating",
					"placement_rating",
					"college_life_rating",
					"faculty_rating",
					"affordability_rating",
					"post_anonymously",
					"added_on",
					"college_infra",
					"academics",
					"placements",
					"value_for_money",
					"campus_life",
					"anything_else",
					"mark_status",
					"college_id"
					)
					
			user_ids = []
			for val in review_fields:
				user_ids.append(val["uid"])
			user_data = User.objects.filter(id__in=user_ids).values('id', 'profile_picture', 'name')
			user_data_dict = {data['id']: data for data in user_data}

			course_name = None
			name = CollegeCourse.objects.filter(id=course_id).values('course_name','college_id', 'published')
			url = url_helper.course_url(course_id,name[0]['college_id'])
			if name[0]['published'] == 'published':
				published = 1
			else:
				published = 0
			course_name = {
				'name':name[0]['course_name'],
				'published': published,
				'url': url   
			}
			index = 0
			for item in review_fields:
				if not item['post_anonymously']:
					user_object = user_data_dict.get(item['uid'])
					try:
						if user_object.get('profile_picture'):
							profile_picture = get_profile_picture_url(user_object.get('profile_picture'))
						else:
							profile_picture = None
					except Exception as e:
						profile_picture = None
					try:
						url = f'https://www.careers360.com/user/{user_object.get("id")}'
					except Exception as e:
						url=None
					user_data_dict = {
						'name':user_object.get('name') if user_object else None,
						'user_url':url,
						'profile_picture' : profile_picture
					}
					item["user_name"] = user_data_dict
				else:
					item["user_name"] = {'name':'Anonymous'}
				
				index += 1
				item["course_name"] = course_name

				indivisual = {}
				indivisual['infra_rating'] = round(int(item['infra_rating'])/20,1)
				indivisual['placement_rating'] = round(int(item['placement_rating'])/20,1)
				indivisual['faculty_rating'] = round(int(item['faculty_rating'])/20,1)
				indivisual['affordability_rating'] = round(int(item['affordability_rating'])/20,1)
				indivisual['college_life_rating'] = round(int(item['college_life_rating'])/20,1)
				indivisual['overall_rating'] = round(int(item['overall_rating'])/20,1)
				item["indivisual_review_rating"] = indivisual

				if item["college_id"] and not college_id:
					college_id = item["college_id"]

			college_avg_parameter_rating = course_reviews.aggregate(Avg('infra_rating'),Avg('placement_rating'),Avg('faculty_rating'),Avg('affordability_rating'),Avg('college_life_rating'),Avg('overall_rating'))
			college_review_url = None
			if college_id:
				clg_source = f"college/{college_id}/review-listing"
				link = UrlAlias.objects.filter(source=clg_source).values("alias")
				if link:
					college_review_url = f"https://www.careers360.com/{link[0].get('alias')}"
				else:
					college_review_url = None
			context = {
						'review_url' : college_review_url,
						'flag':int(0),
						'total_review_count':course_reviews.count(),
						'institute_review':list(review_fields),
						'college_avg_parameter_rating':{ key:round(value/20,1) if value else None for key,value in college_avg_parameter_rating.items() }
						}
			return context
		else:
			context ={
					'message': "review not present",
					'flag':int(1)
					} 
			return context

	return None

def college_ranking_overview_helper_v2(college_id, flag=None):
	
	sub_domain_names = {
		1: "Engineering",
		2: "Bschool",
		3: "Medicine",
		4: "Law",
		5: "Design",
		6: "Media",
		17: "Universities",
		17: "Universities",
		17: "Universities",
		10: "IT",
		11: "Pharmacy",
		17: "Universities",
		13: "Hospitality",
	}

	ranking_authority_NIRF = 'NIRF'
	ranking_authority_CAREERS = 'CAREERS360'
	cache_key_NIRF = f'college_detail_institute_{college_id}_ranking_overview_{ranking_authority_NIRF}'
	cache_key_CAREERS360 = f'college_detail_institute_{college_id}_ranking_overview_{ranking_authority_CAREERS}'
	if flag:
		cache.delete(cache_key_NIRF)
		cache.delete(cache_key_CAREERS360)

	institute_ranking_cached_NIRF= cache.get(cache_key_NIRF)
	institute_ranking_cached_CAREERS= cache.get(cache_key_CAREERS360)
 
	college = College.objects.filter(id=college_id).only('id','ownership','relate_to').first()
	relate_to = college.relate_to
	relate_to_entity = RelateTo.objects.filter(id=relate_to).values('id', 'relate_to')
	domain_dict = dict(Domain.objects.values_list('id','name'))


	if not institute_ranking_cached_NIRF:
		institute_ranking_cached_NIRF = ranking_helper.get_ranking_data_v2(college_id, sub_domain_names, ranking_authority_NIRF, college=college, relate_to_entity=relate_to_entity,domain_dict=domain_dict)
		cache.set(cache_key_NIRF,institute_ranking_cached_NIRF,settings.MAX_CACHE_TIMEOUT)

	if not institute_ranking_cached_CAREERS:
		institute_ranking_cached_CAREERS = ranking_helper.get_ranking_data_v2(college_id, sub_domain_names, ranking_authority_CAREERS, college=college, relate_to_entity=relate_to_entity,domain_dict=domain_dict)
		cache.set(cache_key_CAREERS360,institute_ranking_cached_CAREERS,settings.MAX_CACHE_TIMEOUT)
	
	context = {
		'NIRF': institute_ranking_cached_NIRF,
		'CAREERS360': institute_ranking_cached_CAREERS
	}
	return context

def college_ranking_overview_helper(college_id, flag=None):
	

	sub_domain_names = {
		1: "Engineering",
		2: "Bschool",
		3: "Medicine",
		4: "Law",
		5: "Design",
		6: "Media",
		17: "Universities",
		17: "Universities",
		17: "Universities",
		10: "IT",
		11: "Pharmacy",
		17: "Universities",
		13: "Hospitality",
	}

	ranking_authority_NIRF = 'NIRF'
	ranking_authority_CAREERS = 'CAREERS360'
	cache_key_NIRF = f'college_detail_institute_{college_id}_ranking_overview_{ranking_authority_NIRF}'
	cache_key_CAREERS360 = f'college_detail_institute_{college_id}_ranking_overview_{ranking_authority_CAREERS}'
	if flag:
		cache.delete(cache_key_NIRF)
		cache.delete(cache_key_CAREERS360)

	institute_ranking_cached_NIRF= cache.get(cache_key_NIRF)
	institute_ranking_cached_CAREERS= cache.get(cache_key_CAREERS360)

	if not institute_ranking_cached_NIRF:
		institute_ranking_cached_NIRF = ranking_helper.get_ranking_data(college_id, sub_domain_names, ranking_authority_NIRF)
		cache.set(cache_key_NIRF,institute_ranking_cached_NIRF,settings.MAX_CACHE_TIMEOUT)

	if not institute_ranking_cached_CAREERS:
		institute_ranking_cached_CAREERS = ranking_helper.get_ranking_data(college_id, sub_domain_names, ranking_authority_CAREERS)
		cache.set(cache_key_CAREERS360,institute_ranking_cached_CAREERS,settings.MAX_CACHE_TIMEOUT)
	
	context = {
		'NIRF': institute_ranking_cached_NIRF,
		'CAREERS360': institute_ranking_cached_CAREERS
	}
	return context


from django.db.models import Sum, Avg, F




from collections import defaultdict
from django.db.models import Sum, Avg, F

def get_all_college_graph_data(college_ids, stream_ids, max_years):
    """Fetch all data in a single query for multiple colleges, stream_ids, and max_years."""
    return CollegePlacement.objects.filter(
        college_id__in=college_ids,
        stream_id=stream_ids,
        year=max_years,
        published='published'
    ).select_related('college').annotate(
        college_name=F('college__name'),
        total_student_count_hs=F('student_count_hs'),
        total_no_placed=Sum('no_placed'),
        avg_median_salary=Avg('median_salary'),
        total_graduating_students=Sum('graduating_students'),
        total_male_students=Sum('male_students'),
        total_female_students=Sum('female_students'),
        total_students_count=Sum('total_students'),
        total_economical_backward=Sum('economical_backward'),
        total_socially_challenged=Sum('socially_challenged'),
        total_admitted_students=Sum('admitted_students'),
    ).values(
        'id', 'college_id', 'college_name', 'total_student_count_hs', 'total_no_placed', 
        'avg_median_salary', 'total_graduating_students', 'total_male_students', 
        'total_female_students', 'total_students_count', 'total_economical_backward', 
        'total_socially_challenged', 'total_admitted_students', 'stream_id', 'year'
    )

# Step 1: Extract unique values for filtering



def get_college_graph_data(college_id, stream_id, max_year):
    return CollegePlacement.objects.filter(
        college_id=college_id,
        stream_id=stream_id,
        year=max_year,
        published='published'
    ).select_related('college').annotate(
        college_name=F('college__name'),  # Renamed to avoid conflicts
        total_student_count_hs=F('student_count_hs'),  # Renamed to avoid conflicts
        total_no_placed=Sum('no_placed'),  # Renamed to avoid conflicts
        avg_median_salary=Avg('median_salary'),  # Renamed to avoid conflicts
        total_graduating_students=Sum('graduating_students'),  # Renamed to avoid conflicts
        total_male_students=Sum('male_students'),  # Renamed to avoid conflicts
        total_female_students=Sum('female_students'),  # Renamed to avoid conflicts
        total_students_count=Sum('total_students'),  # Renamed to avoid conflicts
        total_economical_backward=Sum('economical_backward'),  # Renamed to avoid conflicts
        total_socially_challenged=Sum('socially_challenged'),  # Renamed to avoid conflicts
        total_admitted_students=Sum('admitted_students'),  # Renamed to avoid conflicts
    ).values(
        'id', 'college_id', 'college_name', 'total_student_count_hs', 'total_no_placed', 
        'avg_median_salary', 'total_graduating_students', 'total_male_students', 
        'total_female_students', 'total_students_count', 'total_economical_backward', 
        'total_socially_challenged', 'total_admitted_students'
    )


def get_all_college_graph_data(college_ids, stream_id, max_year):
    """Fetch all data in a single query and return as a mapping."""
    return {
        (entry['college_id'], entry['stream_id'], entry['year']): entry
        for entry in CollegePlacement.objects.filter(
            college_id__in=college_ids,
            stream_id=stream_id,
            year=max_year,
            published='published'
        ).select_related('college').annotate(
            college_name=F('college__name'),
            total_student_count_hs=F('student_count_hs'),
            total_no_placed=Sum('no_placed'),
            avg_median_salary=Avg('median_salary'),
            total_graduating_students=Sum('graduating_students'),
            total_male_students=Sum('male_students'),
            total_female_students=Sum('female_students'),
            total_students_count=Sum('total_students'),
            total_economical_backward=Sum('economical_backward'),
            total_socially_challenged=Sum('socially_challenged'),
            total_admitted_students=Sum('admitted_students'),
        ).values(
            'id', 'college_id', 'college_name', 'total_student_count_hs', 'total_no_placed', 
            'avg_median_salary', 'total_graduating_students', 'total_male_students', 
            'total_female_students', 'total_students_count', 'total_economical_backward', 
            'total_socially_challenged', 'total_admitted_students', 'stream_id', 'year'
        )
    }



def extract_college_graph_data(college_ids,stream_id):

	context = []
	college_ids_list = [college_id['college'] for college_id in college_ids ]
	max_year = CollegePlacement.objects.filter(college_id__in=college_ids_list, published='published', stream_id=stream_id).aggregate(Max('year'))['year__max']
	if max_year:
		for col_id in college_ids:
			# Constructing raw query
			my_query = QueryForCollegeGraphData(college_id = col_id['college'], stream_id=stream_id, max_year=max_year).get_query()
			data = CollegePlacement.objects.raw(my_query)
			if data:
				data=data[0]
				temp_data_ = {
					'college': 0 if data.college_id is None else data.college_id,
					'college__name': '' if data.name is None else data.name,
					'no_placed': 0 if data.no_placed is None else data.no_placed,
					'median_salary': 0 if data.median_salary is None else data.median_salary,
					'graduating_students': 0 if data.graduating_students is None else data.graduating_students,
					'male_students': 0 if data.male_students is None else data.male_students,
					'female_students': 0 if data.female_students is None else data.female_students,
					'total_students': 0 if data.total_students is None else data.total_students,
					'admitted_students': 0 if data.admitted_students is None else data.admitted_students,
					'economical_backward': 0 if data.economical_backward is None else data.economical_backward,
					'socially_challenged': 0 if data.socially_challenged is None else data.socially_challenged,
					'student_count_hs': 0 if data.student_count_hs is None else data.student_count_hs,
					'overall_rank': col_id.get('overall_rank')
				}
				context.append(temp_data_)
	return context

def college_graph_helper(college_id,ranking_authority,**kwargs):

	cache_key = f'institute_{college_id}_graph'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_graph = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_graph:
		context = []
		sub_domain_names = {
			1: "Engineering",
			2: "Bschool",
			3: "Medicine",
			4: "Law",
			5: "Design",
			6: "Media",
			17: "Universities",
			17: "Universities",
			17: "Universities",
			10: "IT",
			11: "Pharmacy",
			17: "Universities",
			13: "Hospitality",
		}
		
		bubble = RankingUploadList.objects.filter(college=college_id, ranking__ranking_authority=ranking_authority).values('ranking__ranking_authority', 'ranking__ranking_stream', 'ranking__ranking_entity').annotate(Max('ranking__year')).annotate(Max('ranking__id'))
		for i in bubble:
			rid = i.get('ranking__id__max')
			latest_year = i.get('ranking__year__max')
			authority = i.get('ranking__ranking_authority')
			objs = RankingUploadList.objects.filter(ranking=rid, college=college_id).values('college', 'overall_rank', 'id').first()
			if objs.get('overall_rank') == None:
				continue # if a college does not have a over_rank then it will not be considered for a bubble graph
			pivot_college_id = int(objs.get('id',0)) if int(objs.get('id')) else None
			overall_pivot_college_rank = int(objs.get('overall_rank')) if int(objs.get('overall_rank')) else None
			next_3_colleges = [i for i in range(pivot_college_id + 1,pivot_college_id + 4)]  # to find the range of next 3 college ids to compare for the bubble graph
			
			previous_college_ids = []
			if overall_pivot_college_rank == 1: 
				previous_college_ids = None

			if overall_pivot_college_rank < 4 and overall_pivot_college_rank != 1:
				number_of_steps = overall_pivot_college_rank - 1
				previous_college_ids = [i for i in range(pivot_college_id - number_of_steps, pivot_college_id)]

			if overall_pivot_college_rank >= 4:
				previous_college_ids = [i for i in range(pivot_college_id - 3, pivot_college_id)]
		   
			
			if not previous_college_ids:
				previous_college_count = 7
				next_3_colleges = [i for i in range(pivot_college_id + 1,pivot_college_id + previous_college_count)]
			else:
				if len(previous_college_ids) < 3:
					previous_college_count = 7-len(previous_college_ids)
					next_3_colleges = [i for i in range(pivot_college_id + 1,pivot_college_id + previous_college_count)]
			
			if len(next_3_colleges) < 3:
				next_colleges_count = 7-len(next_3_colleges)
				number_of_steps = overall_pivot_college_rank - next_colleges_count
				previous_college_ids = [i for i in range(pivot_college_id - number_of_steps, pivot_college_id)]
			
			college_ids = RankingUploadList.objects.filter(id__in=next_3_colleges).values('college', 'overall_rank')
			if college_ids:
				next_3_college_data = extract_college_graph_data(college_ids=college_ids,stream_id = i.get('ranking__ranking_stream'))
				previous_3_college_data = extract_college_graph_data(stream_id = i.get('ranking__ranking_stream'),college_ids=RankingUploadList.objects.filter(id__in=previous_college_ids).values('college','overall_rank')) if previous_college_ids else None
				current_college_data = extract_college_graph_data(stream_id = i.get('ranking__ranking_stream'),
					college_ids=RankingUploadList.objects.filter(id__in=[pivot_college_id]).values('college',
																								   'overall_rank'))
				if i.get('ranking__ranking_stream'):
					try:
						domain = Domain.objects.filter(id=i.get('ranking__ranking_stream')).values('name', 'id').first()
						if sub_domain_names.get(domain.get('id')):

							domain['domain_tab_name'] = sub_domain_names.get(domain.get('id'))
						else:
							domain['domain_tab_name'] = None
					except:
						domain = None
					if domain:
						data_singlets = {
							'latest_year': latest_year,
							'ranking_id': rid,
							'sub_domain_name': domain,
							'authority': authority,
							'previous_3_colleges_data': previous_3_college_data,
							'current_college_data': current_college_data,
							'next_3_colleges_data': next_3_college_data,
						}
						context.append(data_singlets)
					else:
						pass
				elif i.get('ranking__ranking_stream') == 0 and i.get('ranking__ranking_entity') == 'Degree Colleges':
					if CollegePlacement.objects.filter(college_id=college_id).order_by('-year').first().entity_type == 'Degree Colleges':
						data_singlets = {
								'latest_year': latest_year,
								'ranking_id': rid,
								'sub_domain_name': None,
								'authority': authority,
								'previous_3_colleges_data': previous_3_college_data,
								'current_college_data': current_college_data,
								'next_3_colleges_data': next_3_college_data,
							}
						context.append(data_singlets)
					else :
						pass
				else :
					pass
		cached_graph = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
	return cached_graph

def college_graph_helper_v1(college_id,ranking_authority,**kwargs):

	cache_key = f'institute_{college_id}_graph'
	flag = kwargs.get('flag', 0)
	college_detail_es_helper = CollegeDetailCachingHelper()
	cached_graph = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)
	if not cached_graph:
		context = []
		sub_domain_names = {
			1: "Engineering",
			2: "Bschool",
			3: "Medicine",
			4: "Law",
			5: "Design",
			6: "Media",
			17: "Universities",
			17: "Universities",
			17: "Universities",
			10: "IT",
			11: "Pharmacy",
			17: "Universities",
			13: "Hospitality",
		}
		
		bubble = RankingUploadList.objects.filter(college=college_id, ranking__ranking_authority=ranking_authority).values('ranking__ranking_authority', 'ranking__ranking_stream', 'ranking__ranking_entity').annotate(
							max_year=Max('ranking__year'),
							max_ranking_id=Max('ranking__id')
						)
		max_ranking_ids = [i.get('max_ranking_id') for i in bubble]
		ranking_list_queryset = RankingUploadList.objects.filter(ranking__in=max_ranking_ids, college=college_id).values('college', 'overall_rank', 'id', 'ranking')
		ranking_list_mapping = {}
		for rank_list in ranking_list_queryset:
			rank_id = rank_list['ranking']
			if rank_id not in ranking_list_mapping:
				ranking_list_mapping[rank_id] = rank_list


		next_and_previous_college_mapping = {}
		all_rank_list_ids = list()
		

		domain_name_data = cache.get('domain_name_data_mapping_cache')
		if domain_name_data is None:
			domain_name_data = dict(Domain.objects.values_list('id', 'name'))
			cache.set('domain_name_data_mapping_cache', domain_name_data, timeout=3600)

		ranking_id_and_stream_mapping = {}
		for i in bubble:
			rid = i.get('max_ranking_id')
			ranking_id_and_stream_mapping[rid] = i['ranking__ranking_stream']
			objs = ranking_list_mapping.get(rid, {})
			if not objs.get('overall_rank'):
				continue # if a college does not have a over_rank then it will not be considered for a bubble graph

			pivot_college_id = int(objs.get('id', 0)) or None
			overall_pivot_college_rank = int(objs.get('overall_rank')) or None

			# Determine previous and next college IDs
			previous_college_ids, next_3_colleges = [], []

			if overall_pivot_college_rank == 1:
				previous_college_ids = []  # No previous colleges if rank is 1
			elif overall_pivot_college_rank < 4:
				previous_college_ids = list(range(pivot_college_id - (overall_pivot_college_rank - 1), pivot_college_id))
			else:
				previous_college_ids = list(range(pivot_college_id - 3, pivot_college_id))

			if previous_college_ids:
				previous_college_count = max(0, 7 - len(previous_college_ids))
			else:
				previous_college_count = 7

			next_3_colleges = list(range(pivot_college_id + 1, pivot_college_id + previous_college_count))

			all_rank_list_ids.extend(next_3_colleges) 
			all_rank_list_ids.extend(previous_college_ids)
			all_rank_list_ids.extend([pivot_college_id])

			next_and_previous_college_mapping[i['max_ranking_id']] = {
				'next_3_colleges': next_3_colleges,
				'pivot_college_id': [pivot_college_id],
				'previous_college_ids': previous_college_ids

			}
		
		rank_list_queryset = RankingUploadList.objects.filter(id__in=set(all_rank_list_ids)).values('id', 'college', 'overall_rank')
		all_college_queryset_mapping = {rank_list['id']:rank_list for rank_list in rank_list_queryset}

		all_college_ids = set()
		final_college_queryset_mapping = {}
		for ranking_id, values in next_and_previous_college_mapping.items():
			temp_data = {
				'next_3_colleges':[],
				'pivot_college_id':[],
				'previous_college_ids':[]
			}
			for key, college_ids in values.items():
				for id in college_ids:
					college_data = all_college_queryset_mapping.get(id)
					if not college_data:
						continue
					temp_data[key].append(college_data)
					if college_data['college']:
						all_college_ids.add(college_data['college'])

			final_college_queryset_mapping[ranking_id] = temp_data

		for i in bubble:
			rid = i.get('max_ranking_id')
			latest_year = i.get('max_year')
			authority = i.get('ranking__ranking_authority')
			objs = ranking_list_mapping.get(rid, {})
			if not objs.get('overall_rank'):
				continue # if a college does not have a over_rank then it will not be considered for a bubble graph

			next_previous_college_ids_data = final_college_queryset_mapping.get(rid, {})
			college_ids = next_previous_college_ids_data.get('next_3_colleges', [])

			if college_ids:
				previous_college_ids = next_previous_college_ids_data.get('previous_college_ids', [])
				pivot_college_ids = next_previous_college_ids_data.get('pivot_college_id', [])
				next_3_college_data, previous_3_college_data, current_college_data = extract_college_graph_data_final(i.get('ranking__ranking_stream'),college_ids, previous_college_ids, pivot_college_ids)

				if i.get('ranking__ranking_stream'):
					try:
						
						domain_ = domain_name_data.get(i.get('ranking__ranking_stream'))
						sub_domain_name = sub_domain_names.get(i.get('ranking__ranking_stream'))
						temp_domain_dict = {
							'id': i.get('ranking__ranking_stream'),
							'name': domain_
						}
						if domain_:
							temp_domain_dict['domain_tab_name'] = sub_domain_name
						else:
							temp_domain_dict['domain_tab_name'] = None
					except Exception as e:
						print('error: ', e)
						temp_domain_dict = None

					if temp_domain_dict:
						data_singlets = {
							'latest_year': latest_year,
							'ranking_id': rid,
							'sub_domain_name': temp_domain_dict,
							'authority': authority,
							'previous_3_colleges_data': previous_3_college_data if previous_3_college_data else None,
							'current_college_data': current_college_data ,
							'next_3_colleges_data': next_3_college_data if next_3_college_data else None
						}
						context.append(data_singlets)
					else:
						pass
				elif i.get('ranking__ranking_stream') == 0 and i.get('ranking__ranking_entity') == 'Degree Colleges':
					if CollegePlacement.objects.filter(college_id=college_id).order_by('-year').first().entity_type == 'Degree Colleges':
						data_singlets = {
								'latest_year': latest_year,
								'ranking_id': rid,
								'sub_domain_name': None,
								'authority': authority,
								'previous_3_colleges_data': previous_3_college_data if previous_3_college_data else None,
								'current_college_data': current_college_data,
								'next_3_colleges_data': next_3_college_data if next_3_college_data else None
							}
						context.append(data_singlets)
					else :
						pass
				else :
					pass
		cached_graph = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key,context)
	return cached_graph


def extract_college_graph_data_final(stream_id, college_ids, previous_college_ids, pivot_college_ids):

	def extract_college_ids(college_data):
		return {college['college'] for college in college_data}  # Using set to remove duplicates

	college_ids_set = extract_college_ids(college_ids)
	previous_college_ids_set = extract_college_ids(previous_college_ids)
	pivot_college_ids_set = extract_college_ids(pivot_college_ids)

	# Combine all college IDs to minimize queries
	all_college_ids = college_ids_set | previous_college_ids_set | pivot_college_ids_set  # Union of sets

	# Fetch max year for all relevant college IDs in one query
	max_year_1 = (CollegePlacement.objects
		.filter(college_id__in=college_ids_set, published='published', stream_id=stream_id)
		.values('college_id')
		.aggregate(Max('year'))['year__max'])
	
	max_year_2 = (CollegePlacement.objects
		.filter(college_id__in=previous_college_ids_set, published='published', stream_id=stream_id)
		.values('college_id')
		.aggregate(Max('year'))['year__max'])
	
	max_year_3 = (CollegePlacement.objects
		.filter(college_id__in=pivot_college_ids_set, published='published', stream_id=stream_id)
		.values('college_id')
		.aggregate(Max('year'))['year__max'])

	max_years_list = [year for year in (max_year_1, max_year_2, max_year_3) if year is not None]
	master_college_placement_qset = CollegePlacement.objects.filter(college_id__in=all_college_ids, stream_id=stream_id, year__in=max_years_list, published='published').select_related('college').values(
        'id', 'college_id', 'college__name', 'student_count_hs', 'no_placed', 
        'median_salary', 'graduating_students', 'male_students', 
        'female_students', 'total_students', 'economical_backward', 
        'socially_challenged', 'admitted_students', 'year'
    )
	college_year_mapping = defaultdict(list)
	for placement in master_college_placement_qset:
		key = f"{placement['college_id']}_{placement['year']}"  # Unique key
		college_year_mapping[key].append(placement) 

	def fetch_college_data(college_list, max_year, college_year_mapping):
		res = []
		if max_year:
			for col_id in college_list:
				college_id_ = col_id['college']
				temp_pacement_data = college_year_mapping[f'{college_id_}_{max_year}']
				temp_dict = {}
				temp_dict['college'] = temp_pacement_data[0].get('college_id') if temp_pacement_data else 0
				temp_dict['college__name'] = temp_pacement_data[0].get('college__name') if temp_pacement_data else ""
				temp_dict['student_count_hs'] = temp_pacement_data[0].get('student_count_hs') if temp_pacement_data else 0
				temp_dict['overall_rank'] = col_id.get('overall_rank')
				total_no_placed = 0
				total_median_salary = 0
				total_graduating_students = 0
				total_male_students = 0
				total_female_students = 0
				total_students_count = 0
				total_economical_backward = 0
				total_socially_challenged = 0
				total_admitted_students = 0
				median_salary_count = 0 
				if temp_pacement_data:
					for place_data in temp_pacement_data:
						# Aggregate values
						total_no_placed += place_data['no_placed'] or 0
						total_median_salary += place_data['median_salary'] or 0
						total_graduating_students += place_data['graduating_students'] or 0
						total_male_students += place_data['male_students'] or 0
						total_female_students += place_data['female_students'] or 0
						total_students_count += place_data['total_students'] or 0
						total_economical_backward += place_data['economical_backward'] or 0
						total_socially_challenged += place_data['socially_challenged'] or 0
						total_admitted_students += place_data['admitted_students'] or 0
						median_salary_count = median_salary_count + 1 if place_data['median_salary'] else median_salary_count
				avg_median_salary = (total_median_salary / median_salary_count) if total_median_salary > 0 else 0

				if avg_median_salary % 1 == 0:
					temp_dict['median_salary'] = int(avg_median_salary) 
				else:
					temp_dict['median_salary'] = float(f'{avg_median_salary:.6f}')

				temp_dict['no_placed'] = total_no_placed
				temp_dict['graduating_students'] = total_graduating_students
				temp_dict['male_students'] = total_male_students
				temp_dict['female_students'] = total_female_students
				temp_dict['total_students'] = total_students_count
				temp_dict['admitted_students'] = total_admitted_students
				temp_dict['economical_backward'] = total_economical_backward
				temp_dict['socially_challenged'] = total_socially_challenged
				res.append(temp_dict)
		return res

	return (
		fetch_college_data(college_ids, max_year_1, college_year_mapping),
		fetch_college_data(previous_college_ids, max_year_2 , college_year_mapping),
		fetch_college_data(pivot_college_ids, max_year_3, college_year_mapping )
	)


def college_accredition_overview_helper(college_id, **kwargs):
	cache_key = f'institute_{college_id}_accredition_overview'
	flag = kwargs.get('flag') if kwargs else 0

	naac_rating_values = {
		"college_id":None,
		"grade":None,
		"cgpa":None,
		"added_on":None,
		"issue_date":None,
		"valid_upto":None,
		"cycle":None,
	}

	college_detail_es_helper = CollegeDetailCachingHelper()
	accredition_overview_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	if not accredition_overview_cached:
		naac_rating_values = CollegeApprovalNaccLog.objects.filter(college_id=college_id,course_id=None).values('college_id', 'grade',
																										 'cgpa', 'added_on',
																										 'issue_date',
																										 'valid_upto', 'cycle').order_by('-added_on').first()
		# if naac_rating_values and naac_rating_values.get('valid_upto'):
		# 	valid_date = datetime.fromisoformat(str(naac_rating_values.get('valid_upto'))).date()
		# 	if valid_date < (datetime.today() - timedelta(days=365)).date():
		# 		naac_rating_values['cycle'] = None
		# 	naac_rating_values['valid_upto'] = datetime.fromisoformat(str(naac_rating_values.get('valid_upto'))).date().strftime('%Y-%m-%d') if naac_rating_values.get('valid_upto') and naac_rating_values.get('cycle') else None

		if naac_rating_values:
			naac_rating_values['valid_upto'] = datetime.fromisoformat(str(naac_rating_values.get('valid_upto'))).date().strftime('%Y-%m-%d') if naac_rating_values.get('valid_upto') else None
			naac_rating_values['issue_date'] = (datetime.strptime(str(naac_rating_values.get('issue_date')), "%m-%Y")).strftime("%b' %Y") if naac_rating_values.get('issue_date') else None

		accreditation_approvals = extract_approval_accreditations(college_id)
		if accreditation_approvals['flag']:
			accreditations = accreditation_approvals['accreditation']
			approvals = accreditation_approvals['approvals']
			accreditation_info_tip = '''Accreditation is a process by which the quality of all the programmes is examined and certified normally by an external body of academics in a college. It validates and certifies the academic processes practiced within an institute are robust and relevant. The accreditation status awarded by NAAC is valid for a period of FIVE / SEVEN years as communicated in the Certificates issued.'''
			approval_info_tip = '''In India, a degree can only be delivered by an approved institution and awarded by an institution authorized to do so by an act of parliament or legislature. Approval of institutions can be in the form of affiliation, autonomy, constituent or even approved institution status accorded by a university'''
			context = {
				'rating_values': naac_rating_values,# if naac_rating_values and naac_rating_values.get('cycle') else {},
				'accreditations': accreditations,
				'approvals': approvals,
				'accreditation_info_tip': accreditation_info_tip,
				'approval_info_tip': approval_info_tip,
				'flag': int(1)
			}
		else:
			context = {
				'message': 'accreditations or approvals does not exist for the given college_id',
				'flag': None
			}
		accredition_overview_cached = context
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, context)
	return accredition_overview_cached


def college_top_rank_helper(college_id, **kwargs):
	cache_key = f'institute_{college_id}_college_top_rank'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_top_rank_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	
	if college_top_rank_cached:
		college_top_rank_cached = college_top_rank_cached.get('data')

	if not college_top_rank_cached:
		college = College.objects.get(id=college_id)
		entity_type = college.type_of_entity
	
		if college.popular_stream:
			stream = college.popular_stream
		else:
			course = CollegeCourse.objects.filter(college_id=college_id, published='published', status=1).values(
				"degree_domain").annotate(count=Count(id))
			course = course.order_by('count').first()
			
			if course:
				stream = course['degree_domain']
			else:
				stream = None
		rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Stream Wise Colleges',
										  ranking_stream=stream)
		rank_id = rank_ids.values_list('id', flat=True)
		rank = RankingUploadList.objects.filter(ranking_id__in=Subquery(rank_id)).order_by('-ranking__year')
		if not rank:
			return None
		rank = rank.filter(ranking__year=rank[0].ranking.year, college_id__isnull=False,
						   overall_rank__isnull=False).values('college_id').exclude(college_id=college_id)
						   
		colleges = College.objects.filter(id__in=Subquery(rank),type_of_entity=entity_type)
		serializer = serializers.OtherCampusesSerializer(colleges[:5], many=True)
		college_top_rank_cached = list(serializer.data)
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_top_rank_cached)
	return college_top_rank_cached

def college_top_rank_helper_v2(college_id, **kwargs):
	cache_key = f'institute_{college_id}_college_top_rank'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_top_rank_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key, flag=flag)
	
	if college_top_rank_cached:
		college_top_rank_cached = college_top_rank_cached.get('data')

	if not college_top_rank_cached:
		college = College.objects.filter(id=college_id).only('id','popular_stream', 'type_of_entity').first()
		entity_type = college.type_of_entity
	
		if college.popular_stream:
			stream = college.popular_stream
		else:
			course = CollegeCourse.objects.filter(college_id=college_id, published='published', status=1).values(
				"degree_domain").annotate(count=Count(id)).order_by('count').first()
			
			if course:
				stream = course['degree_domain']
			else:
				stream = None
		rank_id = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Stream Wise Colleges',
										  ranking_stream=stream).values_list('id', flat=True)
		rank = RankingUploadList.objects.filter(ranking_id__in=rank_id).order_by('-ranking__year')
		if not rank:
			return None
		rank = rank.filter(ranking__year=rank[0].ranking.year, college_id__isnull=False,
						   overall_rank__isnull=False).values('college_id').exclude(college_id=college_id)
						   
		colleges = College.objects.filter(id__in=Subquery(rank),type_of_entity=entity_type).only('id','name','location_id','relate_to','type_of_entity')[:5]
		serializer = serializers.InstituteOtherCampusesSerializer(colleges)
		college_top_rank_cached = serializer.serialize()
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_top_rank_cached)
	return college_top_rank_cached


def college_placement_filter_helper(college_id):
	filter_list = []
	a_list = []
	data_list = PlacementDegrees.objects.filter(college_placement__college_id=college_id).values('degree_id',
																						 'degree__domain__id',
																						 'degree__domain__name',
																						 'college_placement__programme').annotate(
		Count('degree'))
	for li in data_list:
		if li.get('degree_id') not in a_list:
			data_set = {
				# "degree_id" : li.get('degree_id'),
				"stream_name": li.get('degree__domain__name'),
				"stream_id": li.get('degree__domain__id'),
				"duration": li.get('college_placement__programme')
			}
			filter_list.append(data_set)
			a_list.append(li.get('degree_id'))
	filter_list = list({(v.get('stream_id'), v.get('duration')): v for v in filter_list}.values())
	return filter_list

def college_overview_insight_helper(college_id, stream_id, duration, ranking_authority):
	#####  for placemet_percentage insight
	insight_data_response = {}
	data_response={}
	college_placement_data = CollegePlacement.objects.filter(Q(college_id=college_id) & Q(published='published'))
	college_placement = college_placement_data.filter(stream=stream_id, programme=duration)
	max_year = college_placement.aggregate(Max('year'))['year__max']
	insight_data_response['insight_1'] = {}
	insight_data_response['insight_2'] = {}
	if college_placement.filter(year=max_year).exists():
		placement_insight_latest = get_placement_percentage(
			p_data=college_placement.filter(year=max_year).values('no_placed', 'graduating_students'))
		median_salary_insight_latest = get_avg_median_salary(
			ms_data=college_placement.filter(year=max_year).values('median_salary'))

		if college_placement.filter(year=max_year - 1).exists():
			placement_insight_old = get_placement_percentage(
				p_data=college_placement.filter(year=max_year - 1).values('no_placed', 'graduating_students'))
			median_salary_insight_old = get_avg_median_salary(
				ms_data=college_placement.filter(year=max_year).values('median_salary'))

			placement_percentage_diff = placement_insight_latest - placement_insight_old
			median_salary_diff = median_salary_insight_latest - median_salary_insight_old

			if median_salary_diff > 0:
				median_salary_status = 'increase'
			elif median_salary_diff < 0:
				median_salary_status = 'decrease'
			else:
				median_salary_status = 'no_change'

			if placement_percentage_diff > 0:
				percentage_status = 'increase'
			elif placement_percentage_diff < 0:
				percentage_status = 'decrease'
			else:
				percentage_status = 'no_change'

			try:
				diff_in_percentage = round(
					(abs(placement_insight_latest - placement_insight_old) / placement_insight_latest) * 100, 2)
			except ZeroDivisionError:
				diff_in_percentage = 0

			insight_data_response['insight_1'] = {
				"percentage_status": percentage_status,
				"placement_percentage_diff": placement_percentage_diff,
				"diff_in_percentage": diff_in_percentage,
			}
			insight_data_response['insight_2'] = {
				"median_salary_status": median_salary_status,
				"median_salary_diff": median_salary_diff
			}

	#####  for median_salary insight
	rankikg_upload_data = RankingUploadList.objects.filter(college=college_id)
	rank_id = rankikg_upload_data.filter(ranking__ranking_authority=ranking_authority).values(
		'ranking__ranking_authority', 'ranking__ranking_stream', 'ranking__ranking_entity').annotate(
		Max('ranking__year')).annotate(Max('ranking__id'))

	college_ranking_domain = []
	for i in rank_id:
		college_ranking = rankikg_upload_data.filter(ranking_id=i.get('ranking__id__max')).values('id',
																								  'ranking__id',
																								  'ranking__year',
																								  'overall_rank',
																								  'ranking__ranking_authority',
																								  'ranking__nirf_stream',
																								  'ranking__ranking_stream')
		placement_insight = get_insights_data(college_id=college_id, ranking_id=i.get('ranking__id__max'),
												   year=max_year, stream_id=stream_id, duration=duration, overall_rank=college_ranking[0].get('overall_rank'))

		try:
			domain = Domain.objects.filter(id=i.get('ranking__ranking_stream')).values('name', 'id')
		except:
			domain = None

		insight_data_response['insight_3'] = {
			"better_college_count": placement_insight[0],
			"placement_better_from": placement_insight[2]
		}
		insight_data_response['insight_4'] = {
			"better_college_count": placement_insight[0],
			"median_salary_better_from": placement_insight[1]
		}
		college_ranking_domain.append(college_ranking[0])
		college_ranking_domain.append(domain)

	data_response['insights'] = insight_data_response
	data_response['college_ranking'] = college_ranking_domain
	return data_response


def college_placement_detail_helper(college_id,**kwargs):
	cache_key = f'institute_{college_id}_college_placement_detail'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_placement_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not college_placement_cached:

		data_response={}
		placement_reviews = CollegeReview.objects.filter(
			Q(college_id=college_id) & Q(status=1))
		##### for over all rating
		total_overall_rating = placement_reviews.aggregate(Sum('overall_rating'))['overall_rating__sum']
		review_count = placement_reviews.count()

		clg_source = f"college/{college_id}/review-listing"
		link = UrlAlias.objects.filter(source=clg_source).values("alias")
		if link:
			url = f"https://www.careers360.com/{link[0].get('alias')}"
		else:
			url = None
		try:
			data_response['college_rating_overall'] = round((int(total_overall_rating or 0) / review_count) / 20, 1)
		except ZeroDivisionError:
			data_response['placement_overall_rating'] = 0
		data_response['review_count'] = review_count
		data_response['review_url'] = url

		##### for placement review section
		placement_reviews = placement_reviews.values('title', 'uid', 'added_on', 'description', 'post_anonymously',
													 'batch_graduation_year',
													 'graduation_year', 'college_course_id', 'overall_rating',
													 'infra_rating', 'placement_rating', 'faculty_rating',
													 'affordability_rating', 'placements', 'mark_status',
													 'college_life_rating').order_by('-added_on')

		review_limit = placement_reviews[:3]

		lists = []
		for review in review_limit:
			if review.get('placements'):
				review_detail = {}

				review_detail['title'] = review.get('title')
				review_detail['added_on'] = review.get('added_on')
				review_detail['description'] = review.get('description')
				review_detail['post_anonymously'] = review.get('post_anonymously')
				if review.get('placements'):
					review_detail['placements'] = review.get('placements')
				review_detail['mark_status'] = review.get('mark_status')

				if review.get('batch_graduation_year'):
					review_detail['year_graduation'] = review.get('batch_graduation_year')
				else:
					review_detail['year_graduation'] = review.get('graduation_year')

				if review.get('post_anonymously') or (not User.objects.filter(id=review.get('uid')).exists()):
					review_detail['user_name'] = 'Anonymous'
				else:
					user = User.objects.filter(id=review.get('uid')).values('id', 'name', 'profile_picture')
					review_detail['user_id'] = review.get('uid')
					review_detail['user_name'] = user[0].get('name') if user else None
					try:
						if user[0].get("profile_picture"):
							profile_picture = get_profile_picture_url(user[0].get("profile_picture"))
						else:
							profile_picture = None
					except Exception as e:
						profile_picture = None
					review_detail['user_profile_picture'] = get_profile_picture_url(user[0].get("profile_picture"))
					review_detail['user_url'] = url_helper.url_from_user_id(user[0]['id']) if user else None

				if review.get('college_course_id'):
					course_name = CollegeCourse.objects.filter(id=review.get('college_course_id')).values('course_name',
																										  'college_id', 'published')
					url = url_helper.course_url(review.get('college_course_id'), course_name[0]['college_id'])
					review_detail['course_id'] = review.get('college_course_id')
					review_detail['course_name'] = course_name[0]['course_name']
					if course_name[0]['published'] == 'published':
						review_detail['published'] = 1
					else:
						review_detail['published'] = 0
					if url:
						review_detail['course_url'] = url
				else:
					review_detail['course_name'] = ''

				review_detail['rating_infra'] = round(int(review.get('infra_rating') or 0) / 20, 1)
				review_detail['rating_placement'] = round(int(review.get('placement_rating') or 0) / 20, 1)
				review_detail['rating_faculty'] = round(int(review.get('faculty_rating') or 0) / 20, 1)
				review_detail['rating_affordability'] = round(int(review.get('affordability_rating') or 0) / 20, 1)
				review_detail['rating_college_life'] = round(int(review.get('college_life_rating') or 0) / 20, 1)
				review_detail['rating_overall'] = round(int(review.get('overall_rating') or 0) / 20, 1)

				lists.append(review_detail)
		data_response['placement_reviews'] = lists
		college_placement_cached = data_response
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_placement_cached)
	return college_placement_cached


def college_placement_detail_helper_v2(college_id,**kwargs):
	cache_key = f'institute_{college_id}_college_placement_detail'
	flag = kwargs.get('flag') if kwargs else 0
	college_detail_es_helper = CollegeDetailCachingHelper()
	college_placement_cached = college_detail_es_helper._get_college_from_redis_by_key(cache_key,flag=flag)

	if not college_placement_cached:
		data_response = {}
		placement_reviews = CollegeReview.objects.filter(college_id=college_id, status=1)
		placement_review_stats = placement_reviews.aggregate(
			total_overall_rating=Sum('overall_rating'),
		)
		total_overall_rating = placement_review_stats['total_overall_rating']

		clg_source = f"college/{college_id}/review-listing"
		link = UrlAlias.objects.filter(source=clg_source).values("alias")
		if link:
			url = f"https://www.careers360.com/{link[0].get('alias')}"
		else:
			url = None

		data_response['review_url'] = url

		##### for placement review section
		placement_reviews = placement_reviews.values('title', 'uid', 'added_on', 'description', 'post_anonymously',
													 'batch_graduation_year',
													 'graduation_year', 'college_course_id', 'overall_rating',
													 'infra_rating', 'placement_rating', 'faculty_rating',
													 'affordability_rating', 'placements', 'mark_status',
													 'college_life_rating').order_by('-added_on')
		review_count = len(placement_reviews) 
		data_response['review_count'] = review_count
		try:
			data_response['college_rating_overall'] = round((int(total_overall_rating or 0) / review_count) / 20, 1)
		except ZeroDivisionError:
			data_response['placement_overall_rating'] = 0
		review_limit = placement_reviews[:3]
  
		user_ids = [review['uid'] for review in review_limit]
		course_ids = [review['college_course_id'] for review in review_limit]
		user_queryset = User.objects.filter(id__in=user_ids).values('id', 'name', 'profile_picture')
		user_queryset_mapping = {user['id']:user for user in user_queryset}
		course_queryset = CollegeCourse.objects.filter(id__in=course_ids).values('id', 'course_name', 'college_id', 'published')
		course_queryset_mapping = {course['id']: course for course in course_queryset}
		course_url_alias = [f'college/{course["college_id"]}/course/{course["id"]}' for course in course_queryset]
		alias_mapping = dict(UrlAlias.objects.filter(source__in=course_url_alias).values_list('source','alias'))

		lists = []
		for review in review_limit:
			if review.get('placements'):
				review_detail = {}

				review_detail['title'] = review.get('title')
				review_detail['added_on'] = review.get('added_on')
				review_detail['description'] = review.get('description')
				review_detail['post_anonymously'] = review.get('post_anonymously')
				if review.get('placements'):
					review_detail['placements'] = review.get('placements')
				review_detail['mark_status'] = review.get('mark_status')

				if review.get('batch_graduation_year'):
					review_detail['year_graduation'] = review.get('batch_graduation_year')
				else:
					review_detail['year_graduation'] = review.get('graduation_year')

				if review.get('post_anonymously') or (not user_queryset_mapping.get(review.get('uid'))):
					review_detail['user_name'] = 'Anonymous'
				else:
					user = user_queryset_mapping.get(review.get('uid'))
					review_detail['user_id'] = review.get('uid')
					review_detail['user_name'] = user['name'] if user else None

					review_detail['user_profile_picture'] = get_profile_picture_url(user.get("profile_picture",''))
					review_detail['user_url'] = url_helper.url_from_user_id(user['id']) if user else None

				if review.get('college_course_id'):
					course_name = course_queryset_mapping.get(review.get('college_course_id'))
					course_url_source = f'college/{course_name["college_id"]}/course/{review.get("college_course_id")}'
					url = alias_mapping.get(course_url_source, '')
					if 'courses-certifications' in url:
						url = f'https://www.careers360.com/{url}'
					
					review_detail['course_id'] = review.get('college_course_id')
					review_detail['course_name'] = course_name['course_name']
					review_detail['published'] = 1 if course_name['published'] == 'published' else 0
					if url:
						review_detail['course_url'] = url
				else:
					review_detail['course_name'] = ''

				review_detail['rating_infra'] = round(int(review.get('infra_rating') or 0) / 20, 1)
				review_detail['rating_placement'] = round(int(review.get('placement_rating') or 0) / 20, 1)
				review_detail['rating_faculty'] = round(int(review.get('faculty_rating') or 0) / 20, 1)
				review_detail['rating_affordability'] = round(int(review.get('affordability_rating') or 0) / 20, 1)
				review_detail['rating_college_life'] = round(int(review.get('college_life_rating') or 0) / 20, 1)
				review_detail['rating_overall'] = round(int(review.get('overall_rating') or 0) / 20, 1)

				lists.append(review_detail)
		data_response['placement_reviews'] = lists
		college_placement_cached = data_response
		college_detail_es_helper._create_or_update_college_from_redis_by_key(cache_key, college_placement_cached)
	return college_placement_cached


def college_download_brochure_course_hepler(college_id):
	college = College.objects.get(id=college_id)
	brochure_courses = []

	current_college_courses = CollegeCourse.objects.filter(college_id=college_id,
														   brochure_pdf_path__isnull=False,published='published',status=1).annotate(
		brochure_pdf_path_full=Concat(V('https://cache.careers360.mobi/media'), 'brochure_pdf_path')).values('id',
																											 'course_name',
																											 'brochure_pdf_path_full',
																											 'degree_domain')
	brochure_courses.append({
		'label': college.name,
		'options': current_college_courses
	})

	for college in College.objects.filter(entity_reference=college_id):
		current_college_courses = CollegeCourse.objects.filter(college_id=college.id,
															   brochure_pdf_path__isnull=False,published='published',status=1).annotate(
			brochure_pdf_path_full=Concat(V('https://cache.careers360.mobi/media'), 'brochure_pdf_path')).values(
			'id', 'course_name', 'brochure_pdf_path_full', 'degree_domain')
		brochure_courses.append(
			{
				'label': college.name,
				'options': current_college_courses
			}
		)
	return brochure_courses


def affiliated_detail_serializer_helper(college_ids,college_status):
	serialied_data = []
	college_data = College.objects.filter(id__in=college_ids).values('id','name','short_name','ownership','popular_stream','type_of_entity','sub_entity')
	
	courses_count = CollegeCourse.objects.filter(college_id__in=college_ids,published='published', status=1).values('college_id').annotate(course_count=Count('id'))

	ownership_wiki = {
		1 : "Public/Government",
		2 : "Private"
	}

	for college in college_data:
		for course in courses_count:
			if college.get('id') == course.get('college_id'):
				college['course_count']=course.get('course_count')
				ownership_id = college.get('ownership')
				ownership_string = ownership_wiki[ownership_id]
				college['ownership'] = {
					'ownership_id':ownership_id,
					'ownership_string':ownership_string
				}
		popular_stream = college.get('popular_stream')
		if popular_stream :
			stream = popular_stream
		else:
			course = CollegeCourse.objects.filter(college_id=college.get('id'),published='published',status=1).values("degree_domain").annotate(count=Count(id))
			course = course.order_by('count').first()
			stream = course['degree_domain'] if course else None
		

		current_year = datetime.today().year
		rank_showing_year = [current_year , current_year-1, current_year+1]

		stream_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Stream Wise Colleges',ranking_stream=stream, year__in=rank_showing_year).order_by('-year')
		stream_rank_id = stream_rank_ids.values_list('id',flat=True)
		stream_rank = RankingUploadList.objects.filter(college_id=college.get('id'),ranking_id__in=Subquery(stream_rank_id)).order_by('-ranking__year')

		overall_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Overall',ranking_stream=0, year__in=rank_showing_year).order_by('-year')
		overall_rank_id = overall_rank_ids.values_list('id',flat=True)
		overall_rank = RankingUploadList.objects.filter(college_id=college.get('id'),ranking_id__in=Subquery(overall_rank_id)).order_by('-ranking__year')

		university_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Universities',ranking_stream=0, year__in=rank_showing_year).order_by('-year')
		university_rank_id = university_rank_ids.values_list('id',flat=True)
		university_rank = RankingUploadList.objects.filter(college_id=college.get('id'),ranking_id__in=Subquery(university_rank_id)).order_by('-ranking__year')

		degree_colleges_rank_ids = Ranking.objects.filter(ranking_authority='NIRF', ranking_entity='Degree Colleges',ranking_stream=0, year__in=rank_showing_year).order_by('-year')
		degree_colleges_rank_id = degree_colleges_rank_ids.values_list('id',flat=True)
		degree_rank = RankingUploadList.objects.filter(college_id=college.get('id'),ranking_id__in=Subquery(degree_colleges_rank_id)).order_by('-ranking__year')

		rank = None
		
		if overall_rank:
			ranking_stream = 0
			ranking_entity = overall_rank_ids[0].ranking_entity
			rank = overall_rank
		elif university_rank:
			ranking_stream = 0
			ranking_entity = university_rank_ids[0].ranking_entity
			rank = university_rank
		elif degree_rank:
			ranking_stream = 0
			ranking_entity = degree_colleges_rank_ids[0].ranking_entity
			rank = degree_rank
		elif stream_rank:
			ranking_stream = stream
			ranking_entity = stream_rank_ids[0].ranking_entity
			rank = stream_rank

		if rank:
			rank = rank[0]
			college['rank'] = rank.overall_rank
			if rank.ranking and rank.ranking.nirf_stream:
				college['nirf_stream'] = rank.ranking.nirf_stream
			else:
				college['nirf_stream'] = None
		else:
			college['rank'] = None
			college['nirf_stream'] = None
		
		url = url_helper.college_url(college.get('id'))
		college['college_url'] = url
		college['course_url'] = url+'/courses' if url else None
		
		degrees_ids = CollegeCourse.objects.filter(college_id = college.get('id'),published= "published").exclude(credential=2).values_list("degree_id", flat=True).distinct().count()
		college['degree_count'] = degrees_ids
		
		accreditation_colleges = CollegeAccrediationApproval.objects.filter(college_id=college['id'],value__in=[3,4,5],status='published').values_list('value',flat=True)
		if accreditation_colleges:
			if college_status:
				if '4' in accreditation_colleges and 4 in college_status:
					college['college_type_value'] = 4
					college['college_type_value_label'] = 'Autonomous College'
				if '3' in accreditation_colleges and 3 in college_status:
					college['college_type_value'] = 3
					college['college_type_value_label'] = 'Affiliated College'
				if '5' in accreditation_colleges and 5 in college_status:
					college['college_type_value'] = 5
					college['college_type_value_label'] = 'Constituent College'
			else:
				if '4' in accreditation_colleges :
					college['college_type_value'] = 4
					college['college_type_value_label'] = 'Autonomous College'
				if '3' in accreditation_colleges :
					college['college_type_value'] = 3
					college['college_type_value_label'] = 'Affiliated College'
				if '5' in accreditation_colleges :
					college['college_type_value'] = 5
					college['college_type_value_label'] = 'Constituent College'
		
		if college['sub_entity'] in [1,2,3,4,5,7]:
			college['college_type_value'] = 2
			college['college_type_value_label'] = 'Department College'
		elif college['sub_entity'] in [6]:
			college['college_type_value'] = 6
			college['college_type_value_label'] = 'Campus College'
		elif college['sub_entity'] in [8]:
			college['college_type_value'] = 8
			college['college_type_value_label'] = 'Offshore Campus'
		if college['ownership'] and type(college['ownership']) not in [dict]:
			ownership_id = college['ownership']
			college['ownership'] = {
					'ownership_id':ownership_id,
					'ownership_string':ownership_wiki[ownership_id]
				}
		college['course_count'] = college.get("course_count",0)
		serialied_data.append(college)

	return serialied_data

def affiliated_detail_serializer_helper_v2(college_ids, college_status):
	serialied_data = []
	ownership_wiki = {
		1 : "Public/Government",
		2 : "Private"
	}
	college_data = College.objects.filter(id__in=college_ids).values('id','name','short_name','ownership','popular_stream','type_of_entity','sub_entity')
	courses_count = CollegeCourse.objects.filter(college_id__in=college_ids,published='published', status=1).values('college_id').annotate(course_count=Count('id'))
	college_ids = [college['id'] for college in college_data]
	no_popular_stream_college_ids = [college['id'] for college in college_data if not college['popular_stream']]
	no_popular_stream_college_degree_mapping = {}
	if no_popular_stream_college_ids:
		courses = (
			CollegeCourse.objects.filter(
				college_id__in=no_popular_stream_college_ids, published='published', status=1
			)
			.exclude(degree_domain__isnull=True)  
			.values('college_id', 'degree_domain')
			.annotate(count=Count('id'))
			.order_by('-count')  
		)
		seen_colleges = set()
		for course in courses:
			college_id = course['college_id']
			if college_id not in seen_colleges:  # Ensures only the top result per college_id is picked
				no_popular_stream_college_degree_mapping[college_id] = course['degree_domain']
				seen_colleges.add(college_id)
    
	college_stream_mapping = {
		college['id']: college['popular_stream'] or no_popular_stream_college_degree_mapping.get(college['id'])
		for college in college_data
	}
	college_streams_ids = list(college_stream_mapping.values()) + [0]
 
	current_year = datetime.today().year
	rank_showing_year = [current_year , current_year-1, current_year+1]
	ranking_queryset = (
		Ranking.objects.filter(
			ranking_authority='NIRF',
			year__in=rank_showing_year,
			ranking_entity__in=['Stream Wise Colleges', 'Overall', 'Universities', 'Degree Colleges'],
			ranking_stream__in = college_streams_ids
		)
		.order_by('-year')
		.values_list('id', 'ranking_entity', 'ranking_stream')  
	)
 
	stream_rank_id_mapping = defaultdict(list)
	stream_rank_ids = []
	overall_rank_id = []
	university_rank_id = []
	degree_colleges_rank_id = []

	for rank_id, entity, ranking_stream in ranking_queryset:
		if entity == 'Stream Wise Colleges':
			stream_rank_id_mapping[ranking_stream].append(rank_id)
			stream_rank_ids.append(rank_id)
		elif entity == 'Overall' and ranking_stream == 0:
			overall_rank_id.append(rank_id)
		elif entity == 'Universities' and ranking_stream == 0:
			university_rank_id.append(rank_id)
		elif entity == 'Degree Colleges' and ranking_stream == 0:
			degree_colleges_rank_id.append(rank_id)
   
	
	overall_rank = RankingUploadList.objects.filter(college_id__in=college_ids, ranking_id__in=overall_rank_id).order_by('-ranking__year')
	overall_rank_mapping = {}
	for _rank in overall_rank:
		if _rank.college_id not in overall_rank_mapping:
			overall_rank_mapping[_rank.college_id] = _rank
  
	university_rank = RankingUploadList.objects.filter(college_id__in=college_ids, ranking_id__in=university_rank_id).order_by('-ranking__year')
	university_rank_mapping = {}
	for _rank in university_rank:
		if _rank.college_id not in university_rank_mapping:
			university_rank_mapping[_rank.college_id] = _rank
  
	degree_rank = RankingUploadList.objects.filter(college_id__in=college_ids,ranking_id__in=degree_colleges_rank_id).order_by('-ranking__year')
	degree_rank_mapping = {}
	for _rank in degree_rank:
		if _rank.college_id not in degree_rank_mapping:
			degree_rank_mapping[_rank.college_id] = _rank
   
	stream_rank_quset = RankingUploadList.objects.filter(college_id__in=college_ids,ranking_id__in=stream_rank_ids).order_by('-ranking__year')
	ranking_id_wise_rank_data_mapping = defaultdict(list)
	for _rank in stream_rank_quset:
		ranking_id_wise_rank_data_mapping[_rank.ranking_id].append(_rank)
  
	stream_wise_rank_mapping = {}
	for college_id in college_ids:
		stream_id = college_stream_mapping.get(college_id)
		rank_ids = stream_rank_id_mapping.get(stream_id,[])
		for rank_id in rank_ids:
			rank_data = ranking_id_wise_rank_data_mapping.get(rank_id)
			if rank_data and college_id not in stream_wise_rank_mapping:
				stream_wise_rank_mapping[college_id] = rank_data[0]

	rank_data_by_college_ids = {}
	for college in college_data:
		college_id = college.get('id')
		college_rank = overall_rank_mapping.get(college_id) or university_rank_mapping.get(college_id) or degree_rank_mapping.get(college_id) or stream_wise_rank_mapping.get(college_id)
		rank_data_by_college_ids[college_id] = college_rank
  
	college_url_sources = [f'college/{college_id}' for college_id in college_ids]
	college_alias_mapping = dict(UrlAlias.objects.values_list('source','alias').filter(source__in=college_url_sources))
	college_degree_count_mapping = dict(
		CollegeCourse.objects.filter(
			college_id__in=college_ids, published="published"
		)
		.exclude(credential=2)
		.values_list("college_id")  # Group by college_id
		.annotate(degree_count=Count("degree_id", distinct=True))  # Count distinct degree_id per college
	)

	accreditation_colleges_quset = CollegeAccrediationApproval.objects.filter(college_id__in=college_ids, value__in=[3,4,5],status='published').values('college_id', 'value')
	accreditation_colleges_quset_mapping = defaultdict(list)
	for data in accreditation_colleges_quset:
		accreditation_colleges_quset_mapping[data['college_id']].append(data['value'])

	for college in college_data:
		college_id = college.get('id')
		for course in courses_count:
			if college_id == course.get('college_id'):
				college['course_count']=course.get('course_count')
				ownership_id = college.get('ownership')
				ownership_string = ownership_wiki[ownership_id]
				college['ownership'] = {
					'ownership_id':ownership_id,
					'ownership_string':ownership_string
				}
		
		rank = rank_data_by_college_ids.get(college.get('id'), None)
		if rank:
			college['rank'] = rank.overall_rank
			if rank.ranking and rank.ranking.nirf_stream:
				college['nirf_stream'] = rank.ranking.nirf_stream
			else:
				college['nirf_stream'] = None
		else:
			college['rank'] = None
			college['nirf_stream'] = None
		
		url = college_alias_mapping.get(f'college/{college_id}', None)
		college['college_url'] = url
		college['course_url'] = url+'/courses' if url else None
		
		college['degree_count'] = college_degree_count_mapping.get(college_id,0)
		accreditation_colleges = accreditation_colleges_quset_mapping.get(college_id)
		if accreditation_colleges:
			if college_status:
				if '4' in accreditation_colleges and 4 in college_status:
					college['college_type_value'] = 4
					college['college_type_value_label'] = 'Autonomous College'
				if '3' in accreditation_colleges and 3 in college_status:
					college['college_type_value'] = 3
					college['college_type_value_label'] = 'Affiliated College'
				if '5' in accreditation_colleges and 5 in college_status:
					college['college_type_value'] = 5
					college['college_type_value_label'] = 'Constituent College'
			else:
				if '4' in accreditation_colleges :
					college['college_type_value'] = 4
					college['college_type_value_label'] = 'Autonomous College'
				if '3' in accreditation_colleges :
					college['college_type_value'] = 3
					college['college_type_value_label'] = 'Affiliated College'
				if '5' in accreditation_colleges :
					college['college_type_value'] = 5
					college['college_type_value_label'] = 'Constituent College'
		
		if college['sub_entity'] in [1,2,3,4,5,7]:
			college['college_type_value'] = 2
			college['college_type_value_label'] = 'Department College'
		elif college['sub_entity'] in [6]:
			college['college_type_value'] = 6
			college['college_type_value_label'] = 'Campus College'
		elif college['sub_entity'] in [8]:
			college['college_type_value'] = 8
			college['college_type_value_label'] = 'Offshore Campus'
		if college['ownership'] and type(college['ownership']) not in [dict]:
			ownership_id = college['ownership']
			college['ownership'] = {
					'ownership_id':ownership_id,
					'ownership_string':ownership_wiki[ownership_id]
				}
		college['course_count'] = college.get("course_count",0)
		serialied_data.append(college)

	return serialied_data



def college_review_detail_filter_helper(request_data):

	college_id  =request_data.get('college_id')
	verified    =request_data.get('verified')
	rating      =request_data.get('rating') 
	sort_by     =request_data.get('sort_by') 
	review_category=request_data.get('review_category')
 
	study_mode= degree_id=  branch_id= None
	if request_data.get('study_mode'):
		study_mode=request_data.get('study_mode').split(',')
	if request_data.get('degree'):
		degree_id=request_data.get('degree').split(',')
	if request_data.get('branch'):
		branch_id=request_data.get('branch').split(',')
	
	count_review = None
	formatted_degrees = []
	formatted_branches = []
	study_mode_formatted = []
	college_avg_parameter_rating = None

	study_mode_wiki = {
		1: "Part time",
		2: "Full time",
		3: "Distance",
		4: "Online"
	}

	review_detail = get_object_review(college_id)
	review_detail_fields = review_detail

	college_avg_parameter_rating = review_detail_fields.aggregate(Avg('infra_rating'), Avg('placement_rating'),
																Avg('faculty_rating'),Avg('affordability_rating'),
																Avg('college_life_rating'), Avg('overall_rating'))
	if verified:
		review_detail_fields = review_detail_fields.filter(mark_status='pv')

	if rating:
		review_detail_fields = review_detail_fields.filter(overall_rating__lte=int(rating) * 20,overall_rating__gte=(int(rating) - 1) * 20)

	if degree_id:
		review_detail_fields = review_detail_fields.filter(college_course__degree_id__in=degree_id)

	if branch_id:
		review_detail_fields = review_detail_fields.filter(college_course__branch_id__in=branch_id)

	if study_mode:
		review_detail_fields = review_detail_fields.filter(college_course__study_mode__in=study_mode)


	degrees = review_detail_fields.annotate(degree_id=F('college_course__degree_id'),degree_name=F('college_course__degree__name')).filter(degree_id__isnull=False).values('degree_id', 'degree_name').distinct().order_by('degree_id')
	for obj in degrees:
		formatted_degrees.append({'id': obj.get('degree_id'), 'label': obj.get('degree_name'), 'value': obj.get('degree_name')})


	branches = review_detail_fields.annotate(branch_id=F('college_course__branch_id'),branch_name=F('college_course__branch__name')).filter(branch_id__isnull=False).values('branch_id', 'branch_name').distinct().order_by('branch_id')
	for obj in branches:
		formatted_branches.append({'id': obj.get('branch_id'), 'label': obj.get('branch_name'), 'value': obj.get('branch_name')})


	study_mode_ = review_detail_fields.annotate(study_mode=F('college_course__study_mode')).filter(study_mode__isnull=False).values('study_mode').distinct().order_by('study_mode')
	for i in study_mode_:
		ctx = {}
		ctx['id'] = i['study_mode']
		ctx['value'] = study_mode_wiki[i['study_mode']]
		ctx['label'] = study_mode_wiki[i['study_mode']]
		study_mode_formatted.append(ctx)
	
	
	count_review = review_detail.count()
	context = {
		'college_avg_parameter_rating':college_avg_parameter_rating,
		'degree':formatted_degrees,
		'branch':formatted_branches,
		'study_mode':study_mode_formatted,
		'count_review':count_review
		}

	return context

def get_cid_from_slug(slug):
	#### created for CourseListingH1TagAPI Exception Handel
	cache_key = f'get_cid_from_slug_{slug}'
	college_id = 0
	try:
		temp_col_id = cache.get(cache_key)
		if not temp_col_id:
			temp_col_id = UrlAlias.objects.filter(alias=slug, source__isnull=False).first().source
			cache.set(cache_key, temp_col_id, settings.MAX_CACHE_TIMEOUT)
	except Exception as e:
		return college_id
	
	try:
		if re.search('college\/(.*\d)\/',temp_col_id):
			college_id=re.search('college\/(.*\d)\/',temp_col_id).group(1)
		elif re.search('college\/(.*\d)',temp_col_id):
			college_id = re.search('college\/(.*\d)',temp_col_id).group(1)
		else:
			college_id = 0
		return college_id
	except Exception as e:
		return college_id

def college_exam_dates_helper(college_id, year):

	
	examdict ={}
	col_exam_ids = CollegeExam.objects.filter(college_id=college_id, exam__instance_year=year).values_list('exam_id',flat=True)
	exams = Exam.objects.filter(id__in=col_exam_ids, instance_year=year)
	ug_exams = exams.annotate(converted_education=Case(When(preferred_education_level_id__in=[6,7,8,17], then=1))).filter(converted_education=1)
	pg_exams = exams.annotate(converted_education=Case(When(preferred_education_level_id__in=[14,15,16,18], then=2))).filter(converted_education=2)
	ug_exams_list = [get_dates(i) for i in ug_exams if get_dates(i) is not None]
	pg_exams_list = [get_dates(i) for i in pg_exams if get_dates(i) is not None]
	examdict['UG_Exams'] = ug_exams_list
	examdict['PG_Exams'] = pg_exams_list
	return (examdict)

def college_certification_dates_helper(college_id, course_id, date_time_now):
	"""
		This method is a helper function for CollegeCertificationDatesAPI.
		Args:
			college_id (string): Id to fetch college country_id, type_of_entity 
			date_time_now (datetime): date_time_now to show upcoming or running certification courses by comparing.
		Returns:
			list: result_set(list of certification data if found.)
	"""

	date_type_mapping = {
		0:"Other",
		1:"Enrollment Date",
		2:"Course Commencement Date",
		3:"Late Fees",
		4:"Application Date",
		5:"Ongoing",
		6:"Certificate Exam Date"
	}
	result_set = []
	college = College.objects.filter(id = college_id).values("country_id", "type_of_entity").first()
	# Checking whether college is a inidan college/University or not.
	if college['country_id'] == 1 and college['type_of_entity'] in [1, 2]:
		result = ProgrammeDate.objects.filter(status=1, course_id=course_id).values("date_type", "start_date", "end_date", "tentative_date")		
		date_time_now = pytz.utc.localize(date_time_now)
		for item in result:
			try:
				tentative_date = None
				if item['tentative_date'] is not None:
					if item['tentative_date'] > date_time_now:
						tentative_date = convert_gmt_to_ist_time(item['tentative_date'])
				
				if item['start_date'] and item['end_date']:
					if item['start_date'] < item['end_date']:
						if item['start_date'] < date_time_now:
							if item['end_date'] > date_time_now:
								result_set.append({
									"date_type":date_type_mapping[item['date_type']],
									"start_date":convert_gmt_to_ist_time(item['start_date']),
									"end_date":convert_gmt_to_ist_time(item['end_date']),
									"tentative_date":tentative_date
								})
						else:
							result_set.append({
									"date_type":date_type_mapping[item['date_type']],
									"start_date":convert_gmt_to_ist_time(item['start_date']),
									"end_date":convert_gmt_to_ist_time(item['end_date']),
									"tentative_date":tentative_date
								})
				elif item['start_date'] and item['end_date'] is None:
					if item['start_date'] > date_time_now:
						result_set.append({
								"date_type":date_type_mapping[item['date_type']],
								"start_date":convert_gmt_to_ist_time(item['start_date']),
								"end_date":None,
								"tentative_date":tentative_date
							})
				elif item['start_date'] is None and item['end_date']:
					if item['end_date'] > date_time_now:
						result_set.append({
								"date_type":date_type_mapping[item['date_type']],
								"start_date":None,
								"end_date":convert_gmt_to_ist_time(item['end_date']),
								"tentative_date":tentative_date
							})
				else:
					if tentative_date is not None:
						result_set.append({
								"date_type":date_type_mapping[item['date_type']],
								"start_date":None,
								"end_date":None,
								"tentative_date":tentative_date
							})
			except Exception as e:
				print(f"Error occur at college_certification_dates_helper:- {e}", college_id)
	return result_set

def college_page_view(entity_type=None, entity_id=None, ip=None, device_type=None):
	if entity_type and entity_id:
		pass
		# base_hit = BaseHit.objects.create(entity_type=entity_type, entity_id=entity_id, ip=ip, device_type=device_type)
	return

def get_client_ip(request):
	x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
	if x_forwarded_for:
		ip = x_forwarded_for.split(',')[0]
	else:
		ip = request.META.get('REMOTE_ADDR')
	return ip

def get_user_ip(request):
	return request.data.get('user_ip','127.0.0.1') 


def get_enrolled_placement_data(course_datas, course_duration):
	"""
	  input list of course_datas and course_duration
	  check sequence of year present or not
	  output list of sequence year and percentage of placement
	"""
	enrollment = None
	placement = None
	try:
		latest_two_years = [course_datas[0][0], course_datas[1][0]]
		placement_data = []
		for id, year in enumerate(latest_two_years):
			validate_year = None
			count = 0
			for key, data in enumerate(course_datas[id:id + course_duration]):
				if key == 0:
					placement = data[1]
					validate_year = data[0]
				elif key == len(course_datas[id:id + course_duration]) - 1:
					if validate_year-count != data[0]:
						pass
					enrollment = data[3]
					try:
						percentage_placement = (placement / enrollment) * 100
					except:
						percentage_placement = 0
					if percentage_placement > 100:
						percentage_placement = 100
						placement_data.append([year, int(round(percentage_placement))])
					elif percentage_placement >= 1:
						placement_data.append([year, int(round(percentage_placement))])
					
				else:
					if validate_year-count != data[0]:
						return []
				count = count + 1
		if len(placement_data) == 2:
			return placement_data
		else:
			return []
	except:
		return []

def get_course_data(level_value):
	course_placement_data = []
	for course_name, percentage_details in level_value.items():
		course_data = {}
		course_data['course_name'] = course_name
		course_data['placement_details'] = [{'year': f'{i[0]}-{i[0]+1}', 'percentage': i[1]} for i in percentage_details]
		course_placement_data.append(course_data)
	return course_placement_data

def get_domain_data(domain_value):
	levels = []
	for level_id, level_value in domain_value.items():
		level_obj = {}
		level_obj['level_name'] = PreferredEducationLevel.objects.get(id=int(level_id)).name
		level_obj['course_data'] = get_course_data(level_value)
		levels.append(level_obj)
	return levels

def get_aicte_formatted_data(data):
	aicte_placements = []
	for domain_id, domain_value in data.items():
		domain_obj = {}
		domain_name = Domain.objects.get(id=int(domain_id)).name
		domain_data = get_domain_data(domain_value)
		domain_obj['domain_name'] = domain_name
		domain_obj['domain_data'] = domain_data
		aicte_placements.append(domain_obj)
	return aicte_placements


def college_placement_graph_helper(*args, **kwargs):
	college_id = kwargs.get('college_id')
	flag = kwargs.get('flag')
	aiect_course_ids = []

	college_placement_graph_key = f"institute_{college_id}_aicte_placement_graph"
	college_detail_es_helper = CollegeDetailCachingHelper()
	aicte_placement_data = college_detail_es_helper._get_college_from_redis_by_key(college_placement_graph_key, flag=flag)

	if not aicte_placement_data:
		aicte_data = get_data_from_django(
			'SELECT aicte_placement.course_id,colleges_courses.college_id,aicte_placement.year,aicte_placement.enrollment,aicte_placement.intake,aicte_placement.placement,colleges_courses.course_name,colleges_courses.level,colleges_courses.course_duration,colleges_courses.degree_domain,colleges_courses.status FROM aicte_placement INNER JOIN colleges_courses on colleges_courses.id = aicte_placement.course_id where colleges_courses.college_id=%s and colleges_courses.status=1 and colleges_courses.credential !=2 order by aicte_placement.year DESC',
			[college_id])

		for data in aicte_data:
			if data['course_id'] not in aiect_course_ids:
				aiect_course_ids.append(data['course_id'])

		aicte_placement_dict = dict()
		temp_aicte_dict = dict()
		# Below line are forming the structure of aicte data nested dictionary with parent key as domain name
		for course_id in aiect_course_ids:
			for data in aicte_data:
				if data['course_id'] == course_id:
					try:
						if temp_aicte_dict[data['degree_domain']]:
							try:
								temp_aicte_dict[data['degree_domain']][data['level']][
									data['course_name']] = \
									temp_aicte_dict[data['degree_domain']][data['level']][
										data['course_name']] + [
										[data['year'], data['placement'], (data['course_duration'] // 12),
										 data['enrollment']]]
							except:
								try:
									temp_aicte_dict[data['degree_domain']][data['level']][
										data['course_name']] = [
										[data['year'], data['placement'], (data['course_duration'] // 12),
										 data['enrollment']]]
								except:
									try:
										temp_aicte_dict[data['degree_domain']][data['level']] = {
											data['course_name']: [
												[data['year'], data['placement'], (data['course_duration'] // 12),
												 data['enrollment']]]}
									except:
										pass
					except:
						try:
							temp_aicte_dict[data['degree_domain']] = {
								**temp_aicte_dict[[data['degree_domain']]][data['level']],
								data['course_name']: [
									[data['year'], data['placement'], (data['course_duration'] // 12),
									 data['enrollment']]]}
						except:
							temp_aicte_dict[data['degree_domain']] = {data['level']: {
								data['course_name']: [[data['year'], data['placement'], (data['course_duration'] // 12),
													   data['enrollment']]]}}

		aicte_placement_dict = copy.deepcopy(temp_aicte_dict)

		# Below lines are validating the sequence year present or not
		for level, level_value in temp_aicte_dict.items():
			for domain, domain_value in level_value.items():
				for course, course_value in domain_value.items():
					if course_value[0][2]+1 <= len(course_value):
						course_duration = int(course_value[0][2] + 1)
						course_datas = course_value[:course_duration]
						lastest_year_datas = get_enrolled_placement_data(course_datas, course_duration - 1)
						aicte_placement_dict[level][domain][course] = lastest_year_datas
						if len(aicte_placement_dict[level][domain][course]) < 1:
							aicte_placement_dict[level][domain].pop(course)
							if len(aicte_placement_dict[level][domain]) < 1:
								aicte_placement_dict[level].pop(domain)
								if len(aicte_placement_dict[level]) < 1:
									aicte_placement_dict.pop(level)
					else:
						aicte_placement_dict[level][domain].pop(course)
						if len(aicte_placement_dict[level][domain]) < 1:
							aicte_placement_dict[level].pop(domain)
						if len(aicte_placement_dict[level]) < 1:
							aicte_placement_dict.pop(level)

		for key, value in aicte_placement_dict.items():
			for level,level_values in value.items():
				aicte_placement_dict[key][level] = dict(sorted(level_values.items()))
			aicte_placement_dict[key] = dict(sorted(value.items()))

		aicte_placement_dict = dict(sorted(aicte_placement_dict.items()))
		aicte_placement_data = get_aicte_formatted_data(aicte_placement_dict)
		college_detail_es_helper._create_or_update_college_from_redis_by_key(college_placement_graph_key, aicte_placement_data)
		return aicte_placement_data
	return aicte_placement_data


def college_aicte_query_helper(college_id):
	try:
			#   (aicte_placement.placement/aicte_placement.enrollment)*100 as percentage ,
		return get_data_from_django(
			'SELECT aicte_placement.course_id,colleges_courses.college_id,aicte_placement.year,aicte_placement.enrollment,aicte_placement.intake,aicte_placement.placement,colleges_courses.course_name,colleges_courses.level,colleges_courses.course_duration,colleges_courses.degree_domain,colleges_courses.status, \
				domain.name as domain_name, preferred_education_levels.name as level_name\
				FROM aicte_placement \
					INNER JOIN colleges_courses on colleges_courses.id = aicte_placement.course_id \
					INNER JOIN domain on colleges_courses.degree_domain = domain.id \
					INNER JOIN preferred_education_levels on colleges_courses.level = preferred_education_levels.id \
				where colleges_courses.college_id=%s \
					and colleges_courses.status=1 \
					and colleges_courses.credential !=2 \
				order by aicte_placement.year DESC',
			[college_id])
	except Exception as e:
		print(f"error found : {e}")
		return False


def college_aicte_placement_data_helper(*args, **kwargs):
	college_id = kwargs.get('college_id')
	flag = kwargs.get('flag')
	current_year = (datetime.now()).year

	aicte_placement_graph = f"institute_{college_id}_aicte_placement"
	college_detail_es_helper = CollegeDetailCachingHelper()
	aicte_placement_data_list = college_detail_es_helper._get_college_from_redis_by_key(aicte_placement_graph, flag=flag)

	if not aicte_placement_data_list:
		aicte_data = college_aicte_query_helper(college_id)
		if not aicte_data:
			return False

		#NOTE: To get unique level and degree_domain list from dataset
		aicte_levels =  list(set(map(itemgetter('level'), aicte_data)))
		aicte_domians = list(set(map(itemgetter('degree_domain'),aicte_data)))

		aicte_domain_list = list()
		aicte_course_id_list = list()
		for domain in aicte_domians:
			aicte_level_list = list()
			aicte_domain_dict = dict()

			for level in aicte_levels:
				aicte_course_list = list()
				aicte_level_dict = dict()

				for aicte in aicte_data:
					append = False
					if aicte["course_id"] not in aicte_course_id_list:
						#NOTE: To make list from course_id
						c_list = list(filter(lambda c_id: c_id['course_id'] == aicte["course_id"], aicte_data))

						#NOTE: To get maximum year data
						maxyear = max(c_list, key=lambda x:x['year'])

						if maxyear.get("year") and maxyear.get("year") in [current_year-2,current_year-1,current_year]:
							#NOTE: To get course duration in year from maximum year data
							max_year_course_duration = round(int(maxyear.get('course_duration')//12)) if maxyear.get('course_duration') else 0

							#NOTE: To get latest year and latest year-1 data from dataset after subtracting course duration from max_year
							max_year_data_ = list(filter(lambda y_list: y_list['year'] == maxyear.get('year')-1 , c_list))
							max_year_data_1 = list(filter(lambda y_list: y_list['year'] == maxyear.get('year'), c_list))
							max_year_data = max_year_data_1 + max_year_data_

							pick_year_data_ = list(filter(lambda y_list: y_list['year'] == maxyear.get('year')-max_year_course_duration , c_list))
							pick_year_data_1 = list(filter(lambda y_list: y_list['year'] == (maxyear.get('year'))-(max_year_course_duration-1), c_list))
							pick_year_data = pick_year_data_1+pick_year_data_

							if len(pick_year_data):
								for year_data in pick_year_data:
									if year_data["degree_domain"] == domain and year_data['level'] == level:
										resp = []
										# for max_y in max_year_data:
										# 	if max_y["year"] == (year_data["year"]+(max_year_course_duration-1)):
										# 		resp.append(max_y)
										resp = [max_y for max_y in max_year_data if max_y["year"] == year_data["year"]+(max_year_course_duration-1)]
										maxyear = resp[0] if resp else {}

										#NOTE: checking data where year equals to (maxyear - course_duration) or (maxyear - course_duration)-1
										year_course_duration = int(year_data["course_duration"])//12 if year_data["course_duration"] else 0
										if maxyear.get('year') and  (year_data["year"] == (maxyear.get('year') - year_course_duration) \
											or year_data["year"] == (maxyear.get('year') - (year_course_duration - 1))):

											if not maxyear['placement'] or not year_data['enrollment'] :
												continue

											aicte_level_dict["level_id"] = year_data["level"]
											aicte_level_dict["level_value"] = year_data["level_name"]

											aicte_domain_dict["domain_id"] =  year_data["degree_domain"]
											aicte_domain_dict["domain_value"] = year_data["domain_name"]

											year_by_course_duration = int(year_data['year']) + int(year_course_duration - 1)
											precentage_of_year = round(((maxyear['placement']/year_data['enrollment'])*100),2)

											year_data["year_percentage"] = [{"year":f"{year_by_course_duration-1}-{year_by_course_duration}", 
																	"percentage":100.0 if precentage_of_year > 100 else precentage_of_year}] 

											for course in aicte_course_list:
												if course['course_id'] == year_data['course_id']:
													append = True
													precentage_of_year = round(((maxyear['placement']/year_data['enrollment'])*100),2)
													course["year_percentage"].append({"year":f"{year_by_course_duration-1}-{year_by_course_duration}", 
																					"percentage":100.0 if precentage_of_year > 100 else precentage_of_year})

											if not append:
												# del year_data['year']
												# del year_data['intake']
												# del year_data['placement']
												# del year_data['enrollment']
												aicte_course_list.append(year_data)
											if aicte["course_id"] not in aicte_course_id_list:
												aicte_course_id_list.append(aicte["course_id"])

				if aicte_course_list:
					aicte_level_dict["level_courses"] = aicte_course_list
				if aicte_level_dict and aicte_course_list:
					aicte_level_list.append(aicte_level_dict)
			if aicte_level_list:
				aicte_domain_dict["domin_levels"] = aicte_level_list
			if aicte_domain_dict:
				aicte_domain_list.append(aicte_domain_dict)

		aicte_placement_data_list = dict()
		aicte_placement_data_list["college_id"] = college_id
		aicte_placement_data_list["college_domains"] = aicte_domain_list if aicte_domain_list else list()
		college_detail_es_helper._create_or_update_college_from_redis_by_key(aicte_placement_graph, aicte_placement_data_list)
	return aicte_placement_data_list 


def generate_h1_title_desc(request_data={}):
	slug = request_data.get('slug')
	course_id = request_data.get('course_id')
	degree_id = request_data.get('degree_id')
	stream_id = request_data.get('stream_id')
	page_type = request_data.get('page_type')
	college_id = request_data.get('college_id')
	course_slug = request_data.get('course_slug')
	study_mode_id = request_data.get('study_mode_id')
	page_source = ''
	h1_tag = None
	title = None
	description = None

	if slug:
			college_id = get_cid_from_slug(slug)

	if course_slug:
		course_id = course_id_from_slug(course_slug)

	if page_type=='course-list':
		page_source = None
		if stream_id:
			page_source = f'college/{college_id}/courses/stream={stream_id}&degree=&study_mode='
		elif degree_id:
			page_source = f'college/{college_id}/courses/stream=&degree={degree_id}&study_mode='
		elif study_mode_id:
			page_source = f'college/{college_id}/courses/stream=&degree=&study_mode={study_mode_id}'
					
		if not UrlAlias.objects.filter(source=page_source).exists():
			page_source = f'college/{college_id}/courses'
		
	if page_type == 'college-overview':
		page_source = f'college/{college_id}'

	if page_type == 'college-admission':
		page_source = f'college/{college_id}/admission'

	if page_type =='college-course-detail':
		page_source = f'college/{college_id}/course/{course_id}'
		if not UrlAlias.objects.filter(source=page_source).exists():
			page_source = f'college/{college_id}/certificate/{course_id}'
			url_alias = UrlAlias.objects.filter(source=page_source).first()
			if url_alias:
				h1_tag = ProgrammeCertificate.objects.filter(course=course_id).values_list("page_title",flat=True).first()
				meta_obj = MetaTags.objects.filter(page_url=url_alias.id,status=1).first()
				if meta_obj:
					title = meta_obj.title
					description = meta_obj.meta_desc

			return h1_tag, title, description
			

	if page_type =='college-placement':
		page_source = f'college/{college_id}/placement'

	if page_type == 'college-cutoff':
		page_source = f'college/{college_id}/cutoff'

	if page_type == 'college-reviews':
		page_source = f'college/{college_id}/review-listing'

	if page_type == 'college-facility':
		page_source = f'college/{college_id}/facilities'

	if page_type == 'college-affiliated':
		page_source = f'college/{college_id}/affiliated-colleges'

	if page_type == 'college-qna':
		page_source = f'college/{college_id}/all-questions'

	if page_type == 'college-alumni':
		page_source = f'college/{college_id}/alumni'

	if page_source:
		url_alias = UrlAlias.objects.filter(source=page_source).first()
		if url_alias and url_alias.h1_tag:
			h1_tag = url_alias.h1_tag

			meta_obj = MetaTags.objects.filter(page_url=url_alias.id,status=1).first()
			if meta_obj:
				title = meta_obj.title
				description = meta_obj.meta_desc

	return h1_tag, title, description


def get_formatted_news(data, cache_bust = None):
	news_data = []

	for art_id in data:
		article_cache_key = f"_{art_id.get('article_id')}_article_formatted_news"
		if cache_bust:
			cache.delete(article_cache_key)

		article_formatted_news_data = cache.get(article_cache_key)

		if not article_formatted_news_data:
			article = Article.objects.get(id=art_id.get('article_id'))
			article_domain = 24 if (article.type in ['news','news_domain'] and article.language_id == 66) else article.domain 
			domain = Domain.objects.get(id=article_domain)

			domain_name = domain.old_domain_name
			source_string = 'news_domain' if article.domain in [20, 24] else 'article'

			try:
				alias = UrlAlias.objects.get(source=f"{source_string}/{art_id.get('article_id')}").alias
				article_url = f'https://{domain_name}/{alias}' if alias else None
			except UrlAlias.DoesNotExist:
				article_url = None

			if art_id.get('article__article_image'):
				art_image = art_id.get('article__article_image')
			# 	check_ext = art_image.split(".")
			# 	check_ext[1] = ".jpg"
			# 	art_image = ''.join(check_ext)
				art_image = f"{settings.CDN_MEDIA_DIR}{art_image}"

			article_formatted_news_data = {
				"id": art_id.get("article_id"),
				"title": art_id.get('article__title'),
				"page_title": art_id.get('article__page_title'),
				"type": art_id.get('article__type'),
				"entity_id": art_id.get('entity_id'),
				"relate_to": art_id.get('article__relate_to'),
				"url": article_url,
				"updated": art_id.get('article__updated').astimezone().strftime("%B %d, %Y - %I:%M %p %Z"),
				"article_image":art_image
			}

			cache.set(article_cache_key, article_formatted_news_data, 3600)
		news_data.append(article_formatted_news_data)
	return news_data

def get_formatted_tweets(data):
	for tweet in data:
		tweet['updated'] = tweet.get('updated').astimezone().strftime("%B %d, %Y - %I:%M %p %Z")
	
	return data

def get_exam_ids_related_child_college(entity_ids,flag,exclude_ids):
	child_college_exams = []

	for college_id in entity_ids:
		cache_key = "child_college_related_exam_list"+f"_{college_id}"
		
		if flag:
			cache.delete(f"child_college_related_exam_list_{college_id}")
		
		child_college_exams = cache.get(cache_key)
		if not child_college_exams:
			# # -> Child college ids Related to college_id
			child_colleges = list(College.objects.filter(entity_reference=college_id,published='published').values_list('id',flat=True))

			# # -> College Course ids for Child College
			child_college_courses = list(CollegeCourse.objects.filter(college_id__in=child_colleges,status=1,published="published").values_list("id", flat=True))

			# # -> Exam ids Related to College Course
			child_college_exams = list(CollegeCourseExam.objects.filter(collegecourse_id__in=child_college_courses).exclude(exam_id__in=exclude_ids).values_list("exam_id", flat=True))

			cache.set(cache_key,child_college_exams,settings.MAX_CACHE_TIMEOUT)
	
	child_college_exams = child_college_exams + child_college_exams
	return child_college_exams

def get_exam_ids_related_college(entity_ids,flag):
	related_exam_ids = []

	for college_id in entity_ids:
		cache_key = f"college_related_exam_list_{college_id}"

		if flag:
			cache.delete(f"college_related_exam_list_{college_id}")

		related_exam_ids = cache.get(cache_key)
		if not related_exam_ids:
			# # -> College Course ids
			college_course_ids = list(CollegeCourse.objects.filter(college_id=college_id,status=1,published="published").values_list("id", flat=True))

			# # -> Exam ids Related to College Course
			related_exam_ids = list(CollegeCourseExam.objects.filter(collegecourse_id__in=college_course_ids).distinct().values_list("exam_id", flat=True))

			if related_exam_ids:
				parent_exam_ids = list(Exam.objects.filter(id__in = related_exam_ids).exclude(parent_exam_id = False).distinct().values_list("parent_exam_id", flat=True))

				all_fetched_exams = parent_exam_ids + related_exam_ids

				related_exam_ids = list(Exam.objects.filter(parent_exam_id__in = all_fetched_exams).distinct().values_list("id", flat=True))

				related_exam_ids = all_fetched_exams + related_exam_ids

			cache.set(cache_key,related_exam_ids,settings.MAX_CACHE_TIMEOUT)

	return related_exam_ids

def get_latest_tweets(flag=0, entity_ids=[], entity_types=[], article_language=44, tweet_limit=4):
	entity_tweets = []
	current_date = datetime.today()
	show_on_hindi_article = False
	one_month = datetime.strptime(current_date.strftime('%Y%m%d'), '%Y%m%d')  - timedelta(days=30)

	if article_language and int(article_language) != 44:
		show_on_hindi_article = True

	if tweet_limit >= 2:
		entity_tweets = Tweets.objects.filter(
				status = True, 
				show_on_college = True, 
				updated__gte = one_month,
				entity_id__in = entity_ids,
				entity_type__in = entity_types, 
				# show_on_hindi_article = show_on_hindi_article, 
			).values('id','block_details',"entity_id","entity_type","updated").order_by('-updated','-id')[:tweet_limit]

	return entity_tweets

def get_latest_news(flag=0, entity_ids=[], entity_types=[], article_language=44, news_limit=8):
	entity_news = []
	current_date = datetime.today()
	six_months = current_date.replace(tzinfo=UTC) - timedelta(days=180)

	entity_news = ArticleEntities.objects.filter(
		article__type = "news_domain",
		article__status = "published",
		relate_to__in = entity_types,
		entity_id__in = entity_ids,
		article__relate_to__in = entity_types,
		article__updated__gte = six_months,
		article__language_id = article_language
			).values("article_id","article__title", "article__page_title", "article__updated","article__article_image",
				"article__relate_to","article__type","entity_id"
				).order_by('-article__updated','-id')[:news_limit]

	return entity_news

def get_latest_tweets_news(flag, entity_ids, entity_types, article_language, tweet_limit, news_limit):
	latest_tweets = []
	latest_news = []

	if "college" in entity_types:

		if tweet_limit >= 2:
			# # -> College Tweets
			college_tweets = get_latest_tweets(flag=flag, entity_ids=entity_ids, entity_types=["college"], article_language=article_language, tweet_limit=tweet_limit)
			latest_tweets = latest_tweets + list(college_tweets)

		if news_limit >= 2:
			# # -> College news
			college_news = get_latest_news(flag=flag, entity_ids=entity_ids, entity_types=["college"], article_language=44, news_limit=news_limit)
			latest_news = latest_news + list(college_news)


	if "exam" in entity_types:
		# # -> Exam ids Related to College Course
		related_exam_ids =get_exam_ids_related_college(entity_ids,flag)

		if tweet_limit >= 2:
			# # -> Tweets related to Exams of college
			college_exam_tweets = get_latest_tweets(flag=flag, entity_ids=related_exam_ids, entity_types=["exam"], article_language=article_language, tweet_limit=tweet_limit)
			latest_tweets = latest_tweets + list(college_exam_tweets)

			# if len(college_exam_tweets) < tweet_limit:
			# 	tweet_limit = int(tweet_limit) - int(len(college_exam_tweets))

			# 	# # -> Tweets related to Exams of child college
			# 	cc_exam_ids = get_exam_ids_related_child_college(entity_ids,flag,related_exam_ids)
			# 	child_college_exam_tweets = get_latest_tweets(flag=flag, entity_ids=cc_exam_ids, entity_types=["exam"], article_language=article_language, tweet_limit=tweet_limit)
			# 	latest_tweets = latest_tweets + list(child_college_exam_tweets)

		if news_limit >= 2:
			# # -> News related to Exams of college
			college_exam_news = get_latest_news(flag=flag, entity_ids=related_exam_ids, entity_types=["exam"], article_language=44, news_limit=news_limit)
			latest_news = latest_news + list(college_exam_news)

			if len(college_exam_news) < news_limit:
				news_limit = int(news_limit) - int(len(college_exam_news))

				# # -> News related to Exams of child college
				cc_exam_ids = get_exam_ids_related_child_college(entity_ids,flag,related_exam_ids)
				child_college_exam_news = get_latest_news(flag=flag, entity_ids=cc_exam_ids, entity_types=["exam"], article_language=44, news_limit=news_limit)
				latest_news = latest_news + list(child_college_exam_news)

	latest_tweets = get_formatted_tweets(latest_tweets) if len(latest_tweets) >=2 else []
	latest_news = get_formatted_news(latest_news,cache_bust=flag) if len(latest_news) >=2 else []

	return latest_tweets, latest_news


def get_domain_data_with_fallback():
	domain_data = cache.get('domain_name_mapping_cache')
	if domain_data is None:
		domain_data = dict(Domain.objects.values_list('id', 'old_domain_name'))
		cache.set('domain_name_mapping_cache', domain_data, timeout=3600)
	return domain_data

def college_search_helper(query, limit=100, exclude_college_id=None):
    """
    Helper function to search for colleges by name or short name, ensuring relevance ordering,
    and include ranking details with rank and stream fields.
    """
    from django.conf import settings
    from datetime import datetime
    from django.db.models import Case, When, Value, IntegerField, Avg, Q

    # Annotate the queryset with a relevance score
    college_queryset = College.objects.filter(
        Q(name__icontains=query) | Q(short_name__icontains=query),
        status=1,
        published='published'
    )

    # Exclude the currently viewed college
    if exclude_college_id:
        college_queryset = college_queryset.exclude(id=exclude_college_id)

    college_queryset = college_queryset.annotate(
        relevance_score=Case(
            When(name__iexact=query, then=Value(3)),  # Exact match in name gets the highest score
            When(short_name__iexact=query, then=Value(3)),  # Exact match in short name gets the highest score
            When(name__istartswith=query, then=Value(2)),  # Name starts with query gets medium score
            When(short_name__istartswith=query, then=Value(2)),  # Short name starts with query gets medium score
            When(name__icontains=query, then=Value(1)),  # Partial match in name gets lowest score
            When(short_name__icontains=query, then=Value(1)),  # Partial match in short name gets lowest score
            default=Value(0),
            output_field=IntegerField()
        )
    ).order_by('-relevance_score', 'name')[:limit]

    result = []

    for college in college_queryset:
        # Fetch the logo from SocialMediaGallery
        social_media_gallery = SocialMediaGallary.objects.filter(college_id=college.id).first()

        # Fetch overall_score and overall_score_total from RankingUploadList
        ranking_upload = RankingUploadList.objects.filter(
            college_id=college.id
        ).values('overall_score', 'overall_score_total').first()

        overall_score = ranking_upload.get('overall_score') if ranking_upload else None
        overall_score_total = ranking_upload.get('overall_score_total') if ranking_upload else None

        # Calculate overall_rating from CollegeReview
        review = CollegeReview.objects.filter(college_id=college.id, status=1).order_by('-added_on')
        overall_rating = (
            review.aggregate(Avg('overall_rating'))['overall_rating__avg'] / 20
            if review.exists() else None
        )

        # Calculate star_rating safely
        star_rating = None
        if overall_score and overall_score_total and overall_score_total > 0:
            try:
                # Normalize to 5 scale
                normalized_score = (overall_score / overall_score_total) * 5
                star_rating = f"{round(normalized_score, 1)}/5"
            except Exception:
                star_rating = None

        # Construct the logo URL safely
        logo_url = None
        if social_media_gallery and social_media_gallery.logo:
            logo_url = f"{settings.CDN_MEDIA_DIR}{social_media_gallery.logo}"

        # Ranking Logic
        current_year = datetime.today().year
        rank_showing_year = [current_year, current_year - 1, current_year + 1]

        # Check for rankings in different categories
        overall_rank_ids = Ranking.objects.filter(
            ranking_authority='NIRF', ranking_entity='Overall', ranking_stream=0, year__in=rank_showing_year
        ).order_by('-year')[:1]
        overall_rank_id = list(overall_rank_ids.values_list('id', flat=True))
        overall_rank = RankingUploadList.objects.filter(
            college_id=college.id, ranking_id__in=overall_rank_id
        ).order_by('-ranking__year')

        # Determine the rank and stream
        ranking = {}
        if overall_rank:
            rank = overall_rank[0]
            ranking['rank'] = rank.overall_rank if rank.overall_rank else (rank.rank_band if rank.rank_band else None)
            ranking['stream'] = rank.ranking.nirf_stream or "Overall"
        else:
            ranking = None

        # Append the details to the result list, including college_id
        result.append({
            'college_id': college.id,  # Adding college_id here
            'full_name': college.name,
            'short_name': college.short_name if college.short_name else college.name,
            'ranking': ranking,
            'overall_rating': overall_rating,
            'overall_score': overall_score,
            # 'star_rating': star_rating,
            'logo': logo_url,
            'review_count': review.count(),
        })

    return result
