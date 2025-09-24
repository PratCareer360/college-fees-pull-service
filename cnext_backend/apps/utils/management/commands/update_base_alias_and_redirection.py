import csv
from datetime import datetime
from itertools import islice
from django.core.management.base import BaseCommand
from seo.models import UrlAlias
from mainsite.models import UrlRedirections

class Command(BaseCommand):
    help = 'Update URLAlias model records from a CSV file'

    def add_arguments(self, parser):
        parser.add_argument('csv_file', type=str, help='Path to the CSV file')

    def handle(self, *args, **kwargs):
        csv_file = kwargs['csv_file']
        with open(csv_file, 'r') as file:
            reader = csv.reader(file)
            next(reader)  # Skip header row
            for row in reader:
                if UrlAlias.objects.filter(alias=row[2].strip()).exists():
                    UrlAlias.objects.filter(alias=row[2].strip()).update(alias=row[3].strip())
                    timestamp = int(datetime.now().timestamp())
                    redirection_obj = UrlRedirections(
                        source_domain_id=18,
                        source=row[2].strip(),
                        destination_domain_id=18,
                        destination=row[3].strip(),
                        created=timestamp,
                        updated=timestamp,
                        created_by=1,
                        updated_by=1,
                        status=1
                    )
                    redirection_obj.save()
                else:
                    self.stdout.write(self.style.WARNING(f"'{row[2]}' - doesn't exist in UrlAlias."))

        self.stdout.write(self.style.SUCCESS('Bulk update successful'))
