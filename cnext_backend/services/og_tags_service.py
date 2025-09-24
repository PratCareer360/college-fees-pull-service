from datetime import datetime
from django.db.models.aggregates import Count
from django.db.models import F, Q
from requests import get
from io import BytesIO
from PIL import Image
from content.models import Article
from seo.models import UrlAlias, MetaTags
from institutions.models import College, SocialMediaGallary


class ogTagsService():
    def __init__(self, *args, **kwargs):
        self.college = args[0] if args[0] else ''



    def createOgTags(self):
        image_url        =   ""
        image_end_point =   "https://cache.careers360.mobi/media"
        og_site_name    =   "@careers360"
        image_width     =   250
        image_height    =   260
        logo_image      =   "https://cache.careers360.mobi/media/presets/250X260/images/frontend/desktop/c-logo-250-250.png"
        imageUrl        =   None
        og_type         =   "website"
        twitter_card    =   "summary_large_image"
        og_type_dict    =   {4:"college-view",5:"website",77:"website",6:"website",8:"college-admission-view",47:"website",7:"website",9:"website",75:"website",10:"website",65:"website",36:"website",80:"website"}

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
                collegeID = College.objects.filter(published='published',status=1).values('id')[index:offset]


            for college in collegeID:
                og_title = ""
                og_desc = ""
                source = f"college/{college['id']}/"
                collegeUrls = UrlAlias.objects.filter(Q(source__startswith=source) | Q(source=f"college/{college['id']}")).values('id','url_meta_pattern_id','source','alias')

                for url in collegeUrls:
                    og_type = og_type_dict[url['url_meta_pattern_id']]
                    metaDetails = MetaTags.objects.filter(page_url=url['id']).values('title','meta_desc')

                    if metaDetails:
                        og_title = metaDetails[0]['title']
                        og_desc = metaDetails[0]['meta_desc']


                    collegeLogo = SocialMediaGallary.objects.filter(college_id=college['id']).values('logo')
                    if collegeLogo:
                        imageUrl = collegeLogo[0]['logo']

                    if imageUrl:
                        og_image_url = image_end_point+'/'+imageUrl
                        try:
                            image_raw = get(og_image_url)
                            image = Image.open(BytesIO(image_raw.content))
                            og_image_width, og_image_height = image.size
                        except:
                            continue

                    else:
                        og_image_url = logo_image
                        og_image_width = image_width
                        og_image_height = image_height

                    print(og_type)
                    print(og_site_name)
                    print(url['alias'])
                    print(og_title)
                    print(og_desc)
                    print(og_image_url)


                    metaObject = MetaTags.objects.filter(page_url=url['id'])
                    print(metaObject)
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
                    else:
                        print("________Creat new !!")
                        MetaTags.objects.create(
                            page_url = url['id'],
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
                            created_by = 1,
                            updated_by = 1,
                            status = 1

                    )


