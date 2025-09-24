from typing import Any
from django.core.management.base import BaseCommand
from institutions.models import CollegeReview
from time import sleep
from cnext_backend.services.mongo_service import MongoUtils

class Command(BaseCommand):

    def handle(self, *args, **options):
        mongo_db = MongoUtils()
        filter = {"mark_status": {"$in": ['punv', 'pv', 'pvm', 'pvrej']}}
        review_ids_from_mysql = CollegeReview.objects.filter(mark_status__in=['punv', 'pv', 'pvm', 'pvrej']).values_list('id',flat=True)
        mongo = mongo_db.db['college_reviews'].find(filter,{"review_id": 1})
        review_ids_from_mongo = [doc['review_id'] for doc in mongo]

        

        ids_to_be_processed = set(review_ids_from_mysql) ^ set(review_ids_from_mongo)
        ids_to_be_processed = list(ids_to_be_processed)
        reviews_to_process = CollegeReview.objects.filter(id__in=ids_to_be_processed)

        print(f"{len(reviews_to_process)} reviews wil be processed")
        user_iput = input("Do you with to continue ? (y/n)")
        
        if user_iput == "y":
            for review in reviews_to_process:

                if review.is_sync == 1:
                    review.is_sync=0
                    review.save()
                elif review.is_sync == 0:
                    review.is_sync=1
                    review.save()

                print(f"review with id - {review.id} processed")
        