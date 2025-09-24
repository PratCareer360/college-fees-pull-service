from datetime import datetime, timezone
import re,sys
from content.models import Article, ArticleEntities
from ..helpers import url_helper
from mainsite.models import Domain, Location
from rest_framework import serializers
from mainsite.models import Location
from cnext_backend.apps.utils.helpers.response import SuccessResponse
from utils.views import CustomSerializer
from exams.models import (Exam,ExamArticleMapping,ExamDetails,ExamDates)
from django.db.models import Q, Count, Avg,Subquery
from users.models import User
from institutions.models import (ApprovalAccrediation, CertificateProvidingAuthority, CourseApplication, CourseApprovalAccrediation, CourseJob, CourseLearningMode, DegreesDurationMode,
    CAppCollegeContact,CAppCollege,BranchesDomainCollegeCount,CollegeReviewMedia,CollegePlacement,Degrees, Instructor, JobQualification, ProgrammeCareers, ProgrammeContentProvider, ProgrammeCurriculum, ProgrammeInstructionMedium, ProgrammeModeOfDelivery, ProgrammeOffering, ProgrammeServiceProvider, ProgrammeSkills, QuestionKeyword,Ranking,RankingUploadList,NirfRanking,CollegeApprovalNaccLog,RankingParameters,College,Certificate,CollegeAccrediationApproval,CollegeAdmissionDetails,CollegeApplication,CollegeApplicationModeTypeDate,CollegeApprovalStat,CollegeCompare,
    CollegeContacts,CollegeCourse,CollegeCourseDomains,CollegeCourseFeeFeesType,CollegeData,CollegeExamCta,CollegeExamCtaSlice,CollegeExamCtaEntities,CollegeExamCtaEntitiesSlice,CollegeExamCtaUserStats,CollegeFacility,CollegeMedia,CollegePlacementCompanies,CollegeReview,CollegeReviewUserPaytm,CollegeReviewUserVote,CollegeSynonymMapping,CollegeVisitAction,CollgeCourseFeeType,
    Company, SocialMediaGallary, SocialVideoUrl,TempCollegeAccrediationApproval,TempCollegeApplication,TempCollegeCourse,TempCollege,TempCollegeAdmissionDetails,TempCollegeCourseDomains,FacetRankingContent,OriginalCourseFeeDuration,OriginalCourseFeeAmountType,PreferredEducationLevel,RecommendedCollegeManager,Branches,FollowCountDataStateWise,Gender,AlmanacQuestion,Syllabus,
    Question,QuestionAnswer,FeesBifurcation,CPCutoffMasterData,CPCutoffFinal,NotableAlumni,NotableAlumniLevelMapping,ProgrammeCertificate,Company,CollegeCourseExam,Domain,CourseStudyMode,QuestionUser,AnswerLater,QuestionReport,RelateTo)
from seo.models import Keywords, UrlAlias
from django.conf import settings
from utils.helpers.common import get_profile_picture_url
from collections import defaultdict

# from zoneinfo import ZoneInfo
try:
    from zoneinfo import ZoneInfo  # For Python 3.9+
except ImportError:
    from backports.zoneinfo import ZoneInfo

from pytz import timezone as pytz_timezone


class CAppCollegeContactSerializer(serializers.ModelSerializer):
    """
    CApp College Details
    """
    class Meta:
        model = CAppCollegeContact
        fields = "__all__"


class CAppCollegeSerializer(serializers.ModelSerializer):
    """
    CApp for College serializer
    """
    class Meta:
        model = CAppCollege
        fields = "__all__"


class BranchesDomainCollegeCountSerializer(serializers.ModelSerializer):
    """
    Branched w.r.t  Domain  and specific College Count Serializer
    """
    class Meta:
        model = BranchesDomainCollegeCount
        fields = "__all__"


class CollegeReviewMediaSeriaizer(serializers.ModelSerializer):
    """
    Media for College Review Serializer
    """
    class Meta:
        model = CollegeReviewMedia
        fields = "__all__"



class CollegeReviewSerializer(serializers.ModelSerializer):
    """
    College Review Serializer for Overview Page
    """
    user_name = serializers.SerializerMethodField()
    course_name = serializers.SerializerMethodField()
    indivisual_review_rating = serializers.SerializerMethodField()
    college_id = serializers.SerializerMethodField()


    class Meta:
        model = CollegeReview
        fields = ["title","user_name","college_id","college_course_id","course_name","batch_graduation_year","graduation_year","indivisual_review_rating","post_anonymously","disapprove","added_on","college_infra","academics","placements","value_for_money","campus_life","anything_else",'mark_status']

    def get_user_name(self,obj):
        if not obj['post_anonymously']:
            user = User.objects.filter(id=obj['uid']).first()
            try:
                if user.profile_picture:
                    profile_picture = get_profile_picture_url(user.profile_picture)
                else:
                    profile_picture = None
            except Exception as e:
                profile_picture = None
            context = {
                'name':user.name if user else None,
                'user_url':url_helper.url_from_user_id(user.id) if user else None,
                'profile_picture' : profile_picture

            }
            return context
        return {'name':'Anonymous'}

    def get_course_name(self,obj):
        context = None
        if obj['college_course_id']:
            name = CollegeCourse.objects.filter(id=obj['college_course_id']).values('course_name','college_id', 'published')
            url = url_helper.course_url(obj['college_course_id'],name[0]['college_id'])
            if name[0]['published'] == 'published':
                published = 1
            else:
                published = 0
            context = {
                'name':name[0]['course_name'],
                'published': published,
                'url': ('https://www.careers360.com/'+url) if url else None
            }
        return context

    def get_indivisual_review_rating(self,obj):
        indivisual = {}
        indivisual['infra_rating'] = round(int(obj['infra_rating'])/20,1)
        indivisual['placement_rating'] = round(int(obj['placement_rating'])/20,1)
        indivisual['faculty_rating'] = round(int(obj['faculty_rating'])/20,1)
        indivisual['affordability_rating'] = round(int(obj['affordability_rating'])/20,1)
        indivisual['college_life_rating'] = round(int(obj['college_life_rating'])/20,1)
        indivisual['overall_rating'] = round(int(obj['overall_rating'])/20,1)
        return indivisual

    def get_college_id(self,obj):
        return self.context.get('college_id')

class CollegePlacementSerializer(serializers.ModelSerializer):
    """
    College Placement Serializer
    """
    class Meta:
        model = CollegePlacement
        fields = "__all__"


class DegreesSerializer(serializers.ModelSerializer):
    """
    Degree Serializer
    """

    url = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()
    
    class Meta:
        model = Degrees
        fields = ["value","full_name", "id", "url"]


    def get_value(self,obj):
        return obj.name

    def get_url(self, obj,):
        
        domain_id = ""
        
        college_id = self.context.get("college_id")

        degree_id = obj.id
        clg_source = F"college/{college_id}/courses"
        url_string = F"{clg_source}/stream={domain_id}&degree={degree_id}&study_mode="
        college_name = College.objects.filter(id=college_id).values("name")
        slug = url_helper.college_url(college_id)

        url = []
        link = UrlAlias.objects.filter(source=url_string).values("alias")
        if link:
            url = f"{link[0].get('alias')}"
        else:
            url = f"{slug}/courses?degree={degree_id}"
            
        
        return url

class PreferredEducationLevelSerializer(serializers.ModelSerializer):
    """
    Preferred Education Level Serializer
    """
    class Meta:
        model = PreferredEducationLevel
        fields = "__all__"

class CollegeSerializer(serializers.ModelSerializer):
    """
    College Serializer
    """
    # locations = serializers.SerializerMethodField()
    course_count = serializers.SerializerMethodField()
    course_url = serializers.SerializerMethodField()
    degree_count = serializers.SerializerMethodField()
    college_url = serializers.SerializerMethodField()
    
    class Meta:
        model = College
        fields = ["name","id","short_name","course_count","degree_count","course_url","college_url","type_of_entity","former_name","official_college_name","year_of_establishment","ownership","popular_stream","location_id","relate_to"]

    def get_course_count(self, obj):
        count_courses = CollegeCourse.objects.filter(college=obj.id,published="published"
                                ).exclude(credential=2).values("college_id").annotate(total_courses=Count("college_id"))

        for data in count_courses:
            
            return data['total_courses']

    def get_degree_count(self,obj):
        degrees_ids = CollegeCourse.objects.filter(college = obj.id,published= "published").exclude(credential=2).values_list("degree_id", flat=True)
        degrees = list(set(degrees_ids))
        degree_count = len(degrees)
        return degree_count

    def get_course_url(self,obj):
        host_domain = self.context
        url_string = f'college/{obj.id}/courses'
        link = UrlAlias.objects.filter(source=url_string).values('alias').first()
        urls = f"{host_domain.get('host_domain')}{link.get('alias')}"
        return urls

    def get_college_url(self,obj):
        host_domain = self.context
        url_string = f'college/{obj.id}'
        link = UrlAlias.objects.filter(source=url_string).values("alias").first()
        urls = f"{host_domain.get('host_domain')}{link.get('alias')}"
        return urls
class CollegeDepartmentserializer(serializers.ModelSerializer):
    """
    College Serializer for different departments present in the college
    """
    class Meta:
        model = College
        fields = [""]


class CollegeOverviewSerializer(serializers.ModelSerializer):
    """
    College Serializer
    """
    location_lat_lng = serializers.SerializerMethodField()
    general_info_map_data = serializers.SerializerMethodField()
    entity_details = serializers.SerializerMethodField()
    class Meta:
        model = College
        fields = ("entity_details","location_lat_lng","name","short_name","ownership","institute_type_1","institute_type_2","year_of_establishment","campus_size","total_student_intake","total_faculty","about_college","website_url","address_of_campus","zip_code","general_info_map_data","status","seo_name","contact_number_1","contact_number_2","email_1","email_2")

    def get_entity_details(self, obj):
        context = {
            "entity_id":obj.id,
            "entity_type": "college"
        }
        return context
    def get_location_lat_lng(self,obj):
        longitude = obj.location.lng
        latitute = obj.location.lat
        context = {
            'longitude':longitude,
            'latitude':latitute
        }
        return context
    
    def get_general_info_map_data(self,obj):
        return str(f"{settings.CDN_MEDIA_DIR}{obj.general_info_map}")


