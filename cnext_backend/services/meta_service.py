from datetime import datetime
from django.db.models.aggregates import Count
from institutions.models import (
    College,
    CollegeCourse,
    CollegeCourseDomains,
    FeesBifurcation,
    Branches,
    Degrees,
    CollegeFacility,
    CollegeExam,
    RelateTo,
    DegreeDomain
)
from mainsite.models import Domain
from django.conf import settings
from seo.models import UrlAlias, MetaTags
from django.db.models import Q
from django.core.cache import cache


class MetaDataTags():
    def __init__(self, *args, **kwargs):
        self.collegeId = kwargs.get('college')



    def generateMetaTags(self):


        degreeObj = Degrees.objects.filter(published="published").values('id', 'name')
        if degreeObj:
            degreeDict = {int(degree['id']): degree['name'] for degree in degreeObj}

        domainObj = Domain.objects.all().values('id', 'name')
        if domainObj:
            domainDict = {int(domain['id']): domain['name'] for domain in domainObj}

        courseObj = CollegeCourse.objects.filter(published="published", status=1).values('id','course_name')
        if courseObj:
            courseDict = {int(course['id']): course['course_name'] for course in courseObj}
        studyModeDict = {1: 'Part Time', 2: 'Full Time', 3: 'Distance', 4: 'Online'}

        if self.collegeId:
            totalCount = 1
        else:
            totalCount = College.objects.filter(published='published', status=1).count()
        print("Total Count => ", totalCount)

        offset = totalCount if totalCount <= 10000 else 10000
        for index in range(0, totalCount, offset):
            print("index => ", index)
            if not self.collegeId:
                collegeID = College.objects.filter(published='published', status=1).values('id','name')[index:offset]
            else:
                collegeID = College.objects.filter(id=self.collegeId).values('id','name')

            for college in collegeID:
                try:
                    aliasData = UrlAlias.objects.filter(Q(source__startswith=f"college/{college['id']}/") | Q(source=f"college/{college['id']}")).values('id', 'url_meta_pattern_id',
                                                                                            'source', 'alias')
                    if len(aliasData) > 0:
                        for alias in aliasData:
                            aliasId     =   alias['id']
                            source      =   alias['source']
                            meta_pattern_id =   alias['url_meta_pattern_id']
                            sourcelist  =   ""
                            entityDict =   {'college_name': '', 'course_name':'', 'certificate': '', 'stream': '','degree': '','mode': ''}
                            if meta_pattern_id == 77:
                                sourcelist  =   source.replace(f'colleges/{college["id"]}/courses/', '').split('&')


                            if sourcelist:
                                stream = None
                                degree = None
                                mode = None
                                if sourcelist[0]:
                                    stream  =   sourcelist[0].split('=')[1]
                                if sourcelist[1]:
                                    degree  =   sourcelist[1].split('=')[1]
                                if sourcelist[2]:
                                    mode    =   sourcelist[2].split('=')[1]

                                if stream:
                                    entityDict['stream'] = domainDict[int(stream)]
                                if degree :
                                    entityDict['degree'] = degreeDict[int(degree)]
                                if mode :
                                    entityDict['mode'] = studyModeDict[int(mode)]

                            entityDict['college_name'] = college["name"]
                            if meta_pattern_id == 10:
                                # print(type(int(source.split('/')[-1])))
                                entityDict['course_name'] = courseDict[int(source.split('/')[-1])] if courseDict.__contains__(int(source.split('/')[-1])) else ""
                            if meta_pattern_id == 65:
                                entityDict['certificate'] = courseDict[int(source.split('/')[-1])] if courseDict.__contains__(int(source.split('/')[-1])) else ""



                            # print(entityDict)
                            metaData = self.getMetaTags(entityDict, meta_pattern_id)
                            if metaData:
                                print(alias['alias'])
                                print(metaData)
                                print("\n")

                                UrlAlias.objects.filter(id=aliasId).update(h1_tag=metaData['h1'])
                                print(UrlAlias)
                                metaObj = MetaTags.objects.filter(page_url=aliasId)
                                if metaObj:
                                    print("update", )
                                    metaObj.update(title=metaData['title'],meta_desc=metaData['desc'])
                                else:
                                    MetaTags.objects.create(page_url=aliasId,title=metaData['title'],meta_desc=metaData['desc'],created_by = 1,updated_by = 1,status=1)
                except Exception as e:
                    cache_key = 'meta_institution_issue_key'
                    cached_meta_college_ids = cache.get(cache_key)
                    if cached_meta_college_ids:
                        context = cached_meta_college_ids.extend(college)
                    else: 
                        context = list(college)
                    cache.set(cache_key,context,settings.MAX_CACHE_TIMEOUT)
                    

    def getMetaTags(self,entityDict,metaPatternId):
        current_years = str(datetime.today().year)

        entityDict['year'] = current_years
        metaTags = self.metaTagsPattern(metaPatternId,entityDict)

        h1Tag   =   metaTags['h1'].format(**entityDict)
        title   =   metaTags['title'].format(**entityDict)
        desc    =   metaTags['desc'].format(**entityDict)

        context = {
            "h1"    : ' '.join(h1Tag.split()),
            "title" : ' '.join(title.split()),
            "desc"  : ' '.join(desc.split())
        }
        return context


    def metaTagsPattern(self,metaPatternId,entityDict):
        pattern = {"title":"","desc":"","h1":""}
        if metaPatternId == 4:
            pattern['title']    = "{college_name}: Admission, Fees, Courses, Placements, Cutoff, Ranking"
            pattern['desc']     = "View all details about {college_name} like admission process, fee structure, courses offered, placements, ranking, reviews, cut off, facilities & more."
            pattern['h1']       = "{college_name}: Admission, Courses, Fees, Placements"
        if metaPatternId == 5:
            pattern['title']    = "{college_name} Courses & Fees Structure {year}: Duration, Seats & Study Mode"
            pattern['desc']     = "Browse top courses at {college_name} with fees structure, duration, seats, study mode, how to apply, download brochure & other important details."
            pattern['h1']       = "{college_name} Courses & Fees Structure {year}"
        if metaPatternId == 8:
            pattern['title']    = "{college_name} Admission: Eligibility, Dates, Application, Fees"
            pattern['desc']     = "View all details about admission process of {college_name} like eligibility, application form, dates, how to apply, cutoff, courses & fees structure etc."
            pattern['h1']       = "{college_name} Admission Details: Eligibility, Dates, Application, Fees"
        if metaPatternId == 10 or metaPatternId == 65:
            pattern['title']    = "{course_name} Course at {college_name}: Fees, Admission, Seats, Reviews"
            pattern['desc']     = "View details about {course_name} at {college_name} like admission process, eligibility criteria, fees, course duration, study mode, seats, and course level"
            pattern['h1']       = "{course_name} at {college_name}"
        if metaPatternId == 47:
            pattern['title']    = "{college_name} Placements – Salary Average Package, Course wise Trends"
            pattern['desc']     = "Check out {college_name} placement details like average & highest salary package, course wise placement trends, top companies & more. Download Free Placement details of {college_name}!"
            pattern['h1']       = "{college_name} Placements - Salary Trends, Highest, Average & Median Salary, Top Companies"
        if metaPatternId == 6:
            pattern['title']    = "{college_name} Cutoff: Check Previous Year’s Closing Cut Off Score/Trends"
            pattern['desc']     = "Check out {college_name} course & exam wise Cutoffs for last years with closing score/rank trends. Download Free Cutoff details of {college_name}!"
            pattern['h1']       = "{college_name} Cut-off - Previous Years Trends with Opening & Closing Rank for all Courses"
        if metaPatternId == 7:
            pattern['title']    = "{college_name} Reviews on Placements, Courses, Faculty & Facilities"
            pattern['desc']     = "View genuine student’s reviews for {college_name}. Know what students and alumni say about {college_name} placement, faculty, courses, fee structure, hostel admission etc."
            pattern['h1']       = "{college_name} Reviews on Infrastructure, Campus, Placement, Facilities & Faculty"
        if metaPatternId == 75:
            pattern['title']    = "{college_name} Facilities Details: Hostel, Campus, Infrastructure, Library, Canteen"
            pattern['desc']     = "View all details about {college_name} facilities available like hostel, classrooms, faculties, campus, library, sports, it infrastructure, canteen, swimming pool and more."
            pattern['h1']       = "{college_name} Facilities Details: Hostel, Campus, Infrastructure, Library, Canteen"
        if metaPatternId == 80:
            pattern['title']    = "{college_name} Facilities Details: Hostel, Campus, Infrastructure, Library, Canteen"
            pattern['desc']     = "View all details about {college_name} facilities available like hostel, classrooms, faculties, campus, library, sports, it infrastructure, canteen, swimming pool and more."
            pattern['h1']       = "{college_name} Facilities Details: Hostel, Campus, Infrastructure, Library, Canteen"

        if metaPatternId == 9:
            pattern['title']    = "{college_name} Top Affiliated Colleges {year} with Courses & Fees"
            pattern['desc']     = "{college_name} Colleges - Check the list of top affiliated colleges with {college_name} and compare with others similar colleges based upon branches and course offered."
            pattern['h1']       = "{college_name} Affiliated Colleges List"
        if metaPatternId == 77:
            if entityDict['stream']:
                pattern['title']    = "{stream} Courses at {college_name} - Admission, Fees, How to Apply"
                pattern['desc']     = "View list of {stream} courses at {college_name} with eligibility criteria, admission process, fees, course duration, study mode, and more."
                pattern['h1']       = "{college_name} {stream} Courses & Fees {year}"
            elif entityDict['degree']:
                pattern['title']    = "{college_name} {degree} Courses & Admission: Eligibility, Fees, Cut-Offs, Placement"
                pattern['desc']     = "View list of {degree} courses, offered by {college_name} with admission process, eligibility, fees, cut-off, placement, duration, study mode, and more."
                pattern['h1']       = "{college_name} {degree} Courses & Fees"
            elif entityDict['mode']:
                pattern['title']    = "{mode} Courses at {college_name} : Eligibility, Fees, Cut-Offs, Placement"
                pattern['desc']     = "View list of {mode} courses, offered by {college_name} with eligibility, fees, cut-off, admission process, placement, duration, study mode, and more."
                pattern['h1']       = "{college_name} {mode} Courses"


        return pattern




