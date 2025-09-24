from datetime import timezone,datetime
from cnext_backend.apps.institutions.helpers import url_helper
from users.models import User
from cnext_backend.services.mailer_service import MailerService
from django.template.loader import render_to_string
import pytz,requests
from datetime import datetime,date
from django.db.models import Q,F
from institutions.helpers import college_helper,url_helper
from exams.models import Exam
from institutions.models import College,CollegeCourse,CollegeCourseExam,Ebook,AdmissionDomainStream,CourseBrochure,OriginalCourseFeeDuration,CollegeAdmissionDetails,CollgeCourseFeeType,CollegeCourseFeeFeesType,OriginalCourseFeeAmountType,CollegeApplication,CollegeApplicationModeTypeDate,FeesBifurcation,ProgrammeCertificate
import pdfkit,os
from content.models import Article, ArticleEntities
from collections import OrderedDict 
from django.conf import settings
import jsonpickle, json
from requests_futures.sessions import FuturesSession

class TaskService:
	"""
	Handles Task Functions
	"""
	def __init__(self, *args, **kwargs):
		self.request = kwargs.get('request')
		user = None
		if self.request:
			user = self.request.user
		else:
			user = kwargs.get('user')
		self.user = user

	def task_test(self):
		print(2+2)
		print("It is working")

	def task_download_brochure_email(self,college_id,course_id, **kwargs):

####	mailer_data
		mailer_service = MailerService()
		user_id = kwargs.get('user_id')
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		course = CollegeCourse.objects.filter(id=course_id).first()
		context_mailer = {}

		context_mailer['user_name'] = user_values.get('name','User') if user_values else 'User'
		context_mailer['user_email'] = user_values.get('email')
		context_mailer['course_url'] = url_helper.course_url(course_id,college_id)
		context_mailer['college_url'] = url_helper.college_url(college_id)
		context_mailer['course_name'] = course.course_name
		context_mailer['college_name'] = course.college.name
		context_mailer['college_short_name'] = course.college.short_name

		exam_college = CollegeCourseExam.objects.filter(collegecourse_id = course_id).values('exam_id')
		exam_name = Exam.objects.filter(id__in=exam_college).values('status','id','type_of_exam','parent_exam_id')
		exam_final = []

		for exam in exam_name:
			if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
				exam_final.append(exam['id'])
			elif exam['type_of_exam'] == "":
				parent_exam = Exam.objects.filter(id=exam['parent_exam_id'],status='published').values('id')
				if parent_exam[0]['id'] not in exam_final:
					exam_final.append(parent_exam[0]['id'])
		ebooks = Ebook.objects.filter(entity_type='Exam',entity_id__in=exam_final,status='published').values('id','title','description','image_upload','domain__old_domain_name').order_by('-updated')[:3]
		context_mailer['ebooks'] = []
		for ebook in ebooks:
			ctx = {
				'title' : ebook['title'],
				'description' : ebook['description'],
				'image': f'https://cache.careers360.mobi/media/{ebook["image_upload"]}',
				'url': url_helper.ebook_url(ebook['id'],ebook['domain__old_domain_name'])
			}
			context_mailer['ebooks'].append(ctx)

		# review_data = college_helper.college_review_overview_helper(college_id=college_id, course_id=course_id)
		review_data = college_helper.college_review_overview_helper(college_id=college_id)
		if review_data:
			if not review_data['flag']:
				context_mailer['review_block'] = review_data
				for i in context_mailer['review_block']['institute_review']:
					i['added_on'] = str(i['added_on']).replace('T'," ").replace('+05:30', '+0530')
					i['added_on'] = datetime.strptime(i['added_on'], "%Y-%m-%d %H:%M:%S%z").astimezone(pytz.timezone('Asia/Kolkata')).strftime("%d %b %Y")
					if i['batch_graduation_year']:
						i['batch_graduation_year'] = datetime.strptime(i['batch_graduation_year'], "%Y-%m-%d").astimezone(pytz.timezone('Asia/Kolkata')).strftime("%Y")
					else:
						grad = i.get('graduation_year')
						if isinstance(grad, str):
							grad = datetime.strptime(grad, "%Y-%m-%d")
						elif isinstance(grad, date) and not isinstance(grad, datetime):
							grad = datetime.combine(grad, datetime.min.time())
						i['batch_graduation_year'] = (grad.astimezone(pytz.timezone('Asia/Kolkata')).strftime("%Y") if isinstance(grad, datetime) else '' )
						# i['batch_graduation_year'] = datetime.strptime(i['graduation_year'], "%Y-%m-%d").astimezone(pytz.timezone('Asia/Kolkata')).strftime("%Y")  if i['graduation_year'] else ''
			else:
				context_mailer['review_block']=None
		else:
			context_mailer['review_block']=None

		popular_college_course = college_helper.popular_college_course_helper(course_id)
		if type(popular_college_course) in [dict]:
			popular_college_course = popular_college_course['data']
		else:
			popular_college_course = {'data':popular_college_course}


		context_mailer['popular_college_block'] = popular_college_course
		college_brochures = AdmissionDomainStream.objects.filter(college=college_id)
		domain_course = course.degree_domain
		flag=0
		pdf_2 = None
		complete_link_pdf=None
		if college_brochures:
			college_brochure = college_brochures.filter(domain='all').first()
			if college_brochure and college_brochure.domain =='all':
				temp_link = college_brochure.upload_brochure
				complete_link_pdf=f"https://cache.careers360.mobi/media/{temp_link}"
				flag=1
			else:
				college_brochure = college_brochures.filter(domain=domain_course).first()
				domain = int(college_brochure.domain) if college_brochure and college_brochure.domain else 1
				if domain_course == domain:
					college_brochure=college_brochures.filter(degree=course.degree_id).first()
					if college_brochure and ((college_brochure.degree == ' ') or (college_brochure.degree == None) or (college_brochure.degree == course.degree_id)):
						temp_link = college_brochure.upload_brochure
						complete_link_pdf=f"https://cache.careers360.mobi/media/{temp_link}"
						flag=1
					elif college_brochure and college_brochure.degree != course.degree:
						pdf_2=None
		else:
			pdf_2=None
		if course.study_mode==4:
			college_brochure=CourseBrochure.objects.filter(id=course_id).annotate(official_brochure_link=F('brochure_link')).values('upload_brochure','official_brochure_link',)