class CollegeHeaderSerializer(serializers.ModelSerializer):
    """
    College Serializer for heder
    """
    current_location = serializers.SerializerMethodField()
    parent_institution = serializers.SerializerMethodField()
    ownership_value = serializers.SerializerMethodField()
    institution_type_name = serializers.SerializerMethodField()
    college_url = serializers.SerializerMethodField()
    entity_data = serializers.SerializerMethodField()
    class Meta:
        model = College
        fields = ['entity_data','name','short_name','college_url','parent_institution','university_category','ownership_value','year_of_establishment','current_location',"institution_type_name",'sub_entity']

    def get_entity_data(self,obj):
        context = {}
        child_college_entity_wiki = {
            '1': "College",
            '2': "Departments",
            '3': "Affiliated College",
            '4': "Autonomous",
            '5': "Constituent College",
            '6': "Campus College"
        }
        
        sub_entity_wiki = {
            '1':'Department',
            '2':'Centre',
            '3':'School',
            '4':'Faculty',
            '5':'Institute',
            '6':'Campus',
            '7':'Division',
            '8':'Offshore',
            '9':'Indian campus'
        }
        
        sub_entity = ''
        if obj.sub_entity:
            try:
                sub_entity = sub_entity_wiki.get(str(obj.sub_entity)) + ' of '
            except Exception as e:
                sub_entity = ''
        else:
            try:
                sub_entity = []
                college_accredition_approvals = CollegeAccrediationApproval.objects.filter(status = 'published', accrediation_approval_type = 'college_approvals', value__in = [3,4,5], college_id=obj.id)
                if college_accredition_approvals.exists() and college_accredition_approvals.count() > 1:
                    # for caa in college_accredition_approvals:
                    #     sub_entity.append(f"{child_college_entity_wiki.get(str(caa.value))} of ")
                    # sub_entity = ",".join(sub_entity)

                    value_list = []
                    for caa in college_accredition_approvals:
                        value_list.append(str(caa.value))
                    is_constituent_college=False
                    if '5' in value_list :
                        if '4' in value_list:
                            is_constituent_college=True
                            sub_entity.append(f"{child_college_entity_wiki.get('5')}")
                    if '4' in value_list or is_constituent_college==False:
                        sub_entity.append(f"{child_college_entity_wiki.get('4')}")
                    if '3' in value_list:
                        sub_entity.append(f"{child_college_entity_wiki.get('3')}")
                    if len(sub_entity)>1:
                        if sub_entity[1]=='Autonomous':
                            sub_entity = sub_entity[::-1]

                    sub_entity_string = ", ".join(sub_entity)
                    sub_entity = f"{sub_entity_string} College of" if sub_entity_string in ["Departments", "Affiliated", "Autonomous"] else f"{sub_entity_string} of "
                else:
                    if child_college_entity_wiki.get(str(college_accredition_approvals.first().value)) in ["Departments", "Affiliated", "Autonomous"]:
                        sub_entity = child_college_entity_wiki.get(str(college_accredition_approvals.first().value)) + ' College of '
                    else:
                        sub_entity = child_college_entity_wiki.get(str(college_accredition_approvals.first().value)) + ' of '

            except Exception as e:
                sub_entity = ''
        context = {'entity_id':obj.id, 'sub_entity':sub_entity.replace(", ","/")}
        return context

    def get_college_url(self,obj):
        url = url_helper.college_url(obj.id)
        return url

    def get_ownership_value(self,obj):

        if not obj.ownership:
            context = {}
            return context
        
        if obj.ownership ==1:
            context = {
                'id':1,
                'value':'Public/Government'
            }
            return context
        if obj.ownership ==2:
            context = {
                'id':2,
                'value': None if (obj.institute_type_1 == 2 or obj.institute_type_2 == 2) and obj.ownership == 2 else 'Private'
            }
            return context
        if obj.ownership ==3:
            context = {
                'id':3,
                'value':'Community'
            }
            return context
        if obj.ownership ==4:
            context = {
                'id':4,
                'value':'Trade/Career'
            }
            return context
        if obj.ownership ==5:
            context = {
                'id':5,
                'value':'Global Partnershi'
            }
            return context

    def get_institution_type_name(self,obj):
        institute_type_1 = obj.institute_type_1
        institute_type_2 = obj.institute_type_2
        institute_names_dict = {
            1:'Central University',
            2: "State University" if obj.ownership==1 else "State Private University",
            3:'Deemed to be University',
            4:'Institute of National Importance',
            5:'Institute of Eminence'
            }
        context = {}
        name = "State University" if obj.ownership==1 else "State Private University"
        if institute_type_1:
            context['institute_type_1']={
                'id':institute_type_1,
                'name': name if institute_type_1 == 2  else institute_names_dict.get(institute_type_1,'')
            }
        if institute_type_2:
            context['institute_type_2']={
                    'id':institute_type_2,
                    'name': name if institute_type_2 == 2 else institute_names_dict.get(institute_type_2,'')
                    }

        return context
    

    def get_current_location(self, obj):
        location_values = Location.objects.filter(id=obj.location_id).values('state_id','city_id','loc_string')
        city = int(location_values[0].get('city_id'))
        state = int(location_values[0].get('state_id'))
        if city:
            url_string = f'colleges/stream=18&state=&city={city}&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type='
            link = UrlAlias.objects.filter(source=url_string).values('alias','url_meta_pattern_id')
            if link:
                city_redirection = f"https://www.careers360.com/{link[0].get('alias')}"
            else:
                city_redirection=None

        if state:
            url_string = f'colleges/stream=18&state={state}&city=&ownership=&exam=&degree=&branch=&mode=&relate_to=&entity_type='
            try:
                link = UrlAlias.objects.filter(source=url_string).values('alias','url_meta_pattern_id')
                state_redirection = f"https://www.careers360.com/{link[0].get('alias')}"
            except:
                state_redirection=city_redirection

        location_raw = location_values[0].get('loc_string')
        location_split = location_raw.split(',')
        city_name = location_split[0]
        state_name = location_split[1]

            
        context = {
            'city_name':city_name,
            'state_name':state_name,
            'city_redirection': city_redirection,
            'state_redirection': state_redirection
        }
        return context
    
    def get_parent_institution(self, obj): 
        if obj.entity_reference:
            parent_college_id =obj.entity_reference
            while parent_college_id:
                parent_inst = College.objects.filter(id=parent_college_id).values('entity_reference','name','id','published','country_id')
                parent_college_id=parent_inst[0]['entity_reference']
                country_id = parent_inst[0]['country_id']
            redirect_alias = UrlAlias.objects.filter(source = f"college/{parent_inst[0].get('id')}").values('alias')
            if country_id>1:
                college_link = f"https://studyabroad.careers360.com/{redirect_alias[0]['alias']}"
            else:
                college_link = f"https://www.careers360.com/{redirect_alias[0]['alias']}"
            context = {
                "parent_institution_name":parent_inst[0].get('name'),
                "parent_link":college_link if parent_inst[0].get('published') == "published" else None
            }
            return context
        return None

class AffiliatedCollegeDetailSerializer(serializers.ModelSerializer):
    """
    Affiliated College Serializer
    """
    course_count = serializers.SerializerMethodField()
    college_url = serializers.SerializerMethodField()
    ownership = serializers.SerializerMethodField()
    rank = serializers.SerializerMethodField()
    class Meta:
        model = College
        fields = ["id","name","short_name","ownership","course_count","rank","college_url"]

    def get_course_count(self, obj):
        count_courses = CollegeCourse.objects.filter(college=obj.id,published="published",status=1).count()
        return count_courses
    
    def get_ownership(self, obj):
        ownership_wiki = {
            1 : "Public/Government",
            2 : "Private"
        }
        context={
            'ownership_id':obj.ownership,
            'ownership_string':ownership_wiki[obj.ownership]
        }
        return context

    def get_rank(self,obj):
        if obj.popular_stream:
            stream = obj.popular_stream
        else:
            course = CollegeCourse.objects.filter(college_id=obj.id,published='published',status=1).values("degree_domain").annotate(count=Count(id))
            course = course.order_by('count').first()
            stream = course['degree_domain']
        rank_ids = Ranking.objects.filter(ranking_authority='NIRF',ranking_entity='Stream Wise Colleges',ranking_stream=stream)
        rank_ids = rank_ids.values_list('id',flat=True)
        rank = RankingUploadList.objects.filter(college_id=obj.id,ranking_id__in=Subquery(rank_ids)).order_by('-ranking__year')
        
        if rank:
            return rank[0].overall_rank
        return None

    def get_college_url(self,obj):
        college_url = url_helper.college_url(obj.id)
        course_url = college_url + '/courses'
        context = {
            'college_url':college_url,
            'course_url':course_url
        }
        return context

class FeesBifurcationSerializer(serializers.ModelSerializer):
    """
    Fees Bifurcation  Serializer
    """

    class Meta:
        model = FeesBifurcation
        fields = "__all__"

class CollegeAdmissionDetailsSerializer(serializers.ModelSerializer):
    """
    Details Regarding College Application
    """
    # admission_process = serializers.SerializerMethodField()
    class Meta:
        model = College
        # model = CollegeAdmissionDetails
        # college
    #     fields = ['id','admission_process']
    # def get_admission_process(self, obj):
    #     data = CollegeAdmissionDetails.objects.filter()

class CollegeCourseoverviewSerializer(serializers.ModelSerializer):
    """
    College course serializer for overview page
    """
    fees_details = serializers.SerializerMethodField()
    exam_name_link = serializers.SerializerMethodField()
    study_mode_definitions = serializers.SerializerMethodField()
    course_name_url = serializers.SerializerMethodField()
    course_duration = serializers.SerializerMethodField()

    class Meta:
        model = CollegeCourse
        fields = ["id","exam_name_link","fees_details","exam","course_duration","course_name_url","study_mode_definitions","brochure_pdf_path","approved_intake"]

    def get_course_name_url(self,obj):
        course_url = url_helper.course_url(course_id=obj.id,college_id=obj.college_id)
        context = {
            'course_url':course_url,
            'course_name':obj.course_name
        }
        return context

    def get_course_duration(self, obj):
        duration = {}
        if obj.course_duration >= 12:
            duration['duration'] = round(obj.course_duration/12)
            duration['type'] = 'Years'
            if duration["duration"] == 1:
                duration['type'] = 'Year'
        else: 
            duration['duration'] = obj.course_duration
            duration['type'] = 'Months'

        return duration
        
    
    def get_study_mode_definitions(self,obj):
        study_mode_wiki = {
            1 : "Part time",
            2 : "Full time",
            3 : "Distance",
            4 : "Online",
        }
        context={
            'study_mode_id':obj.study_mode,
            'study_mode_string':study_mode_wiki[obj.study_mode] if obj.study_mode else None
        }

        return context

    def get_fees_details(self, obj):
        fees = FeesBifurcation.objects.filter(college_course_id=obj.id,category='gn').order_by("-id").first()
        if fees is not None:
            return fees.total_fees
        else:
            return 0
    
    def get_exam_name_link(self,obj):
        exams_accepted = CollegeCourseExam.objects.filter(collegecourse_id=obj.id).values('exam_id')
        temp_exams_list = Exam.objects.filter(Q(id__in=Subquery(exams_accepted))).values('id','parent_exam_id','exam_short_name','exam_name','type_of_exam','domain__old_domain_name','domain','status')
        exams_to_be_shown = []
        context = []
        for exam in temp_exams_list:
            if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
                exams_to_be_shown.append(exam)
            elif exam['type_of_exam'] == '':
                parent_exam = Exam.objects.filter(id=exam.get('parent_exam_id'),status='published').values('id','parent_exam_id','exam_short_name','exam_name','type_of_exam','domain__old_domain_name','domain','status')
                if parent_exam[0] not in exams_to_be_shown:
                    exams_to_be_shown.append(parent_exam[0])

        for one_exam in exams_to_be_shown:
            exam_id = one_exam.get('id')
            domain_name = one_exam.get('domain__old_domain_name')
            exam_url = url_helper.exam_url(exam_id=exam_id,domain_name=domain_name)
            exam_specifications = {
                'redirection_link': exam_url,
                'exam_name':one_exam.get('exam_name'),
                'exam_short_name':one_exam.get('exam_short_name')
            }
            context.append(exam_specifications)
        return context


class CollegeCourseSerializer(CustomSerializer):
    """
    College Courses Serializer
    """
    fees_details = serializers.SerializerMethodField()
    college_admin_details = serializers.SerializerMethodField()
    
    class Meta:
        model = CollegeCourse
        fields = '__all__'
        extra_fields = ['college_admin_details','fees_details']

    def get_fees_details(self, obj):
        fees = FeesBifurcation.objects.filter(college_course_id=obj.id)
        serializer = FeesBifurcationSerializer(fees,many=True)
        return serializer.data

    def get_college_admin_details(self, obj):
        admin_detail = CollegeAdmissionDetails.objects.filter(college_id = obj.college_id).values_list('admission_process')
        return admin_detail
    
class CollegeCourseListingSerializer(serializers.ModelSerializer):
    """
    College Courses Serializer
    """
    total_fees = serializers.SerializerMethodField()
    course_url = serializers.SerializerMethodField()
    fees_category = serializers.CharField(default="gn")
    currency = serializers.SerializerMethodField()
    exam_accepted = serializers.SerializerMethodField()
    mode = serializers.SerializerMethodField()
    duration = serializers.SerializerMethodField()
    college_name = serializers.SerializerMethodField()
    credential = serializers.SerializerMethodField()
    class Meta:
        model = CollegeCourse
        fields = ['id','college_id','course_name','course_url','college_name','mode','credential','duration','approved_intake','currency','total_fees','fees_category','exam_accepted']

    def get_total_fees(self, obj):
        if obj.credential == 2:
            fees = ProgrammeCertificate.objects.values_list('course_price',flat=True).get(course_id=obj.id)
            fees = int(fees or 0)
        else:
            fees = FeesBifurcation.objects.values_list('total_fees',flat=True).filter(college_course_id=obj.id,category="gn").first()

            if not fees:
                fees = 0
        return fees

    def get_currency(self, obj):
        if obj.credential == 2:
            currency = ProgrammeCertificate.objects.values_list('course_currency',flat=True).get(course_id=obj.id)
        else:
            currency = "INR"
        
        return currency

    def get_exam_accepted(self, obj):
        exam_college = CollegeCourseExam.objects.filter(collegecourse_id = obj.id).values('exam_id')
        exam_name = Exam.objects.filter(id__in=Subquery(exam_college)).values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
        exam_final = []
        for exam in exam_name:
            if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
                exam_final.append(exam)
            elif exam['type_of_exam'] == "":
                parent_exam = Exam.objects.filter(id=exam['parent_exam_id'],status='published').values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
                if parent_exam[0] not in exam_final:
                    exam_final.append(parent_exam[0])
        exam_accepted = []
        for i in exam_final:
            temp = {}
            exam_id = i['id']
            url_domain = i['domain__old_domain_name']
            temp["exam_id"] = i['id']
            temp["exam_short_name"] = i['exam_short_name']
            temp["exam_full_name"] = i['exam_name']
            temp["exam_url"] = url_helper.exam_url(exam_id,url_domain)
            if i['exam_short_name']=="":
                temp["exam_short_name"]=None
            exam_accepted.append(temp)
        
        return exam_accepted

    def get_mode(self, obj):
        mode = []
        temp = {}
        if obj.credential != 2:
            study_mode = obj.study_mode
            temp['study_mode_id'] = study_mode
            
            if study_mode == 1:
                temp['study_mode_value'] = "Part Time"
            elif study_mode == 2:
                temp['study_mode_value'] = "Full Time"
            elif study_mode == 3:
                temp['study_mode_value'] = "Distance"
            elif study_mode == 4:
                temp['study_mode_value'] = "Online"
            
            mode.append(temp)

        if obj.credential == 2:
            study_mode = CourseStudyMode.objects.values_list('mode',flat=True).filter(course_id=obj.id,status=1)
            for i in study_mode:
                temp = {}
                temp['study_mode_id'] = i
                if i == 1:
                    temp['study_mode_value'] = "Part Time"
                elif i == 2:
                    temp['study_mode_value'] = "Full Time"
                elif i == 3:
                    temp['study_mode_value'] = "Distance"
                elif i == 4:
                    temp['study_mode_value'] = "Online"
                mode.append(temp)
        return mode
    
    def get_duration(self, obj):
        duration = {}
        if obj.course_duration >= 12:
            duration['duration'] = round(obj.course_duration/12)
            duration['type'] = 'Years'
            if duration["duration"] == 1:
                duration['type'] = 'Year'
        else: 
            duration['duration'] = obj.course_duration
            duration['type'] = 'Months'
        if obj.credential == 2:
            type = ProgrammeCertificate.objects.values_list('program_duration_type',flat=True).get(course_id=obj.id)
            duration['duration'] = obj.course_duration
            if type == 0:
                duration['type'] = "Hours" 
            elif type == 1:
                duration['type'] = "Days"
            elif type == 2:
                duration['type'] = "Weeks"
            elif type == 3:
                duration['type'] = "Months"

        return duration
    
    def get_college_name(self, obj):
        college = College.objects.filter(id=obj.college_id).values("name","short_name")[0]
        college['url']=url_helper.college_url(obj.college_id)
        return college
    
    def get_course_url(self, obj):
        url = url_helper.course_url(obj.id,obj.college_id)
        if obj.credential == 2:
            url = url_helper.certificate_url(obj.id,obj.college_id)
        return url

    def get_credential(self,obj):
        i = obj.credential
        if i==0:
            cred = "Degree"
        elif i==1:
            cred = "Diploma"
        elif i==2:
            cred = "Certificate"
        else:
            cred = None
        return cred

