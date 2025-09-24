from functools import lru_cache
from django.conf import settings
from django.db.models import F, Q, Count, Sum, Avg,Subquery,Max, Value
from django.core.cache import cache
from mainsite.models import Domain
from django.db.models.functions import Cast
from django.db.models import IntegerField
from institutions.models import (
    College,
    CollegeCourse,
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
    RelateTo
    )
from utils.helpers.common import get_data_from_django
from collections import defaultdict


def ranking_insights_1(college_id, ranking_id):
    overall_rank = RankingUploadList.objects.filter(college=college_id, ranking__id=ranking_id).first().overall_rank
    current_ownership = College.objects.filter(id=college_id).values('ownership')
    better_colleges = None
    if current_ownership and overall_rank:
        query = f"""
                SELECT `ranking_upload_list`.`college_id` FROM `ranking_upload_list` WHERE (`ranking_upload_list`.`overall_rank` > {overall_rank} AND `ranking_upload_list`.`ranking_id` = {ranking_id})
                """
        x = get_data_from_django(query,[])
        
        x=[i['college_id'] for i in x]

        better_colleges = College.objects.filter(id__in=x).exclude(ownership=current_ownership[0].get('ownership'))
        return better_colleges.count()
    return better_colleges

def ranking_insights_2(college_id, ranking_id, relate_to):
    # if relate_to:
    #     extra_query = f"and c.relate_to in ({int(relate_to)})"
    # else:
    #     extra_query = ' '
    
    # query = f"""SELECT count(distinct c.id) as collective_count 
    #             from ranking_upload_list rul 
    #             left join ranking r on r.id = rul.ranking_id 
    #             left join colleges c on c.id = rul.college_id 
    #             where r.`year` in 
    #             (
    #                 SELECT max(r.`year`) 
    #                 from ranking r2
    #             ) 
    #             and rul.college_id != {college_id} 
    #             {extra_query}
    #             and rul.overall_rank > (
    #                 select overall_rank 
    #                 from ranking_upload_list rul 
    #                 where rul.college_id = {college_id} 
    #                 and rul.ranking_id ={ranking_id}
    #                 )"""


    if relate_to:
        related_colleges = College.objects.filter(relate_to=relate_to, published="published", status=1).values_list('id', flat=True)
        # ranking_uploading = RankingUploadList.objects.filter(ranking_id=ranking_id, college_id__in=related_colleges).values("college_id", "overall_rank")
        ranking_uploading = RankingUploadList.objects.annotate(my_field=Cast('overall_rank', IntegerField())).filter(ranking_id=ranking_id, college_id__in=related_colleges).order_by('my_field').values_list('college_id', flat=True)

        if ranking_uploading.count() > 1:
            college_index = list(ranking_uploading).index(int(college_id))
            collective_count = ranking_uploading.count() - (college_index + 1)
        else:
            collective_count = 0

        context = {
            'insight_data': {'collective_count':collective_count},
            'relate_to_entity': RelateTo.objects.filter(id=relate_to).values('id', 'relate_to')

        }
        return context

def ranking_insights_3(college_id=None, ranking_id=None, ranking_data=None):
    complete_data = []
    latest_ranking_year = ranking_data['ranking__year__max']
    ranking_authority = ranking_data['ranking__ranking_authority']
    ranking_stream = ranking_data['ranking__ranking_stream']
    previous_year = int(latest_ranking_year) - 1
    ranking_id_max = ranking_data['ranking__id__max']
    change_in_rank = None
    present_rank = RankingUploadList.objects.filter(ranking=ranking_id_max,college=college_id).values('overall_rank')[0].get('overall_rank')
    previous_year_data = RankingUploadList.objects.filter(college=college_id,ranking__year=previous_year,ranking__ranking_authority=ranking_authority,ranking__ranking_stream = ranking_stream).values('ranking__id','overall_rank')
    if previous_year_data:
        previous_rank = previous_year_data[0].get('overall_rank')

        if previous_rank and present_rank:
            change_in_rank = int(previous_rank) - int(present_rank)
        else:
            change_in_rank = None
        context = {
            'change_in_rank': change_in_rank,
            'ranking_authority': ranking_authority,
            'ranking_stream': ranking_stream,
            'ranking_id': ranking_id_max,
            'ranking_latest_year': latest_ranking_year
        }
        complete_data.append(context)
    else:
        context = {
            'change_in_rank': None,
            'ranking_authority': ranking_authority,
            'ranking_stream': ranking_stream,
            'ranking_id': ranking_id_max,
            'ranking_latest_year': latest_ranking_year
        }
        complete_data.append(context)
    return complete_data

