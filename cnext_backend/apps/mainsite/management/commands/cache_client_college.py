from click import option
from django.core.management.base import BaseCommand
from cnext_backend.services.institute_service import InstituteService
from django.core.cache import cache
from parso import parse
from institutions.models import College,EntityUpdate
import concurrent.futures

class Command(BaseCommand):

    help = "Generate cached instances for client college detail page"

    
    def handle(self, *args, **options):
        college_id = None #Cache Key Delete and rebuild
        college_id_offset = None
        institute_service = InstituteService()
        chunk_size = 50
        

        college_ids = College.objects.filter(adm_client=1).values('id')

        for i in range(0,len(college_ids),chunk_size):
            chunk_colleges = college_ids[i:i+chunk_size]
            initiated_college_ids = [i.get('id') for i in chunk_colleges]

            self.stdout.write(self.style.WARNING('\n\nRunning for next 50---->>>>>>>>'))
            try:
                with concurrent.futures.ThreadPoolExecutor(20) as workers:
                    result = [workers.submit(institute_service.build_college_cache_with_args,[college_id],flag=1) for college_id in initiated_college_ids]
                    for f in concurrent.futures.as_completed(result):
                        print(f.result)
            except Exception as e:
                with concurrent.futures.ThreadPoolExecutor(5) as workers:
                    result = [workers.submit(institute_service.build_college_cache_with_args,[college_id],flag=1) for college_id in initiated_college_ids]
                    for f in concurrent.futures.as_completed(result):
                        print(f.result)
            
            self.stdout.write(self.style.SUCCESS('Successfully run'))

        
        

        
