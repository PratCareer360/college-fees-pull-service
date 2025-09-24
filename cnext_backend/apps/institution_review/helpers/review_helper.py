from io import BytesIO
from django.core.cache import cache
import random
import string
from django.db.models import Q, Sum, Count, Case, When, Value, BooleanField, OuterRef, Subquery, F, Count, TextField, Max
from django.db.models.functions import Length, Concat, ExtractYear
from cnext_backend import settings
from cnext_backend.apps.institutions.helpers.college_helper import get_client_ip
from institutions.models import Branches, College, CollegeCourse, CollegeReview, CollegeReviewUserVote, Degrees, Domain, CollegeReview, CollegeReviewMedia, SocialMediaGallary
from cnext_backend.apps.utils.helpers.response import SuccessResponse, ErrorResponse
from rest_framework import status
from users.models import User
from django.conf import settings
from seo.models import UrlAlias
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.files.storage import default_storage
import math
import datetime
from PIL import Image
from cnext_backend.apps.institutions.helpers.college_helper import get_user_name_review,get_course_name_review
from institutions.helpers import url_helper
from utils.helpers.common import get_profile_picture_url
from cnext_backend.services.mongo_service import MongoUtils
from cnext_backend.services.cloudfront_service import CloudFrontService
import requests,jsonpickle,os
def get_profile_picture_url(profile_picture):
    if profile_picture and 'https' not in profile_picture:
        profile_picture = f"{settings.CDN_MEDIA_DIR}{profile_picture}"
    return profile_picture


def url_from_user_id(user_id):
    url = f'https://www.careers360.com/user/{user_id}'
    return url