class OtherCampusesSerializer(serializers.ModelSerializer):
    """
    Other Campuses Serializer
    """
    urls = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    logo = serializers.SerializerMethodField()
    college_category=serializers.SerializerMethodField()
    class Meta:
        model = College
        fields = ['id','name','location','urls','logo','type_of_entity','college_category']
    

    
    def get_urls(self, obj):
        menu_urls = CollegeAdmissionDetails.objects.filter(college=obj.id)
        temp = {}
        temp['overview'] = url_helper.college_url(obj.id)
        if menu_urls.filter((Q(cutoffs__isnull=False) & ~Q(cutoffs='')) & Q(ctf_status=1)) or CPCutoffFinal.objects.filter(college_id=obj.id).exists():
            temp['cut-off'] = UrlAlias.objects.filter(source='college/'+ str(obj.id) +'/cutoff', alias__isnull=False).first().alias
        else:
            temp['cut-off'] = None
        if menu_urls.filter((Q(placements__isnull=False) & ~Q(placements='')) & Q(plc_status=1)).exists():
            temp['placements'] = UrlAlias.objects.filter(source=f'college/{obj.id}/placement',alias__isnull=False).first().alias
        else:
            temp['placements'] = None
        if menu_urls.filter((Q(admission_process__isnull=False) & ~Q(admission_process='')) & Q(adm_status=1)).exists():
            temp['admissions'] = UrlAlias.objects.filter(source=f'college/{obj.id}/admission',alias__isnull=False).first().alias
        else:
            temp['admissions'] = None
        if CollegeCourse.objects.filter(college=obj.id,published='published',status=1).exists():
            college_courses = CollegeCourse.objects.filter(college=obj.id)
            if college_courses.exists():
                temp['courses_fees'] = UrlAlias.objects.filter(source=f'college/{obj.id}/courses',alias__isnull=False).first().alias
        else:
            temp['courses_fees'] = None
        
        if CollegeReview.objects.filter(college_id=obj.id,status=1).exists():
           temp['reviews'] = UrlAlias.objects.filter(source=f'college/{obj.id}/review-listing',alias__isnull=False).first().alias
        else:
            temp['reviews'] = None
        

        return temp

    def get_location(self, obj):
        loc = Location.objects.values_list("loc_string",flat=True).get(id=obj.location_id)
        return loc

    def get_logo(self, obj):
        college_logo = SocialMediaGallary.objects.filter(college_id=obj.id)
        if college_logo:
            return f'{settings.CDN_MEDIA_DIR}{college_logo[0].logo}'
        else:
            return None
        
    def get_college_category(self,obj):
        college_id=College.objects.get(id=obj.id)  
        if college_id.relate_to:    
            college_category_type=RelateTo.objects.get(id=college_id.relate_to)    
            print(college_category_type.relate_to)
        else:
            return None

        return college_category_type.relate_to
    
    
class OtherSubCollegesCampusesSerializer(serializers.ModelSerializer):
    """
    Other Campuses Serializer
    """
    urls = serializers.SerializerMethodField()
    location = serializers.SerializerMethodField()
    logo = serializers.SerializerMethodField()
    class Meta:
        model = College
        fields = ['id','name','location','urls','logo','type_of_entity',]
    

    
    def get_urls(self, obj):
        menu_urls = CollegeAdmissionDetails.objects.filter(college=obj.id)
        temp = {}
        temp['overview'] = url_helper.college_url(obj.id)
        if menu_urls.filter((Q(cutoffs__isnull=False) & ~Q(cutoffs='')) & Q(ctf_status=1)) or CPCutoffFinal.objects.filter(college_id=obj.id).exists():
            temp['cut-off'] = UrlAlias.objects.filter(source='college/'+ str(obj.id) +'/cutoff', alias__isnull=False).first().alias
        else:
            temp['cut-off'] = None
        if menu_urls.filter((Q(placements__isnull=False) & ~Q(placements='')) & Q(plc_status=1)).exists():
            temp['placements'] = UrlAlias.objects.filter(source=f'college/{obj.id}/placement',alias__isnull=False).first().alias
        else:
            temp['placements'] = None
        if menu_urls.filter((Q(admission_process__isnull=False) & ~Q(admission_process='')) & Q(adm_status=1)).exists():
            temp['admissions'] = UrlAlias.objects.filter(source=f'college/{obj.id}/admission',alias__isnull=False).first().alias
        else:
            temp['admissions'] = None
        if CollegeCourse.objects.filter(college=obj.id,published='published',status=1).exists():
            college_courses = CollegeCourse.objects.filter(college=obj.id)
            if college_courses.exists():
                temp['courses_fees'] = UrlAlias.objects.filter(source=f'college/{obj.id}/courses',alias__isnull=False).first().alias
        else:
            temp['courses_fees'] = None
        
        if CollegeReview.objects.filter(college_id=obj.id,status=1).exists():
           temp['reviews'] = UrlAlias.objects.filter(source=f'college/{obj.id}/review-listing',alias__isnull=False).first().alias
        else:
            temp['reviews'] = None
        

        return temp

    def get_location(self, obj):
        loc = Location.objects.values_list("loc_string",flat=True).get(id=obj.location_id)
        return loc

    def get_logo(self, obj):
        college_logo = SocialMediaGallary.objects.filter(college_id=obj.id)
        if college_logo:
            return f'{settings.CDN_MEDIA_DIR}{college_logo[0].logo}'
        else:
            return None
    
    

class CollegesSerializer(serializers.ModelSerializer):
    """
    Other Campuses Serializer
    """
    urls = serializers.SerializerMethodField()
    brochure_count = serializers.SerializerMethodField()
    logo = serializers.SerializerMethodField()
    class Meta:
        model = College
        fields = ['id','name','brochure_count','urls','logo']
    
    def get_urls(self, obj):
        
        menu_urls = CollegeAdmissionDetails.objects.filter(college=obj.id)
        temp = {}
        temp['overview'] = url_helper.college_url(obj.id)
        if menu_urls.filter((Q(cutoffs__isnull=False) & ~Q(cutoffs='')) & Q(ctf_status=1)) or CPCutoffFinal.objects.filter(college_id=obj.id).exists():
            temp['cut-off'] = UrlAlias.objects.filter(source='college/'+ str(obj.id) +'/cutoff', alias__isnull=False).first().alias
        else:
            temp['cut-off'] = None
        if menu_urls.filter((Q(placements__isnull=False) & ~Q(placements='')) & Q(plc_status=1)).exists():
            temp['placements'] = UrlAlias.objects.filter(source=f'college/{obj.id}/placement',alias__isnull=False).first().alias
        else:
            temp['placements'] = None
        if menu_urls.filter((Q(admission_process__isnull=False) & ~Q(admission_process='')) & Q(adm_status=1)).exists():
            temp['admissions'] = UrlAlias.objects.filter(source=f'college/{obj.id}/admission',alias__isnull=False).first().alias
        else:
            temp['admissions'] = None
        if CollegeCourse.objects.filter(college=obj.id,published='published',status=1).exists():
            college_courses = CollegeCourse.objects.filter(college=obj.id)
            if college_courses.exists():
                temp['courses_fees'] = UrlAlias.objects.filter(source=f'college/{obj.id}/courses',alias__isnull=False).first().alias
        else:
            temp['courses_fees'] = None
        
        if CollegeReview.objects.filter(college_id=obj.id,status=1).exists():
           temp['reviews'] = UrlAlias.objects.filter(source=f'college/{obj.id}/review-listing',alias__isnull=False).first().alias
        else:
            temp['reviews'] = None

        return temp

    def get_brochure_count(self, obj):
        courses = CollegeCourse.objects.filter(college_id=obj.id,degree_domain=self.context,published='published',status=1).values('id')
        ctas = CollegeExamCtaSlice.objects.filter(action='download-brochure',college_course_id__in=Subquery(courses)).values('id')
        counts = CollegeExamCtaEntitiesSlice.objects.filter(entity_type = 'college',college_exam_cta_id__in=Subquery(ctas)).values('entity_id').annotate(count = Count('entity_id'))
        if counts:
            return counts[0]['count']
        else:
            return 0
    
    def get_logo(self, obj):
        college_logo = SocialMediaGallary.objects.filter(college_id=obj.id)
        if college_logo:
            return f'{settings.CDN_MEDIA_DIR}{college_logo[0].logo}'
        else:
            return None


class RecommendedCollegeManagerSerializer(serializers.ModelSerializer):
    """
    Recommendation manager for colle
    """
    class Meta:
        model = RecommendedCollegeManager
        fields = "__all__"


class CollegeCourseDomainsSerializer(serializers.ModelSerializer):
    """
    Courses Domain for College Serializer
    """
    class Meta:
        model  = CollegeCourseDomains
        fields = "__all__"


class CollegeDataSerializer(serializers.ModelSerializer):
    """
    College Data Serializer
    """
    class Meta:
        model = CollegeData
        fields = "__all__"


class CollegeAccrediationApprovalSerializer(serializers.ModelSerializer):
    """
    Accrediation Approval for College Serializer
    """
    class Meta:
        model = CollegeAccrediationApproval
        fields = "__all__"





class CollegeApplicationSerializer(serializers.ModelSerializer):
    """
    College Application Serializer
    """
    class Meta:
        model = CollegeApplication
        fields = "__all__"


class CollegeApplicationModeTypeDateSerializer(serializers.ModelSerializer):
    """
    College application Mode Type Serializer
    """
    class Meta:
        model = CollegeApplicationModeTypeDate
        fields = "__all__"


class CollegeApprovalNaccLogSerializer(serializers.ModelSerializer):
    """
    College Approvals by NAAC log Serializer
    """
    class Meta:
        model = CollegeApprovalNaccLog
        fields = "__all__"


class CollegeApprovalStatSerializer(serializers.ModelSerializer):
    """
    Approvals Received by College Serializer
    """
    class Meta:
        model = CollegeApprovalStat
        fields = "__all__"


class CollegeCompareSerializer(serializers.ModelSerializer):
    """
    Comparing College Serializer
    """
    class Meta:
        model = CollegeCompare
        fields = "__all__"


class CollegeContactsSerializer(serializers.ModelSerializer):
    """
    Contact Details of Colleges Serializer
    """
    class Meta:
        model = CollegeContacts
        fields = "__all__"


class OriginalCourseFeeDurationSerializer(serializers.ModelSerializer):
    """
    Course Fee Duration Serializer
    """
    class Meta:
        model = OriginalCourseFeeDuration
        fields = "__all__"



class OriginalCourseFeeAmountTypeSerializer(serializers.ModelSerializer):
    """
    Course Fee Amount Type Serializer
    """
    class Meta:
        model = OriginalCourseFeeAmountType
        fields = "__all__"


class CollegeCourseFeeFeesTypeSerializer(serializers.ModelSerializer):
    """
    College Cource Fees Fee Type Serializer
    """
    class Meta:
        model = CollegeCourseFeeFeesType
        fields = "__all__"


class CollgeCourseFeeTypeSerializer(serializers.ModelSerializer):
    """
    College Course Fee Types present Serializer
    """
    class Meta:
        model = CollgeCourseFeeType
        fields = "__all__"


class ExamArticleMappingSerializer(serializers.ModelSerializer):
    """
    Links for each exam
    """
    detail_about_id_name = serializers.SerializerMethodField()
    class Meta:
        model = ExamArticleMapping
        fields = ("article_mapped","detail_about_id_name")

    def get_detail_about_id_name(self, obj):
        detail_about_id_name = ExamDetails.objects.filter(id=obj.details_about_id).values('name')
        return detail_about_id_name

