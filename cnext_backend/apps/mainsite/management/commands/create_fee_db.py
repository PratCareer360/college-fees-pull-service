from django.core.management.base import BaseCommand
from institutions.helpers.fee_db_helpers import FeeOverviewDetails
from institutions.models import *

class Command(BaseCommand):
    help = 'Fees Content Seeder'
    def add_arguments(self, parser):
        parser.add_argument('-l', '--limit', type=int, help='limit')
        parser.add_argument('--college_id', type=int, help='College ID')
        parser.add_argument('--u', type=int, help='University')
        parser.add_argument('--o', type=int, help='Order by')
        parser.add_argument(
            '--college_ids',
            nargs='+',
            type=int,
            help='List of college IDs to process'
        )
    def handle(self, *args, **options):
        print("Command options >",options,"\n")   
        fee_overview_details = FeeOverviewDetails(**options)
        fee_overview_details.process_college()
        print("Colleges Fees Processed and Added in SQL :)")
   