def send_review_submission_mail(instance, **kwargs):
    if instance.wmailer_status ==0 and instance.mark_status=='tbd':
        user_obj = User.objects.filter(id=instance.uid).values('name','email').first()
        username = user_obj['name'] if user_obj else None
        user_email = user_obj['email'] if user_obj else None
        college_name = College.objects.filter(id=instance.college_id).values('name').first()['name'] if instance.college_id else None
        current_year = datetime.datetime.now().year
        html_content = f"""
        <html>
            <head>
            <meta charset="utf-8">
            <title>Mailer from Ticketing Service</title>
                
            <link href="https://fonts.googleapis.com/css2?family=Open+Sans:wght@300;400;600;700&display=swap" rel="stylesheet">
            <link href="https://fonts.googleapis.com/css2?family=Lora:wght@400;600;700&display=swap" rel="stylesheet">	
                
            </head>
            <body style="background-color: #fff;">
                <table bgcolor="#f2f2f2" border="0" cellspacing="0" cellpadding="0" style="margin:0 auto;background-color:#f2f2f2">
    <tbody>
        <tr>
        <td bgcolor="#f2f2f2" width="500" style="width:375pt;padding:50px 50px 10px 50px;border:1px solid #e5e5e5"><table width="100%" border="0" cellspacing="0" cellpadding="0" style="color:#211f20;font:16px/21px Arial">
            <tbody>
                <tr>
                <td bgcolor="#3a4d95" style="padding:26px 30px"><table width="100%" border="0" cellspacing="0" cellpadding="0">
                    <tbody>
                        <tr>
                        <td align="left"><a href="https://www.careers360.com/" style="text-decoration:none;border:none" target="_blank" ><img src="https://static.careers360.mobi/images/logo.png" style="display:block" alt="careers360" class="CToWUd" data-bit="iit"></a></td>
                        <td align="right">
                            <a href="https://play.google.com/store/apps/details?id=org.careers.mobile" style="border-radius:4px;background-color:#02a569;color:#fff;text-decoration:none;font-size:9px;font-weight:bold;text-align:center;font-family:Arial;padding:3px 4px 2px 4px;text-transform:uppercase;vertical-align:middle" target="_blank">Get App</a>
                        </td>
                        </tr>
                    </tbody>
                    </table></td>
                </tr>
                <tr>
                <td>
                    <table border="0" cellspacing="0" cellpadding="0" width="100%" style="background-color:#fff;padding:25px 30px 25px;font-size:16px">
                    <tbody>
                        <tr>
                        <td style="padding:2px 0 0;color:#666;font-size:14px;font-weight:normal;font-family:Arial">Thank you <strong>{username}</strong>!</td>
                        </tr>
                        <tr>
                            <td style="padding:4px 0 0;color:#666;font-size:14px;font-weight:normal;font-family:Arial">Thanks for taking time for reviewing one of the college listed on Careers360.</td>
                        </tr>
                        <tr>
                            <td style="padding:4px 0 0;color:#666;font-size:14px;font-weight:normal;font-family:Arial">You reviewed <strong>{college_name}</strong></td>
                        </tr>
                        <tr>
                            <td style="padding:4px 0 0;color:#666;font-size:14px;font-weight:normal;font-family:Arial">The review will be published after verification by moderators. It usually takes close to 24-72 hrs for the review to be verified.</td>
                        </tr>
                        <tr>
                            <td height="20"></td>
                        </tr>

                        <tr>
                            <td style="padding:4px 0 0;color:#666;font-size:14px;font-weight:normal;font-family:Arial">Copyright © {current_year} Careers360.com, All rights reserved<br>Cheers,
                                <br>Team Careers360</td>
                        </tr>
                    </tbody>
                    </table></td>
                </tr>


                <tr>
                <td bgcolor="#f2f2f2"><table width="100%" border="0" cellspacing="0" cellpadding="0">
                    <tbody>

                        <tr>
                        <td style="text-align:center;padding:10px 15px 0"><div style="max-width:110px;width:100%;display:inline-block;color:#666666;font-size:14px;padding-top:10px;vertical-align:top;padding-bottom:12px"> <img style="float:left;margin-right:10px" src="https://static.careers360.mobi/images/footer-icon-01.png" alt="" class="CToWUd" data-bit="iit">
                            <div style="float:left;text-align:left"> <span style="display:block;line-height:11px">150M+</span> <span style="color:#999999;display:block;font-size:12px;line-height:19px">Students</span> </div>
                            </div>
                            <div style="max-width:110px;width:100%;display:inline-block;color:#666666;font-size:14px;padding-top:10px;vertical-align:top;padding-bottom:12px"> <img style="float:left;margin-right:10px" src="https://static.careers360.mobi/images/footer-icon-02.png" alt="" class="CToWUd" data-bit="iit">
                            <div style="float:left;text-align:left"> <span style="display:block;line-height:11px">30,000+</span> <span style="color:#999999;display:block;font-size:12px;line-height:19px">Colleges</span> </div>
                            </div>
                            <div style="max-width:110px;width:100%;display:inline-block;color:#666666;font-size:14px;padding-top:10px;vertical-align:top;padding-bottom:12px"> <img style="float:left;margin-right:10px" src="https://static.careers360.mobi/images/footer-icon-03.png" alt="" class="CToWUd" data-bit="iit">
                            <div style="float:left;text-align:left"> <span style="display:block;line-height:11px">500+</span> <span style="color:#999999;display:block;font-size:12px;line-height:19px">Exams</span> </div>
                            </div>
                            <div style="max-width:110px;width:100%;display:inline-block;color:#666666;font-size:14px;padding-top:10px;vertical-align:top;padding-bottom:12px"> <img style="float:left;margin-right:10px" src="https://static.careers360.mobi/images/footer-icon-04.png" alt="" class="CToWUd" data-bit="iit">
                            <div style="float:left;text-align:left"> <span style="display:block;line-height:11px">1500+</span> <span style="color:#999999;display:block;font-size:12px;line-height:19px">E-books</span> </div>
                            </div></td>
                        </tr>
                        <tr>
                        <td style="text-align:center;padding:0 0 2px">
                            <a href="https://www.facebook.com/Careers360" style="display:inline-block;margin:2px 1px 0px 0" target="_blank" ><img src="https://static.careers360.mobi/images/fb.jpg" alt="fb" class="CToWUd" data-bit="iit"></a>
                            <a href="https://twitter.com/careers360" style="display:inline-block;margin:2px 1px 0px 0" target="_blank" ><img src="https://static.careers360.mobi/images/twitter.jpg" alt="twitter" class="CToWUd" data-bit="iit"></a>
                            <a href="https://www.youtube.com/mycareers360" style="display:inline-block;margin:2px 1px 0px 0" target="_blank" ><img src="https://static.careers360.mobi/images/youtube.jpg" alt="Youtube" class="CToWUd" data-bit="iit"></a>
                            <a href="https://blog.careers360.com/" style="display:inline-block;margin:2px 1px 0px 0" target="_blank" ><img src="https://static.careers360.mobi/images/medium.png" alt="Medium" class="CToWUd" data-bit="iit"></a>
                        </td>
                        </tr>

                    </tbody>
                    </table></td>
                </tr>
            </tbody>
            </table></td>
        </tr>
    </tbody>
    </table>
            </body>
            </html>
    """
        
        body_fields ={
            "status":True
        }
        context = {
            "subject": "Thanks for your review",
            "to": user_email,
            "cc": "",
            "bcc": "",
            "from_email": os.getenv('EMAIL_FROM'),
            "html": html_content,
            "body_fields":body_fields
        }

        mailer_service_url = 'https://mailer-service.careers360.com/api/1/mailer/send'
        # 'http://cnext-mailer-staging-service/api/1/mailer/send'
        # 'https://mailer-service.careers360.de/api/1/mailer/send'
        headers = {
            'x-api-key': os.getenv('WEB_API_KEY'),
            'Content-Type': 'application/json'
        }
        
        r = requests.post(mailer_service_url, json=context, headers=headers)
        # print(context)
        return r.status_code