class CollegeExamSerializer(serializers.ModelSerializer):
    """
    Accepted Exams for each College
    """
    exam_url = serializers.SerializerMethodField()
    exam_links = serializers.SerializerMethodField()
    exam_date = serializers.SerializerMethodField()
    latest_dated_exam = serializers.SerializerMethodField()
    class Meta:
        model = Exam
        fields = ("exam_name","exam_short_name","exam_url","exam_date","exam_links","latest_dated_exam","id")
    
    def get_exam_url(self, obj):
        
        domain = obj.domain.old_domain_name
        url = url_helper.exam_url(obj.id,domain)
            
        return url
    
    def get_exam_links(self, obj):    
        exam = Exam.objects.filter(super_parent_id=obj.id,type_of_exam='exam',closing_status=0).exclude(instance_id=0).order_by('-instance_id').values_list('id',flat=True)
        if exam:
            articles_mapped = ExamArticleMapping.objects.filter(exam_id=exam[0]).exclude(article_mapped=None).order_by('attop').values('details_about__name','article_mapped')
        else:
            articles_mapped=None
        return list(articles_mapped)

    def get_exam_date(self, obj):
        exam = Exam.objects.filter(super_parent_id=obj.id,closing_status=0).exclude(instance_id=0).order_by('-instance_id').values_list('id',flat=True)
        exam_date = ExamDates.objects.filter(exam_id__in=Subquery(exam)).values("date_type","start_date","end_date","mode","date_name")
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
        mini = latest.index(min(latest)) if latest else None
        if mini:
            exam_date = exam_date[mini]
            if actual[mini] < 0:
                exam_date = None
            if not exam_date:       
                exam_date = None
        else:
            exam_date=None
        return exam_date
    
    def get_latest_dated_exam(self, obj):
        exam_date = self.get_exam_date(obj)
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

class CollegeGallerySerializer(serializers.ModelSerializer):
    """
    Media paths for each category of images
    """
    sub_category = serializers.CharField(source="catagory")
    category = serializers.CharField(default="photo")
    media_path = serializers.SerializerMethodField()
    class Meta:
        model = CollegeMedia
        fields = ["id","category","sub_category","media_path","caption"]
    
    def get_media_path(self, obj):
        if re.search('^/static/media/', str(obj['media_path'])):
            path = f"{settings.CDN_MEDIA_DIR}{str(obj['media_path']).replace('/static/media/','',1)}"
        else:
            path = f"{settings.CDN_MEDIA_DIR}{str(obj['media_path'])}"
        return path
    
class SocialVideoUrlSerializer(serializers.ModelSerializer):
    """
    Media paths for each category of videos
    """
    sub_category = serializers.CharField(source="social_media_name")
    category = serializers.CharField(default="video")
    class Meta:
        model = SocialVideoUrl
        fields = ["id","category","sub_category","video_url","caption"]


class OfflineCourseSerializer(serializers.ModelSerializer):
    """
    Course Detail for offline degree
    """
    quick_facts = serializers.SerializerMethodField()
    header = serializers.SerializerMethodField()
    fees_details = serializers.SerializerMethodField()
    exam_acceped = serializers.SerializerMethodField()
    course_details = serializers.SerializerMethodField()
    important_dates = serializers.SerializerMethodField()

    class Meta:
        model = CollegeCourse
        fields = ["id","header","course_name","quick_facts","fees_details","exam_acceped","important_dates","course_details","admission_procedure","eligibility_criteria"]
    
    def get_header(self, obj):
        college_id = obj.college_id
        name = obj.college.name
        short_name = obj.college.short_name
        url = url_helper.college_url(college_id)
        college_keyword = Keywords.objects.filter(entity_id=obj.college_id,entity_type = 'college').values_list('id',flat=True)
        question_keyword = QuestionKeyword.objects.filter(keyword__in=college_keyword).values_list('question',flat=True)
        question_vals_count = Question.objects.filter(id__in=question_keyword,status='Published',answer_count__gte=1).count()
        review = CollegeReview.objects.filter(college_id=obj.college_id,status=1).order_by('-added_on')
        if review:
            overall_rating = review.aggregate(Avg('overall_rating'))['overall_rating__avg']/20
        else: 
            overall_rating=None
        
        try:
            college_logo = f'{settings.CDN_MEDIA_DIR}{SocialMediaGallary.objects.get(college_id=obj.college_id).logo}'
        except Exception as e:
            college_logo=None

        context = {
            'course_name': obj.course_name,
            'college_name': name,
            'college_short_name': short_name,
            'college_url':url,
            'location': obj.college.location.loc_string,
            'qna_count':question_vals_count,
            'overall_rating':round(overall_rating,1),
            'review_count':review.count(),
            'college_logo' : college_logo,
            'entity_data':{'entity_id':college_id}
        }
        return context

    def get_quick_facts(self, obj):
        context = {}
        try:
            fees = FeesBifurcation.objects.values_list('total_fees',flat=True).get(college_course_id=obj.id,category="gn")
        except FeesBifurcation.DoesNotExist:
            fees = None

        exam_college = CollegeCourseExam.objects.filter(collegecourse_id = obj.id).values('exam_id')
        exam_name = Exam.objects.filter(id__in=Subquery(exam_college)).values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
        exam_final = []
        for exam in exam_name:
            if exam['type_of_exam'] == 'Exam' and exam['status'] == 'published':
                exam_final.append(exam)
            elif exam['type_of_exam'] == "":
                parent_exam = Exam.objects.filter(id=exam['parent_exam_id'],status='published').values('status','id','type_of_exam','parent_exam_id','exam_short_name',"exam_name","domain_id","domain__old_domain_name")
                if parent_exam[0] not in exam_final:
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
        approved = CourseApprovalAccrediation.objects.filter(course_id=obj.id,status='published').values('value')
        if approved:
            approved_by = ApprovalAccrediation.objects.filter(id__in=Subquery(approved)).values("short_name","full_name").exclude(id=19)
        else:
            approved_by=None
        context = {
            "total_fees" : fees,
            "exams" : exam_accepted,
            "seats" : obj.approved_intake,
            "approval": approved_by
        }
        return context

    def get_fees_details(self, obj):
        category_wiki = {
            'gn' : "General",
            'obc' : "OBC",
            'oc' : "OC",
            'st' : "ST",
            'sc' : "SC",
            'mq' : "MQ",
            'nq' : "NQ"
        }
        fees = FeesBifurcation.objects.filter(college_course_id=obj.id).values('total_fees','category')
        for i in fees:
            i['category'] = category_wiki[i['category']]

        return fees

    def get_exam_acceped(self, obj):
        exam_data = CollegeCourseExam.objects.filter(collegecourse_id=obj.id).values_list('exam_id').distinct()
        exam_data = Exam.objects.filter(id__in=exam_data)
        exams_to_be_shown = []
        for i in exam_data:
            if i.type_of_exam == 'Exam' and i.status == 'published':
                exams_to_be_shown.append(i)
            elif i.type_of_exam == '':
                parent_exam = Exam.objects.filter(id=i.parent_exam_id,status='published')
                if parent_exam[0] not in exams_to_be_shown:
                    exams_to_be_shown.append(parent_exam[0])
        serializer = CollegeExamSerializer(exams_to_be_shown, many=True)		
        serializer_data = sorted(serializer.data, key=lambda k: k['latest_dated_exam'])
        return serializer_data

    def get_important_dates(self, obj):
        exam_data = CollegeCourseExam.objects.filter(collegecourse_id=obj.id).values_list('exam_id').distinct()
        exam_data = Exam.objects.filter(id__in=exam_data)
        exams_to_be_shown = []
        for i in exam_data:
            if i.type_of_exam == 'Exam' and i.status == 'published':
                exams_to_be_shown.append(i)
            else:
                parent_exam = Exam.objects.filter(id=i.parent_exam_id,status='published')
                if parent_exam[0] not in exams_to_be_shown:
                    exams_to_be_shown.append(parent_exam[0])
        important_dates = []
        for i in exams_to_be_shown:
            dates = self.get_dates(i)
            important_dates.append(dates)
        return important_dates
    
    def get_dates(self, exam_obj):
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

    def get_course_details(self, obj):
        study_mode_wiki = {
            1 : "Part time",
            2 : "Full time",
            3 : "Distance",
            4 : "Online",
        }

        duration = {}
        if obj.course_duration >= 12:
            duration['duration'] = round(obj.course_duration/12)
            duration['type'] = 'Years'
            if duration["duration"] == 1:
                duration['type'] = 'Year'
        else: 
            duration['duration'] = obj.course_duration
            duration['type'] = 'Months'

        offered = obj.degree_offered_college_id
        if offered:
            offered = College.objects.values_list('name',flat=True).get(id=offered)
        context={
            'study_mode_id':obj.study_mode,
            'study_mode_string':study_mode_wiki[obj.study_mode],
            'duration' : duration['duration'],
            'duration_type' : duration['type'],
            'offered_by' : offered,
            'course_details' : obj.course_details
        }
        return context


class OnlineCourseSerializer(serializers.ModelSerializer):
    """
    Course Detail for online degree
    """
    highlights = serializers.SerializerMethodField()
    header = serializers.SerializerMethodField()
    fees_details = serializers.SerializerMethodField()
    course_details = serializers.SerializerMethodField()
    syllabus = serializers.SerializerMethodField()
    evaluation_process = serializers.SerializerMethodField()
    admission = serializers.SerializerMethodField()
    expert_review = serializers.SerializerMethodField()

    class Meta:
        model = CollegeCourse
        fields = ["id","header","course_name","highlights","fees_details","course_details","syllabus","eligibility_criteria","evaluation_process","admission","expert_review"]
    
    def get_header(self, obj):
        college_id = obj.college_id
        name = obj.college.name
        short_name = obj.college.short_name
        url = url_helper.college_url(college_id)
        college_keyword = Keywords.objects.filter(entity_id=obj.college_id,entity_type = 'college').values_list('id',flat=True)
        question_keyword = QuestionKeyword.objects.filter(keyword__in=college_keyword).values_list('question',flat=True)
        question_vals_count = Question.objects.filter(id__in=question_keyword,status='Published',answer_count__gte=1).count()
        review = CollegeReview.objects.filter(college_id=obj.college_id,status=1).order_by('-added_on')
        if review:
            overall_rating = review.aggregate(Avg('overall_rating'))['overall_rating__avg']/20
        else: 
            overall_rating=None

        try:
            college_logo = f'{settings.CDN_MEDIA_DIR}{SocialMediaGallary.objects.get(college_id=obj.college_id).logo}'
        except Exception as e:
            college_logo=None

        approved = CourseApprovalAccrediation.objects.filter(course_id=obj.id,status='published').values('value')
        approved_by = ApprovalAccrediation.objects.filter(id__in=Subquery(approved)).values("short_name","full_name").exclude(id=19)
        duration = {}
        if obj.course_duration >= 12:
            duration['duration'] = round(obj.course_duration/12)
            duration['duration_type'] = 'Years'
            if duration["duration"] == 1:
                duration['duration_type'] = 'Year'
        else: 
            duration['duration'] = obj.course_duration
            duration['duration_type'] = 'Months'
        
        context = {
            'course_name': obj.course_name,
            'college_name': name,
            'college_short_name': short_name,
            'college_url':url,
            'location': obj.college.location.loc_string,
            'qna_count':question_vals_count,
            'overall_rating':round(int(overall_rating),1) if overall_rating else None,
            'review_count':review.count(),
            'college_logo' : college_logo,
            'approved_by': approved_by,
            'duration': duration
        }
        return context

    def get_highlights(self, obj):
        context = {}
        approved = CourseApprovalAccrediation.objects.filter(course_id=obj.id,status='published').values('value')
        approved_by = ApprovalAccrediation.objects.filter(id__in=Subquery(approved)).values("short_name","full_name").exclude(id=19)
        study_mode_wiki = {
            1 : "Part time",
            2 : "Full time",
            3 : "Distance",
            4 : "Online",
        }

        duration = {}
        if obj.course_duration >= 12:
            duration['duration'] = round(obj.course_duration/12)
            duration['duration_type'] = 'Years'
            if duration["duration"] == 1:
                duration['duration_type'] = 'Year'
        else: 
            duration['duration'] = obj.course_duration
            duration['duration_type'] = 'Months'

        context = {
            'approved_by': approved_by,
            'study_mode_id':obj.study_mode,
            'study_mode_string':study_mode_wiki[obj.study_mode],
            'duration' : duration['duration'],
            'duration_type' : duration['duration_type'],
        }
        return context

    def get_fees_details(self, obj):
        category_wiki = {
            'gn' : "General",
            'obc' : "OBC",
            'oc' : "OC",
            'st' : "ST",
            'sc' : "SC",
            'mq' : "MQ",
            'nq' : "NQ"
        }
        fees = FeesBifurcation.objects.filter(college_course_id=obj.id).values('total_fees','category')
        for i in fees:
            i['category'] = category_wiki[i['category']]

        return list(fees)
 
    def get_course_details(self, obj):
        offering = ProgrammeOffering.objects.filter(course_id=obj.id,status=1).values("offerings_id","offerings__name").distinct()
        context={
            'offered_by' : offering,
            'course_details' : obj.course_details
        }
        return context
    
    def get_admission(self, obj):
        form = CourseApplication.objects.filter(course_id=obj.id).values_list('application_detail',flat=True)
        details = obj.admission_procedure
        if details == "":
            details = None

        form = form[0] if form else None
        if form == "":
            form = None

        if not form and not details:
            return None

        context = {
            'procedure' : details,
            'application_form' : form
        }
        return context

    def get_syllabus(self, obj):
        gen_details = ProgrammeCertificate.objects.values_list('syllabus_gn_details',flat=True).get(course_id=obj.id)
        if gen_details == "":
            gen_details = None
        syllabus_details = ProgrammeCurriculum.objects.filter(course_id=obj.id).values('title','topic','details')
        context = {
            'gen_details' : gen_details,
            'syllabus_details' : syllabus_details
        }
        return context
    
    def get_evaluation_process(self, obj):
        details = ProgrammeCertificate.objects.values_list('exam_details',flat=True).get(course_id=obj.id)
        return details

    def get_expert_review(self, obj):
        article = ArticleEntities.objects.filter(entity_id=obj.id,relate_to='institute',sub_entity_type='course').values_list('article_id',flat=True)
        if article:
            details = Article.objects.filter(id=article[0],alias_type='courses-certifications',status='published').values_list('story',flat=True)
            if details:
                context= {
                    'details' : details[0],
                    'url' : url_helper.article_url(article[0])
                }
            else:
                return None
        else:
            return None
        return context
    
