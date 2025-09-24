from statistics import mode
from django.db import models
from django.db.models.expressions import F
from seo.models import Keywords,Keywords
from django.core.validators import MinValueValidator,FileExtensionValidator,MaxValueValidator
from mainsite.models import Domain,Location,Language
from exams.models import Exam
from datetime import date
import re
from django.core.exceptions import ValidationError
from django.utils import timezone
import datetime
from django.conf import settings

def phoneValidator(val):
	if not re.match("^([+][9][1]|[9][1]|[0]){0,1}([6-9]{1})([0-9]{9})$", val):
		raise ValidationError('Invalid Mobile Number')


class AlmanacQuestion(models.Model):
	question = models.TextField()
	question_user_id = models.IntegerField(null=False, blank=False)
	answer = models.TextField()
	answer_user_id = models.IntegerField(null=False, blank=False)
	question_id = models.IntegerField(null=True)
	answer_id = models.IntegerField(null=True)
	is_tagged = models.BooleanField(default=False)
	reason = models.TextField(default=None)

	class Meta:
		db_table = 'qna_question_almanac'
		managed = False

	def __str__(self):
		return self.question



class RankingUploadList(models.Model):
	college = models.ForeignKey('College',db_column='college_id' ,related_name='rul_colleges',null=True,on_delete=models.DO_NOTHING)
	overall_rank = models.CharField(max_length=255,null=True, blank=True)
	overall_score = models.FloatField(null=True)
	overall_score_total = models.PositiveIntegerField(null=True)
	overall_rating = models.CharField(max_length=255, null=True, blank=True)
	ranking = models.ForeignKey('Ranking',related_name='rul_ranking', on_delete=models.CASCADE)
	rank_band = models.CharField(max_length=255, null=True, blank=True)
	
	class Meta:
		verbose_name = 'ranking_upload_list'
		verbose_name_plural = 'ranking_upload_lists'
		db_table = 'ranking_upload_list'
		managed = False

	def __str__(self):
		return self.college.name



class RankingParameters(models.Model):
	name = models.CharField(max_length=200, null=True, blank=True)
	score = models.FloatField(null=True, blank=True)
	total = models.PositiveIntegerField(null=True, blank=True)
	ranking_upload = models.ForeignKey("RankingUploadList", db_column='ranking_upload_id', on_delete=models.DO_NOTHING, null=True)
	
	class Meta:
		verbose_name = 'ranking_parameter'
		verbose_name_plural = 'ranking_parameters'
		db_table = 'ranking_parameters'
		managed = False
		
	def __str__(self):
		return self.name



class Ranking(models.Model):
	ranking_authority = models.CharField(max_length=255, null=False, blank=True)
	ranking_entity = models.CharField(max_length=255, null=False, blank=True)
	ranking_stream = models.PositiveIntegerField(null=True, blank=True)
	year = models.PositiveIntegerField(null=True, default=None)
	upload_file = models.FileField(upload_to='ranking/', validators=[FileExtensionValidator(['xls', 'xlsx'])])
	nirf_stream = models.CharField(max_length=255, null=True, blank=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=True)
	status = models.IntegerField(default=0)

	class Meta:
		verbose_name = 'ranking'
		verbose_name_plural = 'rankings'
		db_table = 'ranking'
		managed = False

	def __str__(self):
		return self.ranking_authority



class NirfRanking(models.Model):
	year = models.IntegerField(null=False, blank=False)
	entity_type = models.IntegerField(null=False, blank=False)
	college_id = models.IntegerField(null=False, blank=False)
	stream_id = models.IntegerField(null=False, blank=False)
	rank = models.IntegerField(null=False, blank=False)
	score = models.FloatField(null=True, blank=True, default=None)
	ranking_type = models.CharField(max_length=100, blank=False, null=False)
	nirf_stream = models.CharField(max_length=100, blank=False, null=False)

	class Meta:
		db_table = 'nirf_ranking_data'
		indexes = [
			models.Index(fields=['year', ]),
			models.Index(fields=['entity_type', ]),
			models.Index(fields=['college_id', ]),
			models.Index(fields=['stream_id', ]),
			models.Index(fields=['ranking_type', ]),
		]
		managed = False

	def __str__(self):
		return self.name



class FacetRankingContent(models.Model):
	url = models.CharField(max_length=255, null=False, blank=True)
	title = models.CharField(max_length=255, null=False, blank=True)
	description = models.TextField(blank=False)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	status = models.CharField(max_length=45, blank=True, null=True, default=None)

	class Meta:
		verbose_name = 'facet_ranking_content'
		verbose_name_plural = 'facet_ranking_contents'
		db_table = 'facet_ranking_content'
		managed = False

	def __str__(self):
		return self.title




class CollegePlacementCompanies(models.Model):

	college_placement = models.ForeignKey('CollegePlacement', on_delete=models.CASCADE)
	company = models.ForeignKey('Company', on_delete=models.CASCADE)

	class Meta:
		verbose_name = 'CollegePlacementCompany'
		verbose_name_plural = 'CollegePlacementCompanies'
		db_table = 'college_placements_companies'
		managed = False

	def __str__(self):
		return self.company




class TempCollegeApplication(models.Model):
	year = models.IntegerField(null=False)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING)
	form_fee = models.PositiveIntegerField(null=True, blank=True, default=None)
	form_desc = models.TextField(max_length=1023, null=True, blank=True)
	degree = models.ForeignKey('Degrees', models.DO_NOTHING)
	app_link = models.URLField(null=True, blank=True, error_messages={'invalid': "Enter a valid URL"})
	status = models.CharField(max_length=255, default="unpublished", blank=False)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	revision_status = models.IntegerField(default=0, null=False, blank=False)
	qced_by = models.IntegerField(default=0, null=False, blank=False)

	class Meta:
		verbose_name = 'temp_college application'
		verbose_name_plural = 'temp_college applications'
		db_table = 'temp_college_applications'
		indexes = [
			models.Index(fields=['year', ]),
			models.Index(fields=['status', ]),
		]
		managed = False

	def __str__(self):
		return self.year



class TempCollegeAdmissionDetails(models.Model):

	MANAGEMENT_QUOTA=(
		(None, 'Select'),
		(1, 'Yes'),
		(2, 'No')
	)

	admission_process = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	college = models.ForeignKey('TempCollege', on_delete=models.DO_NOTHING)
	seat_reservation_details = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	management_quota = models.IntegerField(choices=MANAGEMENT_QUOTA, null=True, blank=True, default=None)
	cut_off_marks_12 = models.IntegerField(null=True, blank=True, default=None)
	no_fresh_admissions = models.PositiveIntegerField(null=True, default=None, blank=True)
	remark = models.TextField(max_length=10000000, null=True, blank=True, default=None)

	facilities = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	cutoffs = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	placements = models.TextField(max_length=10000000, null=True, blank=True, default=None)

	scholarship_detail = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	course_lists_detail = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	video_detail = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	adm_status = models.IntegerField(null=True, blank=True, default=None)
	ab_clg_status = models.IntegerField(null=True, blank=True, default=None)
	plc_status = models.IntegerField(null=True, blank=True, default=None)
	ctf_status = models.IntegerField(null=True, blank=True, default=None)
	flty_status = models.IntegerField(null=True, blank=True, default=None)
	video_dtl_status = models.BooleanField(default=False)


	class Meta:
		verbose_name = 'temp_college_admission_detail'
		verbose_name_plural = 'temp_college_admission_detail'
		db_table = "temp_college_admission_details"
		managed = False

	def __str__(self):
		return self.admission_process




class TempCollegeAccrediationApproval(models.Model):
	college = models.ForeignKey('TempCollege', on_delete=models.DO_NOTHING)
	value = models.CharField(max_length=155, null=False, blank=False)
	accredation_approval_type= models.CharField(db_column='type',max_length=155, null=False)
	status = models.CharField(max_length=155)

	class Meta:
		db_table = 'temp_college_accrediation_approvals'
		managed = False

	def __str__(self):
		return str(self.id)



class TempCollege(models.Model):

	OWNERSHIP = (
		(None, 'Select'),
		(1, 'Public/Government'),
		(2, 'Private'),
		(3, 'Community'),
		(4, 'Trade/Career '),
		(5, 'Global Partnership')
		)

	UNIVERSITY_CATEGORY = (
		(None, 'Select'),
		(1, 'Comprehensive'),
		(2, 'Specialized'),
		(3, 'Category I'),
		(4, 'Category II')
		)

	COLLEGE_SUB_ENTITY = (
		(None, 'Select'),
		(1, 'Department'),
		(2, 'Centre'),
		(3, 'School'),
		(4, 'Faculty'),
		(5, 'Institute'),
		(6, 'Campus'),
		(7, 'Division'),
		)

	COLLEGE_TYPE_ENTITY = (
		(None, ''),
		(1, 'University'),
		(2, 'College'),
		(3, 'Hospital'),
		(4, 'Instructor'),
		(5, 'Organization')
)

	country_id = models.IntegerField(null=False, default=None)
	type_of_entity = models.IntegerField(choices=COLLEGE_TYPE_ENTITY, null=False, default=None)
	sub_entity = models.IntegerField(choices=COLLEGE_SUB_ENTITY, null=True, blank=True, default=None)
	name = models.CharField(max_length=250, null=False)
	short_name = models.CharField(max_length=250, blank=True, null=True, default=None)
	entity_reference = models.IntegerField(blank=True, null=True, default=None)
	university_category = models.IntegerField(choices=UNIVERSITY_CATEGORY, blank=True, null=True, default=None)
	specialized_in = models.IntegerField(null=True, blank=True, default=None)
	ownership = models.IntegerField(choices=OWNERSHIP, blank=True, null=True, default=None)
	institute_type_1 = models.IntegerField(blank=True, null=True, default=None)
	institute_type_2 = models.IntegerField(blank=True, null=True, default=None)
	year_of_establishment = models.IntegerField(blank=True, null=True, default=None)
	campus_size = models.DecimalField(decimal_places=5, max_digits=20, blank=True, null=True, validators=[MinValueValidator(0.01)])
	total_student_intake = models.IntegerField(blank=True, null=True)
	total_faculty = models.PositiveIntegerField(blank=True, null=True)
	remark_1 = models.TextField(max_length=2, blank=True)
	about_college = models.TextField(max_length=2,blank=True, null=True)
	website_url = models.URLField(max_length=255, blank=True, null=True)
	contact_number_1 = models.CharField(max_length=35, blank=True, null=True)
	contact_number_2 = models.CharField(max_length=35, blank=True, null=True)
	email_1 = models.EmailField(max_length=155, blank=True, null=True)
	email_2 = models.EmailField(max_length=155, blank=True, null=True)
	address_of_campus = models.CharField(max_length=1000, blank=True, null=True)
	zip_code = models.PositiveIntegerField(blank=True, null=True)
	relate_to = models.CharField(max_length=255, blank=True, null=True)
	total_enrollments = models.PositiveIntegerField(blank=True, null=True)
	college_type = models.CharField(max_length=55, default='normal')
	published = models.CharField(max_length=255)
	remark_2 = models.TextField(max_length=1000, null=True, blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	location_id = models.IntegerField(default=None, null=False, blank=False)
	revision_status = models.IntegerField(default=0, null=False, blank=False)
	qced_by = models.IntegerField(default=0, null=False, blank=False)
	general_info_map = models.ImageField(
		'Image',
		upload_to='colleges/staticmap/' + str(date.today().year) + '/' + str(date.today().month) + '/' + str(date.today().day) + '/',
		null=True,
		default=None
	)
	admission_phone = models.CharField(max_length=35, blank=True, null=True)
	former_name = models.CharField(max_length=250, blank=True, null=True, default=None)
	unpublish_category = models.IntegerField(default=None, null=True, blank=True)
	unpublish_reason_text = models.TextField(max_length=100000, default=None, null=True, blank=True)
	merged_into_college_id = models.IntegerField(default=None, null=True, blank=True)
	top_college = models.PositiveIntegerField(default=None, null=True, blank=True)
	unpublish_timestamp = models.DateTimeField(default=None, null=True, blank=True)
	official_college_name = models.CharField(max_length=250, blank=True, null=True, default=None)
	adm_client = models.IntegerField(default=0, null=False, blank=False)
	is_hospital = models.IntegerField(default=0)
	status = models.BooleanField(default=True)
	popular_stream = models.IntegerField(default=None, null=True, blank=True)
	seo_name = models.CharField(max_length=250, blank=True, null=True)
	last_updated = models.DateTimeField(auto_now=True)
	is_top = models.BooleanField(default=False)
	
	class Meta:
		verbose_name = 'temp_college'
		verbose_name_plural = 'temp_colleges'
		db_table = 'temp_colleges'
		indexes = [
			models.Index(fields=['name', ]),
			models.Index(fields=['short_name', ]),
			models.Index(fields=['entity_reference', ]),
			models.Index(fields=['university_category', ]),
			models.Index(fields=['ownership', ]),
			models.Index(fields=['year_of_establishment', ]),
			models.Index(fields=['total_student_intake', ]),
			models.Index(fields=['published', ]),
			models.Index(fields=['relate_to', ]),
			models.Index(fields=['zip_code', ]),
			models.Index(fields=['college_type', ]),
		]
		managed = False

	def __str__(self):
		return self.name




class Certificate(models.Model):
	name = models.CharField(max_length=255, unique=True)
	short_name = models.CharField(max_length=255, blank=True, unique=True, null=True)
	logo = models.ImageField(
		'Image',
		upload_to='college/certificates/',
		blank=True
	)
	conducting_body = models.CharField(max_length=1023, blank=True)
	validity = models.CharField(max_length=255, blank=True)
	body = models.CharField(max_length=1023, blank=True)
	published = models.CharField(max_length=255)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	created_by = models.IntegerField(null=False, blank=False)
	updated_by = models.IntegerField(null=False, blank=False)

	class Meta:
		verbose_name = 'certificate'
		verbose_name_plural = 'certificates'
		db_table = 'certificates'
		ordering = ['added_on']
		indexes = [
			models.Index(fields=['name', ]),
			models.Index(fields=['short_name', ]),
			models.Index(fields=['published', ]),
		]
		managed = False

	def __str__(self):
		return self.name



class Syllabus(models.Model):
	name = models.CharField(max_length=255, unique=True, null=False)
	published = models.CharField(max_length=255)
	created_by = models.IntegerField(null=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	updated_by = models.IntegerField(null=True)

	class Meta:
		db_table = "syllabus"
		indexes = [
			models.Index(fields=['name', ]),
			models.Index(fields=['published', ]),
		]
		managed = False
	def __str__(self):
		return self.name




class Branches(models.Model):
	name = models.CharField(max_length=255, unique=True, null=False)
	description = models.TextField(max_length=10000000, null=True, blank=True)
	eligibility_criteria = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	scope = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	skills = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	course_curriculum = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	abt_syllabus = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	abt_company = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	abt_salary = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	abt_careers = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	company = models.ManyToManyField('Company', related_name='branch_company')
	certificate = models.ManyToManyField('Certificate', related_name="branch_certificate")
	syllabus = models.ManyToManyField('Syllabus', related_name="branch_syllabus")
	default_domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING, default=None, related_name="branch_default_domain")
	no_of_hits = models.IntegerField(null=True, default=None, blank=True)
	relate_to = models.CharField(max_length=255, blank=True, null=True)
	image = models.ImageField('Images', upload_to='branches/', blank=True, null=True)
	old_nids = models.CharField(max_length=255, unique=True, null=False)
	published = models.CharField(max_length=255)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	created_by = models.IntegerField(null=True)
	updated_by = models.IntegerField(null=True)
	page_title = models.CharField(max_length=255, blank=True, null=True, default=None)
	page_description = models.TextField(max_length=500, blank=True, null=True, default=None)
	branches_keywords = models.TextField(max_length=500, blank=True, null=True, default=None)
	download_count = models.IntegerField(null=True)
	upcoming_trends_topics = models.TextField(max_length=10000000, null=True, blank=True, default=None)
	branch_pdf_path = models.CharField(max_length=255, blank=True, null=True, default=None)

	class Meta:
		verbose_name = "branch"
		verbose_name_plural = "branches"
		db_table = "branches"
		indexes = [
			models.Index(fields=['published', ]),
		]
		managed = False

	def __str__(self):
		return self.name



class TempCollegeCourse(models.Model):

	COURSE_CREDENTIAL = (
		(None, 'Select Credential'), 
		(0, 'Degree'),
		(1, 'Diploma'),
		(2, 'Certificate')
	)

	LEARNING_EFFORTS_TYPE = (
		(None, 'Please Select'),
		(0, 'Hours'),
		(1, 'Week'),
		(2, 'Month'),
		(3, 'Year'),
		(4, 'Hours Per Week')
		)

	course_name = models.CharField(max_length=255, null=False, default=None)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING, null=True, blank=True)
	degree_offered_college_id = models.IntegerField(null=True, default=None)
	degree = models.ForeignKey('Degrees', on_delete=models.DO_NOTHING)
	branch = models.ForeignKey('Branches', on_delete=models.DO_NOTHING)
	exam = models.ManyToManyField(Exam, blank=True)
	level = models.IntegerField(null=True)
	study_mode = models.IntegerField(null=True, default=None, blank=True)
	course_duration = models.FloatField(null=True, default=None, blank=True)
	approved_intake = models.PositiveIntegerField(null=True, default=None, blank=True)
	course_details = models.TextField(null=True, blank=True)
	eligibility_criteria = models.TextField(null=True, blank=True)
	admission_procedure = models.TextField(null=True, blank=True)
	sort_order = models.IntegerField(null=True, default=None, blank=True)
	no_fresh_admission = models.PositiveIntegerField(null=True, default=None, blank=True)
	published = models.CharField(max_length=255)
	other_detail_fees = models.TextField(null=True, blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	status = models.BooleanField(default=True)
	degree_domain = models.PositiveIntegerField(null=True)
	old_course_nid = models.IntegerField(blank=True, null=True)
	brochure_pdf_path = models.CharField(max_length=255, null=True, blank=True, default=None)
	dummy_course_url = models.CharField(max_length=1000, default=None)
	revision_status = models.IntegerField(default=0, null=False, blank=False)
	qced_by = models.IntegerField(default=0, null=False, blank=False)
	dummy_course_url = models.CharField(max_length=1000, default=None, null=True)
	unpublish_category = models.IntegerField(default=None, null=True, blank=True)
	unpublish_reason_text = models.TextField(max_length=100000, default=None, null=True, blank=True)
	unpublish_timestamp = models.DateTimeField(default=None, null=True, blank=True)
	remark = models.TextField(max_length=1000, null=True, blank=True)
	credential = models.IntegerField(choices=COURSE_CREDENTIAL, null=True, default=None, blank=True)
	learning_efforts_type = models.IntegerField(choices=LEARNING_EFFORTS_TYPE, null=True, default=None, blank=True)
	efforts_start = models.PositiveIntegerField(null=True, default=None, blank=True)
	efforts_end = models.PositiveIntegerField(null=True, default=None, blank=True)
	course_credits = models.FloatField(null=True, default=None, blank=True)
	created_brochure_status = models.BooleanField(default=False)
	created_brochure = models.CharField(max_length=255)
	move_to_top = models.IntegerField(default=0, null=False, blank=False)

	class Meta:
		verbose_name = 'temp_college course'
		verbose_name_plural = 'temp_college courses'
		db_table = 'temp_colleges_courses'
		indexes = [
			models.Index(fields=['course_name', ]),
			models.Index(fields=['degree_offered_college_id', ]),
			models.Index(fields=['level', ]),
			models.Index(fields=['study_mode', ]),
			models.Index(fields=['approved_intake', ]),
			models.Index(fields=['sort_order', ]),
			models.Index(fields=['no_fresh_admission', ]),
			models.Index(fields=['published', ]),
		]
		managed = False

	def __str__(self):
		return self.course_name



class TempCollegeCourseDomains(models.Model):
	college_course = models.ForeignKey('TempCollegeCourse',on_delete=models.DO_NOTHING)
	domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING)
	college = models.ForeignKey('TempCollege', on_delete=models.DO_NOTHING, related_name='collegedomain')
	status = models.BooleanField(default=False)

	class Meta:
		verbose_name = 'temp college course domain'
		verbose_name_plural = 'temp college courses domains'
		db_table = 'temp_colleges_course_domains'
		indexes = [
			models.Index(fields=['status', ]),
		]
		managed = False

	def __str__(self):
		return str(self.college_course)