#####pdf data
		context_pdf=college_helper.common_download_enquire_cta_pdf(college_id,course_id,popular_college_course)
		if CollegeCourse.objects.get(id=course_id).credential !=2:
			context_pdf['course_fees'] = FeesBifurcation.objects.filter(college_course_id=course_id).first().total_fees if FeesBifurcation.objects.filter(college_course_id=course_id) else 'No Data Available'
		elif CollegeCourse.objects.get(id=course_id).credential ==2:
			fees = ProgrammeCertificate.objects.filter(course_id=course_id).values('course_price','course_type').first()
			if fees:
				if fees.get('course_type') == 'free':
					context_pdf['course_fees'] = 'Free'
				elif fees.get('course_fees') == 'paid':
					context_pdf['course_fees'] = fees.get('course_price')
			else:
				context_pdf['course_fees'] = None
		else:
			context_pdf['course_fees'] = None
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		subject = f"College Brochure | {context_mailer['course_name']} - {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{context_mailer["course_name"]}-{college_name}_Admission-Details_{dt}.pdf'
		if flag:
			pdf_name_2=f'Official Brochure of {course.course_name} for {course.college.name}.pdf'
		else:
			pdf_name_2=None 
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}

		body_fields= {
					
					"pdf_context":context_pdf,
					"context_mailer" : context_mailer	
				}
		context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"course_id":course_id,
				"template_id":8,
				"pdf_template_id":17,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,
				"extra_data":{
					"pdf_name_2":pdf_name_2,
					"pdf_link_2":complete_link_pdf
				}
			}

		session = FuturesSession()
		session.post(mailer_service_url,data=jsonpickle.encode(context,unpicklable=False),headers=headers)
		# mailer_service.send_mail('mailers/college-download-mailer/index.jinja', context_mailer, subject, text_content ,context_mailer['user_email'] ,pdf_name=pdf_name,pdf_name_2=pdf_name_2, attachment=pdf,attachment2=pdf_2)


	def task_enquire_cta_brochure_email(self,college_id,course_id,**kwargs):