class CertificateCourseSerializer(serializers.ModelSerializer):
    """
    Course Detail for Certifications
    """
    header = serializers.SerializerMethodField()
    quick_facts = serializers.SerializerMethodField()
    course_overview = serializers.SerializerMethodField()
    admission = serializers.SerializerMethodField()
    programme_offering = serializers.SerializerMethodField()
    certificate_details = serializers.SerializerMethodField()
    eligibility_criteria = serializers.SerializerMethodField()
    syllabus = serializers.SerializerMethodField()
    for_who_details = serializers.SerializerMethodField()
    learning_details = serializers.SerializerMethodField()
    instructors = serializers.SerializerMethodField()
    expert_review = serializers.SerializerMethodField()

    class Meta:
        model = ProgrammeCertificate
        fields = ["course_id","header","quick_facts","course_overview","course_highlight","programme_offering","certificate_details","eligibility_criteria","learning_details"\
                    ,"exam_details","for_who_details","admission","syllabus","scholarship_details","benefits","instructors","expert_review"]

    def get_header(self, obj):
        context = {}
        content_providers = ProgrammeContentProvider.objects.filter(course_id=obj.course_id,status=1).values('college_id','college__name').exclude(college_id=obj.course.college_id)
        provider_service = ProgrammeServiceProvider.objects.filter(course_id=obj.course_id,status=1).values('college_id','college__name').exclude(college_id=obj.course.college_id)
        
        main_provider = {
            'college_id' : obj.course.college_id,
            'college__name': obj.course.college.name,
            'college_short_name':obj.course.college.short_name,
            'url': url_helper.college_url(obj.course.college_id)
        }
        for i in content_providers:
            i['url'] = url_helper.college_url(i['college_id'])

        for i in provider_service:
            i['url'] = url_helper.college_url(i['college_id'])

        level_wiki = {
            1 : "Beginner",
            2 : "Intermediate",
            3 : "Expert"
        }
        if not obj.programme_level:
            level = None
        else:
            level = level_wiki[obj.programme_level]
        
        mode = []
        study_mode_wiki = {
            1 : "Part time",
            2 : "Full time",
            3 : "Distance",
            4 : "Online",
        }
        study_mode = CourseStudyMode.objects.values_list('mode',flat=True).filter(course_id=obj.course_id,status=1,mode__isnull=False)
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
        if not obj.course.course_duration:
            duration = None
        else:
            duration = {
                'duration':obj.course.course_duration,
                'duration_type':type_wiki[obj.program_duration_type]
            }

        context = {
            'course_name': obj.page_title,
            'main_provider': main_provider,
            'content_providers' : content_providers if content_providers else None,
            'service_providers' : provider_service if provider_service else None,
            'page_description' : obj.page_description if obj.page_description else None,
            'level' : level,
            'study_mode' : mode,
            'duration' : duration,
            'course_type': obj.course_type,
            'course_price': obj.course_price,
            'course_currency': obj.course_currency
        }
        return context


    def get_course_overview(self, obj):
        details = obj.course.course_details
        return details
    
    def get_admission(self, obj):
        form = CourseApplication.objects.filter(course_id=obj.course_id).values_list('application_detail',flat=True)
        details = obj.course.admission_procedure
        if details == "":
            details = None
        
        form = form[0] if form else None
        if form == "":
            form = None

        if not form and not details:
            return None

        context = {
            'procedure' : details,
            'application_form' : form if form else None
        }
        return context
    
    def get_for_who_details(self, obj):
        career_tags = ProgrammeCareers.objects.filter(status=1,course_id=obj.course_id).values('career_id','career__name')
        for i in career_tags:
            i['career_url'] = url_helper.career_url(i['career_id'])
        details = obj.job_details
        if details == "":
            details = None

        if not career_tags and not details:
            return None

        context = {
            'career_tags':career_tags if career_tags else None,
            'job_details': details
        }
        return context
    
    def get_learning_details(self, obj):
        skill_tags = ProgrammeSkills.objects.filter(status=1,course_id=obj.course_id).values('skill_id','skill__name')
        details = obj.learning_term_details
        if details == "":
            details = None

        if not skill_tags and not details:
            return None

        context = {
            'skill_tags':skill_tags,
            'learning_term_details': details
        }
        return context

    def get_eligibility_criteria(self, obj):
        details = obj.course.eligibility_criteria
        if details == "":
            details = None
        return details

    def get_programme_offering(self, obj):
        offering = ProgrammeOffering.objects.filter(course_id=obj.course_id,status=1).values("offerings_id","offerings__name").distinct()
        if not offering:
            return None
        return offering

    def get_certificate_details(self, obj):
        authority = CertificateProvidingAuthority.objects.filter(course_id=obj.course_id,status=1).values('college_id','college__name','college__short_name')
        for i in authority:
            i['url'] = url_helper.college_url(i['college_id'])
        context = {
            'certificate_fee_details' : obj.fee_detail,
            'availability' : obj.availability,
            'certificate_providing_authority' : authority,
            'certificate_fee' : obj.fee,
            'certificate_currency': obj.currency,
            'certificate_availability_detail': obj.availability_detail if obj.availability_detail else None 
        }
        return context
    
    def get_quick_facts(self,obj):
        language = ProgrammeInstructionMedium.objects.filter(course_id=obj.course_id,status=1).values('language_id','language__name')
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
        learning_mode = CourseLearningMode.objects.values_list('mode',flat=True).filter(course_id=obj.course_id,status=1)
        delivery_mode = ProgrammeModeOfDelivery.objects.values_list('mode',flat=True).filter(course_id=obj.course_id,status=1)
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
        
        if obj.class_frequency:
            frequency = frequency_wiki[obj.class_frequency]
        else:
            frequency = None

        if obj.course.learning_efforts_type:
            l = 'Hours per week'
        else:
            l = None
        
        context = {
            'medium_of_instruction' : language,
            'learning_mode' : mode_learn,
            'delivery_mode' : mode_delivery,
            'course_credits' : obj.course.course_credits,
            'class_frequency' : obj.class_frequency,
            'frequency_value' : frequency,
            'learning_efforts_type': l,
            'learning_efforts_start':obj.course.efforts_start,
            'learning_efforts_end':obj.course.efforts_end,
        }
        return context
    
    def get_syllabus(self, obj):
        gen_details = obj.syllabus_gn_details
        if gen_details == "":
            gen_details = None
        syllabus_details = ProgrammeCurriculum.objects.filter(course_id=obj.course_id).values('title','topic','details')
        context = {
            'gen_details' : gen_details,
            'syllabus_details' : syllabus_details
        }
        return context
    
    def get_instructors(self, obj):
        context = []
        instructors = CourseJob.objects.filter(course_id=obj.course_id).values("college_id","college__name")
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

    def get_expert_review(self, obj):
        article = ArticleEntities.objects.filter(entity_id=obj.course_id,relate_to='institute',sub_entity_type='course').values_list('article_id',flat=True)
        if article:
            details = Article.objects.filter(id=article[0],alias_type='courses-certifications',status='published').values_list('story',flat=True)
            if details:
                context= {
                    'details' : details[0],
                    'url' : url_helper.article_url(article[0])
                }
            else:
                return None
        else:
            return None
        return context
       
class CollegeExamCtaSerializer(serializers.ModelSerializer):
    """
    CTA for College Exam 
    """
    class Meta:
        model = CollegeExamCta
        fields = "__all__"


class CollegeExamCtaEntitiesSerializer(serializers.ModelSerializer):
    """
    Entities CTA for College Exam Serializer
    """
    class Meta:
        model = CollegeExamCtaEntities
        fields = "__all__"


class CollegeExamCtaUserStatsSerializer(serializers.ModelSerializer):
    """
    College Exam CTA for User W.r.t State Serializer
    """
    class Meta:
        model = CollegeExamCtaUserStats
        fields = "__all__"


class CollegeFacilitySerializer(serializers.ModelSerializer):
    """
    College Facility Serializer
    """
    facility_name = serializers.SerializerMethodField()

    class Meta:
        model = CollegeFacility
        fields = ["facility_name","description"]

    def get_facility_name(self,obj):
        facility_choice = {
            1: 'Boys Hostel',
            2: 'Girls Hostel',
            3: 'Classrooms',
            4: 'Wifi',
            5: 'Library',
            6: 'Laboratories',
            7: 'Moot Court',
            8: 'Auditorium',
            9: 'Cafeteria',
            10: 'Medical/Hospital',
            11: 'Convenience Store',
            12: 'I.T Infrastructure',
            13: 'Swimming Pool',
            14: 'Gym',
            15: 'Sports',
            16: 'Alumni Associations',
            17: 'Banks/ATMs',
            18: 'Guest Room/Waiting Room',
            19: 'Parking Facility',
            20: 'Transport Facility',
            21: 'Accommodation',
            22: 'Club',
            23: 'Mess',
            24: 'Workshops',
            25: 'Extra Curricular Activities',
            26: 'Training and Placement Cell',
            27: 'Physical Challenged Student',
            28: 'Smart Classrooms',
        }
        facility_names = facility_choice[int(obj.facility)] if obj.facility else None
        return facility_names




class FollowCountDataStateWiseSerializer(serializers.ModelSerializer):
    """
    State wise Follow count 
    """
    class Meta:
        model = FollowCountDataStateWise
        fields = "__all__"


class GenderSerializer(serializers.ModelSerializer):
    """
    Gender serializer for gender the college is open for
    """
    class Meta:
        model = Gender
        fields = "__all__"


class CollegeMediaSerializer(serializers.ModelSerializer):
    """
    College Media Serializer
    """
    class Meta:
        model = CollegeMedia
        fields = "__all__"



class CompanySerializer(serializers.ModelSerializer):
    """
    Comapany Serializer
    """
    class Meta:
        model = Company
        fields = "__all__"


class CollegeReviewUserVoteSerializer(serializers.ModelSerializer):
    """
    College review for Users Vote
    """
    class Meta:
        model = CollegeReviewUserVote
        fields = "__all__"


class CollegeReviewUserPaytmSerializer(serializers.ModelSerializer):
    """
    College Review User Paytm
    """
    class Meta:
        model  = CollegeReviewUserPaytm
        fields = "__all__"


class CollegeSynonymMappingSerializer(serializers.ModelSerializer):
    """
    College Synonym Mapping Serializer
    """
    class Meta:
        model = CollegeSynonymMapping
        fields = "__all__"


class CollegeVisitActionSerializer(serializers.ModelSerializer):
    """
    College Visit Action Serialiser
    """
    class Meta:
        model = CollegeVisitAction
        fields = "__all__"


class TempCollegeCourseDomainsSerializer(serializers.ModelSerializer):
    """
    College Course Domain (Temp)
    """
    class Meta:
        model = TempCollegeCourseDomains
        fields = "__all__"


class TempCollegeCourseSerializer(serializers.ModelSerializer):
    """
    College Courses (Temp)
    """
    class Meta:
        model = TempCollegeCourse
        fields = "__all__"


class BranchesSerializer(serializers.ModelSerializer):
    """
    Branch Serializer
    """
    class Meta:
        model = Branches
        fields = "__all__"


class SyllabusSerializer(serializers.ModelSerializer):
    """
    Syllabus Serializer
    """
    class Meta:
        model =  Syllabus
        fields = "__all__"


class CertificateSerializer(serializers.ModelSerializer):
    """
    Cirtificate Serializer
    """
    class Meta:
        model = Certificate
        fields = "__all__"


class TempCollege(serializers.ModelSerializer):
    """
    Serializer for College (temp)
    """
    class Meta:
        model = TempCollege
        fields = "__all__"


class TempCollegeAccrediationApprovalSerializer(serializers.ModelSerializer):
    """
    College Accredation Approval Serializer (temp)
    """
    class Meta:
        model = TempCollegeAccrediationApproval
        fields = "__all__"


class TempCollegeAdmissionDetailsSerializer(serializers.ModelSerializer):
    """
    Admission detail serializer (temp)
    """
    class Meta:
        model = TempCollegeAdmissionDetails
        fields = "__all__"


class TempCollegeApplicationserializer(serializers.ModelSerializer):
    """
    Temp College Application Serializer
    """
    class Meta:
        model  = TempCollegeApplication
        fields = "__all__"


class CollegePlacementComapniesSerializer(serializers.ModelSerializer):
    """
    College Placement with companies Serializer
    """
    class Meta:
        model = CollegePlacementCompanies
        fields = "__all__"


class FacetRankingContentSerializer(serializers.ModelSerializer):
    """
    Facet ranking Content Serializer
    """
    class Meta:
        model = FacetRankingContent
        fields = "__all__"


class NirfRankingSerializer(serializers.ModelSerializer):
    """
    Nirf Serializer
    """
    class Meta:
        model = NirfRanking
        fields = "__all__"

class RankingSerializer(serializers.ModelSerializer):
    """
    Serializer for Ranking
    """
    class Meta:
        model = Ranking
        fields = "__all__"

class RankingParameterSerializer(serializers.ModelSerializer):
    """
    Serializer for Ranking Paramater
    """
    class Meta:
        model = RankingParameters
        fields = "__all__"


