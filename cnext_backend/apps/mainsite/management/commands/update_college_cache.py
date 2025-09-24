from click import option
from django.core.management.base import BaseCommand
from cnext_backend.services.institute_service import InstituteService
from institutions.helpers.url_helper import college_url
from cnext_backend.services.cdn_cache_service import cdn_purge_urls

class Command(BaseCommand):

	help = "Update all college cache keys"

	def add_arguments(self, parser):
		parser.add_argument('-c', '--college_id', type=int,nargs='*', help='specific college you want cache for')

	def handle(self, *args, **options):

		college_id = None
		
		if options['college_id']:
			college_id = options['college_id']

		if college_id:
			institute_service = InstituteService()
			institute_service.build_college_cache_with_args([college_id], flag=1)
			self.stdout.write(self.style.SUCCESS('Successfully build college cache'))

			urls = college_url(college_id)
			print(f" Running for urls for college ID {college_id}:{urls}")
			cdn_purge_urls(urls, entity_type='college', entity_id=college_id, article_type=None)
			self.stdout.write(self.style.SUCCESS('Successfully cleared cloudfront cache'))
