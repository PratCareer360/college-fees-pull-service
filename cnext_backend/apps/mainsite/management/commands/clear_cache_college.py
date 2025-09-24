from click import option
from django.core.management.base import BaseCommand
from cnext_backend.services.institute_service import InstituteService
from institutions.helpers.college_helper import CollegeDetailCachingHelper
from django.core.cache import cache
from parso import parse
from institutions.models import College
import concurrent.futures

class Command(BaseCommand):

    help = "Generate cached instances for college detail page"

    def add_arguments(self, parser):
        parser.add_argument('-c', '--college_id', type=int,nargs='*', help='delete specific college id from redis cache and ES')
        parser.add_argument('-dl', '--delete_all', type=bool, help='delete cache for all colleges')
    
    
    def handle(self, *args, **options):
        college_id = None #Cache Key Delete and rebuild
        rebuild_cache =None
        
        if options['college_id']:
            college_id = options['college_id']

        if options['delete_all']:
            cache.delete_many('institute_*')

        if college_id is not None:
            redis_cache_clear_count = cache.delete_many(f'institute_{college_id}_*')
            print('deleting cache for college_id ->',college_id,'-->',redis_cache_clear_count)

        
        college_detail_caching_helper = CollegeDetailCachingHelper()
        college_detail_caching_helper._delete_college_keys_by_id(college_id)
        
        self.stdout.write(self.style.SUCCESS('Successfully run'))