def desired_format_date(date_str:str, format:str)-> str:
    """Converts date string to desired format
    Note: date string should be in this format : "%Y-%m-%d"

    Args:
        date_str (str): date string in "%Y-%m-%d" format
        format (str): desired date format eg: "%d %b '%y"

    Returns:
        str: date string
    """    
        
    if not date_str:
        return date_str
    return datetime.datetime.strptime(date_str, "%Y-%m-%d").strftime(format)

def course_url(course_id, college_id):

    try:
        alias = UrlAlias.objects.values_list('alias', flat=True).get(
            source=f'college/{college_id}/course/{course_id}')
        if 'courses-certifications' in alias:
            url = f'https://www.careers360.com/{alias}'
        else:
            url  = f'https://www.careers360.com/{alias}'
    except Exception as e:
        return None
    return url


def college_url(college_id):

    try:
        alias = UrlAlias.objects.values_list(
            'alias', flat=True).get(source=f'college/{college_id}')
        url = f'{alias}'
    except Exception as e:
        return None
    return url


class SearchHelper():
        
    def college_query_helper(self, query, page_type):
        if page_type == 'review_listing':
            colleges = College.objects.filter(
                Q(name__istartswith=query) |
                Q(short_name__istartswith=query) |
                Q(former_name__istartswith=query) |
                Q(official_college_name__istartswith=query)
            ).filter(status=1,published='published').values('id', 'name')
            return colleges[:50]
        else:
            college_with_courses = CollegeCourse.objects.filter(published='published', status=1).values_list('college_id' , flat=True).distinct()
            colleges = College.objects.filter(id__in=college_with_courses).filter(
            Q(name__istartswith=query) |
            Q(short_name__istartswith=query) |
            Q(former_name__istartswith=query) |
            Q(official_college_name__istartswith=query)
            ).filter(status=1,published='published').values('id', 'name')
            return colleges[:50]

    def college_course_helper(self, college_ids):
        college_with_courses = CollegeCourse.objects.values_list('college_id' , flat=True).distinct()
        colleges_without_courses = College.objects.filter(~Q(id__in=college_with_courses)).values_list('id',flat=True).distinct()
        college_id = college_ids[0]
        college = College.objects.exclude(id__in=colleges_without_courses).filter(
            id=college_id, status=1, published='published').values('id', 'name')

        college_filter = {'entity_reference': college_id,
                          'status': 1, 'published': 'published'}
        col = College.objects.exclude(id__in=colleges_without_courses).filter(
            **college_filter).values_list('id', flat=True).all()
        college_ids = []
        college_ids.append(college_id)
        for id in col:
            college_ids.append(id)
        
        clauses = ' '.join(['WHEN id=%s THEN %s' % (pk, i) for i, pk in enumerate(college_ids)])
        ordering = 'CASE %s END' % clauses
        

        college_list = College.objects.exclude(id__in=colleges_without_courses).filter(
            id__in=college_ids).extra(
           select={'ordering': ordering}, order_by=('ordering',)).values('name', 'id')
        
        course_filter = {'college_id__in': college_ids,
                         'status': 1, 'published': 'published'}
        courses = CollegeCourse.objects.filter(
            **course_filter).all().values('id', 'course_name', 'college__id')
        colleges_courses = dict()
        for crs in courses:
            temp_course_dict = {'id': crs['id'],
                                'course_name': crs['course_name']}
            if crs['college__id'] in colleges_courses.keys():
                colleges_courses[crs['college__id']].append(temp_course_dict)
            else:
                colleges_courses[crs['college__id']] = [temp_course_dict]

        course_list = list()
        for item in college_list:
            temp_dict = {
                'label': item['name'],
                'options': colleges_courses[item['id']] if item['id'] in colleges_courses.keys() else [],
            }
            course_list.append(temp_dict)

        return college, course_list

    def get_college_list(self, college_id):
        college_with_courses = CollegeCourse.objects.values_list('college_id' , flat=True).distinct()
        colleges_without_courses = College.objects.filter(~Q(id__in=college_with_courses)).values_list('id',flat=True).distinct()
        if college_id:
            selected_colleges = College.objects.exclude(id__in=colleges_without_courses).filter(
                id__in=college_id, status=1, published='published').values('id', 'name')
            additional_colleges_count = 50 - len(college_id)
            additional_colleges = College.objects.exclude(id__in=colleges_without_courses).filter(
                ~Q(id__in=college_id), status=1, published='published'
            ).values('id', 'name')[:additional_colleges_count]

            colleges = list(selected_colleges) + list(additional_colleges)


        if not college_id:
            colleges = College.objects.exclude(id__in=colleges_without_courses).filter(
                status=1, published='published').values('id', 'name')[:50]
        return colleges


