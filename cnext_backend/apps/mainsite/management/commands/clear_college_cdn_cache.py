from click import option
from django.core.management.base import BaseCommand
from cnext_backend.services.cdn_cache_service import cdn_purge_urls
from institutions.helpers.url_helper import college_url
from institutions.models import College

class Command(BaseCommand):
	# To use run python3 manage.py clear_college_cdn_cache -c id1 id2 id3
	# python manage.py clear_college_cdn_cache -dl --delete_all
	help = "Clear cdn cache from cloudfront "
	
	def add_arguments(self, parser):
		parser.add_argument('-c', '--college_ids', type=int, nargs='*', help='College ID to process')
		parser.add_argument('-dl', '--delete_all', action='store_true', help='delete cache for all colleges')
	
	def handle(self, *args, **options):
		college_ids = None
		if options['college_ids']:
			college_ids = options['college_ids']
		if options['delete_all']:
			college_ids = list(College.objects.all().values_list('id', flat=True).distinct())
			print(college_ids)
		elif not college_ids:
			self.stderr.write(self.style.ERROR('Please provide college ID(s) or use -dl to clear cache for all colleges'))
			return
		for college_id in college_ids:
			urls = college_url(college_id)
			print(f" Running for urls for college ID {college_id}:{urls}")
			cdn_purge_urls(urls, entity_type='college', entity_id=college_id, article_type=None)
		
		self.stdout.write(self.style.SUCCESS('Successfully cleared cloudfront cache'))