class RankingUploadListSerializer(serializers.ModelSerializer):
    """
    Serializer for Ranking Upload
    """
    class Meta:
        model = RankingUploadList
        fields = "__all__"


class AlmanacQuestionSerializer(serializers.ModelSerializer):
    """
    Serializer for Almanac Questions
    """
    class Meta:
        model = AlmanacQuestion
        fields = "__all__"

class FaqSerializer(serializers.ModelSerializer):
    """
    serializer for faq api
    """
    answer = serializers.SerializerMethodField()
    question = serializers.CharField(source="title")

    class Meta:
        model = Question
        fields = ["id","question","answer"]

    def get_answer(self,obj):
        answer = QuestionAnswer.objects.filter(question_id=obj.id)
        serializer = FaqAnswerSerializer(answer,many=True)
        return serializer.data

class FaqAnswerSerializer(serializers.ModelSerializer):
    """
    Serializer for Questions
    """
    class Meta:
        model = QuestionAnswer
        fields = ["id","text"]


class QuestionSerializer(CustomSerializer):
    """
    Serializer for Questions
    """
    answers = serializers.SerializerMethodField()
    user_name = serializers.SerializerMethodField()
    read_more_url = serializers.SerializerMethodField()
    answer_later_check = serializers.SerializerMethodField()
    report_by_user_check = serializers.SerializerMethodField()


    class Meta:
        model = Question
        fields = "__all__"
        extra_fields = ["answers", "user_name", "answer_later_check", "report_by_user_check"]
    
    def get_answers(self,obj):
        answers = QuestionAnswer.objects.filter(status='Published',question_id=obj.id)
        serializer = QuestionAnswerSerializer(answers,many=True)
        return serializer.data
    
    def get_user_name(self,obj):
        user_data = User.objects.filter(id=obj.user_id).first()
        profile_picture = None
        user_name = 'Anonymous'
        user_url = None
        if user_data:
            try:
                if user_data.profile_picture:
                    profile_picture = get_profile_picture_url(user_data.profile_picture)
                else:
                    profile_picture = None
            except Exception as e:
                profile_picture = None
            if user_data.name :
                user_name = user_data.name
            if user_data.id:
                user_url = url_helper.url_from_user_id(user_data.id)
        context = {
            'user_name'       : user_name,
            'user_url'        : user_url,
            'profile_picture' : profile_picture

        }
        return context
    
    def get_answer_later_check(self,obj):
        flag=0
        answer_later = AnswerLater.objects.filter(question_id=obj.id).exists()
        if answer_later:
            flag=1
            return flag
        return flag
            
    def get_read_more_url(self, obj):
        url = url_helper.question_url(obj.id)
        return url
    
    def get_report_by_user_check(self,obj):
        flag = 0 
        if QuestionReport.objects.filter(question_id=obj.id,user_id=obj.user_id).exists():
            flag=1
            return flag
        return flag

class QuestionAnswerSerializer(serializers.ModelSerializer):
    """
    Serializer for Questions
    """
    answered_by_user_name=serializers.SerializerMethodField() 
    user_badge_count = serializers.SerializerMethodField()

    class Meta:
        model = QuestionAnswer
        fields = ["user_id","text","created_on","modified_on","comment_count","answered_by_user_name","user_badge_count"]

    def get_answered_by_user_name(self,obj):
        user_data = User.objects.filter(id=obj.user_id).values('name','profile_picture','id',).first()
        user_name = 'Anonymous'
        user_url = None
        profile_picture = None
        if user_data:
            try:
                if user_data.get('profile_picture'):
                    profile_picture = get_profile_picture_url(user_data.get('profile_picture'))
                else:
                    profile_picture = None
            except Exception as e:
                profile_picture = None
            user_name = user_data.get('name','Anonymous')
            user_url = url_helper.url_from_user_id(user_data.get('id')) if user_data.get('id') else None
        context = {
            'user_name'         : user_name,
            'user_url'          : user_url,
            'profile_picture'   : profile_picture

        }
        return context

    def get_user_badge_count(self,obj):
        badge = QuestionUser.objects.filter(uid=obj.user_id).values('badges')
        badge_choices = {
            1:'Subscriber',
            2:'Elite',
            3:'Pundit',
            4:'Guru',
            5:'Legend'
            }
        try:
            badge_name = badge_choices[int(badge[0].get('badges'))]
        except Exception as e:
            badge_name = None

        context = {
            'badge':badge,
            'badge_name':badge_name
        }
        return context

class CPCutoffMasterDataSerializer(serializers.ModelSerializer):

    class Meta:
        model = CPCutoffMasterData
        fields = '__all__'

class CPCutoffFinalSerializer(serializers.ModelSerializer):

    class Meta:
        model = CPCutoffFinal
        fields = '__all__'

class CollegeAddSerializer(serializers.ModelSerializer):
    """
    Details Regarding College Application
    """
    class Meta:
        model = CollegeAdmissionDetails
        field = ("course_lists_detail")
        exclude= ("admission_process","college","seat_reservation_details","management_quota","facilities","cutoffs","placements","scholarship_detail","cut_off_marks_12",
                    "no_fresh_admissions","remark","video_detail","adm_status","ab_clg_status","plc_status","ctf_status","flty_status","video_dtl_status" )

class NotableAlumniSerializer(serializers.ModelSerializer):
    """
    Details regarding to the Notable alumni's of a college
    """

    alumni_company = serializers.SerializerMethodField()
    class Meta:
        model = NotableAlumni
        fields= ('id','name','current_designation','fb_wiki_linkedin_twitter','alumni_photo','remark','company','alumni_company')
    
    def get_alumni_company(self,obj):
        company_name = Company.objects.filter(id=obj.company_id).values('name')
        return company_name

class ProgrammeCertificateOverviewSerializer(serializers.ModelSerializer):

    duration = serializers.SerializerMethodField()
    duration_type = serializers.SerializerMethodField()
    study_mode = serializers.SerializerMethodField()
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProgrammeCertificate
        fields = ('course','page_title','url','duration','duration_type','course_currency','course_price','course_type','study_mode')

    def get_duration(self,obj):
        duration = CollegeCourse.objects.values_list('course_duration',flat=True).get(id=obj.course_id)
        return duration
    
    def get_study_mode(self, obj):
        mode = []
        study_mode = CourseStudyMode.objects.values_list('mode',flat=True).filter(course_id=obj.course_id,status=1)
        for i in study_mode:
            temp = {}
            temp['study_mode_id'] = i
            if i == 1:
                temp['study_mode_value'] = "Part Time"
            elif i == 2:
                temp['study_mode_value'] = "Full Time"
            elif i == 3:
                temp['study_mode_value'] = "Distance"
            elif i == 4:
                temp['study_mode_value'] = "Online"
            mode.append(temp)
        
        return mode
    
    def get_duration_type(self, obj):
        type = obj.program_duration_type
        if type == 0:
            duration = "Hours" 
        elif type == 1:
            duration = "Days"
        elif type == 2:
            duration = "Weeks"
        elif type == 3:
            duration = "Months"
        return duration

    def get_url(self,obj):
        pk= self.context
        url = url_helper.certificate_url(obj.course_id,pk)
        return url



class ProgrammeCertificateOverviewSerializerV1:
    def __init__(self, certificates, many=False, context=None):
        self.certificates = certificates
        self.many = many
        self.context = context

    def to_representation(self):
        result = []
        college_id = self.context  # College ID passed as context
        
        # Fetch course IDs from certificates
        course_ids = [certificate.course_id for certificate in self.certificates]

        # Fetch related courses, study modes, and URL aliases in bulk (without prefetch_related)
        courses = CollegeCourse.objects.filter(id__in=course_ids)
        study_modes = CourseStudyMode.objects.filter(course_id__in=course_ids, status=1)
        url_aliases = UrlAlias.objects.filter(
            source__in=[f'college/{college_id}/certificate/{course_id}' for course_id in course_ids]
        ).values('source', 'alias')

        # Create a lookup dictionary for study modes and url aliases
        study_mode_map = {}
        for study_mode in study_modes:
            if study_mode.course_id not in study_mode_map:
                study_mode_map[study_mode.course_id] = []
            study_mode_map[study_mode.course_id].append({
                'study_mode_id': study_mode.mode,
                'study_mode_value': self.get_study_mode_label(study_mode.mode)
            })

        url_map = {alias['source']: alias['alias'] for alias in url_aliases}

        # Iterate over the certificates and build the result list
        for certificate in self.certificates:
            # Get the course object
            course = next((course for course in courses if course.id == certificate.course_id), None)
            course_duration = course.course_duration if course else None
            duration_type = self.get_duration_type(certificate.program_duration_type)

            # Get study modes from the pre-fetched study_mode_map
            study_mode = study_mode_map.get(certificate.course_id, [])

            # Get URL from the pre-fetched url_map
            url_key = f'college/{college_id}/certificate/{certificate.course_id}'
            url = url_map.get(url_key, None)

            result.append({
                'course': certificate.course_id,
                'page_title': certificate.page_title,
                'url': url,
                'duration': course_duration,
                'duration_type': duration_type,
                'course_currency': certificate.course_currency,
                'course_price': certificate.course_price,
                'course_type': certificate.course_type,
                'study_mode': study_mode
            })

        return result

    def get_duration_type(self, type):
        duration_mapping = {
            0: "Hours",
            1: "Days",
            2: "Weeks",
            3: "Months"
        }
        return duration_mapping.get(type, "Unknown")

    def get_study_modes(self, study_modes):
        mode = []
        for study_mode in study_modes:
            mode.append({
                'study_mode_id': study_mode.mode,
                'study_mode_value': self.get_study_mode_label(study_mode.mode)
            })
        return mode

    def get_study_mode_label(self, mode_id):
        mode_mapping = {
            1: "Part Time",
            2: "Full Time",
            3: "Distance",
            4: "Online"
        }
        return mode_mapping.get(mode_id, "Unknown")

class CollegeAccrediationApprovalSerializer(serializers.ModelSerializer):
    """
    college accrediation seralizer
    """
    name = serializers.SerializerMethodField()
    # locations = serializers.SerializerMethodField()
    course_count = serializers.SerializerMethodField()
    degree_count = serializers.SerializerMethodField()
    course_url = serializers.SerializerMethodField()
    college_url = serializers.SerializerMethodField()

    class Meta:
        model = CollegeAccrediationApproval
        fields = ["id","value","status","college","name","course_count","degree_count","course_url",'college_url']

    def get_name(self,obj):
        college_name = CollegeAccrediationApproval.objects.filter(id=obj.id).values_list("college__name")

        return college_name[0][0]

    def get_course_count(self, obj):
        college_name = CollegeAccrediationApproval.objects.filter(id=obj.id).values_list("college__id")
        count_courses = CollegeCourse.objects.filter(college__in=college_name,published="published").exclude(credential=2).values("college_id").annotate(total_courses=Count("college_id"))

        for data in count_courses:
            
            return data['total_courses']

    def get_degree_count(self,obj):
        college_name = CollegeAccrediationApproval.objects.filter(id=obj.id).values_list("college__id")
        degrees_ids = CollegeCourse.objects.filter(college__in = college_name,published= "published").exclude(credential=2).values_list("degree_id", flat=True)
        degrees = list(set(degrees_ids))
        degree_count = len(degrees)
        return degree_count

    def get_course_url(self,obj):
        urls = None
        college_name = CollegeAccrediationApproval.objects.filter(id=obj.id).values("college__id")
        url_string = f"college/{college_name[0].get('college__id')}/courses"
        link = UrlAlias.objects.filter(source=url_string).values('alias').first()
        if link:
            urls = f"https://www.careers360.com/{link.get('alias')}"
        return urls

    def get_college_url(self,obj):
        urls = None
        college_name = CollegeAccrediationApproval.objects.filter(id=obj.id).values("college__id")
        url_string = f"college/{college_name[0].get('college__id')}"
        link = UrlAlias.objects.filter(source=url_string).values("alias").first()
        if link:
            urls = f"https://www.careers360.com/{link.get('alias')}"
        return urls

class DomainSerializer(serializers.ModelSerializer):
    """
    college accrediation seralizer
    """
    url = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()
    
    class Meta:
        model = Domain
        fields = ["value","id","url"]

    def get_value(self, obj):
        return obj.name

    def get_url(self, obj,):
        
        domain_id = obj.id
        
        college_id = self.context.get("college_id")
        degree_id = ''
        clg_source = F"college/{college_id}/courses"
        url_string = F"{clg_source}/stream={domain_id}&degree={degree_id}&study_mode="
        college_name = College.objects.filter(id=college_id).values("name")
        slug = url_helper.college_url(college_id)

        url = []
        link = UrlAlias.objects.filter(source=url_string).values("alias")
        if link:
            url = f"{link[0].get('alias')}"
        else:
            url = f"{slug}/courses?stream={domain_id}"
        
        return url

class CollegeAndChildSerializer(serializers.ModelSerializer):
    """
    College Courses Serializer
    """
    url_alias = serializers.SerializerMethodField()
    
    class Meta:
        model = CollegeCourse
        fields = ["course_name","admission_procedure","id","college","url_alias","approved_intake","flagship_course"]

    def get_url_alias(self, obj):

        url_string = F"college/{obj.college_id}/course/{obj.id}"

        url = []
        link = UrlAlias.objects.filter(source=url_string).values("alias")
        if link:
            url = f"https://www.careers360.com/{link[0].get('alias')}"
        else:
            pass
        
        return url

