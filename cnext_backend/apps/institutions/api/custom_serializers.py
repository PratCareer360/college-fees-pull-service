from mainsite.models import Domain
from exams.models import Exam
from datetime import timedelta
from seo.models import UrlAlias
from ..helpers import url_helper, college_helper

class CustomObjectSerializer:

    def __init__(self, obj, fields=None):
        if fields:
            self.fields = fields
        else:
            self.fields = []

        self.object = obj
        self.data = self._reduce_fields()

    def _reduce_fields(self):
        formatted_dict = dict()
        for k,v in self.object.__dict__.items():
            if k in self.fields:
                formatted_dict[k] = v
        return formatted_dict

class CustomCollegeOverviewSerializer(CustomObjectSerializer):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        university_category_value = {
            # 1: "Comprehensive",
            # 2: "Specialized",
            3: "Category I",
            4: "Category II",
            }
        context = {}
        self.serialized_dict = self.data
        context = self.data
        context['created_date'] = self.format_date(self.object.added_on)
        context['modified_date'] = self.format_date(self.object.updated_on)
        context["university_category"] = university_category_value.get(context["university_category"]) if context["university_category"] else None
        context['location_lat_lng'] = {
            'longitude':self.object.location.lng,
            'latitude':self.object.location.lat
        }
        context['general_info_map_data'] = str(f"https://cache.careers360.mobi/media/{self.object.general_info_map}" if self.object.general_info_map else None)
        context['entity_details']={
            "entity_id":self.object.id,
            "entity_type": "college"
        }
        self.data['total_student_intake'] = self.data['total_enrollments'] # patch applied to not invole frontend integration for deployment, further will change keys in frontend
        self.data = context
        return None
    
    def format_date(self, date_obj):
        if date_obj:
            adjusted_date = date_obj + timedelta(hours=5, minutes=30)
            return adjusted_date.strftime('%b %d, %Y %I:%M %p')
        return None

class CustomExamsSerializer(CustomObjectSerializer):

    def __init__(self, *args, **kwargs):
        exams = kwargs.get('exams')
        fields = kwargs.get('fields')
        context = {}
        exam_context_list = []
        for exam in exams:
            serializer = CustomObjectSerializer(exam, fields)
            serialized_dict = serializer.data
            context = serialized_dict
            if serialized_dict['type_of_exam'] == '' or serialized_dict['type_of_exam'] == None:
                main_exam = context.get('parent_exam_id', None)
                parent_exam = Exam.objects.filter(parent_exam_id=main_exam, status='published').first()
                main_exam_short_name = parent_exam.exam_short_name if parent_exam else None
                main_domain = parent_exam.domain if parent_exam else None
                final_exam_id = parent_exam.super_parent_id if parent_exam else None
                exam_name = parent_exam.exam_name if parent_exam else None
                if parent_exam and not parent_exam.domain:
                    parent_exam = Exam.objects.filter(id=main_exam, status='published').first()
                domain_name = parent_exam.domain.old_domain_name if parent_exam else None
                redirection_link = url_helper.exam_url(final_exam_id,domain_name)
                ctx = {
                    'exam_name' : exam_name,
                    'exam_short_name':main_exam_short_name,
                    'exam_redirection_link':redirection_link
                }
                
            elif serialized_dict['type_of_exam'] == "Exam":
                domain = Domain.objects.filter(id=exam.domain_id).first()
                redirection_link=None
                if domain:   
                    redirection_link = url_helper.exam_url(exam.id,domain.old_domain_name)
                ctx = {
                    'exam_name' : exam.exam_name if exam.exam_name else '',
                    'exam_short_name':exam.exam_short_name if exam.exam_short_name else '',
                    'exam_redirection_link':redirection_link
                }
            exam_context_list.append(ctx)
        
        context['exam_redirection_link'] = exam_context_list
        self.data = context
        return None
    
    


class CustomExamsDataSerializer(CustomObjectSerializer):

    def __init__(self, *args, **kwargs):
        exams = kwargs.get('exams')
        context = {}
        exam_context_list = []

        parent_exam_ids = [exam.get('parent_exam_id') for exam in exams if exam.get('parent_exam_id')]
        master_exam_data = Exam.objects.filter(parent_exam_id__in=parent_exam_ids, status='published').values('id', 'parent_exam_id', 'domain', 'exam_short_name', 'exam_name', 'super_parent_id') 
        domain_data_dict = college_helper.get_domain_data_with_fallback()
        exam_url_source = [f"exam/{exam['id']}" for exam in exams]
        
        exam_data_mapping_with_parent_exam_id = {}
        for exam in master_exam_data:
            parent_exam_id = exam['parent_exam_id']
            if parent_exam_id not in exam_data_mapping_with_parent_exam_id:
                exam_data_mapping_with_parent_exam_id[parent_exam_id] = exam
        
        super_parent_exam_url_source = [f"exam/{super_parent_id}" for super_parent_id in exam_data_mapping_with_parent_exam_id.keys()]
        url_alias_sources = set(exam_url_source + super_parent_exam_url_source)
        url_alias_data = dict(UrlAlias.objects.filter(source__in=url_alias_sources).values_list('source','alias'))

        for exam in exams:
            serialized_dict = exam
            context = serialized_dict
            if serialized_dict['type_of_exam'] == '' or serialized_dict['type_of_exam'] == None:
                main_exam = context.get('parent_exam_id', None)
                parent_exam = exam_data_mapping_with_parent_exam_id.get(main_exam)
                
                if parent_exam:
                    main_exam_short_name = parent_exam.get('exam_short_name', None)
                    final_exam_id = parent_exam.get('super_parent_id', None) 
                    exam_name = parent_exam.get('exam_name', None)
                    main_domain = parent_exam.get('domain')
                    if not main_domain:
                        main_domain = exam.get('domain')
                    domain_name = domain_data_dict.get(main_domain, None) 
                    redirection_link = None
                    exam_alias = url_alias_data.get(f'exam/{final_exam_id}')
                    if exam_alias:
                        redirection_link = f"https://{domain_name}/{exam_alias}"
                    ctx = {
                        'exam_name' : exam_name,
                        'exam_short_name':main_exam_short_name,
                        'exam_redirection_link':redirection_link
                    }

            elif serialized_dict['type_of_exam'] == "Exam":
                domain = exam.get('domain')
                old_domain_name = domain_data_dict.get(domain)
                redirection_link=None
                if domain:   
                    exam_alias = url_alias_data.get(f"exam/{exam.get('id')}")
                    if exam_alias:
                        redirection_link = f"https://{old_domain_name}/{exam_alias}"
                ctx = {
                    'exam_name' : exam.get('exam_name') if exam.get('exam_name') else '',
                    'exam_short_name':exam.get('exam_short_name') if exam.get('exam_short_name') else '',
                    'exam_redirection_link':redirection_link
                }
            exam_context_list.append(ctx)

        context['exam_redirection_link'] = exam_context_list
        self.data = context
        return None