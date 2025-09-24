from click import option
from django.core.management.base import BaseCommand
from django.core.cache import cache
from parso import parse
from institutions.models import College, TempCollege
import concurrent.futures
from seo.models import UrlAlias
from django.db.models import F, Func, Value


class Replace(Func):
    function = 'REPLACE'
    arity = 3


class Command(BaseCommand):
	
	"""
	This command will update college entity_type university-> college, update the alias of university->colleges
	python manage.py update_entity_type_university -c "28 ,29 ,590 ,1135 ,1700, 1397"
	
	"""
	help = "Update college entity_type university-> college"
	
	def add_arguments(self,  parser):
		parser.add_argument('-c', '--college_ids', type=str,help='Comma-separated college IDs you want to update entity_type')
		

	def handle(self,  *args,  **options):
		college_ids = options['college_ids']
		college_ids_list = []
		if college_ids:
			college_ids_list = [int(_id.strip()) for _id in college_ids.split(',')]
			
		for college_id in college_ids_list:
			temp_table = TempCollege.objects.filter(id=college_id).update(type_of_entity=2)
			main_table = College.objects.filter(id=college_id).update(type_of_entity=2)
			alias = get_base_url_alias(college_id)
			print(alias)
			print("*" * 50)
			set_alias=_update_base_url_university(college_id)
			print(set_alias)
			print("*" * 50)
			
			self.stdout.write(self.style.SUCCESS(f'Successfully updated university  {college_id} to college'))
		

def get_base_url_alias(entity_id):
	__aliases = {
		'college': f'college/{entity_id}',
		'courses': f'college/{entity_id}/courses',
		'cutoff': f'college/{entity_id}/cutoff',
		'reviews': f'college/{entity_id}/review-listing',
		'admission': f'college/{entity_id}/admission',
		'placement': f'college/{entity_id}/placement',
		'facilities': f'college/{entity_id}/facilities',
		'qna': f'college/{entity_id}/all-questions',
		'alumni': f'college/{entity_id}/alumni',
		'affiliated': f'college/{entity_id}/affiliated-colleges'
	}
	
	url_aliases = list(UrlAlias.objects.filter(source__in=__aliases.values(), alias__isnull=False,status=1).only('source', 'alias').exclude(status=0).values('source', 'alias'))
	
	return url_aliases



def _update_base_url_university(entity_id):
	
	updated_count = UrlAlias.objects.filter(
		source__startswith=f'college/{entity_id}',
		alias__isnull=False,
		status=1,
	).update(alias=Replace(F('alias'), Value('university/'), Value('colleges/')))
	
	if updated_count:
		return True
	else:
		return False