class CollegeAndChildSerializer_v1(serializers.ModelSerializer):
    """
    College Courses Serializer
    """
    url_alias = serializers.SerializerMethodField()
    college = serializers.SerializerMethodField()
    def __init__(self, *args, **kwargs):
        self.url_dict = kwargs.pop("parent_url_dict")
        return super().__init__(*args, **kwargs)
    
    class Meta:
        model = CollegeCourse
        fields = ["course_name","admission_procedure","id","college","url_alias","approved_intake","flagship_course"]

    def get_college(self,obj):
        college = obj.get('college_id')
        return college
    
    def get_url_alias(self, obj):
        url_string = F"college/{obj.get('college_id')}/course/{obj.get('id')}"
        path = self.url_dict.get(url_string)
        url = []
        if path:
            url = f"https://www.careers360.com/{path}"
        else:
            pass
        return url

class UrlAliasSerializers(serializers.ModelSerializer):
    """
    UrlAlias serializer
    """
    class Meta:
        model = UrlAlias
        fields = "__all__"


class ChildSerializer(serializers.ModelSerializer):
    """
    College Courses Serializer
    """

    child_data = serializers.SerializerMethodField()
    def __init__(self, *args, **kwargs):
        self.child_courses = kwargs.pop("child_courses")
        self.url_dict = kwargs.pop("url_dict")
        return super().__init__(*args, **kwargs)

    class Meta:
        model = College
        fields = ["name", "id", "short_name", "entity_reference", "child_data"]

    def get_child_data(self, obj):
        full_data = []
        for data in self.child_courses:
            if obj.id == data["college_id"]:
                context = {}
                context["course_name"] = data["course_name"]
                context["id"] = data["id"]
                context["admission_procedure"] = data["admission_procedure"]
                context["approved_intake"] = data["approved_intake"]
                url_string = f"college/{obj.id}/course/{data['id']}"
                # url = []
                # link = UrlAlias.objects.filter(source=url_string).values("alias").first()
                # if link:
                #     url = f"https://www.careers360.com/{link.get('alias')}"
                # else:
                #     url = None
                path = self.url_dict.get(url_string)
                context["url"] = f"https://www.careers360.com/{path}" if path else None
                full_data.append(context)
        return full_data

class CollegeAdmissionSerializer(serializers.ModelSerializer):
    """
    college admission serializer
    """

    class Meta:
        model = College
        fields = ["name", "id","short_name","entity_reference"]

class CollegeDiversityAPISerializer(serializers.ModelSerializer):

    level=serializers.SerializerMethodField()
    duraton=serializers.SerializerMethodField()
    class Meta:
        fields = ('level','duration')

    def get_level(self,obj):
        level = CollegePlacement.objects.filter(Q(college_id=obj.id) & Q(published='published')).order_by("-year").values('degree_id')
        level = Degrees.objects.filter(id= level['degree_id']).values('education_level_id')
        return level

    def get_duration(self,obj):
        duration = CollegePlacement.objects.filter(Q(college_id=obj.id) & Q(published='published')).order_by("-year").values('degree_id')
        duration = DegreesDurationMode.objects.filter(Q(degree = duration['degree_id']) & Q(mode = 2)).values('duration')
        return duration


class OnlineDegreeSerializer(serializers.ModelSerializer):

    total_fees = serializers.SerializerMethodField()
    duration = serializers.SerializerMethodField()
    study_mode = serializers.SerializerMethodField()
    url = serializers.SerializerMethodField()
    duration_type = serializers.SerializerMethodField()
    course_type = serializers.SerializerMethodField()

    class Meta:
        model = CollegeCourse
        fields = ("id", "course_name", "url", "total_fees", "course_type", "duration", "duration_type", "study_mode")

    def get_total_fees(self, obj):
        total_fees = FeesBifurcation.objects.filter(college_course_id=obj.id, category="gn").last().total_fees
        return total_fees

    def get_url(self, obj):
        url = url_helper.course_url(obj.id, obj.college_id)
        return url

    def get_duration(self, obj):
        course_duration = obj.course_duration
        return course_duration

    def get_duration_type(self, obj):
        duration_type_dict = {
            0: "Hours",
            1: "Days",
            2: "Weeks",
            3: "Months",
        }
        duration_type = ""
        program_duration_type = ProgrammeCertificate.objects.filter(course_id=obj.id).last().program_duration_type
        if program_duration_type is None:
            duration_type = "Months"
        else:
            duration_type = duration_type_dict.get(program_duration_type)

        return duration_type

    def get_study_mode(self, obj):
        study_mode = None
        if obj.study_mode == 4:
            study_mode = "Online"
        else:
            study_mode = "Offline"
        return study_mode

    def get_course_type(self, obj):
        total_fees = FeesBifurcation.objects.filter(college_course_id=obj.id, category="gn").last().total_fees
        course_type_display = None
        if total_fees == 0:
            course_type = ProgrammeCertificate.objects.filter(course_id=obj.id).last().course_type
            if course_type == 'free':
                course_type_display = 'Free'
            elif course_type == 'paid':
                course_type_display = 'Paid'
            else:
                course_type_display = course_type
        return course_type_display



class OnlineDegreeSerializerv1:
    def __init__(self, course, college_id, fees_data, certificate_data, url_data):
        self.course = course
        self.college_id = college_id
        self.fees_data = fees_data
        self.certificate_data = certificate_data
        self.url_data = url_data

    def get_duration_type(self):
        duration_mapping = {0: "Hours", 1: "Days", 2: "Weeks", 3: "Months"}
        cert = self.certificate_data.get(self.course.id)
        return duration_mapping.get(cert.program_duration_type if cert else None, "Months")

    def get_study_mode(self):
        return "Online" if self.course.study_mode == 4 else "Offline"

    def get_course_url(self):
        return self.url_data.get(self.course.id)

    def get_course_type(self):
        cert = self.certificate_data.get(self.course.id)
        return 'Free' if cert and cert.course_type == 'free' else 'Paid' if cert and cert.course_type == 'paid' else (cert.course_type if cert else None)

    def get_total_fees(self):
        return self.fees_data.get(self.course.id)

    def serialize(self):
        return {
            "id": self.course.id,
            "course_name": self.course.course_name,
            "url": self.get_course_url(),
            "total_fees": self.get_total_fees(),
            "course_type": self.get_course_type(),
            "duration": self.course.course_duration,
            "duration_type": self.get_duration_type(),
            "study_mode": self.get_study_mode()
        }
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


class InstituteCourseOverviewSerializer:
    STUDY_MODE_WIKI = {
        1: "Part time",
        2: "Full time",
        3: "Distance",
        4: "Online",
    }

    def __init__(self, college_course_data, college_id):
        self.college_course_data = college_course_data
        self.college_id = college_id
        self.course_ids = [course['id'] for course in college_course_data]
        self.course_exam_ids_mapping = self._get_course_exam_ids_mapping()
        self.course_fees_mapping = self._get_course_fees_mapping()
        self.exam_data_mapping, self.parent_exams_data_mapping, self.course_exam_ids = self._get_exam_mappings()
        self.exam_alias = [f'exam/{exam_id}' for exam_id in self.course_exam_ids]
        self.courses_alias = [f'college/{course_data["college_id"]}/course/{course_data["id"]}' for course_data in self.college_course_data]
        self.url_source_and_alias_mapping = self._get_url_source_and_alias_mapping()

    def _get_url_source_and_alias_mapping(self):
        alias_sources = self.courses_alias + self.exam_alias 
        return {
            source: alias for source, alias in UrlAlias.objects.filter(source__in=alias_sources).values_list('source', 'alias')
        }

    def _get_course_duration(self, duration):
        if duration >= 12:
            years = round(duration / 12)
            return {'duration': years, 'type': 'Year' if years == 1 else 'Years'}
        return {'duration': duration, 'type': 'Months'}

    def _get_study_mode_definitions(self, study_mode):
        return {
            'study_mode_id': study_mode,
            'study_mode_string': self.STUDY_MODE_WIKI.get(study_mode)
        }
        
    def _get_course_exam_ids_mapping(self):
        course_exam_data = CollegeCourseExam.objects.filter(collegecourse_id__in = self.course_ids).values('collegecourse_id', 'exam_id')
        course_exam_dict = defaultdict(list)
        for entry in course_exam_data:
            course_exam_dict[entry['collegecourse_id']].append(entry['exam_id'])
        return dict(course_exam_dict)

    def _get_course_fees_mapping(self):
        course_fees = FeesBifurcation.objects.filter(college_course_id__in = self.course_ids, category = 'gn').values('college_course_id', 'total_fees').order_by("-id")
        course_fees_mapping = {}
        for fees_data in course_fees:
            if course_fees_mapping.get(fees_data['college_course_id']):
                continue
            course_fees_mapping[fees_data['college_course_id']] = fees_data.get('total_fees',0)
        return course_fees_mapping

    def _get_exam_mappings(self):
        course_exam_ids = {exam_id for ids in self.course_exam_ids_mapping.values() for exam_id in ids}
        course_exam_data = Exam.objects.filter(id__in=course_exam_ids).values(
            'id', 'parent_exam_id', 'exam_short_name', 'exam_name', 'type_of_exam', 'domain__old_domain_name', 'domain', 'status'
        )
        exam_data_mapping = {exam['id']: exam for exam in course_exam_data}

        parent_exam_ids = {exam['parent_exam_id'] for exam in course_exam_data if exam['type_of_exam'] == ''}
        parent_exams_data_mapping = {}
        if parent_exam_ids:
            parent_exams = Exam.objects.filter(id__in=parent_exam_ids, status='published').values(
                'id', 'parent_exam_id', 'exam_short_name', 'exam_name', 'type_of_exam', 'domain__old_domain_name', 'domain', 'status'
            )
            parent_exams_data_mapping = {exam['id']: exam for exam in parent_exams}
            course_exam_ids.update(parent_exam_ids)
        return exam_data_mapping, parent_exams_data_mapping, course_exam_ids

    def _get_course_exam_data(self, course_id):
        exams_accepted = self.course_exam_ids_mapping.get(course_id, [])
        seen_exam_ids, exams_to_show = set(), []

        for exam_id in exams_accepted:
            exam_data = self.exam_data_mapping.get(exam_id)
            if not exam_data:
                continue
            
            if exam_data['type_of_exam'] == 'Exam' and exam_data['status'] == 'published':
                if exam_data['id'] not in seen_exam_ids:
                    exams_to_show.append(exam_data)
                    seen_exam_ids.add(exam_data['id'])
            elif exam_data['type_of_exam'] == '':
                parent_exam = self.parent_exams_data_mapping.get(exam_data.get('parent_exam_id'))
                if parent_exam and parent_exam['id'] not in seen_exam_ids:
                    exams_to_show.append(parent_exam)
                    seen_exam_ids.add(parent_exam['id'])
        
        exam_list = []
        for exam in exams_to_show:
            exam_source = f"exam/{exam['id']}"
            domain_name = exam['domain__old_domain_name'] 
            exam_url = self.url_source_and_alias_mapping.get(exam_source, None) 

            if domain_name and exam_url:
                exam_url = f"https://{domain_name}/{exam_url}"

            exam_list.append({
                'redirection_link': exam_url,
                'exam_name': exam.get('exam_name'),
                'exam_short_name': exam.get('exam_short_name')
            })
        return exam_list
    
    def serialize(self):
        serialized_data = []
        for course_data in self.college_course_data:
            institute_course = {}
            course_id = course_data['id']
            course_college_id = course_data['college_id']
            course_url_source = f'college/{course_college_id}/course/{course_id}'
            course_alias = self.url_source_and_alias_mapping.get(course_url_source)
            course_url = None
            if course_alias:
                course_url = f'https://www.careers360.com/{course_alias}' if  'courses-certifications' in course_alias else course_alias
            course_name_url = {
                "course_url":  course_url,
                "course_name": course_data['course_name'] 
            }
            institute_course['id'] = course_id
            institute_course['course_duration'] = self._get_course_duration(course_data['course_duration'])
            institute_course['approved_intake'] = course_data['approved_intake']
            institute_course['brochure_pdf_path'] = course_data['brochure_pdf_path']
            institute_course['exam'] = self.course_exam_ids_mapping.get(course_data['id'], [])
            institute_course['study_mode_definitions']  = self._get_study_mode_definitions(course_data['study_mode'])
            institute_course['fees_details'] = self.course_fees_mapping.get(course_id, 0)
            institute_course['course_name_url'] = course_name_url
            institute_course['exam_name_link'] = self._get_course_exam_data(course_id)
            serialized_data.append(institute_course)
        return serialized_data