def get_graduation_year_range():
    current_year = datetime.datetime.now().year
    start_year = current_year + 5
    end_year = current_year - 50
    year_range = list(range(start_year, end_year + 1,-1))
    return [{'year': year} for year in year_range]



class DraftReviewHelper():
    def __init__(self, review_id):
        self.review_id = review_id

    def draft_review_data(self):
        colleges_subquery = College.objects.filter(id=OuterRef('college_id'))
        logo_subquery = SocialMediaGallary.objects.filter(
            college_id=OuterRef('college_id'))
        data = CollegeReview.objects.filter(id=self.review_id).annotate(college_name=Subquery(colleges_subquery.values('name')),
                                                                        logo=Subquery(
                                                                            logo_subquery.values('logo')),
                                                                        course_name=F(
                                                                            'college_course__course_name'),
                                                                        grad_year=ExtractYear(F('graduation_year'))).values(
            'title', 'logo', 'college_name', 'post_anonymously', 'course_name', 'grad_year', 'infra_rating', 'college_infra',
            'faculty_rating', 'academics', 'placement_rating', 'placements', 'affordability_rating', 'value_for_money',
            'college_life_rating', 'campus_life', 'overall_rating', 'anything_else', 'recommend_this_college', 'referral_code'
        )
        data_dict = data[0]
        data_dict.update(
            {"logo": f"{settings.CDN_MEDIA_DIR}{data[0]['logo']}"})
        data_dict['review_media'] = CollegeReviewMedia.objects.filter(review_id=self.review_id).annotate(media_url=Concat(
            Value(settings.CDN_MEDIA_DIR), F('media_path'), output_field=TextField())).values('id', 'media_url', 'media_type')

        return data_dict

    def generate_unique_referral_code(self):
        """
        Gernerate unique referral code
        :return:
        """
        unique_ref_code = True
        while unique_ref_code:
            ref_code = ''.join(random.choices(
                string.ascii_uppercase + string.digits, k=7))
            ref_code = 'C360-' + ref_code
            try:
                ref_code_found = CollegeReview.objects.filter(
                    own_referral_code=ref_code).count()
                if ref_code_found:
                    unique_ref_code = True
                else:
                    unique_ref_code = False
            except:
                unique_ref_code = False
                pass
        return ref_code


