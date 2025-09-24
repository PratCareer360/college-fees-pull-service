import math
import time

from django.core.management.base import BaseCommand
import threading
from institution_review.helpers.review_helper import prepare_and_insert_review_in_mongo
from institutions.models import CollegeReview
from cnext_backend.apps.institution_review.helpers.review_kafka_helper import ReviewKafka


class Command(BaseCommand):

    def __init__(self):
        self.limit = 20
        self.thread_count = 1

    def add_arguments(self, parser):
        parser.add_argument('kafka_service_type', type=str, help='producer or consumer')
                
    def handle(self, *args, **options):
        if 'producer' in options['kafka_service_type']:
            self.publish_initial_topic(offset=0, limit=self.limit)
        elif 'consumer' in options['kafka_service_type']:
            self.consume_data_and_sync_to_mongo()
        print('success')

    def publish_initial_topic(self, offset=None, limit=None):
        ReviewKafka().publish_reviews_topics(offset=offset, limit=limit, review_ids=None)

    def consume_data_and_sync_to_mongo(self):
        consumer = ReviewKafka().consumer()
        print(consumer, '----->>>')
        for message in consumer:
            review_id =  message.value.get('data', {}).get('id',None)
            if review_id is not None:
                review_ids = []
                review_ids.append(review_id)
                self.migrate_data(review_ids=review_ids)
            else:
                review_ids =  message.value.get('review_ids', [])
                if len(review_ids) > 0:
                   self.migrate_data(review_ids=review_ids)

    def write_data_to_mongo(self, reviews):
        print(reviews, '=====')
        threads = list()
        for item in reviews:
            # prepare_and_insert_review_in_mongo(item)
            a = threading.Thread(target=prepare_and_insert_review_in_mongo, args=(item,))
            threads.append(a)

            # Start all threads
        for x in threads:
            x.start()

            # Wait for all of them to finish
        for x in threads:
            x.join()

    def migrate_data(self, review_ids):
        # time.sleep(1)
        # self.import_mysql_connection()
        cc = len(review_ids)
        if cc > 0:
            n = math.ceil(cc/self.thread_count) if cc >= self.thread_count else 1
        else:
            n = 1

        result = []
        sub = []
        for item in review_ids:
            sub += [item]
            if len(sub) == n:
                result += [sub]
                sub = []
        if sub:
            result += [sub]

        for item in result:
            dd = {"reviews": item}
            self.write_data_to_mongo(dd['reviews'])
            # threading.Thread(target=self.write_data_to_mongo, kwargs=(dd)).start()

    def import_mysql_connection(self):
        # Reload DB connections in thread
        from django.db import connections
        for conn in connections.all():
            conn.connect()
