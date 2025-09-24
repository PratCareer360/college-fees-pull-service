from django import forms
from institutions.models import (AdmissionDomainStream, College, CollegeCourse, CPCutoffFinal, Exam, CPGender, CPCaste, CPAdmissionCategory)
from utils.helpers.common import get_data_from_django
from django.db.models import F, Q, Count, Sum, Avg,Subquery,Max,Prefetch

def filter_college_course_data_(*args, **kwargs):
	# method to get filtered data from College Course model
	return CollegeCourse.objects.filter(**kwargs).values(*args)

def filter_college_data_(*args, **kwargs):
	# method to get filtered data from Permission model
	return College.objects.filter(**kwargs).values(*args)

def course_level_check(cid):
	"""
	check levels of college used in method course_offered_browse_by_course, courses_browse_by_specialization
	:param cid:
	:return college id's list:
	"""
	college_id_list = []
	# check of level 1, 2 or 3
	level = filter_college_data_('entity_reference', id=cid)
	# course_data = filter_college_course_data_('id', published="published", status=1, college_id=cid)
	# if course_data:
	college_id_list.append(cid)
	if level:
		if level[0]['entity_reference'] is None:
			# if it comes in this condition, then it means it's a level 1
			level_2 = College.objects.filter(
				Q(college_type='normal', published='published', entity_reference=cid) | Q(college_type='third_level',
																						  entity_reference=cid)).values(
				'id')
			level_2 = [x for x in level_2]
			data = [data['id'] for data in level_2]
			level_3 = College.objects.filter(
				Q(college_type='normal', published='published', entity_reference__in=data) | Q(
					college_type='third_level', entity_reference__in=data)).values('id')
			level_3 = [x for x in level_3]
			if level_3:
				for search_of_next_level in level_3:
					college_id_list.append(search_of_next_level['id'])
			if data:
				for search_of_level in data:
					college_id_list.append(search_of_level)

		else:
			# if it comes in this condition it means it's a level 2 or 3
			level_2_or_3 = filter_college_data_('entity_reference', id=level[0]['entity_reference'])
			# checking it is level 2 or 3 if entity_reference is none it means its level 2 otherwise its level3
			if level_2_or_3[0]['entity_reference'] is None:
				# means its a level 2
				level_2 = College.objects.filter(
					Q(college_type='normal', published='published', entity_reference=cid) | Q(
						college_type='third_level', entity_reference=cid)).values('id')
				if level_2:
					for search_of_level_3 in level_2:
						college_id_list.append(search_of_level_3['id'])
			else:
				pass
	filtered_list = filter_college_course_data_('college_id', published="published", status=1,
												college_id__in=college_id_list).distinct()
	updated_list = list()
	if filtered_list:
		for new_college_list in filtered_list:
			updated_list.append(new_college_list['college_id'])
	return updated_list