class SubmitReviewHelper():
    def get_slug_from_college_id(self, college_id):
        slug = UrlAlias.objects.filter(source=f"college/{college_id}").first()
        return slug.alias if slug else None


class ImageToWebp():
    def convert_to_webp(self, image, quality=75):
        img = Image.open(image)
        webp_output = BytesIO()
        img.save(webp_output, format='WEBP', quality=quality)
        webp_output.seek(0)
        original_name = image.name.rsplit('.', 1)[0]
        webp_image = InMemoryUploadedFile(
            webp_output, None, f'{original_name}.webp', 'image/webp',
            webp_output.getbuffer().nbytes, None
        )
        return webp_image

    def upload_image(self, image, image_path):
        webp = self.convert_to_webp(image)
        image_path = image_path + webp.name
        # Save the uploaded image to your S3 bucket
        with default_storage.open(image_path, 'wb') as img_file:
            for chunk in webp.chunks():
                img_file.write(chunk)
        return webp.name


class ReviewDataHelper:
    def get_review_data(self, request, page): 
        
        from cnext_backend.apps.institution_review.helpers.reviews_mongo_helper import MongoUtils
        data,count = MongoUtils().get_college_review_data(request)
        review_category_wiki = {
            1: 'college_infra',
            2: 'academics',
            3: 'placements',
            4: 'value_of_money',
            5: 'campus_life',
        }
        review_category_list = [1,2,3,4,5]
        total_reviews = count    
        per_page = 20
        total_pages = math.ceil(total_reviews / per_page)
        review_details_list = []
        reviews_to_show = list(data)
        review_category = []
        if request.GET.get('review_category'):
            review_category = set(review_category_list) - set([int(id) for id in request.GET.get('review_category').split(',') if id.strip().isdigit()])
            review_category = list(review_category) 
   
        for review in reviews_to_show:
            review.pop('_id')
            if 'date' in review:
                review['date'] = desired_format_date(review['date'],"%d %b '%y")
            image_list = []
            for item in review['images']:
                x = item.replace("cache.careers360.mobi/media","cnextassets.careers360.com/media_colleges")
                image_list.append(x)
            review['images'] = image_list
            print(review['images'])
            if review_category:
                for category in review_category:
                    if review.get(review_category_wiki[category]):
                        review.pop(review_category_wiki[category])
        if reviews_to_show:
            review_details_list = reviews_to_show
        context = {
            "Review_details": review_details_list,
            "Reviews_count": total_reviews,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total_pages": total_pages,
                "prev": True if page > 1 else False,
                "next": True if page < total_pages else False}, }
        data.close()
        return context

    def get_most_helpful_review_ids(self):
        most_helpful_reviews = CollegeReviewUserVote.objects.filter(value=1).values('review_id').annotate(vote_count=Count('review_id')).order_by('-vote_count')
        sorted_ids = [review['review_id'] for review in most_helpful_reviews]
        return sorted_ids
    
    def convert_string_to_id(self,key):
        id_list = [int(id) for id in self.request.GET.get(key, '').split(',') if id.strip().isdigit()]
        return id_list
    
   