class CollegeVisitAction(models.Model):
	uid = models.IntegerField(null=False, blank=False)
	college_id = models.IntegerField(null=False, blank=False)
	status = models.IntegerField(null=False, blank=False)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	sm_cids = models.CharField(max_length=255,null=True)
	sm_status = models.IntegerField(db_index=True, default=0)
	applied_form_ids = models.CharField(max_length=255, null=True)

	class Meta:
		db_table = 'college_visit_action'
		managed = False

	def __str__(self):
		return str(self.id)



class CollegeSynonymMapping(models.Model):
	college_id = models.IntegerField(null=False, blank=False)
	synonyms_id = models.IntegerField(null=False, blank=False)

	class Meta:
		db_table = 'college_synonym_mapping'
		indexes = [
			models.Index(fields=['college_id', ]),
			models.Index(fields=['synonyms_id', ]),
		]
		managed = False



class CollegeReviewUserPaytm(models.Model):

	review_id = models.IntegerField(default=0, blank=True, null=True)
	order_id = models.CharField(max_length=256, blank=True, null=True)
	mobile = models.CharField(max_length=256, blank=True, null=True)
	amount = models.CharField(max_length=256, blank=True, null=True)
	initial_status = models.CharField(max_length=256, blank=True, null=True)
	initial_status_code = models.CharField(max_length=256, blank=True, null=True)
	initial_checksum = models.TextField(blank=True, null=True)
	final_status = models.CharField(max_length=256, blank=True, null=True)
	final_status_code = models.CharField(max_length=256, blank=True, null=True)
	final_status_message = models.TextField(blank=True, null=True)
	final_checksum = models.TextField(blank=True, null=True)
	response = models.TextField(blank=True, null=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	flag = models.IntegerField(default=0)

	class Meta:
		db_table = 'college_review_user_paytm'
		managed = False



class CollegeReviewUserVote(models.Model):
	uid = models.IntegerField(blank=True, null=True)
	review_id = models.IntegerField(blank=True, null=True)
	value = models.IntegerField(blank=True, null=True)
	ip = models.CharField(max_length=256, blank=True, null=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	old_review_user_vote_id = models.IntegerField(blank=True, null=True)

	class Meta:
		db_table = 'college_review_user_votes'
		managed = False



class PublishedCollegeReviewManager(models.Manager):
	def get_queryset(self):
		return super().get_queryset().filter(status=1)


class CollegeReview(models.Model):

	# This cache_key stores meta information or query cache.
	# This cache_key is a dictionary with query as a key.
	# Eg: CollegeReview.objecs.filter(status=1) -> status__1
	# Eg: CollegeReview.objecs.filter(status=1).count() -> status__1__cnt
	CH_KEY_NAME = 'COLLEGE_REVIEW_MODEL'  # Cache Key Name

	title = models.CharField(max_length=256, blank=True, null=True)
	uid = models.IntegerField(blank=True, null=True)
	college_id = models.IntegerField(blank=True, null=True)
	college_course = models.ForeignKey('CollegeCourse', models.DO_NOTHING,db_column='college_course_id', blank=True, null=True)
	description = models.TextField(blank=True, null=True)
	graduation_year = models.DateField(blank=True, null=True)
	batch_graduation_year = models.DateField(blank=True, null=True)
	overall_rating = models.IntegerField(default=0, blank=True, null=True)
	infra_rating = models.IntegerField(default=0, blank=True, null=True)
	placement_rating = models.IntegerField(default=0, blank=True, null=True)
	industry_rating = models.IntegerField(default=0, blank=True, null=True)
	college_life_rating = models.IntegerField(default=0, blank=True, null=True)
	faculty_rating = models.IntegerField(default=0, blank=True, null=True)
	hostel_rating = models.IntegerField(default=0, blank=True, null=True)
	student_crowd_rating = models.IntegerField(default=0, blank=True, null=True)
	affordability_rating = models.IntegerField(default=0, blank=True, null=True)
	post_anonymously = models.BooleanField(default=False)
	disapprove = models.BooleanField(default=False)
	mark_status = models.CharField(max_length=36, blank=True, null=True)
	flag = models.IntegerField(default=0)
	device_type = models.CharField(max_length=256, blank=True, null=True)
	ip = models.CharField(max_length=256, blank=True, null=True)
	term_and_condition = models.BooleanField(default=False)
	facebook_link = models.CharField(max_length=256, blank=True, null=True)
	google_link = models.CharField(max_length=256, blank=True, null=True)
	linkedin_link = models.CharField(max_length=255, blank=True, null=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	status = models.BooleanField(default=False)
	old_review_id = models.IntegerField(blank=True, null=True)
	old_course_nid = models.IntegerField(blank=True, null=True)
	old_college_nid = models.IntegerField(blank=True, null=True)
	college_infra = models.TextField(blank=True, null=True)
	academics = models.TextField(blank=True, null=True)
	placements = models.TextField(blank=True, null=True)
	value_for_money = models.TextField(blank=True, null=True)
	campus_life = models.TextField(blank=True, null=True)
	anything_else = models.TextField(blank=True, null=True)
	step = models.IntegerField(default=0)
	recommend_this_college = models.CharField(max_length=256, blank=True, null=True)
	wmailer_status = models.IntegerField(default=0, blank=True, null=True)
	referral_code = models.CharField(max_length=256, blank=True, null=True)
	own_referral_code = models.CharField(max_length=256, blank=True, null=True)
	reward_money = models.IntegerField(default=0, blank=True, null=True)
	paytm_gpay_mobile = models.CharField(max_length=256, blank=True, null=True)
	paytm_payment_status = models.IntegerField(default=0, blank=True, null=True)
	ici = models.CharField(max_length=256, blank=True, null=True)
	utm_source = models.CharField(max_length=256, blank=True, null=True)
	utm_medium = models.CharField(max_length=256, blank=True, null=True)
	utm_campaign = models.CharField(max_length=256, blank=True, null=True)
	is_sync = models.IntegerField(blank=True, null=True, default=0)

	objects = models.Manager()
	published_reviews = PublishedCollegeReviewManager()

	class Meta:
		ordering = ['-added_on']
		db_table = 'college_reviews'
		managed = False



class Company(models.Model):
	name = models.CharField(max_length=255, unique=True)
	popular_name = models.CharField(max_length=255, null=True, blank=True, unique=True)
	logo = models.ImageField(
			'Image',
			upload_to='college/companies/',
			)
	published = models.CharField(max_length=255)
	remark = models.TextField(null=True, blank=True)
	created_by = models.IntegerField(null=False, blank=False)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)

	class Meta:
		verbose_name = 'company'
		verbose_name_plural = 'companies'
		db_table = 'companies'
		ordering = ['added_on']
		indexes = [
			models.Index(fields=['name', ]),
			models.Index(fields=['popular_name', ]),
			models.Index(fields=['published', ]),
		]
		managed = False
	
	def __str__(self):
		return self.name



class CollegePlacement(models.Model):
	year = models.PositiveIntegerField(null=False, default=None)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	stream = models.ForeignKey(Domain, on_delete=models.DO_NOTHING)
	no_companies = models.PositiveIntegerField(null=True, default=None)
	total_offers = models.PositiveIntegerField(null=True, default=None)
	max_salary_dom = models.DecimalField(null=True, default=None, max_digits=20, decimal_places=2,
										 validators=[MinValueValidator(0.01)])
	max_salary_inter = models.DecimalField(null=True, default=None, max_digits=20, decimal_places=2,
										   validators=[MinValueValidator(0.01)])
	min_salary = models.DecimalField(null=True, default=None, max_digits=20, decimal_places=2,
									 validators=[MinValueValidator(0.01)])
	avg_salary = models.DecimalField(null=True, default=None, max_digits=20, decimal_places=2,
									 validators=[MinValueValidator(0.01)])
	no_placed = models.PositiveIntegerField(null=True, default=None)
	inter_offers = models.BooleanField(default=False)
	degree = models.ForeignKey('Degrees', on_delete=models.DO_NOTHING)
	median_salary = models.DecimalField(null=True, default=None, max_digits=20, decimal_places=2,
										validators=[MinValueValidator(0.01)])
	companies = models.ManyToManyField('Company')
	published = models.CharField(max_length=255)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	reviewed_on = models.DateTimeField(null=True, blank=True)
	reviewed_by = models.IntegerField(default=None, null=False, blank=False)
	levels = models.CharField(max_length=255)
	programme = models.IntegerField(default=None)
	entity_type = models.CharField(default=None, null=False, blank=False, max_length=255)
	student_count_hs = models.PositiveIntegerField(null=True, default=None)
	intake_year = models.PositiveIntegerField(null=True, default=None)
	graduating_students = models.PositiveIntegerField(null=True, default=None)
	intake_students = models.PositiveIntegerField(null=True, default=None)
	admitted_students = models.PositiveIntegerField(null=True, default=None)
	current_year_intake = models.PositiveIntegerField(null=True, default=None)
	male_students = models.PositiveIntegerField(null=True, default=None)
	female_students = models.PositiveIntegerField(null=True, default=None)
	total_students = models.PositiveIntegerField(null=True, default=None)
	within_state = models.PositiveIntegerField(null=True, default=None)
	outside_state = models.PositiveIntegerField(null=True, default=None)
	outside_country = models.PositiveIntegerField(null=True, default=None)
	economical_backward = models.PositiveIntegerField(null=True, default=None)
	socially_challenged = models.PositiveIntegerField(null=True, default=None)
	reimbursement_gov = models.PositiveIntegerField(null=True, default=None)
	reimbursement_institution = models.PositiveIntegerField(null=True, default=None)
	reimbursement_private_bodies = models.PositiveIntegerField(null=True, default=None)
	reimbursement_not_received = models.PositiveIntegerField(null=True, default=None)

	remark = models.TextField(null=True, blank=True)

	class Meta:
		verbose_name = 'college placement'
		verbose_name_plural = 'college placements'
		db_table = 'college_placements'
		indexes = [
			models.Index(fields=['year', ]),
			models.Index(fields=['published', ]),
		]
		managed = False

	def __str__(self):
		return str(self.id)




class CollegeMedia(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	media_path = models.CharField(null=True,max_length=255)
	college_media_forma = models.CharField(db_column='format',max_length=255)
	catagory = models.CharField(max_length=255)
	caption = models.CharField(max_length=255)
	status = models.BooleanField(default=True)
	media_name = models.CharField(max_length=255)
	is_best = models.BooleanField(default=False)

	class Meta:
		verbose_name = "college_media"
		verbose_name_plural = "college_medias"
		db_table = "college_media"
		indexes = [
			models.Index(fields=['media_path', ]),
			models.Index(fields=['catagory', ]),
			models.Index(fields=['caption', ]),
			models.Index(fields=['status', ]),
		]
		managed = False

	def __str__(self):
		return str(self.media_path)



class Gender(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING, related_name='college_gender_options')
	gender = models.PositiveIntegerField(blank=True, null=True)
	status = models.BooleanField(default=True)

	class Meta:
		db_table = 'college_gender'
		indexes = [
			models.Index(fields=['gender', ]),
			models.Index(fields=['status', ]),
		]
		managed = False

	def __str__(self):
		return str(self.id)



class FollowCountDataStateWise(models.Model):
	college_id = models.IntegerField()
	state_id = models.IntegerField()
	count = models.IntegerField()

	class Meta:
		managed = False
		db_table = 'college_follow_count_data_state_wise'



class CollegeFacility(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	facility = models.CharField(max_length=45, default=None, null=True, blank=True)
	availability = models.CharField(max_length=2, default=None, null=True, blank=True)
	description = models.TextField(null=True, blank=True)

	class Meta:
		db_table = "college_facilities"
		indexes = [
		   models.Index(fields=['availability', ]),
		]
		managed = False




class CollegeExamCtaUserStats(models.Model):
	uid = models.IntegerField()
	action = models.CharField(max_length=255)
	entity_id = models.IntegerField()
	entity_type = models.CharField(max_length=255)
	count = models.IntegerField()
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)

	class Meta:
		db_table = 'college_exam_cta_user_stats'
		managed = False


class CollegeExamCtaEntities(models.Model):
	college_exam_cta = models.ForeignKey('CollegeExamCta', on_delete=models.DO_NOTHING)
	entity_id = models.IntegerField()
	entity_type = models.CharField(max_length=255)

	class Meta:
		db_table = 'college_exam_cta_entities'
		managed = False



class CollegeExamCta(models.Model):
	uid = models.IntegerField()
	action = models.CharField(max_length=255)
	device = models.CharField(max_length=255)
	college_course = models.ForeignKey("CollegeCourse",db_column='college_course_id', on_delete=models.DO_NOTHING)
	brochure_type = models.CharField(max_length=255)
	action_location = models.CharField(max_length=255)
	url = models.CharField(max_length=1990)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	status = models.BooleanField(default=True)
	sf_status = models.IntegerField(default=0, null=True, blank=True)
	class Meta:
		db_table = 'college_exam_cta'
		managed = False
		indexes = [
		   models.Index(fields=['action', ]),
		   models.Index(fields=['uid', ]),
		   models.Index(fields=['college_course', ]),
		   models.Index(fields=['action_location', ])
		]


class CollegeExamCtaEntitiesSlice(models.Model):
	college_exam_cta = models.ForeignKey('CollegeExamCtaSlice', on_delete=models.DO_NOTHING,db_column='college_exam_cta_id',db_constraint=False)
	entity_id = models.IntegerField()
	entity_type = models.CharField(max_length=255)

	class Meta:
		db_table = 'college_exam_cta_entities_slice'
		managed = False



class CollegeExamCtaSlice(models.Model):
	uid = models.IntegerField()
	action = models.CharField(max_length=255)
	device = models.CharField(max_length=255)
	# college_course_id = models.IntegerField() #db_column='college_course_id'
	college_course = models.ForeignKey("CollegeCourse", on_delete=models.DO_NOTHING,db_constraint=False,null=True)
	# college_course_fk = models.ForeignKey("CollegeCourse",db_column='college_course_id', on_delete=models.DO_NOTHING, db_constraint=False)
	brochure_type = models.CharField(max_length=255)
	action_location = models.CharField(max_length=255)
	url = models.CharField(max_length=1990)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	status = models.BooleanField(default=True)
	sf_status = models.IntegerField(default=0, null=True, blank=True)
	class Meta:
		db_table = 'college_exam_cta_slice'
		managed = False
		indexes = [
		   models.Index(fields=['action', ]),
		   models.Index(fields=['uid', ]),
		   models.Index(fields=['college_course_id', ]),
		   models.Index(fields=['action_location', ])
		]



class CollegeExam(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	exam = models.ForeignKey(Exam, on_delete=models.DO_NOTHING)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	published = models.CharField(max_length=255, default="published")
	cutoff_status = models.BooleanField(null=False, default=False, blank=True)

	class Meta:
		db_table = 'college_exams'
		verbose_name = "college_exam"
		verbose_name_plural = "college_exams"
		unique_together = ('college', 'exam',)
		managed = False

	def __str__(self):
		return str(self.college_id)



class CollgeCourseFeeType(models.Model):
	name = models.CharField(max_length=255, null=True, blank=True)

	class Meta:
		verbose_name = "College Course Fee Type"
		verbose_name_plural = "College Course Fee Type"
		db_table = "college_course_fee_type"
		managed = False

	def __str__(self):
		return self.type



class CollegeCourseFeeFeesType(models.Model):
	fee_data = models.ForeignKey('OriginalCourseFeeAmountType', related_name="orginal_course_fee",db_column='fee_data_id',default=None, null=False, blank=True, on_delete=models.DO_NOTHING)
	fee_type = models.ForeignKey('CollgeCourseFeeType', db_column='fee_type',on_delete=models.DO_NOTHING)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)

	class Meta:
		verbose_name = 'college_course_fee_fees_type'
		verbose_name_plural = 'college_course_fee_fees_type'
		db_table = 'college_course_fee_fees_type'
		managed = False

	# def __str__(self):
	#     return self.fee_type




class OriginalCourseFeeAmountType(models.Model):
	fee_category = models.CharField(max_length=255, null=True, blank=True)
	general = models.PositiveIntegerField(null=True, blank=True)
	sc = models.PositiveIntegerField(null=True, blank=True)
	st = models.PositiveIntegerField(null=True, blank=True)
	obc = models.PositiveIntegerField(null=True, blank=True)
	course_fee_duration = models.ForeignKey('OriginalCourseFeeDuration', on_delete=models.CASCADE, null=True)

	class Meta:
		verbose_name = "Temp College Course Fee Data"
		verbose_name_plural = "Temp College Course Fee Data"
		db_table = "college_course_fee_data"
		managed = False

	def __str__(self):
		return self.fee_category



class OriginalCourseFeeDuration(models.Model):
	college_course = models.ForeignKey('CollegeCourse', related_name="original_course_fee", on_delete=models.SET_NULL, null=True)
	session = models.IntegerField(null=True, blank=True)
	session_type = models.CharField(max_length=255, null=True, blank=True)
	created_by = models.IntegerField(default=None, null=True, blank=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	updated_by = models.IntegerField(default=None, null=True, blank=True)

	class Meta:
		verbose_name = "Temp College Course Fee"
		verbose_name_plural = "Temp Course Fee"
		db_table = "college_course_fee"
		managed = False

	def __str__(self):
		return self.session_type



class CollegeContacts(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	contact = models.CharField(max_length=255, null=True, blank=True, default=None)
	contact_type = models.CharField(db_column='type',max_length=55, null=True, blank=True, default=None)
	status = models.BooleanField(default=True)

	class Meta:
		verbose_name = "college_contact"
		verbose_name_plural = "college_contacts"
		db_table = "college_contacts"
		managed = False

	def __str__(self):
		return str(self.id)



class CollegeCompare(models.Model):
	uid = models.CharField(max_length=250)
	college_1 = models.IntegerField(null=False, default=None)
	course_1 = models.IntegerField(null=False, default=None)
	college_2 = models.IntegerField(null=False, default=None)
	course_2 = models.IntegerField(null=False, default=None)
	college_3 = models.IntegerField(null=False, default=None)
	course_3 = models.IntegerField(null=False, default=None)
	college_4 = models.IntegerField(null=False, default=None)
	course_4 = models.IntegerField(null=False, default=None)
	device = models.CharField(max_length=250)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	count = models.IntegerField(default=0)
	download_count = models.PositiveIntegerField(default=None)

	class Meta:
		db_table = 'college_compare_data'
		managed = False



class CollegeApprovalStat(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	other_approvals = models.CharField(max_length=255, null=True, blank=True)
	other_accrediations = models.CharField(max_length=255, null=True, blank=True)
	grade = models.CharField(max_length=10, null=True, blank=True)
	cgpa = models.FloatField(null=True, blank=True)
	valid_upto = models.DateTimeField(null=True, blank=True)
	ramark_2 = models.TextField(null=True, blank=True)
	
	issue_date = models.CharField(max_length=255, null=True, blank=True)
	cycle = models.PositiveIntegerField(null=True,blank=True)
	lastest_year_status = models.PositiveIntegerField(null=True,blank=True,default=0)
	class Meta:
		db_table = "college_approval_stat"
		managed = False

	def __str__(self):
		return str(self.id)



class CollegeApprovalNaccLog(models.Model):
	college_id = models.PositiveIntegerField(null=False,blank=False)
	grade = models.CharField(max_length=10, null=True, blank=True)
	cgpa = models.FloatField(null=True, blank=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	issue_date = models.CharField(max_length=255, null=True, blank=True)
	valid_upto = models.DateTimeField(null=True, blank=True)
	cycle = models.PositiveIntegerField(null=True,blank=True)
	created_by = models.IntegerField(default=None)
	course_id = models.IntegerField(default=None)

	class Meta:
		db_table = "college_approval_naac_log"
		managed = False



class CollegeApplicationModeTypeDate(models.Model):

	APPLICATION_MODE_TYPE = (
		(None, 'Please Select'),
		('online', 'Online'),
		('offline', 'Offline'),
		('not_specified', 'Not Specified'),
)
	college_application = models.ForeignKey('CollegeApplication', on_delete=models.DO_NOTHING)
	date_type = models.CharField(max_length=255,null=True, blank=True)
	mode = models.CharField(max_length=255, choices=APPLICATION_MODE_TYPE, null=True)
	start_date = models.DateTimeField(null=True, blank=True)
	end_date = models.DateTimeField(null=True, blank=True)
	tentative_date = models.CharField(max_length=255, blank=True, null=True)

	class Meta:
		verbose_name = 'College Application Mode, Type, Date'
		verbose_name_plural = 'College Application Modes, Types, Dates'
		db_table = 'college_applications_mode_type_date'
		managed = False
		indexes = [
			models.Index(fields=['mode', ]),
		]

	def __str__(self):
		return self.tentative_date



class CollegeApplication(models.Model):
	year = models.IntegerField(null=False)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING)
	form_fee = models.PositiveIntegerField(null=True, blank=True, default=None)
	form_desc = models.TextField(null=True, blank=True)
	degree = models.ForeignKey('Degrees', on_delete=models.DO_NOTHING)
	app_link = models.URLField(null=True, blank=True, error_messages={'invalid': "Enter a valid URL"})
	status = models.CharField(max_length=255, default="unpublished")
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	created_by = models.IntegerField(default=None)
	updated_by = models.IntegerField(default=None)
	reviewed_on = models.DateTimeField(null=True, blank=True)
	reviewed_by = models.IntegerField(default=None)

	class Meta:
		verbose_name = 'college application'
		verbose_name_plural = 'college applications'
		db_table = 'college_applications'
		indexes = [
			models.Index(fields=['year', ]),
			models.Index(fields=['status', ]),
		]
		managed = False

	def __str__(self):
		return self.year



class CollegeAdmissionDetails(models.Model):

	MANAGEMENT_QUOTA=(
		(None, 'Select'),
		(1, 'Yes'),
		(2, 'No'),
		)

	admission_process = models.TextField(null=True, blank=True)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	seat_reservation_details = models.TextField(null=True, blank=True)
	management_quota = models.IntegerField(choices=MANAGEMENT_QUOTA, null=True, blank=True, default=None)

	facilities = models.TextField(null=True, blank=True)
	cutoffs = models.TextField(null=True, blank=True)
	placements = models.TextField(null=True, blank=True)
	scholarship_detail = models.TextField(null=True, blank=True)
	course_lists_detail = models.TextField(null=True, blank=True)
	cut_off_marks_12 = models.IntegerField(null=True, blank=True, default=None)
	no_fresh_admissions = models.PositiveIntegerField(null=True, default=None, blank=True)
	remark = models.TextField(null=True, blank=True)
	video_detail = models.TextField(null=True, blank=True)
	adm_status = models.IntegerField(null=True, blank=True, default=None)
	ab_clg_status = models.IntegerField(null=True, blank=True, default=None)
	plc_status = models.IntegerField(null=True, blank=True, default=None)
	ctf_status = models.IntegerField(null=True, blank=True, default=None)
	flty_status = models.IntegerField(null=True, blank=True, default=None)
	video_dtl_status = models.BooleanField(default=False)
	cutoff_data_status = models.SmallIntegerField(null=True, default=None)

	class Meta:
		verbose_name = 'college_admission_detail'
		verbose_name_plural = 'college_admission_detail'
		db_table = "college_admission_details"
		managed = False

	def __str__(self):
		return self.admission_process




class CollegeAccrediationApproval(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	value = models.CharField(max_length=155, null=False, blank=False)
	accrediation_approval_type = models.CharField(db_column='type',max_length=155, null=False)
	status = models.CharField(max_length=155,)

	class Meta:
		db_table = 'college_accrediation_approvals'
		managed = False

	def __str__(self):
		return str(self.id)


class ApprovalAccrediation(models.Model):
	short_name = models.CharField(max_length=255, blank=False)
	full_name = models.CharField(max_length=255, blank=False)
	description = models.TextField(null=True, blank=True, default=None)
	status = models.CharField(max_length=255)
	created = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated = models.DateTimeField(default=timezone.now)
	updated_by = models.IntegerField(default=None, null=False, blank=False)

	class Meta:
		verbose_name = 'approval accrediation'
		verbose_name_plural = 'approvals accrediations'
		db_table = 'approvals_accrediations'
		indexes = [
			models.Index(fields=['short_name', ]),
			models.Index(fields=['full_name', ]),
			models.Index(fields=['status', ]),
		]
		managed = False

	def __str__(self):
		return self.full_name


class CollegeData(models.Model):
	college_id = models.IntegerField(blank=True, null=True)
	courses  = models.CharField(max_length=250, blank=True, null=True, default=None)
	cut_off = models.CharField(max_length=250, blank=True, null=True, default=None)
	placements = models.CharField(max_length=250, blank=True, null=True, default=None)
	adm_process = models.CharField(max_length=250, blank=True, null=True, default=None)
	review = models.CharField(max_length=250, blank=True, null=True, default=None)
	total_review = models.CharField(max_length=250, blank=True, null=True, default=None)
	rating = models.CharField(max_length=250, blank=True, null=True, default=None)
	qna_answered = models.CharField(max_length=250, blank=True, null=True, default=None)

	class Meta:
		verbose_name='college data'
		verbose_name_plural='colleges datas'
		db_table='colleges_data'
		managed = False


class CollegeCourseDomains(models.Model):
	college_course = models.ForeignKey('CollegeCourse', models.DO_NOTHING)
	domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING, related_name='collegedomain')
	status = models.BooleanField(default=False)

	class Meta:
		verbose_name = 'college course domain'
		verbose_name_plural = 'college courses domains'
		db_table = 'colleges_course_domains'
		managed = False
		indexes = [
			models.Index(fields=['status', ]),
		]

	def __str__(self):
		return str(self.college_course)


class RecommendedCollegeManager(models.Manager):
	def get_queryset(self):
		return super().get_queryset().values('college_id__name', 'college_id', 'college_id__location_id', 'college_id__ownership').distinct()


class CollegeCourse(models.Model):
	course_name = models.CharField(max_length=255, null=False, default=None)
	college = models.ForeignKey('College', models.DO_NOTHING, related_name='col_course_college',null=True, blank=True)
	degree_offered_college_id = models.IntegerField(null=True, default=None)
	degree = models.ForeignKey('Degrees', models.DO_NOTHING)
	branch = models.ForeignKey('Branches', models.DO_NOTHING)
	exam = models.ManyToManyField(Exam, related_name="exam_id", blank=True)
	level = models.IntegerField(null=False) #choices from college_examination_level
	study_mode = models.IntegerField(null=True, default=None, blank=True)
	management_quota_seats = models.IntegerField(null=True, default=None, blank=True)
	nri_quota_seats = models.IntegerField(null=True, default=None, blank=True)
	course_duration = models.FloatField(null=True, default=None, blank=True)
	approved_intake = models.PositiveIntegerField(null=True, default=None, blank=True)
	course_details = models.TextField(null=True, blank=True)
	eligibility_criteria = models.TextField(null=True, blank=True)
	admission_procedure = models.TextField(null=True, blank=True)
	sort_order = models.IntegerField(null=True, default=None, blank=True)
	no_fresh_admission = models.PositiveIntegerField(null=True, default=None, blank=True)
	published = models.CharField(max_length=255)
	other_detail_fees = models.TextField(null=True, blank=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	status = models.BooleanField(default=True)
	degree_domain = models.PositiveIntegerField(null=True)
	old_course_nid = models.IntegerField(blank=True, null=True)
	brochure_pdf_path = models.CharField(max_length=255, null=True, blank=True, default=None)
	dummy_course_url = models.CharField(max_length=1000, default=None, null=True)
	reviewed_on = models.DateTimeField(null=True, blank=True)
	reviewed_by = models.IntegerField(default=None, null=False, blank=False)
	unpublish_category = models.IntegerField(default=None, null=True, blank=True)
	unpublish_reason_text = models.TextField(max_length=100000, default=None, null=True, blank=True)
	unpublish_timestamp = models.DateTimeField(default=None, null=True, blank=True)
	remark = models.TextField(null=True, blank=True)
	placement_status = models.IntegerField(default=0, null=True, blank=True)
	credential = models.PositiveIntegerField(null=True, default=None, blank=True)
	learning_efforts_type = models.PositiveIntegerField(null=True, default=None, blank=True)
	efforts_start = models.PositiveIntegerField(null=True, default=None, blank=True)
	efforts_end = models.PositiveIntegerField(null=True, default=None, blank=True)
	course_credits = models.FloatField(null=True, default=None, blank=True)
	push_to_google = models.BooleanField(default=False)
	google_json = models.TextField(null=True, blank=True)
	objects = models.Manager()
	recommended_colleges = RecommendedCollegeManager()
	created_brochure_status = models.BooleanField(default=False)
	created_brochure = models.CharField(max_length=255)
	move_to_top = models.IntegerField(default=0, null=False, blank=False)
	flagship_course = models.IntegerField(null=True, default=None, blank=True)
	degree_domain_sa_stream_map = models.ForeignKey("DegreeDomainSaStreamMap", null=True, blank=True, on_delete=models.DO_NOTHING)

	class Meta:
		verbose_name = 'college course'
		verbose_name_plural = 'college courses'
		db_table = 'colleges_courses'
		indexes = [
			models.Index(fields=['course_name', ]),
			models.Index(fields=['degree_offered_college_id', ]),
			models.Index(fields=['level', ]),
			models.Index(fields=['study_mode', ]),
			models.Index(fields=['approved_intake', ]),
			models.Index(fields=['sort_order', ]),
			models.Index(fields=['no_fresh_admission', ]),
			models.Index(fields=['published', ]),
		]
		managed = False

	def __str__(self):
		return self.course_name

class College(models.Model):

	OWNERSHIP = [
		(0, 'Select'),
		(1, 'Public'),
		(2, 'Private'),
		(3, 'Community'),
		(4, 'Trade/Career '),
		(5, 'Global Partnership'),
		(6, 'Public Private Partnership')
		]

	country_id = models.IntegerField(null=False, default=None)
	type_of_entity = models.IntegerField( null=False, default=None)
	sub_entity = models.IntegerField(null=True, blank=True, default=None)
	name = models.CharField(max_length=250, null=False)
	short_name = models.CharField(max_length=250, blank=True, null=True, default=None)
	entity_reference = models.IntegerField(blank=True, null=True, default=None)
	university_category = models.IntegerField(blank=True, null=True, default=None)
	specialized_in = models.IntegerField(null=True, blank=True, default=None)
	ownership = models.IntegerField(choices=OWNERSHIP ,blank=True, null=True, default=None)
	institute_type_1 = models.IntegerField(blank=True, null=True, default=None)
	institute_type_2 = models.IntegerField(blank=True, null=True, default=None)
	year_of_establishment = models.IntegerField(blank=True, null=True, default=None)
	campus_size = models.DecimalField(decimal_places=5, max_digits=20, blank=True, null=True, validators=[MinValueValidator(0.01)])
	total_student_intake = models.IntegerField(blank=True, null=True)
	total_faculty = models.PositiveIntegerField(blank=True, null=True)
	remark_1 = models.TextField(max_length=2, blank=True)
	about_college = models.TextField(max_length=2,blank=True, null=True)
	website_url = models.URLField(max_length=255, blank=True, null=True)
	contact_number_1 = models.CharField(max_length=35, blank=True, null=True)
	contact_number_2 = models.CharField(max_length=35, blank=True, null=True)
	email_1 = models.EmailField(max_length=155, blank=True, null=True)
	email_2 = models.EmailField(max_length=155, blank=True, null=True)
	address_of_campus = models.CharField(max_length=1000, blank=True, null=True)
	zip_code = models.PositiveIntegerField(blank=True, null=True)
	relate_to = models.CharField(max_length=255, blank=True, null=True)
	total_enrollments = models.PositiveIntegerField(blank=True, null=True)
	college_type = models.CharField(max_length=55, default='normal')
	published = models.CharField(max_length=255)
	remark_2 = models.TextField(max_length=1000, null=True, blank=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	old_nid = models.IntegerField(blank=True, null=True)
	google_json = models.TextField(null=True, blank=True)
	general_info_map = models.ImageField(
		upload_to='colleges/staticmap/' + str(date.today().year) + '/' + str(date.today().month) + '/' + str(date.today().day) + '/',
		null=True,
		default=None
	)
	location = models.ForeignKey(Location, on_delete=models.DO_NOTHING)
	admission_phone = models.CharField(max_length=35, blank=True, null=True)
	former_name = models.CharField(max_length=250, blank=True, null=True, default=None)
	reviewed_on = models.DateTimeField(null=True, blank=True)
	reviewed_by = models.IntegerField(default=None, null=False, blank=False)
	unpublish_category = models.IntegerField(default=None, null=True, blank=True)
	unpublish_reason_text = models.TextField(max_length=100000, default=None, null=True, blank=True)
	merged_into_college_id = models.IntegerField(default=None, null=True, blank=True)
	push_to_google = models.BooleanField(default=False)
	top_college = models.PositiveIntegerField(default=None, null=True, blank=True)
	unpublish_timestamp = models.DateTimeField(default=None, null=True, blank=True)
	official_college_name = models.CharField(max_length=250, blank=True, null=True, default=None)
	is_top = models.BooleanField(default=False)
	adm_client = models.IntegerField(default=0, null=False, blank=False)
	push_to_paytm = models.BooleanField(default=False)
	placement_status = models.IntegerField(default=0, null=True, blank=True)
	is_hospital = models.IntegerField(default=0)
	status = models.BooleanField(default=True)
	push_to_search = models.BooleanField(default=True)
	popular_stream = models.IntegerField(default=None, null=True, blank=True)
	seo_name = models.CharField(max_length=250, blank=True, null=True)
	last_updated = models.DateTimeField(auto_now=True)

	class Meta:
		verbose_name = 'college'
		verbose_name_plural = 'colleges'
		db_table = 'colleges'
		indexes = [
			models.Index(fields=['name', ]),
			models.Index(fields=['short_name', ]),
			models.Index(fields=['entity_reference', ]),
			models.Index(fields=['university_category', ]),
			models.Index(fields=['ownership', ]),
			models.Index(fields=['year_of_establishment', ]),
			models.Index(fields=['total_student_intake', ]),
			models.Index(fields=['published', ]),
			models.Index(fields=['relate_to', ]),
			models.Index(fields=['zip_code', ]),
			models.Index(fields=['college_type', ]),
			models.Index(fields=['push_to_search', ]),
		]
		managed=False

	def __str__(self):
		return self.name

	def get_college_url(self):
		from seo.models import UrlAlias
		college_full_url = ''
		college_source_url = 'college/' + str(self.id)
		college_full_url = UrlAlias.objects.filter(source=college_source_url).first().alias
		return college_full_url

class ProgrammeDate(models.Model):
	course_id = models.IntegerField()
	date_type = models.IntegerField(null=True, blank=True)
	date_name = models.CharField(max_length=250, null=True, blank=True)
	start_date = models.DateTimeField(null=False, blank=False)
	end_date = models.DateTimeField(null=False, blank=False)
	tentative_date = models.DateTimeField(null=False, blank=False)
	status = models.IntegerField(default=0)

	class Meta:
		db_table = 'programme_date'
		verbose_name = 'Programme Date'
		verbose_name_plural = 'Programme Dates'
		managed = False
		indexes = [
			models.Index(fields=['course_id', ]),
			models.Index(fields=['status', ]),
		]

class PreferredEducationLevel(models.Model):
	name = models.CharField(max_length=255, null=False, unique=True, default=None)
	parent_id = models.IntegerField(default=False)

	class Meta:
		db_table = 'preferred_education_levels'
		verbose_name = 'Preferred Education Level'
		verbose_name_plural = 'Preferred Education Levels'
		managed = False
		indexes = [
			models.Index(fields=['name', ]),
			models.Index(fields=['parent_id', ]),
		]

	def __str__(self):
		return self.name




class Degrees(models.Model):
	name = models.CharField(unique=True, max_length=255, null=False)
	full_name = models.CharField(max_length=255, null=True, blank=True)
	description = models.TextField(null=True, blank=True, default=None)
	weight = models.PositiveIntegerField(null=True, blank=True)
	education_level = models.ForeignKey('PreferredEducationLevel', models.DO_NOTHING)
	domain = models.ManyToManyField(Domain)
	published = models.CharField( max_length=255)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True)
	created_by = models.IntegerField(null=False, blank=False)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True)
	updated_by = models.IntegerField(null=False, blank=False)
	eligibility_criteria = models.TextField(null=True, blank=True, default=None)
	scope = models.TextField(null=True, blank=True)
	primary_degree = models.BooleanField(default=False)
	class Meta:
		verbose_name = "degree"
		verbose_name_plural = "degrees"
		db_table = "degrees"
		managed = False

		def __str__(self):
			return self.name




class CollegeReviewMedia(models.Model):
	review_id = models.IntegerField(blank=True, null=True)
	media_path = models.FileField(upload_to='colleges/reviews/', max_length=256, blank=True, null=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True,null=True)
	old_fid = models.IntegerField(blank=True, null=True)
	media_type = models.CharField(db_column='type',max_length=255, blank=True, null=True)
	status = models.IntegerField(default=0)

	class Meta:
		db_table = 'college_review_media'
		managed = False

class BranchesDomainCollegeCount(models.Model):
	domain_id = models.IntegerField(null=True, default=None, blank=True)
	branch_id = models.IntegerField(null=True, default=None, blank=True)
	college_count = models.IntegerField(null=True, default=None, blank=True)

	class Meta:
		db_table = 'branches_domain_college_count'
		verbose_name = 'Branches_Domain_College_Count'
		verbose_name_plural = 'Branches_Domain_College_Counts'
		managed=False

class CAppCollege(models.Model):
	
	STATUS_CHOICES = (
		('active', 'Active'),
		('inactive', 'Inactive')
	)

	college_id = models.IntegerField(blank=False, null=False)
	client_id = models.IntegerField(blank=True, null=True)
	college_caption = models.TextField(null=True, blank=True)
	college_logo = models.ImageField('ImageLogo', upload_to='common_app/', blank=True, null=True)
	college_image = models.ImageField('ImagesCollege', upload_to='common_app/banner/', blank=True, null=True)
	start_date = models.DateTimeField(null=False, blank=False)
	end_date = models.DateTimeField(null=False, blank=False)
	is_popular = models.BooleanField(default=False)
	sort_order = models.IntegerField(validators=[MinValueValidator(1),MaxValueValidator(500)], choices=[(x,x) for x in range(1,501)])
	status = models.CharField(max_length=10, choices=STATUS_CHOICES)
	admission_helpline = models.TextField(blank=True, null=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)

	class Meta:
		verbose_name = 'ca_college'
		verbose_name_plural = 'ca_college'
		db_table = 'ca_college'
		managed = False

class CAppCollegeContact(models.Model):

	ca_college_id = models.IntegerField(blank=True, null=True)
	college_id = models.IntegerField(blank=True, null=True)
	mobile = models.CharField(max_length=13, validators=[phoneValidator], blank=True, null=True)
	email = models.EmailField(max_length=100, blank=True)
	added_on = models.DateTimeField(db_column='created',auto_now_add=True,blank=True)
	updated_on = models.DateTimeField(db_column='updated',auto_now=True,blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)

	class Meta:
		verbose_name = 'ca_college_contact'
		db_table = 'ca_college_contact'
		managed = False

QUESTION_STATUS = (
	('Published', 'Published'),
	('Unpublished', 'Unpublished'),
	('Deleted', 'Deleted')
)
DEVICE_CHOICES = (
	(None, 'Device Type'),
	('Mobile', 'Mobile'),
	('App', 'App'),
	('Web', 'Web'),
)
class Question(models.Model):

	title = models.TextField(max_length=300, blank=False, null=False)
	description = models.TextField(max_length=300, blank=True, null=True)
	user_id = models.IntegerField()
	is_announcement = models.BooleanField(default=False)
	status = models.CharField(max_length=255, choices=QUESTION_STATUS)
	source_page = models.CharField(max_length=255,blank=True,default="")
	source_page_type = models.CharField(max_length=255,blank=True,default="")
	unpublish_reasons_id = models.IntegerField(default=0)
	other_unpublish_reason = models.CharField(max_length=255, null=True, blank=True)
	is_passed = models.BooleanField(default=False)
	is_tagged = models.BooleanField(default=False)
	request_count = models.IntegerField(default=0)
	view_count = models.IntegerField(default=0)
	device_type = models.CharField(choices=DEVICE_CHOICES, max_length=255)
	created_on = models.DateTimeField(db_column='created_on',auto_now=True,blank=True)
	modified_on = models.DateTimeField(auto_now=True,blank=True)
	modified_by = models.IntegerField(null=False, blank=False)
	answer_count = models.IntegerField(default=0)
	comment_count = models.IntegerField(default=0)
	report_question_count = models.IntegerField(default=0)
	report_answer_count = models.IntegerField(default=0)
	pinned_answer_id = models.IntegerField(null=True, blank=True)
	old_nid = models.IntegerField(null=True, blank=True)
	is_faq = models.IntegerField(null=True, blank=True, default=0)
	entity_id = models.IntegerField(null=True, blank=True, default=0)
	entity_type = models.CharField(null=True, blank=True, max_length=255)
	no_of_hits = models.IntegerField(null=True, default=None, blank=True)
	listing_url = models.CharField(null=True, blank=True,max_length=500)

	class Meta:
		verbose_name = 'questions'
		verbose_name_plural = 'questions'
		db_table = 'questions'
		indexes = [
			models.Index(fields=['id', ]),
			models.Index(fields=['title', ]),
			models.Index(fields=['user_id', ]),
			models.Index(fields=['is_announcement', ]),
			models.Index(fields=['status', ]),
			models.Index(fields=['source_page', ]),
			models.Index(fields=['source_page_type', ]),
			models.Index(fields=['is_passed', ]),
			models.Index(fields=['is_tagged', ]),
			models.Index(fields=['device_type', ]),
			models.Index(fields=['created_on', ]),
			models.Index(fields=['answer_count', ]),
		]
		managed = False

		def __str__(self):
			return self.title

class QuestionAnswer(models.Model):
	text = models.TextField(null=True, blank=True)
	user_id = models.IntegerField(null=False, blank=False)
	question = models.ForeignKey("Question",db_column='question_id', related_name='question', on_delete=models.DO_NOTHING)
	status = models.CharField(default='Published', choices=QUESTION_STATUS, max_length=255)
	unpublish_reasons_id = models.IntegerField(default=0)
	other_unpublish_reason = models.CharField(max_length=255, null=True, blank=True)
	is_passed = models.BooleanField(default=False)
	device_type = models.CharField(choices=DEVICE_CHOICES, max_length=255)
	created_on = models.DateTimeField(auto_now=True,blank=True)
	modified_on = models.DateTimeField(auto_now=True,blank=True)
	modified_by = models.IntegerField(null=False, blank=False)
	comment_count = models.IntegerField(default=0)
	upvote_count = models.IntegerField(default=0)
	pin = models.BooleanField(default=False)
	first_answer = models.IntegerField(default=0)
	report_count = models.IntegerField(default=0)
	old_id = models.IntegerField(null=True, blank=True)
	old_text = models.TextField(null=True, blank=True)

	class Meta:
		db_table = 'question_answers'
		indexes = [
			models.Index(fields=['id', ]),
			models.Index(fields=['user_id', ]),
			models.Index(fields=['question_id', ]),
			models.Index(fields=['status', ]),
			models.Index(fields=['is_passed', ]),
			models.Index(fields=['device_type', ]),
			models.Index(fields=['created_on', ]),
		]
		managed = False

		def __str__(self):
			return self.text

class FeesBifurcation(models.Model):

	CATEGORY = [
		(None, '--Select Category--'),
		('General', 'General'),
		('OBC', 'OBC'),
		('SC', 'SC'),
		('ST', 'ST'),
		('EWS','EWS'),
		('IS','International Students'),
		('LS','Local Students')
		]

	CURRENCY_LIST = [
		(None, "Please Select"),
		('INR', 'India Rupee (INR)'),
		('USD', 'United States Dollar (USD)'),
		('POUND', 'Pound'),
		('AED', 'AED'),
		('RUB', 'Russian Ruble (RUB)'),
		('AUD', 'Australian Dollar (AUD)'),
		('CHF', 'Swiss Franc (CHF)')
		]

	category = models.CharField(choices=CATEGORY,max_length=255, blank=True, null=True)
	total_fees = models.PositiveIntegerField(blank=True, null=True)
	college_course = models.ForeignKey('CollegeCourse', models.DO_NOTHING, related_name = "fee_details",)
	currency = models.CharField(max_length=255,choices=CURRENCY_LIST,blank=True,null=True,default='')

	class Meta:
		verbose_name = 'fees bifurcation'
		verbose_name_plural = 'fees bifurcations'
		db_table = 'fees_bifurcations'
		indexes = [
			models.Index(fields=['category', ]),
		]
		managed = False

	def __str__(self):
		return self.category

class CPCutoffMasterData(models.Model):
	college_id = models.PositiveIntegerField(null=True, blank=True)
	counselling_course_name = models.CharField(max_length=255, null=True, blank=True)
	college_course_id = models.PositiveIntegerField(null=True, blank=True)
	category_of_admission_id = models.CharField(max_length=255, null=True, blank=True)
	class_12_stream_id = models.CharField(max_length=255, null=True, blank=True)
	pastoral_group_id = models.CharField(max_length=255, null=True, blank=True)
	caste_id = models.CharField(max_length=255, null=True, blank=True)
	sub_caste_id = models.CharField(max_length=255, null=True, blank=True)
	gender_id = models.CharField(max_length=255, null=True, blank=True)
	area_region_id = models.CharField(max_length=255, null=True, blank=True)
	geography_domiceile_id = models.CharField(max_length=255, null=True, blank=True)
	geography_education_id = models.CharField(max_length=255, null=True, blank=True)
	geography_migrant_id = models.CharField(max_length=255, null=True, blank=True)
	minority_religion_id = models.CharField(max_length=255, null=True, blank=True)
	minority_language_id = models.CharField(max_length=255, null=True, blank=True)
	disability_id = models.CharField(max_length=255, null=True, blank=True)
	special_quota_id = models.CharField(max_length=255, null=True, blank=True)
	miscellaneous_id = models.CharField(max_length=255, null=True, blank=True)
	opening = models.FloatField(null=True, blank=True)
	closing = models.FloatField(null=True, blank=True)
	round = models.CharField(max_length=255, null=True, blank=True)
	year = models.IntegerField(null=True, blank=True)
	counselling_id = models.IntegerField(null=True, blank=True)
	exam_sub_exam_id = models.IntegerField(null=True, blank=True)
	process_type = models.CharField(max_length=255, null=True, blank=True)
	rank_type = models.CharField(max_length=255, null=True, blank=True)
	group = models.CharField(max_length=255, null=True, blank=True)
	field_combination_with_round = models.CharField(max_length=500, null=True, blank=True)
	field_combination_without_round = models.CharField(max_length=500, null=True, blank=True)

	class Meta:
		verbose_name = 'cp_cutoff_master_data'
		verbose_name_plural = 'cp_cutoff_master_data'
		db_table = 'cp_cutoff_master_data'
		managed = False

class CPCutoffFinal(models.Model):
	college_id = models.PositiveIntegerField(null=True, blank=True)
	counselling_course_name = models.CharField(max_length=255, null=True, blank=True)
	college_course_id = models.PositiveIntegerField(null=True, blank=True)
	branch_id = models.PositiveIntegerField(null=True, blank=True)
	category_of_admission_id = models.CharField(max_length=255, null=True, blank=True)
	class_12_stream_id = models.CharField(max_length=255, null=True, blank=True)
	pastoral_group_id = models.CharField(max_length=255, null=True, blank=True)
	caste_id = models.CharField(max_length=255, null=True, blank=True)
	sub_caste_id = models.CharField(max_length=255, null=True, blank=True)
	gender_id = models.CharField(max_length=255, null=True, blank=True)
	area_region_id = models.CharField(max_length=255, null=True, blank=True)
	geography_domiceile_id = models.CharField(max_length=255, null=True, blank=True)
	geography_education_id = models.CharField(max_length=255, null=True, blank=True)
	geography_migrant_id = models.CharField(max_length=255, null=True, blank=True)
	minority_religion_id = models.CharField(max_length=255, null=True, blank=True)
	minority_language_id = models.CharField(max_length=255, null=True, blank=True)
	disability_id = models.CharField(max_length=255, null=True, blank=True)
	special_quota_id = models.CharField(max_length=255, null=True, blank=True)
	miscellaneous_id = models.CharField(max_length=255, null=True, blank=True)
	round_wise_opening_cutoff = models.FloatField(null=True, blank=True)
	round_wise_closing_cutoff = models.FloatField(null=True, blank=True)
	final_cutoff = models.FloatField(null=True, blank=True)
	round = models.CharField(max_length=255, null=True, blank=True)
	year = models.IntegerField(null=True, blank=True)
	counselling_id = models.IntegerField(null=True, blank=True)
	exam_sub_exam_id = models.IntegerField(null=True, blank=True)
	process_type = models.CharField(max_length=255, null=True, blank=True)
	rank_type = models.CharField(max_length=255, null=True, blank=True)
	group = models.CharField(max_length=255, null=True, blank=True)

	class Meta:
		verbose_name = 'cp_cutoff_final'
		verbose_name_plural = 'cp_cutoff_final'
		db_table = 'cp_cutoff_final'
		managed = False


class NotableAlumni(models.Model):

	SOCIAL_SITE_LEVELS = (
		(None, 'Please Select'),
		('fb', 'Facebook'),
		('wiki', 'Wikipedia'),
		('linkedin', 'LinkedIn'),
		('twitter', 'Twitter'),
		)
	name = models.CharField(max_length=255, null=False)
	current_designation = models.CharField(max_length=255, null=True, blank=True)
	fb_wiki_linkedin_twitter = models.CharField(choices=SOCIAL_SITE_LEVELS, max_length=255, blank=True, null=True)
	path = models.URLField(blank=True, null=True)
	alumni_photo = models.ImageField(
		'Images',
		upload_to='colleges/alumni/'
	)
	company = models.ForeignKey(Company, models.DO_NOTHING, blank = True, null=True)
	sort_order = models.PositiveIntegerField(null=True, blank=True)
	remark = models.TextField(null=True, blank=True)
	created = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated = models.DateTimeField(default=timezone.now)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	published = models.BooleanField(default=False)

	class Meta:
		db_table="notable_alumni"
		indexes = [
			models.Index(fields=['name', ]),
			models.Index(fields=['sort_order', ]),
		]
		managed = False

	def __str__(self):
		return self.name

class NotableAlumniLevelMapping(models.Model):
	alumni = models.ForeignKey(NotableAlumni, models.DO_NOTHING)
	college = models.ForeignKey(College, models.DO_NOTHING, null=False, blank=False)
	education_level = models.ForeignKey("PreferredEducationLevel",db_column='education_level', on_delete=models.DO_NOTHING)
	sort_order = models.IntegerField(blank=True, null=True)

	class Meta:
		verbose_name = 'notable_alumni_level_mapping'
		verbose_name_plural = 'notable_alumni_level_mappings'
		db_table = 'notable_alumni_level_mapping'
		indexes = [
			models.Index(fields=['education_level', ]),
		]
		managed = False


class CertificateProvidingAuthority(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	college = models.ForeignKey(College, on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		db_table = 'certificate_providing_authority'
		verbose_name = 'certificate_providing_authority'
		verbose_name_plural = 'certificate_providing_authority'
		managed = False


class ProgrammeCertificate(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	popular_name = models.CharField(max_length=160, null=True, blank=True)
	page_title = models.CharField(max_length=255, null=True, blank=True)
	page_description = models.CharField(max_length=255, null=True, blank=True)
	programme_level = models.PositiveIntegerField(null=True)
	learning_time = models.PositiveIntegerField(null=True)
	program_duration_type = models.PositiveIntegerField(null=True)
	course_type = models.CharField(max_length=25, null=True, blank=True)
	course_currency = models.CharField(max_length=30, null=True, blank=True)
	course_price = models.FloatField(null=True)
	discount = models.PositiveIntegerField(null=True)
	total_registered_users = models.PositiveIntegerField(null=True)
	total_enrollments = models.PositiveIntegerField(null=True)
	availability = models.CharField(max_length=20, null=True, blank=True)
	google_json = models.TextField(null=True, blank=True)
	availability_detail = models.TextField(max_length=2, blank=True, null=True)
	currency = models.CharField(max_length=30, null=True, blank=True)
	fee = models.IntegerField(null=True)
	including_gst = models.IntegerField(null=True)
	fee_detail = models.TextField(max_length=2, blank=True, null=True)
	validity_type = models.IntegerField(null=True)
	duration_type = models.IntegerField(null=True)
	duration = models.PositiveIntegerField(null=True)
	skill_details = models.TextField(max_length=2, blank=True, null=True)
	learning_term_details = models.TextField(max_length=2, blank=True, null=True)
	syllabus_title = models.CharField(max_length=255, null=True, blank=True)
	scholarship_details = models.TextField(max_length=2, blank=True, null=True)
	about_course_image = models.ImageField('Images', upload_to='courses/content/', blank=True, null=True)
	course_highlight_image = models.ImageField('Images', upload_to='courses/content/', blank=True, null=True)
	course_highlight = models.TextField(max_length=2, blank=True, null=True)
	job_details = models.TextField(max_length=2, blank=True, null=True)
	syllabus_gn_details = models.TextField(max_length=2, blank=True, null=True)
	benefits = models.TextField(max_length=2, blank=True, null=True)
	exam_details = models.TextField(max_length=2, blank=True, null=True)
	course_classification = models.PositiveIntegerField(null=True,blank=True)
	class_frequency = models.CharField(max_length=30,null=True,blank=True)

	class Meta:
		db_table = 'programme_certificates'
		verbose_name = 'programme_certificates'
		verbose_name_plural = 'programme_certificates'
		managed = False




class CollegeCourseExam(models.Model):
	collegecourse_id = models.IntegerField(null=True, blank=True)
	exam_id = models.IntegerField(null=True, blank=True)
	cutoff_status = models.SmallIntegerField(null=True, blank=True)
	exam_score_accepted = models.FloatField(default=None,null=True)
	class Meta:
		verbose_name = 'colleges_courses_exam'
		verbose_name_plural = 'colleges_courses_exams'
		db_table = 'colleges_courses_exam'
		managed = False
		
	def __str__(self):
		return str(self.collegecourse_id) + str(self.exam_id)


class UrlAliasStreamEducationLevelMapping(models.Model):

	url = models.CharField(max_length=250)
	position = models.PositiveIntegerField()
	college_id = models.PositiveIntegerField()
	created = models.DateTimeField(default=timezone.now, blank=True)

	class Meta:
		db_table = "url_alias_stream_education_level_mapping"
		verbose_name = "Admission Buddy Featured College"
		verbose_name_plural = "Admission Buddy Featured Colleges"
		managed = False

class QuestionKeyword(models.Model):

	TAGGING_CHOICES = (    
		(0, 'manual'),
		(1, 'auto')
		)
	id = models.AutoField(primary_key=True)
	question = models.ForeignKey("Question",db_column='question_id', related_name = 'question_keyword', on_delete=models.DO_NOTHING)
	keyword = models.ForeignKey(Keywords,db_column='keyword_id' , on_delete=models.DO_NOTHING)
	tagged = models.IntegerField(choices=TAGGING_CHOICES)

	class Meta:
		db_table = "question_keywords"
		indexes = [
			models.Index(fields=['id', ]),
			models.Index(fields=['question_id', ]),
			models.Index(fields=['keyword_id', ]),
		]
		managed = False

class SocialMediaUrl(models.Model):
	college = models.ForeignKey(College, on_delete=models.DO_NOTHING)
	social_media_name = models.CharField(max_length=255, null=False)
	social_url = models.URLField(max_length=255, null=False)

	class Meta:
		verbose_name = "social_media_url"
		verbose_name_plural = "social_media_urls"
		db_table = "social_media_url"
		managed = False

	def __str__(self):
		return self.social_media_name


class SocialVideoUrl(models.Model):
	college = models.ForeignKey(College, on_delete=models.DO_NOTHING)
	social_media_name = models.CharField(max_length=255, null=False)
	video_url = models.TextField(max_length=1000000, null=True)
	caption = models.CharField(max_length=255, null= True)

	class Meta:
		verbose_name = "social_video_url"
		verbose_name_plural = "social_videos_urls"
		db_table = "social_video_url"
		managed = False

	def __str__(self):
		return self.social_media_name



class DegreesDurationMode(models.Model):
	degree = models.ForeignKey('Degrees', on_delete=models.DO_NOTHING)
	duration = models.PositiveIntegerField(null=True)
	mode = models.CharField(max_length=255,null=True)

	class Meta:
		verbose_name = "degree_duration_mode"
		verbose_name_plural = "degree_duration_modes"
		db_table = "degree_duration_mode"
		managed = False

	def __str__(self):
		# string representation of degree
		return self.mode


class RelateTo(models.Model):
	relate_to = models.CharField(max_length=255, null=False)

	class Meta:
		db_table = "relate_to_data"
		indexes = [
			models.Index(fields=['relate_to', ]),
		]
		managed = False

	def __str__(self):
		return self.id



class CourseStudyMode(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	mode = models.PositiveIntegerField(null=False)
	status = models.BooleanField(default=False)

	class Meta:
		db_table = 'course_study_modes'
		verbose_name = 'course_study_modes'
		verbose_name_plural = 'course_study_modes'
		managed = False


class QuestionUser(models.Model):
	
	QNA_BADGES = (
		(0, 'None'),
		(1, 'Subscriber'),
		(2, 'Elite'),
		(3, 'Pundit'),
		(4, 'Guru'),
		(5, 'Legend')
		)
	
	uid = models.IntegerField(blank=False, null=False)
	badges = models.IntegerField(default=0, choices=QNA_BADGES)
	answer_count = models.IntegerField(default=0)

	class Meta:
		db_table = 'question_users'
		indexes = [
			models.Index(fields=['uid', ]),
		]
		managed = False

class SocialMediaGallary(models.Model):
	college = models.ForeignKey(College, on_delete=models.DO_NOTHING)
	high_resolution_image = models.ImageField(
		'Images',
		upload_to='colleges/social-media/',
		blank=True, null=True
	)
	logo = models.ImageField(
		'Images',
		upload_to='colleges/social-media/logo',
		blank=True, null=True
	)
	remark_3 = models.TextField(null=True, blank=True)

	class Meta:
		db_table = "social_media_gallary"
		managed = False


class CourseApprovalAccrediation(models.Model):
	course = models.ForeignKey('CollegeCourse',on_delete= models.DO_NOTHING)
	value = models.CharField(max_length=255, null=False)
	type = models.CharField(max_length=255, null=False)
	status = models.CharField(max_length=255, null=False)

	class Meta:
		managed = False
		verbose_name = "Course Approval accrediation"
		verbose_name_plural = "Course Approval accrediations"
		db_table = "course_approval_accrediations"


class Offerings(models.Model):
	name = models.CharField(max_length=255, null=False, blank=False)
	status = models.BooleanField(default=True)

	class Meta:
		managed = False
		db_table = 'offerings'
		verbose_name = 'offerings'
		verbose_name_plural = 'offerings'


class ProgrammeOffering(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	offerings = models.ForeignKey(Offerings, on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=True)

	class Meta:
		managed = False
		db_table = 'programme_offerings'
		verbose_name = 'programme_offerings'
		verbose_name_plural = 'programme_offerings'


class CourseLearningMode(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	mode = models.PositiveIntegerField(null=False)
	status = models.BooleanField(default=False)

	class Meta:
		managed = False
		db_table = 'course_learning_modes'
		verbose_name = 'course_learning_modes'
		verbose_name_plural = 'course_learning_modes'


class ProgrammeInstructionMedium(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	language = models.ForeignKey(Language, on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		managed = False
		db_table = 'programme_instruction_mediums'
		verbose_name = 'programme_instruction_mediums'
		verbose_name_plural = 'programme_instruction_mediums'


class ProgrammeModeOfDelivery(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	mode = models.PositiveIntegerField(null=False)
	status = models.BooleanField(default=False)

	class Meta:
		managed = False
		db_table = 'programme_delivery_mode'
		verbose_name = 'programme_delivery_mode'
		verbose_name_plural = 'programme_delivery_mode'


class ProgrammeContentProvider(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	college = models.ForeignKey(College, on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		managed = False
		db_table = 'programme_content_providers'
		verbose_name = 'programme_content_providers'
		verbose_name_plural = 'programme_content_providers'


class ProgrammeServiceProvider(models.Model):
	course = models.ForeignKey(CollegeCourse, on_delete=models.DO_NOTHING)
	college = models.ForeignKey(College, on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		managed = False
		db_table = 'programme_service_providers'
		verbose_name = 'programme_service_providers'
		verbose_name_plural = 'programme_service_providers'



class Jobs(models.Model):
	id = models.AutoField(primary_key=True)
	title = models.CharField(max_length=255, null=True, blank=True)
	salary_average = models.IntegerField(default=None, blank=True, null=True)
	salary_starting = models.IntegerField(default=None, blank=True, null=True)
	salary_junior_level = models.IntegerField(default=None, blank=True, null=True)
	salary_middle_level = models.IntegerField(default=None, blank=True, null=True)
	salary_senior_level = models.IntegerField(default=None, blank=True, null=True)
	salary_top_level = models.IntegerField(default=None, blank=True, null=True)
	description = models.TextField(default=None, blank=True, null=True)
	salary_description = models.TextField(default=None, blank=True, null=True)
	remark_1 = models.TextField(default=None, blank=True, null=True)
	status = models.IntegerField(blank=True, null=True, default=0)
	created = models.DateTimeField(default=timezone.now, blank=True)
	updated = models.DateTimeField(default=timezone.now, blank=True)
	created_by = models.IntegerField(default=None, blank=False, null=False)
	updated_by = models.IntegerField(default=None, blank=False, null=False)

	class Meta:
		db_table = 'jobs_master'
		verbose_name = 'jobs_master'
		verbose_name_plural = 'jobs_master'
		managed = False


class ProgrammeFAQs(models.Model):
	course = models.ForeignKey('CollegeCourse', on_delete=models.DO_NOTHING)
	question = models.CharField(max_length=255, null=True, blank=True)
	answer = models.CharField(max_length=2, blank=True, null=True)

	class Meta:
		db_table = 'programme_faqs'
		verbose_name = 'programme_faqs'
		verbose_name_plural = 'programme_faqs'
		managed = False


class Instructor(models.Model):

	ORGANIZATION_TYPE = (
		(None, 'Please Select'),
		(1, 'Organization'),
		(2, 'Companies'),
		(3, 'Freelancer')
)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	title = models.CharField(max_length=20, null=True, blank=True)
	organization_type = models.PositiveIntegerField(choices=ORGANIZATION_TYPE, null=False)
	organization_id = models.PositiveIntegerField(null=False)
	occupation = models.CharField(max_length=250, null=False, blank=False)
	job = models.ForeignKey('Jobs', on_delete=models.DO_NOTHING)

	class Meta:
		verbose_name = 'instructors'
		verbose_name_plural = 'instructors'
		db_table = 'instructors'
		managed = False


class Industry(models.Model):
	UNPUBLISHED = 0
	PUBLISHED = 1
	STATUSES = [
		(UNPUBLISHED, 'Unpublished'),
		(PUBLISHED, 'Published'),
]

	name = models.CharField(max_length=255)
	domain_id = models.IntegerField(default=None, blank=True, null=True)
	remark_1 = models.TextField()
	created = models.DateTimeField(default=timezone.now)
	updated = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, blank=True, null=True)
	updated_by = models.IntegerField(default=None, blank=True, null=True)
	status = models.IntegerField(choices=STATUSES, default=UNPUBLISHED)

	class Meta:
		db_table = 'industries'
		managed = False
		verbose_name = 'Industry'
		verbose_name_plural = 'Industries'



class Organization(models.Model):
	course_content_dir_path = 'colleges/organization' + str(date.today().year) + '/' + str(
		date.today().month) + '/' + str(date.today().day) + '/'

	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	industry = models.ForeignKey('Industry', on_delete=models.DO_NOTHING)
	awards = models.PositiveIntegerField()
	benefits = models.CharField(max_length=1000, null=True, blank=True)
	accessibility_app = models.BooleanField(default=False)
	accessibility_web = models.BooleanField(default=False)
	registered_users = models.PositiveIntegerField(null=True, default=None)
	course_enrollments = models.PositiveIntegerField(null=True, default=None)
	organization_image = models.ImageField(
		'organization_image',
		upload_to='colleges/organization',
		null=True,
		default=None
	)
	class Meta:
		verbose_name = 'organizations'
		verbose_name_plural = 'organizations'
		db_table = 'organizations'
		managed = False


class ProgrammeCurriculum(models.Model):
	course = models.ForeignKey('CollegeCourse', on_delete=models.DO_NOTHING)
	title = models.CharField(max_length=255, null=True, blank=True)
	topic = models.CharField(max_length=255, null=True, blank=True)
	details = models.CharField(max_length=2, blank=True, null=True)

	class Meta:
		db_table = 'programme_curriculum'
		verbose_name = 'programme_curriculum'
		verbose_name_plural = 'programme_curriculum'
		managed = False



class CourseApplication(models.Model):
	application_dir_path = 'private/applications/course_offline_form_uploaded/' + str(date.today().year) + '/' + str(
		date.today().month) + '/' + str(date.today().day) + '/'

	course = models.ForeignKey('CollegeCourse', on_delete=models.DO_NOTHING)
	offline_form = models.FileField(upload_to=application_dir_path, null=True, default=None)
	application_url = models.URLField(max_length=255, null=True)
	application_detail = models.CharField(max_length=2, blank=True, null=True)

	class Meta:
		db_table = 'course_application'
		verbose_name = 'course_application'
		verbose_name_plural = 'course_application'
		managed = False


class Career(models.Model):

	UNPUBLISHED, PUBLISHED = range(2)
	STATUSES = [
		(UNPUBLISHED, 'Unpublished'),
		(PUBLISHED, 'Published'),
		]

	work_activities_placeholder = "Civil engineers do a lot more than design buildings and bridges. They work in the aerospace industry," + \
		" designing jetliners and space stations. They can be found in the automotive industry, calculating the load-carrying capacity of" + \
		" a chassis and improving the crash resistance of bumpers and doors. They are part of the shipbuilding industry, the power industry," + \
		" and multiple other industries requiring constructed facilities. Civil engineering is a particularly exciting profession because" + \
		" those that work in this field can see the results of their work: a completed bridge, a high-rise building, a subway station, or a" + \
		" hydroelectric dam. The civil world is extremely diverse. It follows, therefore, that civil engineers have particularly varied career" + \
		" options. This means that the answer to the question, What does a civil engineer do? is also varied, depending on the specialty pursued." + \
		" Regardless of their chosen sub-discipline, however, there are some common tasks that most civil engineers will undertake daily."

	travel_dependency_placeholder = "Such as Travel is really dependant on what type of marine life you are going to study. If you work" + \
		" in a lab, then obviously you will do a very little traveling, if at all. If you get a job at the zoo or an aquarium, the position" + \
		" will be based there, with perhaps the occasional need to travel for a research project. If you are researching the migration" + \
		" of whales or are doing deep-sea research, then you can expect to be traveling and to be out at sea for extended periods."

	name = models.CharField(max_length=255)
	quote = models.CharField(max_length=255, blank=True, null=True)
	special_needs_flag = models.IntegerField(blank=True, null=True, default=None)
	gender_suitability_description = models.TextField(blank=True, null=True)
	special_needs_description = models.TextField(blank=True, null=True)
	description = models.TextField(blank=True, null=True)
	short_description = models.TextField(
		blank=True, null=True
	)
	work_activities_description = models.TextField(blank=True, null=True)
	career_types_description = models.TextField(blank=True, null=True)
	work_environment_description = models.TextField(blank=True, null=True)
	travel_dependency = models.IntegerField(default=None, blank=True, null=True)
	travel_dependency_description = models.TextField(blank=True, null=True)
	employment_shifts_description = models.TextField(blank=True, null=True)
	employment_nature_description = models.TextField(blank=True, null=True)
	work_place_description = models.TextField(blank=True, null=True)
	work_hours = models.IntegerField(default=None, blank=True, null=True)
	work_hours_description = models.TextField(blank=True, null=True)
	geographical_areas_description = models.TextField(blank=True, null=True)
	time_pressure = models.IntegerField(default=None, blank=True, null=True)
	time_pressure_description = models.TextField(blank=True, null=True)
	overtime = models.IntegerField(default=None, blank=True, null=True)
	overtime_description = models.TextField(blank=True, null=True)
	skills_description = models.TextField(blank=True, null=True)
	internship_availability = models.IntegerField(default=None, blank=True, null=True)
	internship_availability_description = models.TextField(blank=True, null=True)
	certificates_description = models.TextField(blank=True, null=True)
	work_experience_required = models.IntegerField(default=None, blank=True, null=True)
	work_experience_duration_type = models.IntegerField(default=None, blank=True, null=True)
	work_experience_duration = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
	work_experience_description = models.TextField(blank=True, null=True)
	progression_description = models.TextField(blank=True, null=True)
	market_insights_description = models.TextField(blank=True, null=True)

	logo = models.ImageField(
		'Images',
		upload_to='careers/logos/{}/{}/{}'.format(
			datetime.datetime.today().year, datetime.datetime.today().month, datetime.datetime.today().day),
		blank=True, null=True
	)
	banner_image = models.ImageField(
		'Images',
		upload_to='careers/banner_images/{}/{}/{}'.format(
			datetime.datetime.today().year, datetime.datetime.today().month, datetime.datetime.today().day),
		blank=True, null=True
	)
	created_brochure = models.CharField(max_length=255, blank=True, null=True)
	created_brochure_status = models.IntegerField(default=UNPUBLISHED)

	remark_1 = models.TextField(blank=True, null=True)
	remark_2 = models.TextField(blank=True, null=True)
	remark_3 = models.TextField(blank=True, null=True)
	remark_4 = models.TextField(blank=True, null=True)
	remark_5 = models.TextField(blank=True, null=True)
	remark_6 = models.TextField(blank=True, null=True)
	remark_7 = models.TextField(blank=True, null=True)
	remark_8 = models.TextField(blank=True, null=True)

	created = models.DateTimeField(default=timezone.now)
	updated = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, blank=True, null=True)
	updated_by = models.IntegerField(default=None, blank=True, null=True)
	status = models.IntegerField(choices=STATUSES, default=UNPUBLISHED)
	no_of_hits = models.IntegerField(null=True, default=None, blank=True)
	reason_unpublish = models.CharField(max_length=255, blank=True, null=True)

	class Meta:
		db_table = 'careers'
		managed = False
		verbose_name = 'Career'
		verbose_name_plural = 'Careers'
		managed = False


class ProgrammeCareers(models.Model):
	course = models.ForeignKey('CollegeCourse', on_delete=models.DO_NOTHING)
	career = models.ForeignKey('Career', on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		db_table = 'programme_careers'
		verbose_name = 'programme_careers'
		verbose_name_plural = 'programme_careers'
		managed = False


class CareerSkillMaster(models.Model):

	UNPUBLISHED, PUBLISHED = range(2)
	STATUSES = [
		(UNPUBLISHED, 'Unpublished'),
		(PUBLISHED, 'Published'),
		]
	name = models.CharField(max_length=255)
	skill_type = models.IntegerField(default=None, blank=True, null=True)
	created = models.DateTimeField(default=timezone.now)
	updated = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, blank=True, null=True)
	updated_by = models.IntegerField(default=None, blank=True, null=True)
	status = models.IntegerField(choices=STATUSES, default=UNPUBLISHED)

	class Meta:
		db_table = 'career_skill_master'
		managed = False
		verbose_name = 'CareerSkillMaster'
		verbose_name_plural = 'CareerSkillMaster'
		managed = False


class ProgrammeSkills(models.Model):
	course = models.ForeignKey('CollegeCourse', on_delete=models.DO_NOTHING)
	skill = models.ForeignKey('CareerSkillMaster', on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		db_table = 'course_programme_skills'
		verbose_name = 'course_programme_skills'
		verbose_name_plural = 'course_programme_skills'
		managed = False
	

class ProgrammeCategory(models.Model):
	name = models.CharField(max_length=255, null=False, blank=False)
	image = models.CharField(max_length=255, null=True, blank=True)
	status = models.BooleanField(default=False)
	domain_id = models.IntegerField(default=1, db_index=True)
	group_id = models.IntegerField(default=0, db_index=True)
	group_name = models.CharField(max_length=255, null=False, blank=False)

	class Meta:
		db_table = 'programme_categories'
		verbose_name = 'programme_categories'
		verbose_name_plural = 'programme_categories'
		managed = False



class ProgrammeCourseCategory(models.Model):
	course = models.ForeignKey('CollegeCourse', on_delete=models.DO_NOTHING)
	category = models.ForeignKey('ProgrammeCategory', on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		db_table = 'programme_course_categories'
		verbose_name = 'programme_course_categories'
		verbose_name_plural = 'programme_course_categories'
		managed = False


class AnswerLater(models.Model):
	id = models.AutoField(primary_key=True)
	question_id = models.IntegerField()
	user_id = models.IntegerField()
	created_on = models.DateTimeField(default=timezone.now)
	status = models.IntegerField(default=0)
	answered_on = models.DateTimeField(null=True, blank=True)
	device_type = models.CharField(choices=DEVICE_CHOICES, max_length=255)

	class Meta:
		db_table = "question_answer_later"
		managed = False


class QuestionReport(models.Model):

	QNA_REPORT_ACTIONS = (
		(0, 'None'),
		(1, 'Accept with penalty'),
		(2, 'Accept without penalty'),
		(3, 'Reject with penalty'),
		(4, 'Reject without penalty'),
		)
	REPORT_REASON = {
		(0,'None'),
		(1,"Inappropriate/Abusive"),
		(2,"Can be made better"),
		(3,"Incorrect Topic"),
		(4,"Spam"),
		(5,"Irrelevent"),
	}
	id = models.AutoField(primary_key=True)
	question_id = models.IntegerField()
	user_id = models.IntegerField()
	additional_text = models.TextField(blank=True, null=True)
	report_reason_id = models.IntegerField(default=0,choices=REPORT_REASON)
	device_type = models.CharField(choices=DEVICE_CHOICES, max_length=255)
	created_on = models.DateTimeField(default=timezone.now)
	modified_on = models.DateTimeField(default=timezone.now)
	question_user_id = models.IntegerField()
	action_taken = models.IntegerField(default=0, choices=QNA_REPORT_ACTIONS)

	class Meta:
		db_table = 'question_reports'
		managed = False


class CollegeSearchVolume(models.Model):
	id = models.AutoField(primary_key=True)
	college_id = models.IntegerField()
	search_volume = models.IntegerField(blank=True, null=True)
	created_on = models.DateTimeField(default=timezone.now)
	updated_on = models.DateTimeField(default=timezone.now)

	class Meta:
		db_table = 'college_search_volume'
		managed = False

class CPProductCampaign(models.Model):
	type = models.CharField(max_length=255)
	name = models.CharField(max_length=255)
	alias = models.CharField(max_length=255)
	description = models.TextField(null=True, blank=True)
	aakash_input_desc = models.TextField(null=True, blank=True)
	input_desc = models.TextField(null=True, blank=True)
	listing_desc = models.CharField(max_length=500)
	# icon = VersatileImageField('Images', upload_to='products/', blank=True, null=True)
	# image = VersatileImageField('Images2', upload_to='products/', blank=True, null=True)
	youtube = models.CharField(max_length=255, null=True, blank=True)
	published = models.CharField(max_length=255, null=True, blank=True)
	app_status = models.CharField(max_length=255, null=True, blank=True)
	companion_mapp = models.CharField(max_length=255, null=True, blank=True)
	display_price = models.CharField(max_length=255, null=True, blank=True)
	display_coupon = models.CharField(max_length=255, null=True, blank=True)
	coupon_placeholder = models.CharField(max_length=255, null=True, blank=True)
	consume_type = models.CharField(max_length=255)
	domain = models.IntegerField(default=None, null=False, blank=True)
	currency = models.CharField(max_length=255, null=True, blank=True)
	price = models.IntegerField(default=None, null=False, blank=True)
	offer_price = models.IntegerField(default=None, null=False, blank=True)
	knockout_user_discount_percentage = models.FloatField(default=None, null=False, blank=True)
	created = models.DateTimeField(default=timezone.now, blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=True)
	updated = models.DateTimeField(default=timezone.now, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)
	total_applicant = models.IntegerField(default=0, null=False, blank=False)
	rank_type = models.CharField(max_length=10, null=True, blank=True)
	percentile_type = models.CharField(max_length=10, null=True, blank=True)
	is_landing_page = models.CharField(max_length=10, null=True, blank=True)
	landing_page_desc = models.TextField(null=True, blank=True)
	seo_heading = models.CharField(max_length=255, null=True, blank=True)
	seo_desc = models.TextField(null=True, blank=True)
	parent_pid = models.ForeignKey("self", blank=True, null=True, on_delete=models.DO_NOTHING,db_column='parent_pid')
	recharge_limit = models.IntegerField(default=None, null=True, blank=True)
	recharge_pid_status = models.SmallIntegerField(default=1, null=True, blank=True)
	college_count = models.IntegerField(default=None, null=True, blank=True)
	allowed_mailer = models.IntegerField(default=3, null=True, blank=True)
	allowed_sms = models.IntegerField(default=3, null=True, blank=True)
	sms_text = models.CharField(max_length=255, null=True, blank=True)
	exam_page_pitch = models.CharField(max_length=100, null=True, blank=True)
	rp_disclaimer = models.TextField(null=True, blank=True)

	class Meta:
		managed = False
		verbose_name = 'cp_product_campaign'
		verbose_name_plural = 'cp_product_campaign'
		db_table = 'cp_product_campaign'


class CPProductCampaignItems(models.Model):
	product_id = models.IntegerField(default=None, null=False, blank=True)
	counselling_id = models.IntegerField(default=None, null=True, blank=True)
	exam_id = models.IntegerField(default=None, null=False, blank=True)
	eligibility_msg = models.CharField(max_length=1000)
	updated = models.DateTimeField(default=timezone.now, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)
	limit_set = models.PositiveIntegerField(default=None, null=True, blank=True)
	reset_usage = models.CharField(max_length=255, default='no_change', null=True, blank=True)
	college_count = models.IntegerField(default=None, null=True, blank=True)

	class Meta:
		managed = False
		verbose_name = 'cp_product_campaign_items'
		verbose_name_plural = 'cp_product_campaign_items'
		db_table = 'cp_product_campaign_items'


class CPProductMapping(models.Model):
	pid = models.IntegerField(default=None, null=False, blank=True)
	mapped_pid = models.IntegerField(default=None, null=False, blank=True)
	updated = models.DateTimeField(default=timezone.now, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)

	class Meta:
		managed = False
		verbose_name = 'cp_product_mapping'
		verbose_name_plural = 'cp_product_mapping'
		db_table = 'cp_product_mapping'

class JobQualification(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	degree = models.ForeignKey('Degrees', on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		db_table = 'job_qualifications'
		verbose_name = 'job_qualifications'
		verbose_name_plural = 'job_qualifications'
		managed = False

class CourseJob(models.Model):
	course = models.ForeignKey('CollegeCourse', on_delete=models.DO_NOTHING)
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	status = models.BooleanField(default=False)

	class Meta:
		db_table = 'course_jobs'
		verbose_name = 'course_jobs'
		verbose_name_plural = 'course_jobs'
		managed = False


class CourseBrochure(models.Model):
	brochure_dir_path = 'private/brochures/course_brochure_uploaded/' + str(date.today().year) + '/' + str(
		date.today().month) + '/' + str(date.today().day) + '/'

	course = models.ForeignKey("CollegeCourse", on_delete=models.DO_NOTHING)
	upload_brochure = models.FileField(upload_to=brochure_dir_path, null=True, default=None)
	brochure_link = models.URLField(max_length=255, null=True)

	class Meta:
		db_table = 'course_brochures'
		verbose_name = 'course_brochures'
		verbose_name_plural = 'course_brochures'
		managed = False


class AdmissionDomainStream(models.Model):
	brochure_dir_path = 'private/brochures/college_brochure_uploaded/' + str(date.today().year) + '/' + str(
		date.today().month) + '/' + str(date.today().day) + '/'

	college = models.ForeignKey("College", on_delete=models.DO_NOTHING)
	domain = models.CharField(max_length=255, null=False)
	upload_brochure = models.FileField(upload_to=brochure_dir_path, null=True, default=None)
	official_brochure_link = models.URLField(max_length=255, null=True)
	degree = models.IntegerField(("degree"), null=True, blank=True, default=None)

	class Meta:
		verbose_name = 'admission domain stream'
		verbose_name_plural = 'domain streams'
		db_table = 'admission_domain_stream'
		managed = False


class CPCaste(models.Model):
	parent_id = models.PositiveIntegerField(null=True, blank=True)
	name = models.CharField(max_length=255, unique=True)
	description = models.TextField(max_length=1023, blank=True)
	published = models.CharField(max_length=255, null=True, blank=True)
	created = models.DateTimeField(default=timezone.now, blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=True)
	updated = models.DateTimeField(default=timezone.now, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)

	class Meta:
		verbose_name = 'cp_caste'
		verbose_name_plural = 'cp_caste'
		db_table = 'cp_caste'
		indexes = [
			models.Index(fields=['parent_id', ]),
			models.Index(fields=['name', ]),
		]
		managed = False

	def __str__(self):
		return self.name

	def update(self):
		self.updated=timezone.now()

	def get_data(self, *args, **kwargs):
		if len(kwargs.keys()) > 0:
			return self.objects.filter(**kwargs)
		else:
			return self.objects.all()

class CPGender(models.Model):
	parent_id = models.PositiveIntegerField(null=True, blank=True)
	name = models.CharField(max_length=255, unique=True)
	description = models.TextField(max_length=1023, blank=True)
	published = models.CharField(max_length=255, null=True, blank=True)
	created = models.DateTimeField(default=timezone.now, blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=True)
	updated = models.DateTimeField(default=timezone.now, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)

	class Meta:
		verbose_name = 'cp_gender'
		verbose_name_plural = 'cp_gender'
		db_table = 'cp_gender'
		indexes = [
			models.Index(fields=['parent_id', ]),
			models.Index(fields=['name', ]),
		]
		managed = False

	def __str__(self):
		return self.name

	def update(self):
		self.updated = timezone.now()

	def get_data(self, *args, **kwargs):
		if len(kwargs.keys()) > 0:
			return self.objects.filter(**kwargs)
		else:
			return self.objects.all()


class CPAdmissionCategory(models.Model):
	parent_id = models.PositiveIntegerField(null=True, blank=True)
	name = models.CharField(max_length=255, unique=True)
	description = models.TextField(max_length=1023, blank=True)
	published = models.CharField(max_length=255, null=True, blank=True)
	created = models.DateTimeField(default=timezone.now, blank=True)
	created_by = models.IntegerField(default=None, null=False, blank=True)
	updated = models.DateTimeField(default=timezone.now, blank=True)
	updated_by = models.IntegerField(default=None, null=False, blank=True)

	class Meta:
		verbose_name = 'cp_admission_category'
		verbose_name_plural = 'cp_admission_category'
		db_table = 'cp_admission_category'
		indexes = [
			models.Index(fields=['parent_id', ]),
			models.Index(fields=['name', ]),
		]
		managed = False

	def __str__(self):
		return self.name

	def update(self):
		self.updated=timezone.now()

	def get_data(self, *args, **kwargs):
		if len(kwargs.keys()) > 0:
			return self.objects.filter(**kwargs)
		else:
			return self.objects.all()


class PlacementDegrees(models.Model):
	college_placement = models.ForeignKey('CollegePlacement', models.DO_NOTHING)
	degree = models.ForeignKey(Degrees, models.DO_NOTHING)

	class Meta:
		managed = False
		verbose_name = 'placement_degrees'
		verbose_name_plural = 'placement_degrees'
		db_table = 'placement_degrees'


class DegreeDomain(models.Model):
	degrees_id = models.IntegerField(null=True, blank=True)
	domain_id = models.IntegerField(null=True, blank=True)

	class Meta:
		db_table = 'degrees_domain'
		managed = False

class ClientCollegeBrochure(models.Model):

	college = models.ForeignKey("College",related_name='ccb_colleges',on_delete=models.DO_NOTHING,db_constraint=False)
	domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING,db_constraint=False)
	microsite_link = models.CharField(max_length=255,null=True,blank=True)

	class Meta:
		db_table = 'client_college_brochure'
		managed = False


class Filters(models.Model):
	entity_type = models.CharField(max_length=255)
	name = models.CharField(max_length=255, null=True)
	created = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated = models.DateTimeField(default=timezone.now)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	status = models.BooleanField(default=True)

	class Meta:
		db_table = 'filters'
		indexes = [
			models.Index(fields=['id', ]),
			models.Index(fields=['name', ]),
			models.Index(fields=['entity_type', ]),
			models.Index(fields=['status', ]),
		]
		managed = False

	def __str__(self):
		return self.name


class Subject(models.Model):

	UNPUBLISHED = 0
	PUBLISHED = 1
	STATUSES = [
		(UNPUBLISHED, 'Unpublished'),
		(PUBLISHED, 'Published'),
		]

	name = models.CharField(max_length=255, blank=True, null=True)
	learnsubject_id = models.IntegerField(blank=True, null=True, default=None)
	created = models.DateTimeField(default=timezone.now)
	updated = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, blank=True, null=True)
	updated_by = models.IntegerField(default=None, blank=True, null=True)
	status = models.IntegerField(
		choices=STATUSES, default=UNPUBLISHED)

	class Meta:
		db_table = 'subjects'
		managed = False
		verbose_name = 'Subject'
		verbose_name_plural = 'Subjects'
	
	def __str__(self):
		return self.name



class EducationLevel(models.Model):

	UNPUBLISHED = 0
	PUBLISHED = 1
	STATUSES = [
		(UNPUBLISHED, 'Unpublished'),
		(PUBLISHED, 'Published'),
		]

	name = models.CharField(max_length=255, blank=True, null=True)
	preferrededucationlevel_id = models.IntegerField(blank=True, null=True, default=None)
	created = models.DateTimeField(default=timezone.now)
	updated = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, blank=True, null=True)
	updated_by = models.IntegerField(default=None, blank=True, null=True)
	status = models.IntegerField(
		choices=STATUSES, default=UNPUBLISHED)
	learn_id = models.IntegerField(default=0, blank=True, null=True)


	def __str__(self):
		return self.name


class Ebook(models.Model):

	title = models.CharField(("Title"), max_length=255, null=False, blank=False)
	type = models.CharField(("Type"), max_length=255, null=False)
	subscription_type = models.CharField(("Subscription type"), max_length=255, null=False)
	entity_type = models.CharField(("Entity type"), max_length=255, null=False, blank=False)
	entity_id = models.IntegerField(("Entity id"), null=True, blank=True)
	domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING,db_column='domain_id', null=False, blank=False)
	description = models.TextField(("Description"), null=False, blank=False)
	created = models.DateTimeField(("Created"), default=timezone.now)
	created_by = models.IntegerField(("Created by"), default=None, null=False, blank=False)
	updated = models.DateTimeField(("Update"), default=timezone.now)
	updated_by = models.IntegerField(("Updated by"), default=None, null=False, blank=False)
	now = datetime.datetime.now()
	image_upload = models.ImageField(
		'Image Uploaded',
		upload_to='private/ebooks/images/' + str(now.year) + '/' + str(now.strftime('%h')) + '/' + str(now.day) + '/',
		null=False,
		blank=False
	)
	pdf_upload = models.ImageField(
		'PDF Uploaded',
		upload_to='private/ebooks/pdf/' + str(now.year) + '/' + str(now.strftime('%h')) + '/' + str(now.day) + '/',
		null=False,
		blank=False
	)
	status = models.CharField(("Status"), max_length=255, null=False, blank=False)
	total_downloads = models.IntegerField(("Total Downloads"), null=False, blank=False, default=0)
	old_nid = models.IntegerField(("Old nid"), null=True, blank=True, default=0)
	weight = models.CharField(default=1, max_length=255)
	preparetype = models.ForeignKey("Filters", related_name='ebooks', on_delete=models.DO_NOTHING)
	year = models.IntegerField(null=True, default=None, blank=True)
	subject = models.ForeignKey('Subject', related_name='ebooks', on_delete=models.DO_NOTHING)
	educationlevel = models.ForeignKey(
		'EducationLevel', related_name='ebooks', on_delete=models.DO_NOTHING)


	class Meta:
		db_table = 'ebooks'
		indexes = [
			models.Index(fields=['title', ]),
			models.Index(fields=['entity_type', ]),
			models.Index(fields=['domain_id', ]),
			models.Index(fields=['created', ]),
			models.Index(fields=['entity_id', ]),
			models.Index(fields=['status', ]),
			models.Index(fields=['type', ]),

		]
		managed = False

class QuestionFilter(models.Model):
	
	TAGGING_CHOICES = (
	(0, 'manual'),
	(1, 'auto'))

	id = models.AutoField(primary_key=True)
	question = models.ForeignKey("Question",db_column='question_id', on_delete=models.DO_NOTHING)
	filter = models.ForeignKey("Filters",db_column='filter_id' ,on_delete=models.DO_NOTHING)
	tagged = models.IntegerField(choices=TAGGING_CHOICES)

	class Meta:
		db_table = 'question_filters'
		indexes = [
			models.Index(fields=['id', ]),
			models.Index(fields=['question_id', ]),
			models.Index(fields=['filter_id', ]),
		]
		managed=False

class BranchStream(models.Model):
	branch = models.ForeignKey('Branches',db_column='branch_id',on_delete=models.DO_NOTHING)
	domain = models.ForeignKey(Domain,db_column='domain_id', on_delete=models.DO_NOTHING)
	degree = models.ForeignKey('Degrees', db_column='degree_id',on_delete=models.DO_NOTHING)
	default = models.BooleanField(default=False)

	class Meta:
		db_table = 'branch_streams'
		verbose_name = 'branch stream'
		verbose_name_plural = 'branch streams'
		indexes = [
			models.Index(fields=['default', ]),
		]
		managed = False

class DegreesDomainCount(models.Model):
	id = models.AutoField(primary_key=True)
	degree_id = models.IntegerField(null=True, default=None, blank=True)
	domain = models.ForeignKey(Domain,db_column='domain_id', on_delete=models.DO_NOTHING)
	models.IntegerField(null=True, default=None, blank=True)
	domain_count = models.IntegerField(null=True, default=None, blank=True)

	class Meta:
		db_table = 'degrees_domain_count'
		verbose_name = 'Degrees Domain Count'
		verbose_name_plural = 'Degrees Domain Counts'
  
class CourseRelevantLinkUrl(models.Model):
	relevant_links_choice = (
		(None, 'Select'),
		('eligibility_url', 'Eligibility URL'),
		('admission_process_url', 'Admission Process URL'),
		('fee_information_url', 'Fee Information URL'),
		('official_course_url', 'Official Course URL'),
	)
	college_course = models.ForeignKey(CollegeCourse, models.DO_NOTHING)
	relevant_links = models.CharField(max_length=55, choices=relevant_links_choice, default=None, null=True, blank=True)
	relevant_url = models.URLField(max_length=255, null=True, blank=True)

	class Meta:
		verbose_name = 'Course Relevant Link & Url'
		verbose_name_plural = 'Course Relevant Links & Urls'
		db_table = 'course_relevant_link_url'
		managed = False
		
	def __str__(self):
		return self.relevant_links
	
class EntityUpdate(models.Model):
    entity = models.ForeignKey("College", db_column='entity_id',db_constraint=False,on_delete=models.DO_NOTHING)
    entity_type = models.CharField(max_length=255)
    status = models.IntegerField(default=0)
    added_on=models.DateTimeField(auto_now_add=True)
    updated_on=models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'cnext_entity_updates'
        managed = False


class StudyAbroadStream(models.Model):
	name = models.CharField(max_length=255, null=True, blank=True)
	careers_es = models.ForeignKey(Domain, null=True, blank=True, on_delete=models.DO_NOTHING)
	weight = models.SmallIntegerField(null=True, blank=True)
	published = models.BooleanField(default=0)
	created = models.DateTimeField(auto_now_add=True)
	updated = models.DateTimeField(auto_now_add=True)
	is_stream = models.BooleanField(default=1)

	class Meta:
		verbose_name = 'Study Abroad Stream'
		verbose_name_plural = 'Study Abroad Streams'
		db_table = 'study_abroad_streams'
		managed = False

	def __str__(self):
		return f"{self.name} - {self.careers_es_id}"


class DegreeDomainSaStreamMap(models.Model):
	study_abroad_stream = models.IntegerField(null=True, blank=True)
	degree_domain = models.ForeignKey("DegreeDomain", null=True, blank=True, on_delete=models.DO_NOTHING)

	class Meta:
		verbose_name = "Degree Domain SA Stream Mapping"
		verbose_name_plural = "Degree Domain SA Stream Mappings"
		db_table = "degree_domain_sa_stream_map"
		managed = False

	def __str__(self):
		return f"{self.degree_domain.degrees_id}"


class AictePlacement(models.Model):
	id = models.AutoField(primary_key=True)
	course = models.ForeignKey(CollegeCourse, null=True, blank=True, on_delete=models.DO_NOTHING)
	year = models.PositiveIntegerField(null=True, blank=True)
	intake = models.IntegerField(null=True, blank=True)
	enrollment = models.IntegerField(null=True, blank=True)
	placement = models.IntegerField(null=True, blank=True)
	remark = models.IntegerField(null=True, blank=True)

	class Meta:
		verbose_name = 'Aicte Placement'
		verbose_name_plural = 'Aicte Placements'
		db_table = 'aicte_placement'
		managed = False

	def __str__(self):
		return f"Course Id: {self.course}, Year: {self.year}"


class Tweets(models.Model):
    entity_type = models.CharField(max_length=45)
    entity_id = models.IntegerField()
    block_details = models.TextField(null=True, blank=True)
    status = models.BooleanField(default=True)
    show_on_article = models.BooleanField(default=False)
    show_on_hindi_article = models.BooleanField(default=False)
    show_on_college = models.BooleanField(default=False)
    last_article_updated_date = models.DateField(blank=True, null=True)
    created = models.DateTimeField(default=timezone.now, blank=True, null=True)
    created_by = models.IntegerField(default=None, blank=True, null=True)
    updated = models.DateTimeField(default=timezone.now, blank=True, null=True)
    updated_by = models.IntegerField(default=None, blank=True, null=True)

    class Meta:
        db_table = 'tweets'
        managed=False
        indexes = [
            models.Index(fields=['entity_type', ]),
            models.Index(fields=['entity_id', ]),
        ]

class CollegeSection(models.Model):
	"""
	Model for the `college_section` table.
	"""
	college = models.ForeignKey(College, on_delete=models.CASCADE)
	section_name = models.CharField(max_length=255)  
	created_at = models.DateTimeField(auto_now_add=True)  
	updated_at = models.DateTimeField(auto_now=True)
	
	class Meta:
		verbose_name = 'college_section'
		verbose_name_plural = 'college_section'
		db_table = "college_section"
		managed = False


	def __str__(self):
		return f"{self.college.name} - {self.section_name}"


class CollegeSectionData(models.Model):
	college = models.ForeignKey(
		'College', 
		on_delete=models.CASCADE
	)
	section =  models.ForeignKey(
		'CollegeSection',  
		on_delete=models.CASCADE
	)
	data = models.TextField(blank=True, null=True)  
	created_at = models.DateTimeField(auto_now_add=True)  
	updated_at = models.DateTimeField(auto_now=True)  
	updated_by = models.CharField(max_length=255)


	class Meta:
		verbose_name = 'college_section_data'
		verbose_name_plural = 'college_section_data'
		db_table = "college_section_data"
		managed = False


	def __str__(self):
		return f"CollegeSectionData {self.id} - College {self.college_id}"
	


class CollegeSubmenuMaster(models.Model):
	"""
	Model for the `college_section` table.
	"""
	name = models.CharField(max_length=255)
	status = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	class Meta:
		managed = False
		db_table = "cnext_college_submenu_master"
		verbose_name = 'cnext_college_submenu_master'
		verbose_name_plural = 'cnext_college_submenu_master'

	def __str__(self):
		return f"{self.id} - {self.name}"


class CollegeSubmenuData(models.Model):
	college = models.ForeignKey('College', on_delete=models.DO_NOTHING)
	submenu =  models.ForeignKey('CollegeSubmenuMaster',  on_delete=models.DO_NOTHING)
	data = models.TextField(blank=True, null=True)  
	created_at = models.DateTimeField(auto_now_add=True)  
	updated_at = models.DateTimeField(auto_now=True)
	updated_by =  models.CharField(max_length=255)

	class Meta:
		managed = False
		db_table = "cnext_college_submenu_data"
		verbose_name = 'cnext_college_submenu_data'
		verbose_name_plural = 'cnext_college_submenu_data'

	def __str__(self):
		return f"CollegeSubmenuData {self.id} - College {self.college_id}"

        
class FeeOverview(models.Model):
	college = models.OneToOneField('College', on_delete=models.DO_NOTHING, related_name='fee_overview')
	session = models.IntegerField(null=True , blank = True)
	fee_overview = models.TextField()
	is_published = models.BooleanField(default=False)
	initial = models.BooleanField(default=False)
	submenu_id = models.IntegerField(default = 1)
	added_by_id = models.IntegerField(null=True, blank=True)
	updated_by_id = models.IntegerField(null=True, blank=True)
	reviewed_by_id= models.IntegerField(null=True, blank=True)
	added_on = models.DateTimeField(auto_now_add=True)
	updated_on = models.DateTimeField(auto_now=True)
	is_college_fee_updated  = models.BooleanField(default = False)
	class Meta:
		db_table = "college_fee_overview"
		verbose_name = "college_fee_overview"
		verbose_name_plural = "college_fee_overview"
		managed = False


class Submenu(models.Model):
	"""
	Model for the `college_section` table.
	"""
	name = models.CharField(max_length=255)
	status = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	class Meta:
		managed = False
		db_table = "cnext_college_submenu_master"
		verbose_name = 'cnext_college_submenu_master'
		verbose_name_plural = 'cnext_college_submenu_master'

	def __str__(self):
		return f"{self.id} - {self.name}"

        
class FeeDetails(models.Model):
	fee_overview = models.ForeignKey('FeeOverview', on_delete=models.CASCADE, related_name="fee_details")
	degree_type = models.CharField(max_length=255)
	degree_name = models.CharField(max_length=255)
	fee_details = models.TextField(null=True , blank=True)
	fee_comparison = models.TextField(null=True, blank=True)
	is_published =  models.BooleanField(default=False)
	added_on = models.DateTimeField(auto_now_add=True)
	updated_on = models.DateTimeField(auto_now=True)
    
	class Meta:
		db_table = "college_fee_details"
		verbose_name = "college_fee_details"
		verbose_name_plural = "college_fee_details"
		managed = False
		constraints = [
			models.UniqueConstraint(fields=['degree_type', 'degree_name'], name='unique_degree_type_name')
		]

class FeeContentCreated(models.Model):
    college_id = models.CharField(max_length=100)
    is_created = models.BooleanField(default=False)

    class Meta:
        db_table = "college_fee_content_created"
        verbose_name = "college_fee_content_created"
        verbose_name_plural = "college_fee_content_created"

class WebStory(models.Model):
        
    title = models.CharField(max_length=255, null=True, blank=True)
    web_story_link = models.CharField(max_length=255, blank=True, null=True, default=None)
    created = models.DateTimeField(default=timezone.now)
    created_by = models.IntegerField(default=None, null=False, blank=False)
    updated = models.DateTimeField(default=timezone.now)
    updated_by = models.IntegerField(default=None, null=False, blank=False)
    domain = models.IntegerField(default=None, null=False, blank=False)
    language_id = models.IntegerField(default=44)
    status = models.IntegerField(blank=True, null=True, default=None)
    poster = models.JSONField(null=True, blank=True)
    keywords = models.ManyToManyField(Keywords, through='WebStoryKeywordMapping', related_name='web_stories')

    class Meta:
        managed = False
        verbose_name = 'web_story'
        verbose_name_plural = 'web_story'
        db_table = "cnext_web_story"

class WebStoryKeywordMapping(models.Model):
        
    webstory = models.ForeignKey(WebStory, on_delete=models.DO_NOTHING)
    entity_id = models.IntegerField(null=True, blank=True)
    entity_type = models.CharField(max_length=255, null=True, blank=True)
    keywords = models.ForeignKey('seo.Keywords', on_delete=models.DO_NOTHING)
    is_primary = models.IntegerField(null=True, blank=True, default=0)

    class Meta:
        managed = False
        verbose_name = 'webstory_keyword_mapping'
        verbose_name_plural = 'webstory_keyword_mapping'
        db_table = "webstory_keyword_mapping"

class WebStoryPageExclusion(models.Model):
    class PageType(models.IntegerChoices):
        ARTICLES = 1, 'Articles'
        COLLEGES = 2, 'Colleges'
        EXAMS = 3, 'Exams'
        NEWS = 4, 'News'
        EBOOKS = 5, 'e-Books'
        COURSES = 6, 'Courses'
        CAREER_PAGES = 7, 'Career Pages'
        APP = 8, 'App'

    webstory = models.ForeignKey(WebStory, on_delete=models.DO_NOTHING, related_name="excluded_page_types")
    page_type = models.IntegerField(choices=PageType.choices)

    class Meta:
        managed = False
        db_table = 'webstory_page_exclusion'


class WebstoryFiltersMap(models.Model):

    webstory = models.ForeignKey(WebStory, on_delete=models.CASCADE)
    filter = models.ForeignKey(Filters, null=True, blank=True, on_delete=models.SET_NULL)
    entity_id = models.IntegerField(null=True, blank=True)
    entity_type = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'webstory_filters_map'
