import csv
import requests
import threading
from django.conf import settings
from django.core.management.base import BaseCommand
import concurrent.futures

from institutions.models import College

from cnext_backend.services.institute_service import InstituteService
from institutions.helpers.url_helper import college_url
from cnext_backend.services.cdn_cache_service import cdn_purge_urls

class Command(BaseCommand):

    help = "Generate cached instances for college detail page"

    def add_arguments(self, parser):
        parser.add_argument("-cids", "--college_ids", type=int, nargs='*', help="College ids for clearing cache.")
        parser.add_argument("-capis", "--college_apis", type=str, nargs='*', help="College Apis for clearing cache..")

    def update_apis(self, api, college_id):
        headers = {
            'Content-Type': 'application/json',
            'x-api-key': settings.WEB_API_KEY
        }
        requests.get(api, headers=headers)
        urls = college_url(college_id)
        print("urls =>  ", urls)
        if urls:
            update_cdn = threading.Thread(target=cdn_purge_urls, args=([urls],), kwargs={'entity_type': 'college', 'article_type': None})
            update_cdn.start()

            reload_page_thread = threading.Thread(target=institution_service.reload_page_after_invalidation, kwargs={'colleges_count': 10})
            reload_page_thread.start()

    def handle(self, *args, **options):

        if options['college_ids']:
            college_ids = options['college_ids']
        else:
            college_ids = College.objects.filter(published="published").values_list('id', flat=True)

        all_api_list = []
        if options['college_apis'] and 'all_apis' in options['college_apis']:
            for cid in college_ids:
                api_dict = {}
                api = f"{settings.BASE_URL}api/1/institution/update-college-cache?entity_type=college&entity_id={cid}"
                api_dict['college_id'] = cid
                api_dict['api'] = api
                all_api_list.append(api_dict)

        elif options['college_apis'] and not 'all_apis' in options['college_apis']:
            for cid in college_ids:
                for endpoint in options['college_apis']:
                    api_dict = {}
                    api = f"{settings.BASE_URL}api/1/institution/{endpoint}?college_id={cid}&flag=1"
                    api_dict['college_id'] = cid
                    api_dict['api'] = api
                    all_api_list.append(api_dict)

        with concurrent.futures.ThreadPoolExecutor(30) as workers:
            api_result = [workers.submit(self.update_apis, col_obj.get("api"), col_obj.get("college_id")) for col_obj in all_api_list]
            concurrent.futures.wait(api_result)

        print("CACHING... DONE")