def get_breadcrumb(request, version, format=None):
    page_type = str(request.GET.get('page_type', "review_listing"))
    domain = f'https://www{settings.SESSION_DOMAIN_NAME}'
    listing = f'{domain}/colleges/reviews'
    if page_type == 'review_listing':
        meta_tags = {
            'meta_title': 'College Reviews – Careers360.com',
            'og_title': 'College Reviews – Careers360.com',
            'meta_desc': 'College Reviews- Careers360 provides you review of colleges across India posted by students and alumni for students.',
            'og_desc': 'College Reviews- Careers360 provides you review of colleges across India posted by students and alumni for students.',
            'og_type': 'Website',
            'og_url': 'https://www.careers360.com/colleges/reviews',
            'og_site_name': 'Careers360'
        }
    else:
        meta_tags = {
            'meta_title': 'Review Your College – Careers360.com',
            'og_title': 'Review Your College – Careers360.com',
            'meta_desc': 'Help other Students by Writing Review and Providing Rating to The College You Attend Based on Infrastructure, Academics, Placements and Campus Life.',
            'og_desc': 'Help other Students by Writing Review and Providing Rating to The College You Attend Based on Infrastructure, Academics, Placements and Campus Life.',
            'og_type': 'Website',
            'og_url': 'https://www.careers360.com/colleges/reviews/write-review',
            'og_site_name': 'Careers360'
        }
    breadcrumbs = [
        {"label": "Home", "url": domain},
        {"label": "College Reviews", "url": listing}
    ]
    breadcrumb_mapping = {
        'review_draft': "Draft Review",
        'preview_review': "Preview & Publish",
        'write_review': "Write a Review"
    }
    if page_type in breadcrumb_mapping:
        label = breadcrumb_mapping[page_type]
        breadcrumbs.append({"label": label, "url": None})

    return breadcrumbs, meta_tags

def review_filter_cache_helper(request):        
        st = ''
        for key,value in request.GET.items():
            if value and key!='flag':
                st += "_" + key + "_" + value

        cache_key = "review_listing_filter_" + st
        if request.GET.get("flag"):
            cache.delete(cache_key)
            # cloud_front_obj = CloudFrontService(path_list=['/colleges/reviews/*'], entity_type="college_reviews",distribution_id=settings.AWS_DISTRIBUTION_ID)
            # cloud_front_obj.cdn_purge_urls()
        data=cache.get(cache_key)
        return cache_key,data

def review_listing_cache_helper(request):        
        st = ''
        for key,value in request.GET.items():
            if value and key!='flag':
                st += "_" + key + "_" + value

        cache_key = "review_listing_" + st
        if request.GET.get("flag"):
            cache.delete(cache_key)
            # cloud_front_obj = CloudFrontService(path_list=['/colleges/reviews/*'], entity_type="college_reviews",distribution_id=settings.AWS_DISTRIBUTION_ID)
            # cloud_front_obj.cdn_purge_urls()
        data=cache.get(cache_key)
        return cache_key,data


def get_my_review_votes(request, review_ids):
    uid = request.GET.get('uid')
    flattened_list = []
    if uid:
        my_vote_list = CollegeReviewUserVote.objects.filter(uid=uid).values('review_id','value').annotate(max_created=Max('added_on')).order_by('-max_created')
        vote_up_list=my_vote_list.filter(value=1).values_list('review_id',flat=True)
        flattened_list = list(vote_up_list)
    vote_count=CollegeReviewUserVote.objects.filter(value=1,review_id__in=review_ids).values('review_id').annotate(count=Count('value'))
    context={"my_votes":flattened_list, "review_votes_count":vote_count}
    return context

