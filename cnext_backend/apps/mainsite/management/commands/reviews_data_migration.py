from typing import Any
from django.core.management.base import BaseCommand
from institutions.models import CollegeReview
from time import sleep

class Command(BaseCommand):

    def add_arguments(self,parser):
        parser.add_argument("--limit", type=int, help="number of records to update at one go")

    def handle(self, *args, **options):
        if options['limit']:
            limit = options['limit']

        reviews_1 = CollegeReview.objects.filter(is_sync=1,mark_status__in=['punv', 'pv', 'pvm', 'pvrej'])
        count =0 
        for review in reviews_1:
            review.is_sync=0
            review.save()
            count = count + 1
            if count==limit:
                sleep(30)
                count=0
        
        reviews_0 = CollegeReview.objects.filter(is_sync=0,mark_status__in=['punv', 'pv', 'pvm', 'pvrej'])
        count =0 
        for review in reviews_0:
            review.is_sync=1
            review.save()
            count = count + 1
            if count==limit:
                sleep(30)
                count=0