def get_ranking_data(college_id, sub_domain_names, ranking_authority):
    current_year_ranking_temp = []
    complete_history_ranking_temp = []
    ranking_insight_1 = None
    ranking_insight_2 = None
    ranking_insight_3 = None

    max_5_year = RankingUploadList.objects.filter(college=college_id, ranking__status=1,ranking__ranking_authority=ranking_authority).aggregate(max_year=Max('ranking__year'))['max_year']-5
    complete_history_ranking = RankingUploadList.objects.filter(college=college_id, ranking__status=1,
                                                                ranking__ranking_authority=ranking_authority, ranking__year__gt=max_5_year).values(
        'ranking__ranking_authority', 'ranking__ranking_stream', 'ranking__ranking_entity', 'ranking__year',
        'ranking__id')
    current_year_ranking = RankingUploadList.objects.filter(college=college_id, ranking__ranking_authority=ranking_authority).values(
        'ranking__ranking_authority', 'ranking__ranking_stream', 'ranking__ranking_entity',
        'ranking__ranking_stream').annotate(Max('ranking__year')).annotate(Max('ranking__id'))

    for i in current_year_ranking:
        college_ranking = RankingUploadList.objects.filter(college=college_id, ranking__status=1,ranking_id=i.get('ranking__id__max')).values('id','rankingparameters__name','rank_band','rankingparameters__score','rankingparameters__total','overall_score','overall_rating','overall_rank','overall_score_total','ranking__year','ranking__nirf_stream','ranking__ranking_entity','ranking__ranking_stream','ranking__ranking_authority','ranking__id')
        if college_ranking:
            if not college_ranking[0]['rank_band']:
                ranking_insight_1 = ranking_insights_1(college_id=college_id, ranking_id=i.get('ranking__id__max'))
                ranking_insight_2 = ranking_insights_2(college_id=college_id, ranking_id=i.get('ranking__id__max'),relate_to=College.objects.get(id=college_id).relate_to)
                ranking_insight_3 = ranking_insights_3(college_id=college_id, ranking_data=i)
            
            try:
                domain = Domain.objects.filter(id=i.get('ranking__ranking_stream')).values('name', 'id').first()
                tab_name = sub_domain_names.get(domain.get('id'))
                context_domain = {'domain': domain, 'domain_tab_name': tab_name}
            except:
                domain = None
                context_domain={'domain':None,'domain_tab_name':None}
            college_ranking_according_rank_bands = RankingUploadList.objects.filter(college=college_id, ranking__status=1,ranking_id=i.get('ranking__id__max')).values('overall_score','overall_score_total','ranking__year', 'ranking__id', 'rank_band','ranking__ranking_entity').exclude(Q(rank_band=None)|Q(rank_band=''))
            if college_ranking_according_rank_bands:
                for ranking in college_ranking_according_rank_bands:
                    college_ranking = college_ranking.exclude(rank_band=ranking["rank_band"])

            college = College.objects.filter(id = college_id).first()
            ownership = None
            if college:
                ownership = college.get_ownership_display()

            context = {
                'college_ranking_count':RankingUploadList.objects.filter(ranking_id=i.get('ranking__id__max')).count(),
                'ownership':ownership,
                'college_ranking': college_ranking,
                'domain': context_domain,
                'ranking_insight_1': ranking_insight_1,
                'ranking_insight_2': ranking_insight_2,
                'ranking_insight_3': ranking_insight_3,
                'college_ranking_according_rank_band' : college_ranking_according_rank_bands
            }
            current_year_ranking_temp.append(context)
            
            
    for i in complete_history_ranking:
        college_ranking = RankingUploadList.objects.filter(college=college_id, ranking_id=i.get('ranking__id')).values(
            'id', 'rankingparameters__name', 'rankingparameters__score', 'rankingparameters__total',
            'overall_score', 'overall_rating', 'overall_rank', 'overall_score_total', 'ranking__year',
            'ranking__nirf_stream', 'ranking__ranking_entity', 'ranking__ranking_stream')
        
        ranking_colleges_count = RankingUploadList.objects.filter(ranking_id = i.get('ranking__id')).count()
        try:
            for singlet_ranking in college_ranking:
                singlet_ranking['ranking_colleges_count'] = ranking_colleges_count
        except:
            pass
        try:
            domain = Domain.objects.filter(id=i.get('ranking__ranking_stream')).values('name', 'id').first()
            tab_name = sub_domain_names.get(domain.get('id'))
            context_domain = {'domain': domain, 'domain_tab_name': tab_name}
        except:
            domain = None
            context_domain = {'domain': domain, 'domain_tab_name': None}
   
        college_ranking_according_rank_bands = RankingUploadList.objects.filter(college=college_id,ranking__status=1,ranking_id=i.get('ranking__id')).values('overall_score','overall_score_total','ranking__year', 'ranking__id', 'rank_band','ranking__ranking_entity','ranking__ranking_stream').exclude(Q(rank_band=None)|Q(rank_band=''))
        if college_ranking_according_rank_bands:
            for ranking in college_ranking_according_rank_bands:
                college_ranking = college_ranking.exclude(rank_band=ranking["rank_band"])

        context = {
            'ranking_colleges_count':ranking_colleges_count,
            'college_ranking': college_ranking,
            'domain': context_domain,
            'college_ranking_according_rank_band' : college_ranking_according_rank_bands
          
        }
        complete_history_ranking_temp.append(context)
    context = {
        'latest_year_ranking': current_year_ranking_temp,
        'complete_ranking_history': complete_history_ranking_temp,   
    }

    return context