class ReviewVoteHelper():

    def get_vote_count(self,review_id):
        # sum_value = CollegeReviewUserVote.objects.filter(review_id=review_id).aggregate(Sum('value'))['value__sum']
        sum_value = CollegeReviewUserVote.objects.filter(value='1', review_id=review_id).count()
        context = {'review_id':review_id, 'votes':sum_value}
        return context

    def create_vote(self,review_id,request):
        present = CollegeReviewUserVote.objects.filter(review_id=review_id,uid=request.data['uid'])
        return present

def import_mysql_connection():
    # Reload DB connections in thread
    from django.db import connections
    for conn in connections.all():
        conn.connect()
def prepare_and_insert_review_in_mongo(review_id):
        from django.db import connection
        review = CollegeReview.objects.filter(id=review_id).first()
        reviews_dict = dict()
        db = MongoUtils()
        user_ids = []
        
        reviews_dict['review_id'] = review.id
        collection = "college_reviews"
        user_ids.append(review.uid)
        users = User.objects.filter(id__in=user_ids).values_list('id','username','profile_picture')
        user_data_dict = {user[0]: (user[1], user[2]) for user in users}
        streams_dict = dict(Domain.objects.filter(is_stream=1).values_list('id', 'name'))
        print(review, '------->>>>>>>>>>>>>>>>>>www')
        reviews_dict['course_data'] = {}
        reviews_dict['college_data']={}
        reviews_dict['college_id'] = review.college_id
        if hasattr(review, 'uid'): reviews_dict['user_id'] = review.uid if review.uid else None
        if hasattr(review, 'uid'): reviews_dict['user_data'] = {
                                        "user_url": f"https://www.careers360.com/user/{review.uid}" if review.uid else None}
        if review.uid and user_data_dict.get(review.uid):
            reviews_dict['user_data']['name'] = user_data_dict[review.uid][0] if review.uid else None
            reviews_dict['user_data']['profile_picture'] = user_data_dict[review.uid][0] if review.uid else None
        else:
            reviews_dict['user_data']['name'] = None
            reviews_dict['user_data']['profile_picture'] = None

        try:
            if hasattr(review, 'college_course'): reviews_dict['college_course_id'] = review.college_course.id
        except:
            pass
        
        try:
            if hasattr(review, 'college_course'): reviews_dict['branch_id'] = review.college_course.branch.id
        except:
            pass
        
        try:
            if hasattr(review, 'college_course'): reviews_dict['branch_name'] = review.college_course.branch.name
        except:
            pass

        try:    
            if hasattr(review, 'college_course'): reviews_dict['study_mode'] = review.college_course.study_mode
        except:
            pass
        
        try:
            if hasattr(review.college_course, 'degree'): reviews_dict['degree_id'] = review.college_course.degree.id
        except:
            pass

        try:
            if hasattr(review.college_course, 'degree'): reviews_dict['degree_name'] = review.college_course.degree.name
        except:
            pass

        try:
            if hasattr(review, 'college_course'): reviews_dict['stream_id'] = review.college_course.degree_domain
        except:
            pass

        try:
            if hasattr(review, 'college_course'): reviews_dict['stream_name'] = streams_dict[review.college_course.degree_domain]
        except:
            pass
        
        try:
            if hasattr(review, 'college_course'): reviews_dict['course_data']['course_name'] = review.college_course.course_name
        except:
            pass

        try:
            if hasattr(review, 'college_course'): reviews_dict['course_data']['course_url'] = course_url(review.college_course.id,review.college_course.college.id)
        except:
            pass

        try:
            if hasattr(review, 'college_course'): reviews_dict['course_data']['published'] = review.college_course.published
        except:
            pass

        try:
            if hasattr(review, 'college_course'): reviews_dict['college_data']['college_name'] = review.college_course.college.name
        except:
            pass

        try:
            if hasattr(review, 'college_course'): reviews_dict['college_data']['college_url'] = f"https://www.careers360.com/{college_url(review.college_course.college.id)}"
        except:
            pass

        try:
            if hasattr(review, 'college_course'): reviews_dict['college_data']['published'] = review.college_course.college.published
        except:
            pass

        # if hasattr(review, 'college_course'): reviews_dict['course_data'] = {
        #     'course_name': review.college_course.course_name if review.college_course else None,
        #     'course_url': course_url(review.college_course.id,review.college_course.college.id),
        #     'published': review.college_course.published if review.college_course else None
        # }

        # if hasattr(review, 'college_course'):reviews_dict['college_data'] = {
        #     'college_name': review.college_course.college.name if review.college_course else None,
        #     'college_url': f"https://www.careers360.com/{college_url(review.college_course.college.id)}" if review.college_course else None,
        #     'published': review.college_course.college.published if review.college_course else None
        # }
        if hasattr(review, 'title'):reviews_dict['title'] = review.title
        try:
            if hasattr(review, 'updated_on'):reviews_dict['date'] = review.updated_on.strftime("%Y-%m-%d") if review.updated_on else None
        except:
            pass
        if hasattr(review, 'post_anonymously'): reviews_dict['post_anonymously'] = review.post_anonymously
        try:
            if hasattr(review, 'graduation_year'):reviews_dict['batch'] = review.graduation_year.strftime("%Y-%m-%d") 
        except:
            pass
        if hasattr(review, 'overall_rating'):reviews_dict['overall_rating'] = review.overall_rating 
        if hasattr(review, 'infra_rating'):reviews_dict['infra_rating'] = review.infra_rating
        if hasattr(review, 'college_infra'):reviews_dict['college_infra'] = review.college_infra
        if hasattr(review, 'placement_rating'):reviews_dict['placement_rating'] = review.placement_rating
        if hasattr(review, 'placements'):reviews_dict['placements'] = review.placements
        if hasattr(review, 'faculty_rating'):reviews_dict['faculty_rating'] = review.faculty_rating
        if hasattr(review, 'academics'):reviews_dict['academics'] = review.academics
        if hasattr(review, 'affordability_rating'):reviews_dict['affordability_rating'] = review.affordability_rating
        if hasattr(review, 'value_of_money'):reviews_dict['value_for_money'] = review.value_for_money
        if hasattr(review, 'college_life_rating'):reviews_dict['college_life_rating'] = review.college_life_rating
        if hasattr(review, 'campus_life'):reviews_dict['campus_life'] = review.campus_life
        if hasattr(review, 'anyhting_else'):reviews_dict['anything_else'] = review.anything_else
        if hasattr(review, 'mark_status'):reviews_dict['mark_status'] = review.mark_status
        reviews_dict['images'] = [f"https://cache.careers360.mobi/media/{image.media_path}" for image in CollegeReviewMedia.objects.filter(review_id=review.id,media_type='review_image')]
        reviews_dict['votes'] = CollegeReviewUserVote.objects.filter(value='1', review_id=review.id).count()
        reviews_dict['detail_length'] = 0
        if reviews_dict.get('anything_else'):
            reviews_dict['detail_length'] += len(reviews_dict.get('anything_else'))
        if reviews_dict.get('title'):
            reviews_dict['detail_length'] += len(reviews_dict.get('title'))
        #review_doc = db.mongo_db_find_one(collection, {'review_id': review_id})
        #if not review_doc:
            #db.mongo_db_insert_one(collection,reviews_dict)
        #if review_doc:
        db.mongo_db_update(collection,{'review_id': review_id}, reviews_dict,upsert=True)
        CollegeReview.objects.filter(id=review_id).update(is_sync=1)
        connection.close()
        return reviews_dict

def data_sync_helper(review_id):
    from cnext_backend.apps.institution_review.helpers.review_kafka_helper import ReviewKafka
    review_ids = [] 
    if review_id:
        CollegeReview.objects.filter(id=review_id).update(is_sync=0)
        review_ids.append(review_id)
    ReviewKafka().publish_reviews_topics(review_ids=review_ids)
    context = {"message":"Success"}
    return context