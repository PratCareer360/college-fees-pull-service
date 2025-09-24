import concurrent.futures
from django.core.management.base import BaseCommand
from cnext_backend.services.institute_service import InstituteService
from institutions.models import College


class Command(BaseCommand):

	help = "Recreate College Cache."

	def add_arguments(self, parser):
		parser.add_argument('-bs', '--batch_size', type=int,nargs='*', help='Batch college you want cache for')

	def create_batch(self, college_ids, batch_size=1):
		l = len(college_ids)
		for i in range(0, l, batch_size):
			yield college_ids[i:min(i + batch_size, l)]

	def handle(self, *args, **options):

		if options['batch_size']:
			batch_size = options['batch_size']

		institute_service = InstituteService()

		college_ids = College.objects.filter(published="published", status=1).values_list('id', flat=True)

		for college_id_batch in self.create_batch(college_ids, batch_size=batch_size[0]):
			print("Clearing Cache for batch.....", college_id_batch)
			with concurrent.futures.ThreadPoolExecutor(len(college_id_batch)) as workers:
				result = [workers.submit(institute_service.build_college_cache_with_args,[college_id],flag=1) for college_id in college_id_batch]

		self.stdout.write(self.style.SUCCESS('Successfully run'))