####	mailer_data
		mailer_service = MailerService()
		user_id = kwargs.get('user_id')
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		course = CollegeCourse.objects.filter(id=course_id).first()
		context_mailer = {}
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['user_email'] = user_values.get('email')
		context_mailer['course_url'] = url_helper.course_url(course_id,college_id)
		context_mailer['college_url'] = url_helper.college_url(college_id)
		context_mailer['course_name'] = course.course_name
		context_mailer['college_name'] = course.college.name
		context_mailer['college_short_name'] = course.college.short_name
		qna_data = college_helper.college_qna_helper(filter_selected=0,page=0,college_id=college_id,page_size=20,page_type=1,sorting_order="latest",request=self.request)
		if qna_data is None:
			context_mailer['qna_block']={}
		else:
			context_mailer['qna_block'] = qna_data	
		
		exam_college = CollegeCourseExam.objects.filter(collegecourse_id = course_id).values('exam_id')
		exam_name = Exam.objects.filter(id__in=exam_college).values('status','id','type_of_exam','parent_exam_id')
		exam_final = []
		for exam in exam_name:
			if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
				exam_final.append(exam['id'])
			elif exam['type_of_exam'] == "":
				parent_exam = Exam.objects.filter(id=exam['parent_exam_id'],status='published').values('id')
				
				if parent_exam and parent_exam[0]['id'] not in exam_final:
					exam_final.append(parent_exam[0]['id'])	
		branch = course.branch_id
		article_ids = ArticleEntities.objects.filter(Q(relate_to='branch',entity_id=branch) | Q(relate_to='exam',entity_id__in=exam_final)).values('article_id')
		articles = Article.objects.filter(id__in=article_ids,status='published',language=44).values('id','page_title','article_image','page_description').order_by('-updated')[:3]
		for i in articles:
			i['article_url'] = url_helper.article_url(i['id'])
			i['article_image'] = f"https://cache.careers360.mobi/media/{i['article_image']}"
		context_mailer['important_articles'] = articles

		certification_data = college_helper.branch_certification_helper(course_id=course_id)
		context_mailer['certification_block'] = certification_data
		context_mailer['important_articles'] = list(context_mailer['important_articles'])
				

		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		subject = f"College Brochure | {context_mailer['course_name']} - {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{context_mailer["course_name"]}-{college_name}_College-Brochure_{dt}.pdf'

		popular_college_course = college_helper.popular_college_course_helper(course_id)
		if type(popular_college_course) in [dict]:
			context_mailer['popular_college_block'] = popular_college_course
		else:
			context_mailer['popular_college_block'] = {'data':popular_college_course}

		college_brochure = AdmissionDomainStream.objects.filter(college=college_id).first()
		domain_course = course.degree_domain
		flag=0
		complete_link_pdf=None
		if college_brochure:
			if college_brochure.domain =='all':
				temp_link = college_brochure.upload_brochure
				complete_link_pdf=f"https://cache.careers360.mobi/media/{temp_link}"
				flag=1

			else:
				domain = int(college_brochure.domain)
				if domain_course == domain:
					if (college_brochure.degree == ' ') or (college_brochure.degree == None) or (college_brochure.degree == course.degree):
						temp_link = college_brochure.upload_brochure
						complete_link_pdf=f"https://cache.careers360.mobi/media/{temp_link}"
						flag=1
					elif college_brochure.degree != course.degree:
						pdf_2=None
		else:
			pdf_2=None
		####pdf data
		context_pdf=college_helper.common_download_enquire_cta_pdf(college_id,course_id,context_mailer)
		context_pdf['course_fees'] = FeesBifurcation.objects.filter(college_course_id=course_id).first().total_fees if FeesBifurcation.objects.filter(college_course_id=course_id) else 'No Data Availiable'
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		subject = f"College Details | {context_mailer['course_name']} - {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{context_mailer["course_name"]}-{college_name}_Admission-Details_{dt}.pdf'

		if flag:
			pdf_name_2=f'Official Brochure of {course.course_name} for {course.college.name}.pdf'
		else:
			pdf_name_2=None
		# mailer_service.send_mail('mailers/certification-enq-mailer/index.jinja', context_mailer, subject, text_content ,context_mailer['user_email'] ,pdf_name,pdf_name_2=pdf_name_2,attachment=pdf,attachment2=pdf_2)
		body_fields= {
					"context_mailer" : context_mailer,
					"pdf_context": context_pdf,
				}

		context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"course_id":course_id,
				"template_id":7,
				"pdf_template_id":17,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,
				"extra_data": {
					"pdf_name_2" : pdf_name_2,
					"pdf_link_2" : complete_link_pdf
				}
			} 
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}

		session = FuturesSession()
		session.post(mailer_service_url,data=jsonpickle.encode(context,unpicklable=False),headers=headers)



	def task_certification_cta_brochure_email(self,course_id,user_id):
		mailer_service = MailerService()
		context_mailer={}
		context_mailer['is_certification']=1
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['user_email'] = user_values.get('email')
		course_data = college_helper.college_course_detail_helper(course_id=course_id)
		college_id=list(CollegeCourse.objects.filter(id=course_id).values('college_id'))[0].get('college_id')
		context_mailer['course_detail_block'] = course_data 
		# context_mailer['course_url'] = context_mailer['course_detail_block']['course_url']
		context_mailer['course_url'] =url_helper.course_url(course_id,college_id) 
	
		context_mailer['college_name']=context_mailer['course_detail_block']['course_data']['header']['main_provider']['college__name']
		context_mailer['college_short_name']=context_mailer['course_detail_block']['course_data']['header']['main_provider']['college_short_name']
		context_mailer['course_name'] = context_mailer['course_detail_block']['course_data']['header']['course_name']
		popular_college_course = college_helper.popular_college_course_helper(course_id)
		context_mailer['popular_college_block'] = popular_college_course

		know_more_data = college_helper.college_exam_articles_submenu_helper(page_type='college',entity_id=college_id,slug=None)
		if type(know_more_data) not in [dict]:
			know_more_data = {'data':know_more_data}
		context_mailer['know_more_block'] = know_more_data
		
		subject = f"College Brochure | {context_mailer['course_name']} - {context_mailer['college_name']}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f"{context_mailer['course_name']}-{context_mailer['college_name']}_Certification-Details_{dt}.pdf"
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}

		body_fields= {
					"context_mailer" : context_mailer,
					"pdf_context": context_mailer,
				}
		context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"course_id":course_id,
				"template_id":21,
				"pdf_template_id":16,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,
			}

		session = FuturesSession()
		session.post(mailer_service_url,data=jsonpickle.encode(context,unpicklable=False),headers=headers)

		# mailer_service.send_mail('mailers/get_admission_details/index.jinja', context_mailer, subject, text_content , context_mailer['user_email'],pdf_name ,attachment=pdf)



	def task_fee_structure_cta_email_pdf(self,course_id,college_id,**kwargs):
		context = {}
		user_id = kwargs.get('user_id')
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		course_data = college_helper.college_course_detail_helper(course_id)
		context['course_detail_block'] = course_data
		
		

		fees_duration_type = (
			(None, 'Select'),
			('year', 'Year'),
			('semester', 'Semester'),
			('trimester', 'Trimester'),
			)
		"""
		College Course Fee Types
		"""
		one_fees_type = (
			(None, 'Select'),
			('one_time_fee', 'One Time Fees'),
			('institute_fee', 'Institute Fees'),
			('hostel_fee', 'Hostel Fees'),
			('other_fee', 'Other Fees')
			)
		qs = OriginalCourseFeeDuration.objects.filter(college_course_id=course_id)
		fees_structures = OrderedDict()
		if not qs:
			print('in if, hence fees is not found for this course id')
			return fees_structures
		latest_year = qs.latest('session').session
		qs = OriginalCourseFeeAmountType.objects.filter(
			course_fee_duration__college_course_id=course_id, course_fee_duration__session=latest_year).values(
			'course_fee_duration__id', 'id', 'course_fee_duration__session_type', 'fee_category', 'general', 'sc', 'st',
			'obc').order_by('course_fee_duration__id')
		duration_type = dict(fees_duration_type)
		fees_type = dict(one_fees_type)
		for q in qs:
			_id = q['course_fee_duration__id']
			if _id not in fees_structures:
				session = OrderedDict()
				fees_structures[_id] = session
				session['session_type'] = duration_type.get(q['course_fee_duration__session_type'])
			else:
				session = fees_structures[_id]
			_category = fees_type.get(q['fee_category'])
			if 'fees' not in session:
				session['fees'] = OrderedDict()
			if _category not in session['fees']:
				session['fees'][_category] = list()
			session['fees'][_category].append({
				'fee_type': ', '.join(CollgeCourseFeeType.objects.filter(
					id__in=CollegeCourseFeeFeesType.objects.filter(fee_data_id=q['id']).values_list(
						'fee_type', flat=True).distinct()).values_list('name', flat=True)),
				'general': college_helper.currency_format_college(q['general']) if q['general'] else None,
				'sc': college_helper.currency_format_college(q['sc']) if q['sc'] else None,
				'st': college_helper.currency_format_college(q['st']) if q['st'] else None,
				'obc':college_helper.currency_format_college(q['obc']) if q['obc'] else None
			})
		context["fees_structures"]=fees_structures
		context['other_fee_details'] = CollegeCourse.objects.get(id=course_id).other_detail_fees
		details = CollegeAdmissionDetails.objects.filter(college_id=college_id).values_list('scholarship_detail',flat=True)
		context['scholarship_detail'] = details[0] if details else None