def ranking_insights_1_v2(overall_rank, ranking_id, current_ownership):
    better_colleges = None
    if current_ownership and overall_rank:
        college_ids = RankingUploadList.objects.annotate(overall_rank_int=Cast('overall_rank', IntegerField())).filter(
                overall_rank_int__gt=overall_rank, ranking_id=ranking_id
            ).values_list('college_id', flat=True)
        
        better_colleges = College.objects.filter(id__in=college_ids).exclude(ownership=current_ownership)
        return better_colleges.count()
    return better_colleges



def ranking_insights_2_v2(college_id, ranking_id, relate_to, overall_rank):

    if relate_to:
        related_colleges = College.objects.filter(relate_to=relate_to, published="published", status=1).values_list('id', flat=True)
        ranking_uploading = RankingUploadList.objects.annotate(my_field=Cast('overall_rank', IntegerField())).filter(ranking_id=ranking_id, college_id__in=related_colleges).order_by('my_field').values_list('college_id', flat=True)
        if ranking_uploading.count() > 1:
            college_index = list(ranking_uploading).index(int(college_id))
            collective_count = ranking_uploading.count() - (college_index + 1)
        else:
            collective_count = 0

        context = {
            'insight_data': {'collective_count':collective_count},
            'relate_to_entity': RelateTo.objects.filter(id=relate_to).values('id', 'relate_to')

        }
        return context
    
def ranking_insights_3_v22(college_id=None, ranking_data=None):
    complete_data = []
    latest_ranking_year = ranking_data['latest_year']
    ranking_authority = ranking_data['ranking__ranking_authority']
    ranking_stream = ranking_data['ranking__ranking_stream']
    previous_year = int(latest_ranking_year) - 1
    ranking_id_max = ranking_data['latest_ranking_id']
    change_in_rank = None
    present_rank = RankingUploadList.objects.filter(ranking=ranking_id_max,college=college_id).values('overall_rank')[0].get('overall_rank')
    previous_year_data = RankingUploadList.objects.filter(college=college_id,ranking__year=previous_year,ranking__ranking_authority=ranking_authority,ranking__ranking_stream = ranking_stream).values('ranking__id','overall_rank')
    if previous_year_data:
        previous_rank = previous_year_data[0].get('overall_rank')

        if previous_rank and present_rank:
            change_in_rank = int(previous_rank) - int(present_rank)
        else:
            change_in_rank = None
        context = {
            'change_in_rank': change_in_rank,
            'ranking_authority': ranking_authority,
            'ranking_stream': ranking_stream,
            'ranking_id': ranking_id_max,
            'ranking_latest_year': latest_ranking_year
        }
        complete_data.append(context)
    else:
        context = {
            'change_in_rank': None,
            'ranking_authority': ranking_authority,
            'ranking_stream': ranking_stream,
            'ranking_id': ranking_id_max,
            'ranking_latest_year': latest_ranking_year
        }
        complete_data.append(context)
    return complete_data

