from django.core.management.base import BaseCommand, CommandError
from cnext_backend.services.og_tags_service import ogTagsService
from institutions.models import College,SocialMediaGallary
from seo.models import UrlAlias,MetaTags
from datetime import datetime
from django.db.models.aggregates import Count
from django.db.models import F, Q
from requests import get
from io import BytesIO
from PIL import Image
from content.models import Article
from seo.models import UrlAlias, MetaTags
from institutions.models import College, SocialMediaGallary
from institutions.helpers.constants import FEES_PAGE_META_PATTERN_ID


class Command(BaseCommand):
    
    college = None
    def add_arguments(self, parser):
        parser.add_argument('--college')

    def handle(self, *args, **options):
        self.college = options.get('college')
        image_url        =   ""
        image_end_point =   "https://cache.careers360.mobi/media"
        #"https://cache.careers360.mobi/media"
        og_site_name    =   "@careers360"
        image_width     =   250
        image_height    =   260
        logo_image      =   "https://cache.careers360.mobi/media/presets/250X260/images/frontend/desktop/c-logo-250-250.png"
        imageUrl        =   None
        og_type         =   "website"
        twitter_card    =   "summary_large_image"
        og_type_dict    =   {4:"college-view",5:"website",77:"website",6:"website",8:"college-admission-view",47:"website",7:"website",9:"website",75:"website",10:"website",65:"website",36:"website",80:"website", FEES_PAGE_META_PATTERN_ID:'fees'}

        if self.college:
            totalCount = 1
        else:
            totalCount = College.objects.filter(published='published', status=1).count()
        print("Total Count => ",totalCount)     

        offset = totalCount if totalCount <= 10000 else 10000
        for index in range(0,totalCount, offset):
            print("index => ", index)
            if self.college:
                collegeID = College.objects.filter(id=self.college).values('id')
            else:
                collegeID = College.objects.filter(country_id=1,
                    published='published',status=1).values('id')[index:offset]


            for college in collegeID:
                print(college)
                og_title = ""
                og_desc = ""
                source = f"college/{college['id']}/fees"
                collegeUrls = UrlAlias.objects.filter(source = source).values('id','url_meta_pattern_id','source','alias')
                print("collegeUrls", collegeUrls)
                for url in collegeUrls:
                    try:
                        og_type = og_type_dict[url['url_meta_pattern_id']]
                        metaDetails = MetaTags.objects.filter(page_url=url['id']).values('title','meta_desc')
                        print("metaDetails", metaDetails)
                        if metaDetails:
                            og_title = metaDetails[0]['title']
                            og_desc = metaDetails[0]['meta_desc']


                        collegeLogo = SocialMediaGallary.objects.filter(college_id=college['id']).values('logo')
                        print("collegeLogo", collegeLogo)
                        if collegeLogo:
                            imageUrl = collegeLogo[0]['logo']
                        print(imageUrl, "imageUrl")
                        if imageUrl:
                            print("Inside IF")
                            og_image_url = image_end_point+'/'+imageUrl
                            print(og_image_url)
                            try:
                                image_raw = get(og_image_url)
                                image = Image.open(BytesIO(image_raw.content))
                                og_image_width, og_image_height = image.size
                            except Exception as e:
                                print(e)
                                continue

                        else:
                            print("Inside Else")
                            og_image_url = logo_image
                            og_image_width = image_width
                            og_image_height = image_height

                        metaObject = MetaTags.objects.filter(page_url=url['id'])
                        print(metaObject, "metaObject")
                        if metaObject:
                            metaObject.update(
                            meta_og_title = og_title,
                            meta_og_type = og_type,
                            meta_og_description = og_desc,
                            meta_og_url =   url['alias'],
                            meta_og_image = og_image_url,
                            meta_og_image_height = og_image_height,
                            meta_og_image_width = og_image_width,
                            twitter_card = twitter_card,
                            twitter_title = og_title,
                            twitter_desc = og_desc,
                            twitter_url = url['alias'],
                            twitter_image = og_image_url,
                            twitter_image_width = og_image_width,
                            twitter_image_height = og_image_height,
                            meta_og_site_name = og_site_name,
                        )
                    except Exception as e:
                        import os,sys
                        print(f"Error in {url} and College - {college}")
                        exc_type, exc_obj, exc_tb = sys.exc_info()
                        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
                        print(exc_type, fname, exc_tb.tb_lineno)
                        print(e)
                    