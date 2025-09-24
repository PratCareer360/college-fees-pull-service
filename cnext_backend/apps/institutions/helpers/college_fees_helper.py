
from cnext_backend.services.og_tags_service import ogTagsService
from institutions.models import College,SocialMediaGallary,FeeDetails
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
import os,sys
from datetime import datetime
from institutions.models import FeeOverview
from .constants import FEES_PAGE_META_PATTERN_ID

class CollegeFeesHelper:
    image_url        =   ""
    image_end_point =   "https://static-assets.careers360.de/media/"
    og_site_name    =   "@careers360"
    image_width     =   250
    image_height    =   260
    logo_image      =   "https://cache.careers360.mobi/media/presets/250X260/images/frontend/desktop/c-logo-250-250.png"
    imageUrl        =   None
    og_type         =   "website"
    twitter_card    =   "summary_large_image"
    og_type_dict    =   {4:"college-view",5:"website",77:"website",6:"website",8:"college-admission-view",47:"website",7:"website",9:"website",75:"website",10:"website",65:"website",36:"website",80:"website", FEES_PAGE_META_PATTERN_ID:'fees'}


        
    def main_method(self,college):
        print("main method called")
        try:
            self.update_fee_base_url(college)
            self.update_meta_tags(college)
            self.update_meta_og(college)
            self.update_missing_h1()
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno)
            
    
    def update_missing_h1(self):
        results = UrlAlias.objects.filter(
            Q(h1_tag="") | Q(h1_tag__isnull=True),
            source__regex=r'^college/\d+/fees$',
        )
        for result in results:
            source = result.source.split('/')[1]
            fees = FeeOverview.objects.filter(college_id = source)
            if fees.exists():
                fees = fees.first()
                fees.is_college_fee_updated =True
                fees.inital = 1
                fees.save()
        
    def update_fee_base_url(self,college):
        from institutions.models import FeeOverview
        print("update_fee_base_url method called")
        try:
            if college and college.published == 'unpublished':
                UrlAlias.objects.filter(
                    source=f"college/{college.id}/fees",
                    url_meta_pattern_id = FEES_PAGE_META_PATTERN_ID, 
                ).update(status=2, status_code=404)
                
            if college and college.published == 'published':
                fee_overview = FeeOverview.objects.filter(college = college)
                if fee_overview.exists():
                    if FeeDetails.objects.filter(fee_overview__in=fee_overview).exists():
                        current_year = datetime.now().year
                        UrlAlias.objects.filter(
                            url_meta_pattern_id = FEES_PAGE_META_PATTERN_ID,
                            source=f"college/{college.id}/fees"
                        ).update(status=1, status_code=200,
                                 h1_tag = f"{college.short_name or college.name} Fees {current_year}"
                                 )
                        
                        print("H1 updated ----->>>")
                        
        except Exception as e:
            print(e)    
    

    def update_meta_tags(self, college):
        print("update_meta_tags method called")
        try:
            url_alias = UrlAlias.objects.filter(source=f"college/{college.id}/fees").first()
            if url_alias:
                year = datetime.now().year
                meta_tags,_ = MetaTags.objects.update_or_create(
                    page_url=url_alias.pk,
                    defaults={
                        'title': f"{college.short_name or college.name} Fees Structure {year}: Admission, Courses & Hostel Fees",
                        'meta_desc': f"Check {college.short_name or college.name} fee structure for all courses, hostel, admission, transport & more. Download the brochure for complete yearly and total fees of {college.name}",
                        'meta_og_title': f"{college.short_name or college.name} Fees Structure {year}: Admission, Courses & Hostel Fees",
                        'meta_og_description': f"Check {college.short_name or college.name} fee structure for all courses, hostel, admission, transport & more. Download the brochure for complete yearly and total fees of {college.name}",
                        'status': 1
                    }
                )
                meta_tags.twitter_title = f"{college.short_name or college.name} Fees Structure {year}"
                meta_tags.twitter_desc = f"Check {college.short_name or college.name} fee structure for all courses, hostel, admission, transport & more. Download the brochure for complete yearly and total fees of {college.short_name or college.name}"
                meta_tags.save()
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)

    def update_meta_og(self,college):
        print("update_meta_og called")
        try:
            imageUrl=None
            og_title = ""
            og_desc = ""
            source = f"college/{college.id}/fees"
            collegeUrls = UrlAlias.objects.filter(source = source, url_meta_pattern_id=FEES_PAGE_META_PATTERN_ID).values('id','url_meta_pattern_id','source','alias')
            for url in collegeUrls:
                og_type = self.og_type_dict[url['url_meta_pattern_id']]
                metaDetails = MetaTags.objects.filter(page_url=url['id']).values('title','meta_desc')
                if metaDetails:
                    og_title = metaDetails[0]['title']
                    og_desc = metaDetails[0]['meta_desc']
                collegeLogo = SocialMediaGallary.objects.filter(college_id=college.id).values('logo')
                if collegeLogo:
                    imageUrl = collegeLogo[0]['logo']
                if imageUrl:
                    og_image_url = self.image_end_point+'/'+imageUrl
                    try:
                        image_raw = get(og_image_url)
                        image = Image.open(BytesIO(image_raw.content))
                        og_image_width, og_image_height = image.size
                    except Exception as e:
                        exc_type, exc_obj, exc_tb = sys.exc_info()
                        fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
                        print(exc_type, fname, exc_tb.tb_lineno,e)
                        og_image_url = self.logo_image
                        og_image_width = self.image_width
                        og_image_height = self.image_height
                        
                else:
                    og_image_url = self.logo_image
                    og_image_width = self.image_width
                    og_image_height = self.image_height
                metaObject = MetaTags.objects.filter(page_url=url['id'])
                if metaObject:
                    metaObject.update(
                    meta_og_title = og_title,
                    meta_og_type = og_type,
                    meta_og_description = og_desc,
                    meta_og_url =   url['alias'],
                    meta_og_image = og_image_url,
                    meta_og_image_height = og_image_height,
                    meta_og_image_width = og_image_width,
                    twitter_card = self.twitter_card,
                    twitter_title = og_title,
                    twitter_desc = og_desc,
                    twitter_url = url['alias'],
                    twitter_image = og_image_url,
                    twitter_image_width = og_image_width,
                    twitter_image_height = og_image_height,
                    meta_og_site_name = self.og_site_name,

                )
                
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            print(exc_type, fname, exc_tb.tb_lineno,e)