####	mailer_data
		mailer_service = MailerService()
		context_mailer = {}
		context_mailer['user_email'] = user_values.get('email')
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['course_url'] = url_helper.course_url(course_id,college_id)
		context_mailer['course_name'] = context['course_detail_block']['course_data']['course_name']
		context_mailer['college_name'] = context['course_detail_block']['course_data']['header']['college_name']
		context_mailer['college_short_name'] = context['course_detail_block']['course_data']['header']['college_short_name']
		know_more_data = college_helper.college_exam_articles_submenu_helper(page_type='college',entity_id=college_id,slug=None)
		if type(know_more_data) not in [dict]:
			know_more_data = {'data':know_more_data}
		context_mailer['know_more_block'] = know_more_data
		popular_college_course = college_helper.popular_college_course_helper(course_id)
		if type(popular_college_course) not in [dict]:
			popular_college_course = {'data':popular_college_course}
		context_mailer['popular_college_block'] = popular_college_course
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		subject = f"Fees Structure | {context_mailer['course_name']} - {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{context_mailer["course_name"]}-{college_name}_Fees-Structure_{dt}.pdf'
		
		similar_college_data=college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=10)
		if(type(similar_college_data) == list):
			context_mailer['similar_college_block'] = similar_college_data[:3] if similar_college_data else None
		else:
			context_mailer['similar_college_block'] = similar_college_data.get('data')[:3] if similar_college_data else None

		
		# mailer_service.send_mail('mailers/download_fee_structure/index.jinja', context_mailer, subject, text_content ,context_mailer['user_email'] ,pdf_name ,attachment=pdf)

		body_fields= {
					"pdf_context": context,
					"context_mailer" : context_mailer,
				}
		final_context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"course_id":course_id,
				"template_id":12,
				"pdf_template_id":18,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,	
			}
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}

		session = FuturesSession()
		session.post(mailer_service_url,data=jsonpickle.encode(final_context, unpicklable=False),headers=headers)

	def task_course_list_cta_email_pdf(self,college_id,child_page,**kwargs):
		main_context = {}
		print("1")
		user_id = kwargs.get('user_id')
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		header_data = college_helper.college_header_helper(college_id=college_id)
		print("2")
		main_context['header_block'] = header_data
		highlights_data = college_helper.college_overview_helper(college_id=college_id)
		main_context['highlights_block'] = highlights_data

		print("3")
		course_data = college_helper.college_course_overview_helper(college_id=college_id)
		course_count = course_data['courses_count']
		main_context['course_count'] = course_count
		degree_count = course_data['degree_count']
		main_context['degree_count'] = degree_count

		print("4")
		courses_data = college_helper.college_course_list_pdf_helper(college_id=college_id,list_pdf=1)
		main_context['course_list'] = courses_data

		print("5")


