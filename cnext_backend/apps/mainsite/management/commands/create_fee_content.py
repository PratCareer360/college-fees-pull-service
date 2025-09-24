from django.core.management.base import BaseCommand
from institutions.helpers.fee_content_helper import CollegeFees

class Command(BaseCommand):
    help = 'Generate and store college fee data on Elastic'
    def add_arguments(self, parser):
        parser.add_argument('-l', '--limit', type=int, help='limit')
        parser.add_argument('--college_id', type=int, help='College ID')
        parser.add_argument('--greater', type=int, help='Greater ID')
        parser.add_argument('--u', type=int, help='For University')
        parser.add_argument('--o', type=int, help='Order By')
        parser.add_argument(
            '--college_ids',
            nargs='+',
            type=int,
            help='List of college IDs to process'
        )
    def handle(self, *args, **options):
        print("Command options >",options,"\n")        
        college_fees = CollegeFees(**options)
        college_fees.process_colleges()
        print("Colleges Fees Processed and Added on Elastic :)")
