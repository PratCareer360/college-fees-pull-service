from click import option
from django.core.management.base import BaseCommand
from cnext_backend.services.institute_service import InstituteService
from django.core.cache import cache
from parso import parse
from institutions.models import College,EntityUpdate
import concurrent.futures

class Command(BaseCommand):

    help = "Generate cached instances for college detail page"

    def add_arguments(self, parser):
        parser.add_argument('-c', '--college_id', type=int,nargs='*', help='specific college you want cache for')
        parser.add_argument('-co', '--college_id_offset', type=int, help='specific college you want cache to start from')
        parser.add_argument('-rc', '--rebuild_cache', type=int,nargs='*', help='specific colleges you want rebuild cache')
        parser.add_argument('-dl', '--delete_all', type=bool, help='build cache for all colleges')
        parser.add_argument('-ba', '--build_all', type=bool, help='build cache for all colleges')
        parser.add_argument('-eu', '--entity_update', type=bool, help='build cache from entity updates table')
        parser.add_argument('-f', '--file_name', help='file present in s3 you want to update colleges from')
    
    
    def handle(self, *args, **options):
        college_id = None #Cache Key Delete and rebuild
        college_id_offset = None
        build_all = None
        rebuild_cache = None
        update_from_s3 = 0
        rebuild_flag = 0
        entity_update = 0
        institute_service = InstituteService()
        
        if options['rebuild_cache']:
            rebuild_cache = 1
            rebuild_flag=1
            college_list = options['rebuild_cache']

        if options['college_id']:
            college_id = options['college_id']
        
        if options['college_id_offset']:
            college_id_offset = options['college_id_offset']
        
        if options['build_all']:
            build_all = options['build_all']

        if options['delete_all']:
            cache.delete_many('institute_*')
        
        if options['file_name']:
            update_from_s3=1
        
        if options['entity_update']:
            entity_update = options['entity_update']

        
        if entity_update:
            from time import sleep
            college_ids = EntityUpdate.objects.filter(status__in=[0,1,3],entity_type='college',entity__country_id=1,entity__published='published').values('entity','id').exclude(entity__country_id=None)
            chunk_size = 50
            for i in range(0,len(college_ids),chunk_size):
                chunk_colleges = college_ids[i:i+chunk_size]
                initiated_college_ids = [i.get('entity') for i in chunk_colleges]

                self.stdout.write(self.style.WARNING('\n\nRunning for next 50----->>>>>>>>'))
                try:
                    EntityUpdate.objects.filter(entity__in=initiated_college_ids, status__in=[0,3],entity__published='published',entity__status=1).update(status=1)
                    with concurrent.futures.ThreadPoolExecutor(20) as workers:
                        result = [workers.submit(institute_service.build_college_cache_with_args,[college_id],flag=1) for college_id in initiated_college_ids]
                        for f in concurrent.futures.as_completed(result):
                            print(f.result)
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'{str(e)} ------->>>>>> sleeping for 1 minute to resume' ))
                    sleep(60)
                    EntityUpdate.objects.filter(entity__in=initiated_college_ids, status__in=[0,3]).update(status=1)
                    
                    with concurrent.futures.ThreadPoolExecutor(5) as workers:
                        result = [workers.submit(institute_service.build_college_cache_with_args,[college_id],flag=1) for college_id in initiated_college_ids]
                        for f in concurrent.futures.as_completed(result):
                            print(f.result)
        self.stdout.write(self.style.SUCCESS('\n\nSuccessfully run-------!!!'))


        if update_from_s3:
            institute_service.build_college_cache_from_s3(file_name=options['file_name'])
            
        if rebuild_cache:      
            with concurrent.futures.ThreadPoolExecutor(30) as workers:
                result = [workers.submit(institute_service.build_college_cache_with_args,[college_id],flag=rebuild_flag) for college_id in college_list]
                for f in concurrent.futures.as_completed(result):
                    print(f.result)
            self.stdout.write(self.style.SUCCESS('Successfully run'))
            
        if not update_from_s3 and not rebuild_cache and not entity_update:
            college_list = College.objects.filter(published='published', status=1).values_list('id',flat=True)
            print(college_id)
            
            if college_id is not None:
                college_list = college_list.filter(id__in=college_id)
                print(college_list,'list---')
                cache.delete_many(f'institute_{college_id}_*')

            if college_id_offset is not None:
                college_list = college_list.filter(id__gte=college_id_offset)


            #If we pass single college id, it will filter that out and build cache for that college
            with concurrent.futures.ThreadPoolExecutor(50) as workers:
                print('in futures')
                print(college_list.count(),'----------------college_list-----------')
                result = [workers.submit(institute_service.build_college_cache_with_args,[college_id],flag=1) for college_id in college_list]
                for f in concurrent.futures.as_completed(result):
                    print(f.result)
            self.stdout.write(self.style.SUCCESS('Successfully run'))

        
        

        