####	mailer_data
		mailer_service = MailerService()
		context_mailer = {}
		context_mailer['user_email'] = user_values.get('email')
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['college_name'] = main_context['header_block']['institution_data']['name']
		context_mailer['college_short_name'] = main_context['header_block']['institution_data']['short_name']

		print("6")
		know_more_data = college_helper.college_exam_articles_submenu_helper(page_type='college',entity_id=college_id,slug=None)
		if type(know_more_data) not in [dict]:
			know_more_data = {'data':know_more_data}
		context_mailer['know_more_block'] = know_more_data

		print("7")
		
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']

		similar_college_data = college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=child_page)
		
		if(type(similar_college_data) == list):
			context_mailer['similar_college_block'] = similar_college_data[:3] if similar_college_data else None
		else:
			context_mailer['similar_college_block'] = similar_college_data.get('data')[:3] if similar_college_data else None
		subject = f"Course List | {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{college_name}_Course-List_{dt}.pdf'
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}

		body_fields= {
					"context_mailer" : context_mailer,
					"pdf_context": main_context,
		}
		context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"template_id":11,
				"pdf_template_id":20,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,
		}

		data = jsonpickle.encode(context,unpicklable=False)

		session = FuturesSession()
		session.post(mailer_service_url,data=data,headers=headers)
		


	def task_college_list_cta_email_pdf(self,college_id,user_id):
		context = {}
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		header_data = college_helper.college_header_helper(college_id=college_id)
		context['header_block'] = header_data
		highlights_data = college_helper.college_overview_helper(college_id=college_id)
		context['highlights_block'] = highlights_data
		course_data = college_helper.college_course_overview_helper(college_id=college_id)
		context['course_count'] = course_data['courses_count']
		degree_data = course_data['degree_count']
		context['degree_count'] = degree_data
		college_ids = college_helper.college_affiliated_detail_helper(college_id, list_pdf=1)
		if type(college_ids) in [dict]:
			try:
				college_data = college_helper.affiliated_detail_serializer_helper(college_ids['data'],college_status=None)
			except:
				college_data = college_helper.affiliated_detail_serializer_helper(college_ids,college_status=None)
		else:
			college_data = college_helper.affiliated_detail_serializer_helper(college_ids,college_status=None)
		context['college_list'] = list(college_data)
		

