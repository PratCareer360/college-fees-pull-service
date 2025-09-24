from click import option
from django.core.management.base import BaseCommand
from django.core.cache import cache
from parso import parse
from institutions.models import College, TempCollege
import concurrent.futures
from seo.models import UrlAlias
from django.db.models import F, Func, Value
from django.db.models import Q


class Replace(Func):
	"""Custom Replace Function: Define a custom Replace function that uses SQL's REPLACE function. """
	function = 'REPLACE'
	arity = 3 # The number of arguments that the function takes.


class Command(BaseCommand):
	"""
	python manage.py update_entity_type_college -c "381, 1570, 2217, 2324, 3083, 3266, 3631, 3665, 3902, 4635, 4651, 4717, 5126, 5816, 6116, 6224, 8365, 8398, 8500, 12462, 40550"
	"""
	
	help = "Update college entity_type college-> university"
	
	def add_arguments(self,  parser):
		parser.add_argument('-c', '--college_ids', type=str,help='Comma-separated college IDs you want to update entity_type')
		

	def handle(self,  *args,  **options):
		college_ids = options['college_ids']
		college_ids_list = []
		if college_ids:
			college_ids_list = [int(_id.strip()) for _id in college_ids.split(',')]
			
		for college_id in college_ids_list:
			temp_table = TempCollege.objects.filter(id=college_id).update(type_of_entity=1, entity_reference=None)
			main_table = College.objects.filter(id=college_id).update(type_of_entity=1, entity_reference=None)
			
			alias = get_base_url_alias(college_id)
			print(alias)
			print("*" * 50)
			set_alias=_update_base_url_alias_colleges(college_id)
			print(set_alias)
			print("*" * 50)
			
			self.stdout.write(self.style.SUCCESS(f'Successfully updated college  {college_id} to university'))
		

def get_base_url_alias(entity_id):
	
	url_aliases = list(UrlAlias.objects.filter(source__startswith=f'college/{entity_id}', alias__isnull=False,status=1).only('source', 'alias').exclude(status=0).values('source', 'alias'))
	
	return url_aliases


def _update_base_url_alias_colleges(entity_id):
	
	updated_count = UrlAlias.objects.filter(
		source__startswith=f'college/{entity_id}',
		alias__isnull=False,
		status=1,
	).update(alias=Replace(F('alias'), Value('colleges/'), Value('university/')))
	if updated_count:
		return True
	else:
		return False
