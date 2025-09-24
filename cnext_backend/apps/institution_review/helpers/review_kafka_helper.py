import os
import math
from django.conf import settings
from kafka import KafkaProducer, KafkaConsumer
import json
from institutions.models import CollegeReview

BOOTSTRAP_SERVERS = settings.KAFKA_BOOTSTRAP_SERVERS

environment = os.environ.get('STAGE','dev')

class ReviewKafka:

    def __init__(self):
        self.topic_name = f"{environment}._django360_college_reviews"

    def producer(self):
        producer = KafkaProducer(bootstrap_servers=BOOTSTRAP_SERVERS,
                                 value_serializer=self.json_serializer,
                                 request_timeout_ms=1000
                                 )
        return producer

    def consumer(self):
        consumer = KafkaConsumer(
            self.topic_name,
            bootstrap_servers=BOOTSTRAP_SERVERS,
            group_id='college_review_consumer',
            value_deserializer=self.json_deserializer,
            auto_offset_reset='latest',
            max_poll_records=200,
            max_poll_interval_ms=1800000
        )
        return consumer

    def publish_reviews_topics(self, offset=0, limit=100, review_ids=None):
        producer = self.producer()
        if review_ids and len(review_ids) > 0:
            data = {"review_ids": review_ids}
            producer.send(self.topic_name, data)
        else:
            ids_list = list(CollegeReview.objects.values_list('id', flat=True).filter(is_sync=0).order_by('id'))
            cc = len(ids_list)
            print('Total Review Ids ---', cc)
            if cc > 0:
                iter_count = math.ceil(cc/limit) if cc >= limit else 1
            else:
                iter_count = 0
            for i in range(iter_count):
                start = offset if i == 0 else start + limit
                end = limit if i == 0 else end + limit
                review_ids = ids_list[start:end]
                data = {"review_ids": review_ids}
                print(data, '===----')
                producer.send(self.topic_name, data)

        producer.flush()

    def json_serializer(self, data):
        return json.dumps(data).encode('utf-8')

    def json_deserializer(self, data):
        return json.loads(data.decode('utf-8'))