class CollegeCutoffForm(forms.Form):
	"""
	College Cutoff Form
	"""

	def __init__(self, *args, **kwargs):
		college_or_univ_id = kwargs.pop('c_id')
		super(CollegeCutoffForm, self).__init__(*args, **kwargs)
		college_type = College.objects.get(id=college_or_univ_id).college_type

		if college_type == 1:  # university code goes here
			col_label = 'College'
			col_class = 'form-control search-college'
		else:
			col_label = ''
			col_class = 'cutoff-hidden-field'
		
		college_id = self.initial.get('college_id') if self.initial.get('college_id') else college_or_univ_id
		exam_id = self.initial.get('exam_sub_exam_id')
		counselling_id = self.initial.get('counselling_id')
		category_of_admission_id = self.initial.get('category_of_admission_id')
		caste_id = self.initial.get('caste_id')
		gender_id = self.initial.get('gender_id')
		self.initial['college_id'] = college_id
		filter_data = dict(filter(lambda key_val: key_val[0] in ['college_id', 'exam_sub_exam_id', 'counselling_id', 'year'] and key_val[1],self.initial.copy().items()))
		self.max_year = filter_data.get('year')
		college_ids = course_level_check(college_or_univ_id)
		college_ids = CPCutoffFinal.objects.filter(college_id__in=college_ids).values_list('college_id',
																						   flat=True).distinct()
		college_list = tuple((x['id'], x['name']) for x in
							 College.objects.filter(id__in=college_ids).values('id', 'name').order_by('name'))
		self.fields['college_id'] = forms.ChoiceField(label=col_label, choices=college_list, required=False,
													  widget=forms.Select(
														  attrs={'id': 'college_id', 'class': col_class}))
		exam_ids = []
		keys = dict()

		cutoff_items = CPCutoffFinal.objects.filter(college_id=college_id).exclude(exam_sub_exam_id=48).values('exam_sub_exam_id', 'counselling_id', 'year').distinct()
		

		for item in cutoff_items:

			exam_item_row = get_data_from_django("""
													SELECT distinct cp_product_campaign.id FROM cp_product_campaign 
													INNER JOIN cp_product_campaign_items ON cp_product_campaign.id=product_id 
													WHERE published='published' and type='college_predictor' and counselling_id={} AND exam_id={};
													""".format(item['counselling_id'], item['exam_sub_exam_id']), [])
			
			if not exam_item_row or item['exam_sub_exam_id'] in exam_ids:
				continue
			
			k = "{}-{}".format(item.get('exam_sub_exam_id'), item.get('counselling_id'))
			
			if k not in keys.keys():
				keys[k] = CPCutoffFinal.objects.raw(F"SELECT id, IFNULL(MAX(DISTINCT year), 0) AS year__max FROM cp_cutoff_final WHERE exam_sub_exam_id={item['exam_sub_exam_id']} AND counselling_id={item['counselling_id']};")[0].year__max
			
			if item.get('year') != keys.get(k):
				continue
			
			if not exam_id:
				exam_id = item.get('exam_sub_exam_id')
				filter_data['exam_sub_exam_id'] = exam_id
			
			exam_ids.append(item['exam_sub_exam_id'])
			if str(item.get('exam_sub_exam_id')) == str(exam_id) and not filter_data.get('year'):
				self.max_year = item.get('year')
				filter_data['year'] = self.max_year
		
		if not exam_ids:
			raise Exception("Predictor not published for this college.")

		self.initial['exam_sub_exam_id'] = exam_id
		parent_exam = lambda e: e['exam_short_name'] or e['exam_name']
		exam_list = tuple((x['id'], F"{parent_exam(Exam.objects.values('exam_short_name', 'exam_name').get(pk=x['parent_exam_id']))} {x['exam_name']}" if x[
			'parent_exam_id'] else parent_exam(x)) for x in Exam.objects.filter(id__in=exam_ids).values(
							  'id', 'exam_name', 'exam_short_name', 'parent_exam_id').order_by('exam_name'))
		self.fields['exam_sub_exam_id'] = forms.ChoiceField(label="Exam",
															choices=exam_list,
															required=False,
															widget=forms.Select(attrs={
																'id': 'exam_sub_exam_id',
																'class': 'form-control'}
															))
		counselling_ids = CPCutoffFinal.objects.filter(college_id=college_id, exam_sub_exam_id=exam_id, year=self.max_year).values_list('counselling_id', flat=True).distinct()
		counselling_list = Exam.objects.filter(id__in=counselling_ids).values_list('id', 'exam_name').order_by('exam_name')
		self.fields['counselling_id'] = forms.ChoiceField(label="Counselling", choices=counselling_list, required=False,
														  widget=forms.Select(
															  attrs={'id': 'counselling_id', 'class': 'form-control'}))
		self.initial['counselling_id'] = counselling_id or counselling_list[0][0] if counselling_list else None
		if not counselling_id and self.initial['counselling_id']:
			filter_data['counselling_id'] = self.initial['counselling_id']
		if exam_id:
			filter_data['exam_sub_exam_id'] = exam_id
			category_of_admission_ids = CPCutoffFinal.objects.filter(
				category_of_admission_id__in=('1', '2', '3'), **filter_data).values_list(
				'category_of_admission_id', flat=True).order_by('category_of_admission_id').distinct()
		else:
			category_of_admission_ids = []
		self.fields['category_of_admission_id'] = forms.ChoiceField(label="Category of Admission",
																	choices=CPAdmissionCategory.objects.filter(id__in=category_of_admission_ids).order_by('id').values_list('id', 'description'),
																	required=False,
																	widget=forms.Select(attrs={
																		'id': 'category_of_admission_id',
																		'class': 'form-control'})
																	)
		self.initial['category_of_admission_id'] = category_of_admission_id or category_of_admission_ids[0] if category_of_admission_ids else None
		if self.initial['category_of_admission_id']:
			filter_data['category_of_admission_id'] = self.initial['category_of_admission_id']
		if exam_id:
			caste_ids = CPCutoffFinal.objects.filter(caste_id__in=('2', '3', '4', '5'), **filter_data).values_list(
				'caste_id', flat=True).order_by('caste_id').distinct()
		else:
			caste_ids = []
		self.fields['caste_id'] = forms.ChoiceField(label="Caste Group",
													choices=CPCaste.objects.filter(id__in=caste_ids).order_by('id').values_list('id', 'name'),
													required=False,
													widget=forms.Select(attrs={
														'id': 'caste_id',
														'class': 'form-control'})
													)
		if not caste_id and caste_ids:
			caste_ids = list(filter(lambda x: bool(x), caste_ids))
			caste_id = caste_ids[0] if caste_ids else None
		self.initial['caste_id'] = caste_id
		if caste_id:
			filter_data['caste_id'] = caste_id
		gender_ids = CPCutoffFinal.objects.filter(**filter_data).values_list('gender_id', flat=True).exclude(gender_id=None).distinct()
		self.fields['gender_id'] = forms.ChoiceField(label="Gender",
													 choices=CPGender.objects.filter(id__in=gender_ids).values_list('id', 'name'),
													 required=False,
													 widget=forms.Select(attrs={
														 'id': 'gender_id',
														 'class': 'form-control'})
													 )
		if not gender_id and gender_ids:
			gender_ids = list(filter(lambda x:bool(x), gender_ids))
			gender_id = gender_ids[0] if gender_ids else None
		self.initial['gender_id'] = gender_id