def ranking_insights_3_v2(college_id=None, ranking_data=None, college_overall_rank_mapping={}):
    complete_data = []
    latest_ranking_year = ranking_data['latest_year']
    ranking_authority = ranking_data['ranking__ranking_authority']
    ranking_stream = ranking_data['ranking__ranking_stream']
    previous_year = int(latest_ranking_year) - 1
    ranking_id_max = ranking_data['latest_ranking_id']
    change_in_rank = None
    # present_rank = RankingUploadList.objects.filter(ranking=ranking_id_max,college=college_id).values('overall_rank')[0].get('overall_rank')
    present_rank = college_overall_rank_mapping.get(ranking_id_max)
    previous_year_data = RankingUploadList.objects.filter(college=college_id,ranking__year=previous_year,ranking__ranking_authority=ranking_authority,ranking__ranking_stream = ranking_stream).values('ranking__id','overall_rank')
    if previous_year_data:
        previous_rank = previous_year_data[0].get('overall_rank')

        if previous_rank and present_rank:
            change_in_rank = int(previous_rank) - int(present_rank)
        else:
            change_in_rank = None
        context = {
            'change_in_rank': change_in_rank,
            'ranking_authority': ranking_authority,
            'ranking_stream': ranking_stream,
            'ranking_id': ranking_id_max,
            'ranking_latest_year': latest_ranking_year
        }
        complete_data.append(context)
    else:
        context = {
            'change_in_rank': None,
            'ranking_authority': ranking_authority,
            'ranking_stream': ranking_stream,
            'ranking_id': ranking_id_max,
            'ranking_latest_year': latest_ranking_year
        }
        complete_data.append(context)
    return complete_data