####	mailer_data
		mailer_service = MailerService()
		context_mailer = {}
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['user_email'] = user_values.get('email')
		context_mailer['college_name'] = context['header_block']['institution_data']['name']
		context_mailer['college_short_name'] = context['header_block']['institution_data']['short_name']

		know_more_data = college_helper.college_exam_articles_submenu_helper(page_type='college',entity_id=college_id,slug=None)
		if type(know_more_data) not in [dict]:
			know_more_data = {'data':know_more_data}
		context_mailer['know_more_block'] = know_more_data
		
		similar_college_data=college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=10)
		if(type(similar_college_data) == list):
			context_mailer['similar_college_block'] = similar_college_data[:3] if similar_college_data else None
		else:
			context_mailer['similar_college_block'] = similar_college_data.get('data')[:3] if similar_college_data else None
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		
		subject = f"College List | {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{college_name}_College-List_{dt}.pdf'
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}

		body_fields= {
					"context_mailer" : context_mailer,
					"pdf_context": context
				}
		context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"template_id":10,
				"pdf_template_id":15,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,
		}
		
		session = FuturesSession()
		session.post(mailer_service_url, data=jsonpickle.encode(context,unpicklable=False),headers=headers)

	def get_imp_dates(self,college_id, degree, domain):
		type_of_date = {
			"None": 'Please Select',
			'1' :'Form Availablity',
			'2' :'Form Submission',
			'3' :'Result'
			}
		
		year = datetime.today().year
		application_id = CollegeApplication.objects.filter(year=year,status='published',college_id=college_id,degree_id=degree,domain_id=domain).values('id')
		date_set = CollegeApplicationModeTypeDate.objects.filter(college_application_id__in=application_id).values("date_type","start_date","end_date","tentative_date","mode")
		dates = []
		for i in date_set:
			temp = {}
			diff = 0
			date = None
			if i['end_date']:
				diff = (i['end_date'] - datetime.now(timezone.utc)).days
				date = i['end_date']
				
			if i['start_date']:
				diff_1 = (i['start_date'] - datetime.now(timezone.utc)).days
				date = i['start_date'] if diff_1 <= diff else date
				diff = diff_1 if diff_1 <= diff else diff
			
			if diff >= 0 and date:
				date = str(date).replace('T'," ").replace('+00:00', '+0000')
				date = datetime.strptime(date, "%Y-%m-%d %H:%M:%S%z").astimezone(pytz.timezone('Asia/Kolkata')).strftime("%d %b %Y")
				temp['date'] = date
				temp['date_type'] = type_of_date[i['date_type']]
				temp['latest_stamp'] = diff
				dates.append(temp)
		return dates
	
	def task_admission_donwload_cta_email_pdf(self,college_id,course_id,user_id):
		context = {}
		
		course_data = college_helper.college_course_detail_helper(course_id)
		if not type(course_data) in [dict]:
			context['course_detail_block'] = {'data':course_data}
		else:
			context['course_detail_block'] = course_data
		for j in context['course_detail_block']['course_data']['exam_acceped']:
			if j['exam_date']:
				j['exam_date']['start_date'] = str(j['exam_date']['start_date']).replace('T'," ").replace('Z', '+0000')
				j['exam_date']['start_date'] = datetime.strptime(j['exam_date']['start_date'], "%Y-%m-%d %H:%M:%S%z").astimezone(pytz.timezone('Asia/Kolkata')).strftime("%d %b %Y")
				if j['exam_date']['end_date']:
					j['exam_date']['end_date'] = str(j['exam_date']['end_date']).replace('T'," ").replace('Z', '+0000')
					j['exam_date']['end_date'] = datetime.strptime(j['exam_date']['end_date'], "%Y-%m-%d %H:%M:%S%z").astimezone(pytz.timezone('Asia/Kolkata')).strftime("%d %b %Y")
				
		course_info = CollegeCourse.objects.filter(id=course_id)[0]
		degree = course_info.degree_id
		domain = course_info.degree_domain
		context['important_dates'] = self.get_imp_dates(college_id,degree,domain)
		context['current_year'] = datetime.today().year

		details = CollegeAdmissionDetails.objects.filter(college_id=college_id).values_list('admission_process',flat=True)
		context['admission_process'] = details[0] if details else None

