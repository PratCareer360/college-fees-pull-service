from institutions.helpers import college_helper
from institutions.models import College, CollegeCourse,EntityUpdate
from seo.models import UrlAlias
import requests
import datetime
from django.core.cache import cache
from django.conf import settings
from institutions.helpers.url_helper import college_url
from cnext_backend.services.cdn_cache_service import cdn_purge_urls, get_boto_client_partial
from django.db import connections


class InstituteService:
	"""
	Handles Institute Functions
	"""
	def __init__(self,*args, **kwargs):
		self.request = kwargs.get('request')
		user = None
		if self.request:
			user = self.request.user
		else:
			user = kwargs.get('user')
		self.user = user

		self.college_id = kwargs.get('college_id')
		self.lower_limit = kwargs.get('lower_limit')
		self.build_all = kwargs.get('build_all')
		self.rebuild_cache = kwargs.get('rebuild_cache')

	def recreate_college_url_caching(self, college_id):
		for conn in connections.all():
			conn.connect()
		print("Starting for %s"%(college_id))
		college_urls_main = list(UrlAlias.objects.filter(source=f'college/{college_id}').values_list('alias',flat=True))
		college_urls_others = list(UrlAlias.objects.filter(source__startswith=f'college/{college_id}/').values_list('alias',flat=True))
		college_urls = college_urls_main + college_urls_others
		for url_alias in college_urls:
			try:
				url = "https://www.careers360.com/" + url_alias
				requests.get(url)
				print(url)
			except Exception as e:
				print("Error", e)

	
	def _elastic_listing_updation(self, college_id):
		try:
			print('---------------\nLISTING ES UPDATION IN PROGRESS\n----------------')
			
			reqUrl = f"https://listing-service.careers360.com/api/1/institution/update/{college_id}"
			
			payload = ""
			
			headersList = {
				"Accept": "*/*",
				"x-api-key": settings.WEB_API_KEY
			}
			response = requests.request("GET", reqUrl, data=payload,  headers=headersList)
			
			
			if response.status_code == 200:
				print(f'College Listing Updated for College with id {college_id}')
			else:
				print(f'Failed to update college listing for {college_id}')
		except:
			pass

	def _elastic_course_listing_updation(self, college_id):
		try:
			import requests

			print('---------------\nLISTING ES UPDATION IN PROGRESS\n----------------')
			
			reqUrl = f"https://listing-service.careers360.com/api/1/elastic/indian-course-update?college_id={college_id}"
			
			payload = ""
			
			headersList = {
				"Accept": "*/*",
				"x-api-key": settings.WEB_API_KEY
			}
			response = requests.request("GET", reqUrl, data=payload,  headers=headersList)
			
			
			if response.status_code == 200:
				print(f'Course Listing Updated for College with id {college_id}')
			else:
				print(f'Failed to update course listing for {college_id}')
		except:
			pass

	def _elastic_abroad_course_listing_updation(self, college_id):
		try:
			import requests

			print('---------------\nLISTING ES UPDATION ABROAD COURSES IN PROGRESS\n----------------')
			
			reqUrl = f"https://listing-service.careers360.com/api/1/elastic/abroad-course-update?college_id={college_id}"
			
			payload = ""
			
			headersList = {
				"Accept": "*/*",
				"x-api-key": settings.WEB_API_KEY
			}
			response = requests.request("GET", reqUrl, data=payload,  headers=headersList)
			
			
			if response.status_code == 200:
				print(f'Abroad Course Listing Updated for College with id {college_id}')
			else:
				print(f'Failed to update abroad course listing for {college_id}')
		except:
			pass


	def _build_college_cache(self, college_id,flag):
		print(f'working for college_id ->{college_id}')
		college_helper.college_header_helper(college_id=college_id,flag=flag) # cache key -> college_header_data_{college_id}
		print('1 -> Done ',college_id)
		college_helper.college_overview_helper(college_id=college_id,flag=flag) # cache key -> institute_overview_{college_id}
		
		print('2 -> Done ',college_id)
		college_helper.college_course_overview_helper(college_id=college_id,flag=flag) # cache key -> institute_courses_{college_id}
		
		print('3 -> Done')
		college_helper.college_popular_courses_helper(college_id=college_id,flag=flag) # cache key -> institute_popular_courses_{college_id}
		
		print('4 -> Done')
		college_helper.college_compare_helper(college_id=college_id,flag=flag) # cache key -> college_compare_cache_{college_id}
		
		print('4.1 -> Done')
		for child_page in range(11):
			print(f'4.1.{child_page} -> Done')
			try:
				college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id, child_page=child_page+1,flag=flag)# child pages -> 1-10  cache key -> colleges_you_may_be_interested_{college_id}_{child_page}
			except:
				pass
		
		print('5 -> Done')
		college_helper.know_your_chances_cta_helper(college_id=college_id,flag=flag) #cache key -> know_your_chances_college_{pk}_cta
		
		print('6 -> Done')
		college_helper.popular_college_state_helper(college_id=college_id,flag=flag) # cache key -> popular_colleges_state_{pk}
		
		print('7 -> Done')
		college_helper.college_exam_accepted_helper(college_id=college_id,flag=flag) # cache key -> institution_exam_accepted_{pk}

		print('8 -> Done')
		college_helper.college_qna_helper(college_id=college_id, page_type=1,filter_selected=0 , page=0, sorting_order='latest',flag=flag) # cache_key -> f"institute_{college_id}_college_qna_cache_{filter_selected}_{page}_{page_type}_{sorting_order}"
		
		
		print('9 -> Done ',college_id)
		college_helper.college_affiliated_filter_helper(college_id=college_id, college_status=None, ownership=None, stream=None,flag=flag) # f"institute_{college_id}_affiliated_college_filter_{college_status}_{institute_type}_{ownership}_{stream}"
		
		print('11 -> Done')
		college_helper.college_review_detail_helper(college_id=college_id, verified=0, rating=0, sort_by=0, review_category=0, study_mode=0, degree_id=0, branch_id=0,flag=flag)


		print('12 -> Done ',college_id)
		college_helper.college_placement_overview_helper(college_id=college_id, global_stream_id=0, duration=0, graph_filter=0, ranking_authority='NIRF',flag=flag) # cache_key -> f"institute_{college_id}_placement_overview_cache_{global_stream_id}_{duration}_{graph_filter}_{ranking_authority}" 
		
		print('13 -> Done')
		for domain_id in [1, 2, 4]:
			college_helper.client_college_helper(domain_id=domain_id,flag=flag) # cache_key -> f"client_college_domain_{domain_id}"

		
		print('14 -> Done')
		college_helper.cutoff_filter_helper({},college_id=college_id,page_domain = 'www.careers360.info',flag=flag) # cache_key -> f"institute_{college_id}_cutoff_filter_{cached_category_of_admission_id}_{cached_caste_id}_{cached_counselling_id}_{cached_exam_id}_{cached_gender}"

		
		print('15 -> Done ',college_id)
		college_helper.fat_footer_helper(college_id=college_id,flag=flag) # cache_key -> f'institute_{college_id}_fat_footer'
		print('16 -> Done ',college_id)

		college_helper.college_admission_helper(college_id=college_id,flag=flag)
		print('17 -> Done')

		college_helper.college_diversity_helper(college_id=college_id,flag=flag)
		print('18 -> Done',college_id)

		college_helper.college_placement_detail_helper(college_id=college_id,flag=flag)
		print('19 -> Done',college_id)
		
		college_helper.college_gallery_helper(college_id=college_id)
		print('20 -> Done',college_id)

		college_helper.college_graph_helper(college_id,'NIRF',flag=flag)
		print('21--> Done ',college_id)

		college_helper.college_exam_articles_submenu_helper(page_type='college', entity_id=college_id,slug=None,flag=flag)
		print('22--> Done ',college_id)

		college_helper.college_affiliated_detail_helper(college_id, None, None, None, None,flag=flag)
		print('23--> Done ',college_id)

		college_helper.college_facility_overview_helper(college_id,flag=flag)
		print('24 -> Done',college_id)
		college_helper.college_scholarship_helper(college_id,flag=flag)

		print('25 -> Done',college_id)
		college_helper.college_browse_degree_helper(college_id,flag=flag)

		print('26 -> Done',college_id)
		college_helper.college_placement_graph_helper(college_id,flag=flag)
	
	
	def _build_course_cache(self, college_id,flag):
		for college_course in CollegeCourse.objects.filter(college_id=college_id, published='published', status=1).only('id', 'college_id'):
			college_helper.college_course_detail_helper(course_id=college_course.id,flag=flag) # cache key -> course_detail_page_{course_id}
			print(f"{college_id}__1 --> Done")
			
			college_helper.college_review_overview_helper(course_id=college_course.id, college_id=college_course.college_id,flag=flag) # cache key -> review_overview_helper_{course_id}_{college_id}
			print(f"{college_id}__2 --> Done")
			
			# college_helper.popular_college_course_helper(course_id=college_course.id,flag=flag) # cache key -> popular_cached_courses_{course_id}
			# print(f"{college_id}__3 --> Done")

			# college_helper.course_detail_articles_helper(course_id=college_course.id,flag=flag)
			# print(f"{college_id}__4 --> Done")


	def build_college_cache_with_args(self, college_list=[],**kwargs):
		college_error_ids = []
		flag = kwargs.get('flag') if kwargs else 0
		print('\n\n---------------------------',flag,'-------------------------------------------------------------------------------------')
		if college_list:
			for college_id in college_list:
				try:
					self._build_college_cache(college_id,flag)
					self._elastic_listing_updation(college_id=college_id)
					#Added Course Listing Updates
					self._elastic_course_listing_updation(college_id=college_id)
					from time import sleep
					sleep(0.5)
					print("\n\nDone with college, runing course\n\n")
					self._build_course_cache(college_id,flag)
					print("\n\nStarting Cloudfront Cache\n\n")
					urls = college_url(college_id)
					cdn_purge_urls([urls], entity_type='college', entity_id=college_id, article_type=None)
					print("\n\nDone Cloudfront Cache\n\n")
					if flag:
						EntityUpdate.objects.filter(entity=college_id).update(status=2)
						print('updated for entity_updates -------->>>>>>>',college_id)
				except Exception as e:
					print(e)
					context = {'message':e,'college_id':college_id}
					college_error_ids.append(context)
					print(context)
					if flag:
						EntityUpdate.objects.filter(entity=college_id).update(status=3)
			try:
				self.reload_page_after_invalidation(colleges_count=100)
			except Exception as e:
				print("cdn cache build error", e)
				pass
		
		cache.set('error_college_ids', college_error_ids, 86400)
	
	def build_college_cache_from_s3(self,file_name,**kwargs):
		import boto3
		import os, csv
		from institutions.models import EntityUpdate
		try:
			# client = boto3.client(
			# 		's3',
			# 		aws_access_key_id = os.getenv('AWS_ACCESS_KEY_ID'),
			# 		aws_secret_access_key = os.getenv('AWS_SECRET_ACCESS_KEY'),
			# 		region_name = 'ap-south-1'
			# 	)
			client = boto3.client
			obj = client.get_object(
			Bucket = 'colleges-update-dump',
			Key = f"{file_name}"
			)
			college_ids = csv.readrow(open(obj['Body']))['college_id']
			updated_colleges_count = 0
			for college_id in college_ids:
				if not EntityUpdate.objects.filter(entity_id=college_id,status__in=[0,3]).exists():
					EntityUpdate.objects.create(entity_id=college_id,entity_type='college',status=0)
					updated_colleges_count+=1
					print(f'college_id -> {college_id} added for cache_update')
				else:
					print(f'{college_id} already lined up for updation')
					EntityUpdate.objects.filter(entity_id=college_id,status__in=[0,3]).update(updated_on=datetime.datetime.now())
			print(f'EntityUpdate table updated with {updated_colleges_count} colleges ')
		except Exception as e:
			print(f'{str(e)} -> either the file name does not exists or the column "college_id"')

	def reload_page_after_invalidation(self, colleges_count=None):
		client = get_boto_client_partial()
		cloudfront = client("cloudfront")
		distribution_id = settings.AWS_DISTRIBUTION_ID

		invalidation_list = cloudfront.list_invalidations(DistributionId=settings.AWS_DISTRIBUTION_ID, MaxItems=str(colleges_count))
		for item in invalidation_list['InvalidationList']['Items']:
			if item['Status'] == 'Completed':
				# Get Path Patterns
				invalidation_response = cloudfront.get_invalidation(DistributionId=settings.AWS_DISTRIBUTION_ID, Id=str(item['Id']))
				path_pattern = invalidation_response['Invalidation']['InvalidationBatch']['Paths']['Items'][0]
				url = f"https://www.careers360.com{path_pattern}"
				req = requests.get(url)

		print(f"{colleges_count} college pages reloaded.")
