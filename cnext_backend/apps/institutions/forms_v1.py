from django import forms
from institutions.models import (AdmissionDomainStream, College, CollegeCourse, CPCutoffFinal, Exam, CPGender, CPCaste, CPAdmissionCategory)
from utils.helpers.common import get_data_from_django
from django.db.models import F, Q, Count, Sum, Avg,Subquery,Max,Prefetch
from django.core.exceptions import ValidationError


def get_filtered_colleges(college_ids=None, **kwargs):
    """
    Efficiently fetch college data with specified fields and filters
    """
    query = College.objects.filter(**kwargs)
    if college_ids:
        query = query.filter(id__in=college_ids)
    return query

def course_level_check(cid):
    """
    Efficiently check levels of college and return associated college IDs with courses
    
    Args:
        cid: College ID to check
        
    Returns:
        List of college IDs that have published courses
    """
    base_filters = {'published': 'published'}

    # Fetch main college
    college = College.objects.filter(id=cid).values('id', 'entity_reference').first()
    if not college:
        return []

    college_ids = {cid}  # Use a set for fast lookups

    if college['entity_reference'] is None:
        # Fetch all level 2 and level 3 colleges in one query
        related_colleges = get_filtered_colleges(**base_filters).filter(
            Q(entity_reference=cid) |  # Level 2
            Q(entity_reference__in=College.objects.filter(entity_reference=cid).values('id'))  # Level 3
        ).values_list('id', flat=True)

        college_ids.update(related_colleges)
    else:
        # Check if it's level 2 by looking up its parent
        parent_college = College.objects.filter(
            id=college['entity_reference']
        ).values_list('entity_reference', flat=True).first()
        
        if parent_college is None:
            # Level 2 college - get level 3 colleges
            level_3_colleges = get_filtered_colleges(
                **base_filters
            ).filter(
                Q(college_type='normal', entity_reference=cid) |
                Q(college_type='third_level', entity_reference=cid)
            ).values_list('id', flat=True)
            
            college_ids.update(level_3_colleges)
    
    # Get only colleges that have published courses in a single query
    colleges_with_courses = CollegeCourse.objects.filter(
        published="published",
        status=1,
        college_id__in=college_ids
    ).values_list('college_id', flat=True).distinct()
    
    return list(colleges_with_courses)


class CollegeCutoffFormV1(forms.Form):
	"""
	College Cutoff Form
	"""

	def __init__(self, *args, **kwargs):
		college_or_univ_id = kwargs.pop('c_id')
		super(CollegeCutoffFormV1, self).__init__(*args, **kwargs)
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
		if not counselling_id and self.initial.get('counselling_id'):
			filter_data['counselling_id'] = self.initial['counselling_id']

		if exam_id:
			filter_data['exam_sub_exam_id'] = exam_id
			category_of_admission_ids = list(
				CPCutoffFinal.objects.filter(category_of_admission_id__in=('1', '2', '3'), **filter_data)
				.values_list('category_of_admission_id', flat=True)
				.order_by('category_of_admission_id')
				.distinct()
			)
		else:
			category_of_admission_ids = []

		category_choices = CPAdmissionCategory.objects.filter(id__in=category_of_admission_ids).order_by('id').values_list('id', 'description')
		self.fields['category_of_admission_id'] = forms.ChoiceField(
			label="Category of Admission",
			choices=category_choices,
			required=False,
			widget=forms.Select(attrs={'id': 'category_of_admission_id', 'class': 'form-control'})
		)

		self.initial['category_of_admission_id'] = category_of_admission_id or (category_of_admission_ids[0] if category_of_admission_ids else None)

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