####	mailer_data
		mailer_service = MailerService()
		context_mailer = {}
		context['is_admission']=1
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['user_email'] = user_values.get('email')
		context_mailer['course_url'] = url_helper.course_url(course_id,college_id)
		context_mailer['course_name'] = context['course_detail_block']['course_data']['course_name']
		context_mailer['college_name'] = context['course_detail_block']['course_data']['header']['college_name']
		context_mailer['college_short_name'] = context['course_detail_block']['course_data']['header']['college_short_name']
		know_more_data = college_helper.college_exam_articles_submenu_helper(page_type='college',entity_id=college_id,slug=None)
		if type(know_more_data) not in [dict]:
			know_more_data = {'data':know_more_data}
		context_mailer['know_more_block'] = know_more_data
		context_mailer['course_detail_block']=context['course_detail_block']
		popular_college_course = college_helper.popular_college_course_helper(course_id)
		if type(popular_college_course) not in [dict]:
			popular_college_course = {'data':popular_college_course}
		context_mailer['popular_college_block'] = popular_college_course
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		subject = f"Admission Details | {context_mailer['course_name']} - {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{context_mailer["course_name"]}-{college_name}_Admission-Details_{dt}.pdf'
		
		context_mailer['similar_college_block'] = []
		similar_college_data=college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=3)
		# context_mailer['similar_college_block'] = similar_college_data[:3] if similar_college_data else None
		if similar_college_data:
			if(type(similar_college_data) == list):
				similar_college_data_list=[]
				for data in similar_college_data:
					if data.get('college_url'):
						similar_college_data_list.append(data)
			else:
				similar_college_data_list=[]
				for data in similar_college_data.get('data'):
					if data.get('college_url'):
						similar_college_data_list.append(data)
			context_mailer['similar_college_block'] = similar_college_data_list[:3] if len(similar_college_data_list) else None
		# mailer_service.send_mail('mailers/get_admission_details/index.jinja', context_mailer, subject, text_content ,context_mailer['user_email'],pdf_name ,attachment=pdf)
		body_fields= {
					"context_mailer" : context_mailer,
					"pdf_context": context,
				}
		context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"course_id":course_id,
				"template_id":21,
				"pdf_template_id":14,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,
			}
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}

		session = FuturesSession()
		session.post(mailer_service_url,data=jsonpickle.encode(context,unpicklable=False),headers=headers)

	def task_placement_report_cta_email_pdf(self,course_id,user_id,college_id,**kwargs):
		context = {}
		# user_id = kwargs.get('user_id')
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		course_data = college_helper.college_course_detail_helper(course_id)
		placement_block = college_helper.placement_block_helper(college_id)
		context['course_block'] = course_data
		context['placement_block'] = placement_block

		
