from django.db.models import Q
from django.conf import settings
from django.core.cache import cache

import concurrent.futures
from datetime import datetime

from institutions.helpers import url_helper, college_helper

from mainsite.models import Domain
from seo.models import UrlAlias, MetaTags
from institutions.models import (
    College,
    CollegeCourse,
    Degrees
)


class CollegeMetaDataTags():
    def __init__(self, *args, **kwargs):
        self.degree_dict = None
        self.domain_dict = None
        self.course_dict = None
        self.study_mode_dict = {1: 'Part Time', 2: 'Full Time', 3: 'Distance', 4: 'Online'}

        self.limit = args[0].get('limit') if args[0] else None
        self.college_slug = args[0].get('slug') if args[0] else None
        self.college_id = args[0].get('college_id') if args[0] else None
        self.meta_pattern_id = args[0].get('pattern_id') if args[0] and args[0].get('pattern_id') else None
        self.meta_tag = args[0].get('meta_tag') if args[0] and args[0].get('meta_tag') else ['h1','title','desc']

    def college_meta_tag_service(self, **kwargs):
        try:
            if self.college_slug and not self.college_id :
                self.college_id = college_helper.get_cid_from_slug(self.college_slug)

            if self.college_id:
                query_set = College.objects.filter( id__in = self.college_id)

                with concurrent.futures.ThreadPoolExecutor(4) as workers:
                    for data in query_set:
                        if url_helper.college_url( data.id ):
                            workers.submit(self._generate_meta_tags, data=data )
                        else:
                            print(f"Url Not found for {data.id}")
            elif self.limit:
                query_set = College.objects.all()[:self.limit]
                with concurrent.futures.ThreadPoolExecutor(4) as workers:
                    for data in query_set:
                        if url_helper.college_url( data.id ):
                            workers.submit(self._generate_meta_tags, data=data )
                        else:
                            print(f"Url Not found for {data.id}")

            else:
                for i in range(0,100000,10000):
                    offset = i
                    limit = i + 10000
                    query_set = College.objects.all()[offset:limit]
                    with concurrent.futures.ThreadPoolExecutor(4) as workers:
                        for data in query_set:
                            if url_helper.college_url( data.id ):
                                print('college_id::::',data.id)
                                workers.submit(self._generate_meta_tags, data=data )
                            else:
                                print(f"Url Not found for {data.id}")   
            print('| Successfully Done. |')
            return True
        except Exception as e:
            print("\n",e)
            print('| NO College Found. |')
            return False

    def _generate_meta_tags(self, **kwargs):
        pattern_id = self.meta_pattern_id
        stream = None
        degree = None
        mode = None
        bua_check = dict()
        h1_updates = []
        meta_update = []
        meta_create = []

        if pattern_id:
            bua_check = {"url_meta_pattern_id__in" : pattern_id}

        if not self.degree_dict:
            degree_obj = Degrees.objects.all().values('id', 'name')
            if degree_obj:
                self.degree_dict = {int(degree['id']): degree['name'] for degree in degree_obj}

        if not self.domain_dict:
            domain_obj = Domain.objects.all().values('id', 'name')
            if domain_obj:
                self.domain_dict = {int(domain['id']): domain['name'] for domain in domain_obj}

        if kwargs.get('data'):
            data = kwargs.get('data')

            college_id = data.id
            college_full_name = data.name
            college_sort_name = data.short_name
            college_name = college_sort_name if college_sort_name else college_full_name

            try:
                if college_id:       
                    alias_data = UrlAlias.objects.filter( **bua_check ).filter(
                            Q(source__istartswith=f"college/{college_id}/") | Q(source=f"college/{college_id}"))
                    
                    if len(alias_data) > 0:
                        for alias in alias_data:
                            entity_dict =   {
                                'college_name': college_name, 
                                'course_name':'',
                                'certificate': '',
                                'stream': '',
                                'degree': '',
                                'mode': ''
                                }
                            source_list = ""
                            aliasId = alias.id
                            source = alias.source
                            pattern_id = [alias.url_meta_pattern_id]
                 

                            maintain_manual_h1 = getattr(alias, 'maintain_manual_h1', 0)
                            current_h1_tag = getattr(alias, 'h1_tag', None)

                            if (10 in pattern_id) or (82 in pattern_id):
                                course_obj = CollegeCourse.objects.filter(id=int(source.split('/')[-1])).values('course_name').first()
                                
                                if course_obj:
                                    entity_dict['course_name'] = course_obj.get("course_name")

                            if 65 in pattern_id:
                                course_obj = CollegeCourse.objects.filter(id=int(source.split('/')[-1])).values('course_name').first()

                                if course_obj:
                                    entity_dict['certificate'] = course_obj.get("course_name")

                            if 77 in pattern_id:
                                source_list = source.replace(f'colleges/{college_id}/courses/', '').split('&')

                                if source_list:
                                    if source_list[0]:
                                        stream = source_list[0].split('=')[1]
                                        if stream:
                                            entity_dict['stream'] = self.domain_dict[int(stream)]

                                    if source_list[1]:
                                        degree = source_list[1].split('=')[1]
                                        if degree :
                                            entity_dict['degree'] = self.degree_dict[int(degree)]

                                    if source_list[2]:
                                        mode = source_list[2].split('=')[1]
                                        if mode :
                                            entity_dict['mode'] = self.study_mode_dict[int(mode)]

                            metaData = self._get_meta_data_tags(entity_dict, pattern_id)
                            if metaData:
                                h1_tag = metaData['h1']
                                title = metaData['title']
                                desc = metaData['desc']

                      
                                if ('h1' in self.meta_tag):
                                    should_update_h1 = True
                     
                                    if maintain_manual_h1 == 1 and current_h1_tag:
                                    
                                        should_update_h1 = False
                                      
                                    
                                    if should_update_h1:
                                                                
                                        alias.h1_tag = h1_tag
                                        h1_updates.append(alias)
                                    
                                if (('title' in self.meta_tag) or ('desc' in self.meta_tag)):
                              
                              
                                    metaObj = MetaTags.objects.filter(page_url=aliasId).first()
                                    if metaObj:
                                        metaObj.title = title
                                        metaObj.meta_desc = desc
                                        metaObj.meta_og_title=title
                                        metaObj.meta_og_description=desc
                                        metaObj.twitter_title=title
                                        metaObj.twitter_desc=desc
                                        
                                        meta_update.append(metaObj)

                                    else:
                                        meta_tags_obj=MetaTags(
                                        page_url = aliasId,
                                        title = title,
                                        meta_desc = desc,
                                        created_by = 1,
                                        updated_by = 1,
                                        status = 1)

                                        meta_create.append(meta_tags_obj)

                            else:
                                print("No meta Data found!")

                        if h1_updates:
                            UrlAlias.objects.bulk_update(h1_updates, ['h1_tag'])

                        if meta_update:
                            MetaTags.objects.bulk_update(
                                meta_update,
                                ['title', 'meta_desc', 'meta_og_title', 'meta_og_description', 'twitter_title', 'twitter_desc']
                            )

                        if meta_create:
                            MetaTags.objects.bulk_create(meta_create)

            except Exception as e:
                cache_key = 'meta_institution_issue_key'
                cached_meta_college_ids = cache.get(cache_key)
                if cached_meta_college_ids:
                    context = cached_meta_college_ids.extend(data)
                else: 
                    context = list(data)
                cache.set(cache_key,context,settings.MAX_CACHE_TIMEOUT)

    def _get_meta_data_tags(self,entity_dict,meta_pattern_id):
        current_years = str(datetime.today().year)

        entity_dict['year'] = current_years
        metaTags = self.metaTagsPattern(meta_pattern_id,entity_dict)

        h1Tag   =   metaTags['h1'].format(**entity_dict)
        title   =   metaTags['title'].format(**entity_dict)
        desc    =   metaTags['desc'].format(**entity_dict)

        context = {
            "h1"    : ' '.join(h1Tag.split()),
            "title" : ' '.join(title.split()),
            "desc"  : ' '.join(desc.split())
        }
        return context


    def metaTagsPattern(self,meta_pattern_id,entity_dict):

        pattern = {
            "h1":"",
            "title":"",
            "desc":"",
            }
        
        if entity_dict['college_name']:
            if 4 in meta_pattern_id:
                pattern['h1']       = "{college_name}: Admission 2025, Courses, Fees, Cutoff, Placements, Ranking"
                pattern['title']    = "{college_name}: Courses, Admission 2025, Cutoff, Fees, Placements, Ranking"
                pattern['desc']     = "View all details about {college_name} like admission process, fee structure, courses offered, placements, ranking, reviews, cut off, facilities & more."

            if 81 in meta_pattern_id:
                pattern['h1']       = "{college_name} Admission, Courses, Fees, Ranking, Scholarship, Eligibility"
                pattern['title']    = "{college_name}: Admission, Courses, Fees, Ranking, Scholarship, Eligibility"
                pattern['desc']     = "View all details about {college_name} like admission process, fee structure, courses offered, placements, ranking, reviews, cut off, facilities & more."

            if 5 in meta_pattern_id:
                pattern['h1']       = "{college_name} Courses List & Fees Structure 2025"
                pattern['title']    = "{college_name} Courses & Fees Structure 2025: Duration, Seats & Study Mode"
                pattern['desc']     = "Check {college_name} top courses with their Fees, Course duration, Seats, Study mode, how to apply, download brochure & other important details."

            if 8 in meta_pattern_id:
                # Every Year Product team create task for H1 Update
                pattern['h1']       = "{college_name} Admission 2025: Dates, Application Form, Courses, Fees & Eligibility"
                pattern['title']    = "{college_name} Admission 2025: Dates, Application Form, Courses, Fees & Eligibility"
                pattern['desc']     = "Check {college_name} admission procedure for all courses, eligibility criteria, application form, important dates, cutoff, seats & fees etc."

            if (entity_dict['course_name'] or entity_dict['certificate']) and ((10  in meta_pattern_id) or (65 in meta_pattern_id)):
                if entity_dict.get('course_name'):
                    pattern['h1']       = "{course_name} at {college_name}"
                    pattern['title']    = "{course_name} Course at {college_name}: Fees, Admission, Seats, Accepted Exams"
                    pattern['desc']     = "View details about {course_name} at {college_name} like fees, course duration, eligibility criteria & study mode. Download Brochures & Admission details of {course_name} courses at {college_name}."
                else:
                    pattern['h1']       = "{certificate} at {college_name}"
                    pattern['title']    = "{certificate} Course at {college_name}: Fees, Admission, Seats, Reviews"
                    pattern['desc']     = "View details about {certificate} at {college_name} like admission process, eligibility criteria, fees, course duration, study mode, seats, and course level"


            if 47 in meta_pattern_id:
                # Every Year Product team create task for H1 Update
                pattern['h1']       = "{college_name} Placements 2025: Highest Package, Average Package, Top Recruiters"
                pattern['title']    = "{college_name} Placements 2025: Average Package, Highest Package, Top Recruiters"
                pattern['desc']     = "Know {college_name} placement details like average package, highest package, salary, course wise placement reports & top companies . Download Free Placement Report Now!"

            if 6 in meta_pattern_id:
                pattern['h1']       = "{college_name} Cutoff 2025: Previous Years Cut off Trends for All Courses"
                pattern['title']    = "{college_name} Cutoff 2025: Check Previous Year's Closing Cut Off Score/Trends"
                pattern['desc']     = "Check {college_name} course & exam wise Cutoffs for 2024, 2023, 2022, 2021 with closing score/rank trends. Download free Cut off details of {college_name}!"

            if 7 in meta_pattern_id:
                pattern['h1']       = "{college_name} Reviews on Infrastructure, Campus, Placement, Facilities & Faculty"
                pattern['title']    = "{college_name} Reviews on Placements, Courses, Faculty & Facilities"
                pattern['desc']     = "View genuine student's reviews for {college_name}. Know what students and alumni say about {college_name} placement, faculty, courses, fee structure, hostel admission etc."

            if 75 in meta_pattern_id:
                pattern['h1']       = "{college_name} Facilities Details: Hostel, Campus, Infrastructure, Library, Canteen"
                pattern['title']    = "{college_name} Facilities Details: Hostel, Campus, Infrastructure, Library, Canteen"
                pattern['desc']     = "View all details about {college_name} facilities available like hostel, classrooms, faculties, campus, library, sports, it infrastructure, canteen, swimming pool and more."

            if 80 in meta_pattern_id:
                pattern['h1']    = "{college_name} Alumni"
                pattern['title'] = "{college_name} Alumni"
                pattern['desc']  = "{college_name} Alumni - Know all the details of notable alumni of {college_name}."

            if 9 in meta_pattern_id:
                pattern['h1']       = "{college_name} Affiliated Colleges List"
                pattern['title']    = "{college_name} Top Affiliated Colleges {year} with Courses & Fees"
                pattern['desc']     = "{college_name} Colleges - Check the list of top affiliated colleges with {college_name} and compare with others similar colleges based upon branches and course offered."

            if 77 in meta_pattern_id:

                if entity_dict['stream']:
                    pattern['h1']       = "{college_name} {stream} Courses & Fees {year}"
                    pattern['title']    = "{stream} Courses at {college_name} - Admission, Fees, How to Apply"
                    pattern['desc']     = "View list of {stream} courses at {college_name} with eligibility criteria, admission process, fees, course duration, study mode, and more."

                if entity_dict['degree']:
                    pattern['h1']       = "{college_name} {degree} Courses & Fees {year}"
                    pattern['title']    = "{college_name} {degree} Courses & Fees - Admission, Eligibility, Cut Offs, Placement"
                    pattern['desc']     = "Find {degree} courses offered by {college_name} with fees structure, admission process, eligibility, cut off, placement, course duration etc."

                if entity_dict['mode']:
                    pattern['h1']       = "{college_name} {mode} Courses"
                    pattern['title']    = "{mode} Courses at {college_name} : Eligibility, Fees, Cut-Offs, Placement"
                    pattern['desc']     = "View list of {mode} courses, offered by {college_name} with eligibility, fees, cut-off, admission process, placement, duration, and more."

            if 36 in meta_pattern_id:
                pattern['h1']    = "{college_name} All Questions"
                pattern['title'] = "{college_name} Q&A on Admission, Fee, Courses, Placements, Cutoff"
                pattern['desc']  = "{college_name} Question and Answers - View all questions about Admission, Placement, Courses, Fees, Eligibility, Ranking &amp; Selection Process at Careers360.com. "

            if 82 in meta_pattern_id:
                pattern['h1'] = "{course_name}  Course at {college_name}: Fees, Admission, Seats, Reviews"
                pattern['title'] = "View details about {course_name} at {college_name} like admission process, eligibility criteria, fees, course duration, study mode, seats, and course level"
                pattern['desc'] = "{course_name} Course at {college_name}: Fees, Admission, Seats, Reviews"
            
            if 84 in meta_pattern_id:
                pattern['h1'] = "{college_name} Popular Courses, Degree Programs, Fees"
                pattern['title'] = "{college_name} Popular Courses, Degree Programs, Fees"
                pattern['desc'] = "{college_name} popular programs/courses, with fees, ranking, scholarship, eligibility, entrance exam, and other important details."
            
            if 101 in meta_pattern_id:
                pattern['h1'] = "Compare {college_name}: Ranking, Fees, Courses, Placement & Reviews"
                pattern['title'] =  "Compare {college_name} with Other Colleges on Fees, Placement, Cutoff and Reviews"
                pattern['desc'] =  "Compare {college_name} with other colleges on their fees, courses offered, placements, cutoff, ranking, and other details. Download free information on admission details, placement report, eligibility criteria, etc."
               

        return pattern