from institutions.helpers import college_helper
from rest_framework import serializers
from mainsite.models import Domain
from cnext_backend.apps.utils.helpers.response import SuccessResponse
from utils.views import CustomSerializer
from exams.models import Exam
from seo.models import UrlAlias

class ExamSerializer(serializers.ModelSerializer):
    """
    Exams serializer
    """

    class Meta:
        model = Exam
        fields = "__all__"

class ExamOverviewSerializer(serializers.ModelSerializer):
    """
    Exams serializer
    """
    exam_redirection_link = serializers.SerializerMethodField()

    class Meta:
        model = Exam
        fields = ['exam_redirection_link']
    
    def get_exam_redirection_link(self, obj):
        main_exam_id = obj.get('parent_exam_id')
        main_domain = obj.get('domain')
        main_exam_short_name = obj.get('exam_short_name')
        final_exam_id = obj.get('id')
        exam_name = obj.get('exam_name')
        type_of_exam = obj.get('type_of_exam')

        if  type_of_exam and type_of_exam == '':
            parent_exam = Exam.objects.filter(id=main_exam_id, status='published').first()

            main_exam_short_name = parent_exam.exam_short_name
            main_domain = parent_exam.domain
            final_exam_id = parent_exam.id
            exam_name = parent_exam.exam_name

        domain = Domain.objects.filter(id=main_domain).first()
        domain_name = domain.old_domain_name
        redirection_link = college_helper.exam_url(final_exam_id, domain_name)
        context = {
            'exam_name' : exam_name,
            'exam_short_name':main_exam_short_name,
            'exam_redirection_link':redirection_link
        }
        return context