####	mailer_data
		mailer_service = MailerService()
		context_mailer = {}
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['user_email'] = user_values.get('email') 
		context_mailer['course_url'] = url_helper.course_url(course_id,college_id)
		context_mailer['course_name'] = context['course_block']['course_data']['course_name']
		context_mailer['college_name'] = context['course_block']['course_data']['header']['college_name']
		context_mailer['college_short_name'] = context['course_block']['course_data']['header']['college_short_name']
		know_more_data = college_helper.college_exam_articles_submenu_helper(page_type='college',entity_id=college_id,slug=None)
		if type(know_more_data) not in [dict]:
			know_more_data = {'data':know_more_data}
		context_mailer['know_more_block'] = know_more_data
		context_mailer['course_detail_block']=context['course_block']
		context_mailer['course_block']=context['course_block']
		popular_college_course = college_helper.popular_college_course_helper(course_id)
		if type(popular_college_course) not in [dict]:
			popular_college_course = {'data':popular_college_course}
		context_mailer['popular_college_block'] = popular_college_course
		context_mailer['similar_college_block'] = []
		similar_college_data=college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=4)
		# context_mailer['similar_college_block'] = similar_college_data[:3] if similar_college_data else None
		if similar_college_data:
			if(type(similar_college_data) == list):
				similar_college_data_list=[]
				for data in similar_college_data:
					if data.get('college_url'):
						similar_college_data_list.append(data)
			else:
				similar_college_data_list=[]
				for data in similar_college_data.get('data'):
					if data.get('college_url'):
						similar_college_data_list.append(data)
			context_mailer['similar_college_block'] = similar_college_data_list[:3] if similar_college_data_list else None

		# context_mailer['similar_college_block'] = similar_college_data_list[:3] if similar_college_data_list else None
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		subject = f"Placement Report | {context_mailer['course_name']} - {college_name}"
		text_content = subject
		dt = datetime.now().strftime('%Y%m%d%H%M%S')
		pdf_name = f'{context_mailer["course_name"]}-Placement-Report_{dt}.pdf'
		mailer_service_url='https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/generate-pdf-send-mail'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}
		body_fields= {
					"context_mailer" : context_mailer,
					"pdf_context":context	
				}
		context = { 
				"subject":subject,
				"to":context_mailer['user_email'],
				"college_id":college_id,
				"course_id":course_id,
				"template_id":9,
				"pdf_template_id":19,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"attachment_name": pdf_name,
				"body_fields": body_fields,
			}

		session = FuturesSession()
		session.post(mailer_service_url,data=jsonpickle.encode(context, unpicklable=False),headers=headers)
		
		# mailer_service.send_mail('mailers/college-placement-report-mailer/index.jinja', context_mailer, subject, text_content ,context_mailer['user_email'],pdf_name ,attachment=pdf)


	def task_cutoff_cta_pdf_email(self, user_id,college_id):
		context = {
			'user_id':user_id,
			'college_id':college_id
			}
		return context
	
	def task_college_contact_detail_cta_email(self,user_id,college_id,child_page,**kwargs):
		context = {}
		user_values = User.objects.filter(id=user_id).values('name','email').first()
		highlights_data = college_helper.college_overview_helper(college_id=college_id)
		context['highlights_block'] = highlights_data

####    mailer_data
		context_mailer = {}
		context_mailer['user_email'] = user_values.get('email')
		context_mailer['user_name'] = user_values.get('name')
		context_mailer['college_name'] = context['highlights_block']['institute_data']['name']
		context_mailer['college_short_name'] = context['highlights_block']['institute_data']['short_name']
		context_mailer['contact_number_1'] = str(context['highlights_block']['institute_data'].get('contact_number_1',"None"))
		context_mailer['contact_number_2'] = str(context['highlights_block']['institute_data'].get('contact_number_2',"None"))
		context_mailer['email_1']=str(context['highlights_block']['institute_data'].get('email_1',"None"))
		context_mailer['email_2']=str(context['highlights_block']['institute_data'].get('email_2',"None"))
		context_mailer['address_of_campus']=context['highlights_block']['institute_data']['address_of_campus']
		context_mailer['website_url']=context['highlights_block']['institute_data']['website_url']
		know_more_data = college_helper.college_exam_articles_submenu_helper(page_type='college',entity_id=college_id,slug=None)
		if type(know_more_data) not in [dict]:
			know_more_data = {'data':know_more_data}
		context_mailer['know_more_block'] = know_more_data
		college_name = context_mailer['college_short_name'] if context_mailer['college_short_name'] else context_mailer['college_name']
		similar_college_data = college_helper.colleges_you_may_be_interested_in_helper(college_id=college_id,child_page=child_page)
		if(type(similar_college_data) == list):
			context_mailer['similar_college_block'] = similar_college_data[:3] if similar_college_data else None
		else:
			context_mailer['similar_college_block'] = similar_college_data.get('data')[:3] if similar_college_data else None
		subject = f"Contact Details | {college_name}"
		text_content = subject
		body_fields=context_mailer
		context = {
				"subject":subject,
				"to":context_mailer['user_email'],
				"template_id":13,
				"cc":"",
				"bcc":"",
				"from_email" : settings.EMAIL_FROM,
				"text" : text_content,
				"body_fields": body_fields,
			}
		mailer_service_url = 'https://mailer-service' + settings.SESSION_DOMAIN_NAME+'/api/1/mailer/send'
		headers = {
			'x-api-key':settings.WEB_API_KEY,
			'Content-Type':'application/json'
		}
		
		session = FuturesSession()
		session.post(mailer_service_url,data=jsonpickle.encode(context),headers=headers)
		