class InstituteExamSerializer:
    
    def __init__(self, college_exam_data, college_id):
        self.college_exam_data = college_exam_data
        self.exam_ids = [exam["id"] for exam in self.college_exam_data] 
        self.url_source_and_alias_mapping = self._get_url_source_and_alias_mapping()
        self.exam_and_super_parent_exam_mapping = self._get_exam_and_super_parent_exam_mapping()
        self.latest_exam_and_super_parent_exam_mapping = self._get_letest_exam_and_super_parent_exam_mapping()
        self.exam_and_article_links_mapping = self._get_exam_and_article_links_mapping()
        self.latest_exam_and_dates_data_mapping = self._get_exam_dates_mapping()        

    def _get_url_source_and_alias_mapping(self):
        alias_sources = [f'exam/{exam_id}' for exam_id in self.exam_ids]
        return dict(UrlAlias.objects.filter(source__in=alias_sources).values_list('source', 'alias'))
        
    def _get_letest_exam_and_super_parent_exam_mapping(self):
        super_parent_exams = Exam.objects.filter(super_parent_id__in=self.exam_ids, type_of_exam='exam', closing_status=0).exclude(instance_id=0).order_by('-instance_id').values('id', 'super_parent_id')
        latest_exam_and_parent_exam_mapping = {}
        for parent_exam in super_parent_exams:
            if parent_exam['super_parent_id'] not in latest_exam_and_parent_exam_mapping:
                latest_exam_and_parent_exam_mapping[parent_exam['super_parent_id'] ] = parent_exam['id']
        return latest_exam_and_parent_exam_mapping
    
    def _get_exam_and_article_links_mapping(self):    
        latest_exam_and_parent_exam_mapping = self.latest_exam_and_super_parent_exam_mapping
        exam_articles_mapping = ExamArticleMapping.objects.filter(exam_id__in = latest_exam_and_parent_exam_mapping.values()).exclude(article_mapped=None).order_by('attop').values('exam_id', 'details_about__name','article_mapped')
        exam_article_mapped_data = defaultdict(list)
        for article in exam_articles_mapping:
            exam_id = article['exam_id']
            if exam_id:
                exam_article_mapped_data[exam_id].append({
                    'details_about__name': article['details_about__name'],
                    'article_mapped': article['article_mapped']
                })

        return dict(exam_article_mapped_data)

    def _get_exam_and_super_parent_exam_mapping(self):
        latest_exam_and_parent_exams = Exam.objects.filter(super_parent_id__in=self.exam_ids, closing_status=0).exclude(instance_id=0).order_by('-instance_id').values('id', 'super_parent_id')
        latest_exam_and_super_parent_exam_mapping = defaultdict(list)
        for exam in latest_exam_and_parent_exams:
            super_parent_id = exam['super_parent_id']
            latest_exam_and_super_parent_exam_mapping[super_parent_id].append(exam['id'])
        return latest_exam_and_super_parent_exam_mapping

    def _get_exam_dates_mapping(self):
        all_exam_ids = []
        for exam_ids in self.exam_and_super_parent_exam_mapping.values():
            all_exam_ids.extend(exam_ids)
            
        exam_dates_data = ExamDates.objects.filter(exam_id__in=all_exam_ids).values("exam_id","date_type","start_date","end_date","mode","date_name")
        temp_latest_exam_and_dates_data_mapping = {}
        for exam in exam_dates_data:
            exam_id = exam['exam_id']
            temp_latest_exam_and_dates_data_mapping.setdefault(exam_id, []).append(exam)
        
        latest_exam_and_dates_data_mapping = {}
        for parent_exam_id, latest_exam_ids in self.exam_and_super_parent_exam_mapping.items():
            for exam_id in latest_exam_ids:
                exam_dates_data = temp_latest_exam_and_dates_data_mapping.get(exam_id)
                if exam_dates_data:
                    latest_exam_and_dates_data_mapping.setdefault(parent_exam_id, []).extend(exam_dates_data)
        
        return latest_exam_and_dates_data_mapping
    
    def _get_exam_dates(self, exam_id):
        exam_date = self.latest_exam_and_dates_data_mapping.get(exam_id, [])
        now = datetime.now(timezone.utc)
        best_exam_date = None
        best_diff = sys.maxsize

        for record in exam_date:
            start_date = record.get("start_date")
            end_date = record.get("end_date")
            
            # Calculate the candidate difference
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
    
    def _get_latest_dated_exam(self, exam_date):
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
    
    def serialize(self):
        serialized_data = []
        for exam_data in self.college_exam_data:
            institute_exam = {}
            exam_id = exam_data['id']
            exam_source = f"exam/{exam_id}"
            domain_name = exam_data['domain__old_domain_name'] 
            exam_url = self.url_source_and_alias_mapping.get(exam_source, None) 
            if domain_name and exam_url:
                exam_url = f"https://{domain_name}/{exam_url}"

            id_of_latest_eaxm = self.latest_exam_and_super_parent_exam_mapping.get(exam_id)
            articles_mapped = []
            if id_of_latest_eaxm:
                articles_mapped = self.exam_and_article_links_mapping.get(id_of_latest_eaxm,[])

            exam_date_data =  self._get_exam_dates(exam_id)
            institute_exam['id'] = exam_id
            institute_exam['exam_name'] = exam_data['exam_name']
            institute_exam['exam_short_name'] = exam_data['exam_short_name']
            institute_exam['exam_url'] = exam_url
            institute_exam['exam_links'] = articles_mapped
            institute_exam['exam_date'] = exam_date_data
            institute_exam['latest_dated_exam']  = self._get_latest_dated_exam(exam_date_data)
            serialized_data.append(institute_exam)
        return serialized_data
    
    
    

class InstituteOtherCampusesSerializer():
    
        
    def __init__(self, college_data):
        self.college_data = college_data
        self.college_ids = [college.id for college in self.college_data] 
        self.college_location_mapping = self.get_college_location_mapping()
        self.college_category_mapping = self.get_college_category_mapping()
        self.college_logo_mapping = self.get_college_logo_mapping()
        self.college_urls_mapping = self.get_college_urls_mapping()
 
    
    def get_college_urls_mapping(self):
        college_urls_mapping = {}
        possible_aliases = []
        for college_id in self.college_ids:
            possible_aliases.extend([
                f'college/{college_id}',
                f'college/{college_id}/cutoff',
                f'college/{college_id}/admission',
                f'college/{college_id}/placement',
                f'college/{college_id}/courses',
                f'college/{college_id}/review-listing'
            ])
            
        url_aliases = dict(UrlAlias.objects.filter(source__in=possible_aliases, alias__isnull=False).values_list('source','alias'))
        menu_urls_queryset = CollegeAdmissionDetails.objects.filter(college__in=self.college_ids).values('college_id', 'cutoffs','ctf_status','admission_process','placements','adm_status','plc_status', 'cutoff_data_status', 'cutoffs')
        menu_urls_queryset_mapping = {menu_data['college_id']:menu_data for menu_data in menu_urls_queryset}
        college_coures_exists_set = set(CollegeCourse.objects.filter(college__in=self.college_ids, published='published', status=1).values_list('college_id',flat=True))
        college_reviews_exists_set =  set(CollegeReview.objects.filter(college_id__in=self.college_ids, status=1).values_list('college_id', flat=True))
        college_cpcutoff_exists_set = set(CPCutoffFinal.objects.filter(college_id__in=self.college_ids).values_list('college_id', flat=True))

        for college_id in self.college_ids:
            temp = {}
            temp['cut-off'] = None
            temp['placements'] = None
            temp['admissions'] =  None
            temp['courses_fees'] =  None
            temp['reviews'] =  None
            
            menu_url = menu_urls_queryset_mapping.get(college_id)
            temp['overview'] = url_aliases.get(f'college/{college_id}')
            if (menu_url and menu_url['cutoffs'] and menu_url['ctf_status'] == 1) or (college_id in college_cpcutoff_exists_set):
                temp['cut-off'] = url_aliases.get(f'college/{college_id}/cutoff', None)

            if menu_url['placements'] and menu_url['plc_status'] == 1:
                temp['placements'] = url_aliases.get(f'college/{college_id}/placement', None)

            if menu_url['admission_process'] and menu_url['adm_status'] == 1:
                temp['admissions'] = url_aliases.get(f'college/{college_id}/admission', None)
                
            if college_id in college_coures_exists_set:
                temp['courses_fees'] = url_aliases.get(f'college/{college_id}/courses', None)

            if college_id in college_reviews_exists_set:
                temp['reviews'] = url_aliases.get(f'college/{college_id}/review-listing', None)
            college_urls_mapping[college_id] = temp
                
        return college_urls_mapping

    def get_college_location_mapping(self):
        college_location_ids = [college.location_id for college in self.college_data]
        location_queryset_mapping = dict(Location.objects.values_list('id',"loc_string").filter(id__in=college_location_ids))
        return location_queryset_mapping

    def get_college_logo_mapping(self):
        college_logo_queryset = SocialMediaGallary.objects.filter(college_id__in=self.college_ids).values('college_id', 'logo')
        college_logo_queryset_mapping = {}
        for logo_data in college_logo_queryset:
            if logo_data['college_id'] not in college_logo_queryset_mapping:
                college_logo_queryset_mapping[logo_data['college_id']] = logo_data['logo']
        return college_logo_queryset_mapping
        
    def get_college_category_mapping(self):
        relate_to_ids = [college.relate_to for college in self.college_data]
        college_relate_to_queryset_mapping = dict(RelateTo.objects.filter(id__in=relate_to_ids).values_list('id','relate_to'))
        return college_relate_to_queryset_mapping
    
    def serialize(self):
        serialized_data = []
        for college in self.college_data:
            institute_data = {}
            college_id = college.id
            institute_data['id'] = college_id
            institute_data['name'] = college.name
            institute_data['location'] = self.college_location_mapping.get(college.location_id)
            institute_data['urls'] = self.college_urls_mapping.get(college_id)
            institute_data['logo'] = f'{settings.CDN_MEDIA_DIR}{self.college_logo_mapping.get(college_id)}' if self.college_logo_mapping.get(college_id) else None
            institute_data['type_of_entity'] = college.type_of_entity
            institute_data['college_category']  = self.college_category_mapping.get(int(college.relate_to)) if college.relate_to else None
            serialized_data.append(institute_data)
        return serialized_data
    
    
    
class InstituteReviewSerializer():
    """
    College Review Serializer for Overview Page
    """
        
    def __init__(self, college_review_data, context):
        self.college_review_data = college_review_data
        self.context = context
        self.user_ids = [review['uid'] for review in self.college_review_data if not review['post_anonymously']] 
        self.college_course_ids = [review['college_course_id'] for review in self.college_review_data if review['college_course_id']]
        self.user_data_mapping = self.get_user_data_mapping()
        self.course_data_mapping = self.get_course_data_mapping()

    def get_user_data_mapping(self):
        user_queryset = User.objects.filter(id__in=self.user_ids).values('id', 'name', 'profile_picture')
        user_queryset_mapping = {user['id']:user for user in user_queryset}
        user_mapping = {}
        for user_id, user_data in user_queryset_mapping.items():
            profile_picture = user_data.get('profile_picture')
            if profile_picture and 'https' not in profile_picture:
                profile_picture = f"{settings.CDN_MEDIA_DIR}{profile_picture}" 
            user_mapping[user_id] = {
                'name': user_data['name'],
                'user_url': f'https://www.careers360.com/user/{user_id}',
                'profile_picture' : profile_picture if profile_picture else None
            }
        return user_mapping
    
    def get_course_data_mapping(self):
        course_data_mapping = {}
        college_course_queryset = CollegeCourse.objects.filter(id__in=self.college_course_ids).values('id', 'course_name','college_id', 'published')
        college_course_queryset_mapping = {college_course['id']:college_course for college_course in college_course_queryset}
        course_sources = [f'college/{college_course["college_id"]}/course/{college_course["id"]}' for college_course in college_course_queryset]
        url_alias_queryset_mapping = dict(UrlAlias.objects.filter(source__in=course_sources).values_list('source','alias'))
        for course_id, course_data in college_course_queryset_mapping.items():
            alias = url_alias_queryset_mapping.get(f'college/{course_data["college_id"]}/course/{course_data["id"]}')
            course_data_mapping[course_id] = {
                'name': course_data['course_name'],
                'published': 1 if course_data['published'] == 'published' else 0,
                'url': f'https://www.careers360.com/{alias}' if alias else None
            }
        return course_data_mapping

    def get_indivisual_review_rating(self, obj):
        indivisual = {}
        indivisual['infra_rating'] = round(int(obj['infra_rating'])/20,1)
        indivisual['placement_rating'] = round(int(obj['placement_rating'])/20,1)
        indivisual['faculty_rating'] = round(int(obj['faculty_rating'])/20,1)
        indivisual['affordability_rating'] = round(int(obj['affordability_rating'])/20,1)
        indivisual['college_life_rating'] = round(int(obj['college_life_rating'])/20,1)
        indivisual['overall_rating'] = round(int(obj['overall_rating'])/20,1)
        return indivisual
    
    def convert_to_timezone(self, timestamp: str, timezone: str = "Asia/Kolkata") -> str:
        """Convert UTC timestamp to a specified timezone in ISO format."""
        
        try:
            utc_time = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))  # Parse UTC time
            # local_time = utc_time.astimezone(ZoneInfo(timezone))  # Convert to target timezone
            local_time = utc_time.astimezone(pytz_timezone(timezone))
            return local_time.isoformat()
        except:
            return ''
        

    def serialize(self):
        serialized_data = []
        for review in self.college_review_data:
            review['added_on'] = self.convert_to_timezone(str(review['added_on']))
            review['user_name'] = self.user_data_mapping.get(review['uid']) if self.user_data_mapping.get(review['uid']) else {'name':'Anonymous'}
            review['college_id'] = self.context.get('college_id')
            review['course_name'] = self.course_data_mapping.get(review['college_course_id'], None)
            review['indivisual_review_rating']  = self.get_indivisual_review_rating(review)
            review.pop('affordability_rating')
            review.pop('college_life_rating')
            review.pop('faculty_rating')
            review.pop('infra_rating')
            review.pop('overall_rating')
            review.pop('placement_rating')
            review.pop('uid')
            serialized_data.append(review)
        return serialized_data
