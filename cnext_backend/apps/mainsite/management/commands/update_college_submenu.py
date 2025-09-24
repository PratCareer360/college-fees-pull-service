from datetime import datetime
from django.core.management.base import BaseCommand
from django.db import transaction
from cnext_backend.apps.institutions.helpers.common_helper import convert_gmt_to_ist_date_time, get_author_details
from institutions.models import (
	CollegeAdmissionDetails, CollegeSectionData, College,
	CollegeSubmenuMaster, CollegeSubmenuData
)
import json, pytz
import concurrent.futures

class Command(BaseCommand):
	help = "Update data in CollegeSectionData based on colleges table for Submenu"

	def add_arguments(self, parser):
		"""
		Defines command-line arguments for the management command.
		"""
		parser.add_argument('-c', '--college_ids', type=str, help='Comma-separated college IDs to update entity_type')
		parser.add_argument('-b', '--batch_size', type=int, help='Batch size for processing')
		parser.add_argument('-l', '--limit', type=int, help='Limit the number of records processed')
		parser.add_argument('-a', '--action', type=str, help='Action to perform: create/update')

	def handle(self, *args, **options):
		"""
		Main execution method that processes colleges and updates submenu data.
		"""
		college_ids_list = []
		college_ids = options['college_ids']
		batch_size = int(options.get('batch_size') or 1000 )
		limit = options.get('limit')
		action = options.get('action')

		if college_ids:
			college_ids_list = [int(_id.strip()) for _id in college_ids.split(',')]

		# Fetch active submenu master records
		submenu_data_dict = {
			sub['name']: sub['id']
			for sub in CollegeSubmenuMaster.objects.filter(status=1).values('id', 'name')
		}

		self.stdout.write(self.style.SUCCESS("Starting the process..."))

		try:
			existing_college_id = []
			filter_query = {'status': 1, 'published': 'published'}
			fields_to_fetch = ['id', 'name', 'updated_on', 'about_college', 'updated_by']

			if action == 'create':
				existing_college_id = list(CollegeSubmenuData.objects.values_list('college_id', flat=True))

			if college_ids_list:
				filter_query['id__in'] = college_ids_list
				colleges = list(College.objects.filter(**filter_query).only(*fields_to_fetch))

				if colleges:
					with concurrent.futures.ThreadPoolExecutor(8) as workers:
						for data in colleges:
							workers.submit(self.update_college_submenu_data, clg_data=data, submenu_data_dict=submenu_data_dict)

			elif limit:
				if action == 'create':
					colleges = list(College.objects.exclude(id__in=existing_college_id).filter(**filter_query).only(*fields_to_fetch)[:limit])
				else:
					colleges = list(College.objects.filter(**filter_query).only(*fields_to_fetch)[:limit])

				if colleges:
					with concurrent.futures.ThreadPoolExecutor(8) as workers:
						for data in colleges:
							workers.submit(self.update_college_submenu_data, clg_data=data, submenu_data_dict=submenu_data_dict)

			else:
				for offset in range(0, 40000000, batch_size):
					limit = offset + batch_size

					if action == 'create':
						colleges = list(College.objects.exclude(id__in=existing_college_id).filter(**filter_query).only(*fields_to_fetch)[offset:limit])
					else:
						colleges = list(College.objects.filter(**filter_query).only(*fields_to_fetch)[offset:limit])

					if colleges:
						with concurrent.futures.ThreadPoolExecutor(8) as workers:
							for data in colleges:
								workers.submit(self.update_college_submenu_data, clg_data=data, submenu_data_dict=submenu_data_dict)
					else:
						break

			self.stdout.write(self.style.SUCCESS("Successfully updated records."))
		except Exception as error:
			self.stdout.write(self.style.ERROR(f"Error Found -> {str(error)}"))

	def convert_gmt_to_ist_date_time(self, utc_date_time):
		"""
		Converts a UTC datetime (string or object) to IST (Indian Standard Time) with full timestamp.
		"""
		if isinstance(utc_date_time, str):
			try:
				utc_date_time = datetime.strptime(utc_date_time, '%Y-%m-%d %H:%M:%S')
			except ValueError:
				try:
					utc_date_time = datetime.fromisoformat(utc_date_time)
				except ValueError:
					raise ValueError("The input string is not in a valid datetime format")

		if utc_date_time.tzinfo is None:
			utc_date_time = pytz.utc.localize(utc_date_time)

		return utc_date_time.astimezone(pytz.timezone('Asia/Kolkata')).strftime('%Y-%m-%d %H:%M:%S')


	def update_college_submenu_data(self, clg_data, submenu_data_dict):
		"""
		Updates submenu data for a given college based on admission details.
		"""
		if clg_data:
			print(f'Updating data for College -> {clg_data.id} -> {clg_data.name}')

			submenu_s1_data = {
				's1': {
					'last_updated_by': clg_data.updated_by,
					'last_updated_at': self.convert_gmt_to_ist_date_time(clg_data.updated_on)
					# 'last_updated_at': str(clg_data.updated_on)
				}
			}

			clg_submenu_data = CollegeAdmissionDetails.objects.filter(college_id=clg_data.id).only(
				'facilities', 'admission_process', 'cutoffs', 'placements', 'course_lists_detail'
			).last()

			if clg_submenu_data:
				submenu_mapping = {
					'overview': clg_data.about_college,
					'courses': clg_submenu_data.course_lists_detail,
					'cutoff': clg_submenu_data.cutoffs,
					'facility': clg_submenu_data.facilities,
					'admission': clg_submenu_data.admission_process,
					'placement': clg_submenu_data.placements,
				}

				for menu_name, menu_value in submenu_mapping.items():
					if menu_value:
						submenu_id = submenu_data_dict.get(menu_name)
						self.create_update_submenu_data(clg_data.id, submenu_id, submenu_s1_data, menu_name)
		return True

	def create_update_submenu_data(self, clg_id, submenu_id, submenu_s1_data, menu_name):
		"""
		Creates or updates CollegeSubmenuData entries for a given submenu.
		"""
		csd_records = CollegeSubmenuData.objects.filter(college_id=clg_id, submenu_id=submenu_id)
		if submenu_s1_data:
			if csd_records.exists():
				current_data = json.loads(csd_records.values('data')[0]['data'])
				current_data['s1'].update({"last_updated_at": submenu_s1_data['s1']['last_updated_at']})
				csd_records.update(
					data=json.dumps(current_data),
					updated_by=submenu_s1_data['s1']['last_updated_at']
					)
			else:
				auth_id = get_author_details(1,submenu_s1_data['s1']['last_updated_by'])
				submenu_s1_data['s1'].update({"last_updated_by": auth_id.get('author_id')})
				CollegeSubmenuData.objects.create(
					college_id=clg_id, 
					submenu_id=submenu_id, 
					data=json.dumps(submenu_s1_data),
					updated_by=auth_id.get('author_id')
					)
		return True

	"""
	Notes:
	- This script processes CollegeSubmenuData updates in batches to improve efficiency.
	- Uses multi-threading with ThreadPoolExecutor for concurrent execution.
	- Ensures existing records are updated while new ones are created as needed.
	"""