def get_ranking_data_v2(college_id, sub_domain_names, ranking_authority, *args, **kwargs):
    current_year_ranking_temp = []
    complete_history_ranking_temp = []
    ranking_insight_1 = None
    ranking_insight_2 = None
    ranking_insight_3 = None
    college = kwargs.get('college')
    current_ownership_id = college.ownership
    ownership = college.get_ownership_display() if college else None
    relate_to = college.relate_to
    relate_to_entity = kwargs.get('relate_to_entity')
    domain_dict = kwargs.get('domain_dict')


    ranking_queryset = RankingUploadList.objects.filter(college=college_id, ranking__status=1, ranking__ranking_authority=ranking_authority)

    if not ranking_queryset:
        return None

    max_5_year = ranking_queryset.aggregate(max_year=Max('ranking__year'))['max_year'] - 5
    
    # Fetch complete history ranking with optimized filtering
    complete_history_ranking = ranking_queryset.filter(ranking__year__gt=max_5_year).values(
        'ranking__ranking_authority', 'ranking__ranking_stream', 'ranking__ranking_entity', 
        'ranking__year', 'ranking__id'
    )

    # Fetch current year ranking efficiently
    current_year_ranking = ranking_queryset.values(
        'ranking__ranking_authority', 'ranking__ranking_stream', 'ranking__ranking_entity'
    ).annotate(
        latest_year=Max('ranking__year'),
        latest_ranking_id=Max('ranking__id')
    )
    
    latest_ranking_ids = [i.get('latest_ranking_id') for i in current_year_ranking ] 
    old_ranking_ids = [i.get('ranking__id') for i in complete_history_ranking ]
    all_ranking_ids = set(latest_ranking_ids + old_ranking_ids)
    
    collge_ranking_values = ('id', 'rankingparameters__name', 'rankingparameters__score', 'rankingparameters__total', 
        'overall_score', 'overall_rating', 'overall_rank', 'overall_score_total', 
        'ranking__year', 'ranking__nirf_stream', 'ranking__ranking_entity', 
        'ranking__ranking_stream', 'ranking__status', 'rank_band', 
        'ranking__ranking_authority', 'ranking__id'
    )

    master_college_ranking_queryset = RankingUploadList.objects.filter(college=college_id, ranking_id__in=all_ranking_ids).values(*collge_ranking_values)
    
    complete_history_college_ranking_mapping = {}
    latest_college_ranking_mapping = {}
    college_ranking_with_rank_band_mapping = {}
    college_overall_rank_mapping = {}

    for college_ranking in master_college_ranking_queryset:
        ranking_id = college_ranking['ranking__id']
        complete_history_college_ranking_mapping.setdefault(ranking_id, []).append(college_ranking)

        if ranking_id not in college_overall_rank_mapping:
            college_overall_rank_mapping[ranking_id] = college_ranking['overall_rank']
        
        if college_ranking['ranking__status'] == 1:
            latest_college_ranking_mapping.setdefault(ranking_id, []).append(college_ranking)
            if college_ranking['rank_band']:
                college_ranking_with_rank_band_mapping.setdefault(ranking_id, []).append(college_ranking)
        
            
    college_ranking_counts = RankingUploadList.objects.filter(ranking_id__in=all_ranking_ids).values('ranking_id').annotate(count=Count('id'))
    college_ranking_count_mapping = {entry["ranking_id"]: entry["count"] for entry in college_ranking_counts}

    better_ranked_college_count = {}
    if current_ownership_id:
        # Fetch colleges and their overall ranks for the latest rankings
        ranked_college_data = (
            RankingUploadList.objects
            .annotate(overall_rank_int=Cast('overall_rank', IntegerField()))
            .filter(ranking_id__in=latest_ranking_ids)
            .values('college_id', 'ranking_id', 'overall_rank_int')
        )

        # Organize data into a mapping of ranking_id -> list of ranked colleges
        ranking_to_colleges_map = defaultdict(list)
        all_college_ids = {entry['college_id'] for entry in ranked_college_data}
        for entry in ranked_college_data:
            ranking_to_colleges_map[entry['ranking_id']].append(entry)

        # Fetch colleges that are not owned by `current_ownership_id`
        non_owned_college_ids = set(
            College.objects
            .filter(id__in=all_college_ids)
            .exclude(ownership=current_ownership_id)
            .values_list('id', flat=True)
        )

        # Compute the count of better-ranked colleges for each ranking
        for ranking_id, college_overall_rank in college_overall_rank_mapping.items():
            if college_overall_rank:
                higher_ranked_colleges = {
                    entry['college_id']
                    for entry in ranking_to_colleges_map.get(ranking_id, [])
                    if entry['overall_rank_int'] and college_overall_rank and entry['overall_rank_int'] > int(college_overall_rank)
                }

                better_ranked_count = len(higher_ranked_colleges & non_owned_college_ids)
                better_ranked_college_count[ranking_id] = better_ranked_count

    if relate_to:           
        related_colleges = set(College.objects.filter(relate_to=relate_to, published="published", status=1).values_list('id', flat=True))
        related_colleges_ranking_data = RankingUploadList.objects.annotate(overall_rank_int=Cast('overall_rank', IntegerField())).filter(ranking_id__in=latest_ranking_ids, college_id__in=related_colleges).order_by('overall_rank_int').values('ranking_id','college_id', 'overall_rank_int')
        related_colleges_ranking_map = defaultdict(list)
        better_ranked_related_college_count = {}
        for entry in related_colleges_ranking_data:
            related_colleges_ranking_map[entry['ranking_id']].append(entry)
        for ranking_id, college_overall_rank in college_overall_rank_mapping.items():
            higher_ranked_related_colleges = {
                entry['college_id']
                for entry in related_colleges_ranking_map.get(ranking_id, [])
                if entry['overall_rank_int'] and college_overall_rank and entry['overall_rank_int'] > int(college_overall_rank)
            }

            better_ranked_count = len(higher_ranked_related_colleges & related_colleges)
            better_ranked_related_college_count[ranking_id] = better_ranked_count


    for ranking_data in current_year_ranking:
        latest_ranking_id = ranking_data.get('latest_ranking_id')
        college_ranking = latest_college_ranking_mapping.get(latest_ranking_id)

        if college_ranking:
            if not college_ranking[0]['rank_band']:
                # ranking_insight_1_ = ranking_insights_1_v2(overall_rank, latest_ranking_id, current_ownership_id)
                # if current_ownership_id and overall_rank:
                ranking_insight_1 = better_ranked_college_count.get(latest_ranking_id)
                
                # print('ranking_insight_1_: ', ranking_insight_1_)
                # print('ranking_insight_1: ', ranking_insight_1)
                # print('\n')
                
                # ranking_insight_2_ = ranking_insights_2_v2(college_id=college_id, ranking_id=latest_ranking_id,relate_to=relate_to, overall_rank=overall_rank)
                ranking_insight_2 = None
                if relate_to_entity:
                    related_college_ranking_data = better_ranked_related_college_count.get(latest_ranking_id)
                    # related_college_count = len(related_college_ranking_data)
                    # if related_college_count > 1:
                    #     college_index = list(related_college_ranking_data).index(int(college_id))
                    #     collective_count = related_college_count - (college_index + 1)
                        
                    ranking_insight_2 = {
                        'insight_data': {'collective_count' : related_college_ranking_data},
                        'relate_to_entity': relate_to_entity
                    }
                
                # print('ranking_insight_2_: ', ranking_insight_2_)
                # print('ranking_insight_2: ', ranking_insight_2)
                # print('\n')
                
                ranking_insight_3 = ranking_insights_3_v2(college_id, ranking_data, college_overall_rank_mapping)
                
            ranking_stream_id = ranking_data.get('ranking__ranking_stream')
            domain_name = domain_dict.get(ranking_stream_id)
            tab_name = sub_domain_names.get(ranking_stream_id)

            context_domain = {
                'domain': {'name': domain_name, 'id': ranking_stream_id} if ranking_stream_id else None,
                'domain_tab_name': tab_name if ranking_stream_id else None
            }

            college_ranking_according_rank_bands = college_ranking_with_rank_band_mapping.get(latest_ranking_id, [])
            if college_ranking_according_rank_bands:
                rank_bands_to_exclude = {ranking["rank_band"] for ranking in college_ranking_according_rank_bands}
                college_ranking = [ranking for ranking in college_ranking if ranking["rank_band"] not in rank_bands_to_exclude]

            keys_to_remove = {'ranking_colleges_count', 'ranking__status'}
            college_ranking_ = [
                    {key: value for key, value in d.items() if key not in keys_to_remove}
                    for d in college_ranking
                ]
            
            keys_to_keep = {'overall_score','overall_score_total','ranking__year', 'ranking__id', 'rank_band','ranking__ranking_entity'}
            college_ranking_according_rank_bands_ = [
                    {key: value for key, value in d.items() if key  in keys_to_keep}
                    for d in college_ranking_according_rank_bands
                ]

            context = {
                'college_ranking_count': college_ranking_count_mapping.get(latest_ranking_id),
                'ownership':ownership,
                'college_ranking': college_ranking_,
                'domain': context_domain,
                'ranking_insight_1': ranking_insight_1,
                'ranking_insight_2': ranking_insight_2,
                'ranking_insight_3': ranking_insight_3,
                'college_ranking_according_rank_band' : college_ranking_according_rank_bands_
            }
            current_year_ranking_temp.append(context)
            
    for ranking_data in complete_history_ranking:
        ranking_id = ranking_data.get('ranking__id')
        college_ranking = complete_history_college_ranking_mapping.get(ranking_id)
        ranking_colleges_count = college_ranking_count_mapping.get(ranking_id)
        
        try:
            for singlet_ranking in college_ranking:
                singlet_ranking['ranking_colleges_count'] = ranking_colleges_count
        except:
            pass
        
        ranking_stream_id = ranking_data.get('ranking__ranking_stream')
        domain_name = domain_dict.get(ranking_stream_id)
        tab_name = sub_domain_names.get(ranking_stream_id)

        context_domain = {
            'domain': {'name': domain_name, 'id': ranking_stream_id} if ranking_stream_id else None,
            'domain_tab_name': tab_name if ranking_stream_id else None
        }
        
        college_ranking_according_rank_bands = college_ranking_with_rank_band_mapping.get(ranking_id, [])

        if college_ranking_according_rank_bands:
            rank_bands_to_exclude = {ranking["rank_band"] for ranking in college_ranking_according_rank_bands}
            college_ranking = [ranking for ranking in college_ranking if ranking["rank_band"] not in rank_bands_to_exclude]
            
        keys_to_remove = {'rank_band', 'ranking__id', 'ranking__ranking_authority', 'ranking__status'}
        college_ranking_ = [
                {key: value for key, value in d.items() if key not in keys_to_remove}
                for d in college_ranking
            ]
        
        keys_to_keep = {'overall_score','overall_score_total','ranking__year', 'ranking__id', 'rank_band','ranking__ranking_entity','ranking__ranking_stream'}
        college_ranking_according_rank_bands_ = [
                {key: value for key, value in d.items() if key  in keys_to_keep}
                for d in college_ranking_according_rank_bands
            ]
        context = {
            'ranking_colleges_count':ranking_colleges_count,
            'college_ranking': college_ranking_,
            'domain': context_domain,
            'college_ranking_according_rank_band' : college_ranking_according_rank_bands_
          
        }
        complete_history_ranking_temp.append(context)

    context = {
        'latest_year_ranking': current_year_ranking_temp,
        'complete_ranking_history': complete_history_ranking_temp,   
    }

    return context


