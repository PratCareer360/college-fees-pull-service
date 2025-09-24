import os
from django.core.management.base import BaseCommand
from elasticsearch import Elasticsearch
from seo.models import UrlAlias

class Command(BaseCommand):
    help = 'Fetch college fee overview data from Elastic in chunks'

    def add_arguments(self, parser):
        parser.add_argument('-l', '--limit', type=int, help='Chunk limit (default 1000)', default=1000)
        parser.add_argument('--greater', type=int, help='Start ID (inclusive)', default=1)
        parser.add_argument('--end', type=int, help='End ID (inclusive)', default=5000)

    def clear_ids(self , ids):
        exact_ids = []
        for id in ids:
            exact_id = id.split('__')[1]
            exact_ids.append(exact_id)
        return exact_ids

    def generate_base_urls(self, exact_ids):
        base_url_sources = []
        for exact_id in exact_ids:
            base_url_sources.append(f"college/{exact_id}/fees")
        return base_url_sources
        
    def update_base_url_alias(self ,sources):
        url_alias = UrlAlias.objects.filter(
            source__in = sources
        )
        print(f"Going to update URL Alias Updated for ",url_alias.count())
        url_alias.update(status = 1, status_code = 200)
        print("Url Alias Updated")
       
        

    def handle(self, *args, **options):
        es = Elasticsearch(os.getenv('ES_URL'), timeout=9000)
        index = 'college_fee_overview'
        scroll = '2m'
        page_size = 1000
        all_ids = []
        response = es.search(
            index=index,
            scroll=scroll,
            size=page_size,
            _source=False,
            body={
                "query": {
                    "match_all": {}
                }
            }
        )
        scroll_id = response.get('_scroll_id')
        hits = response['hits']['hits']
        while hits:
            ids_batch = [doc['_id'] for doc in hits]
            all_ids.extend(ids_batch)
            clear_ids = self.clear_ids(ids_batch)
            base_sources = self.generate_base_urls(clear_ids)
            update_base_url_alias = self.update_base_url_alias(base_sources)
            response = es.scroll(scroll_id=scroll_id, scroll=scroll)
            
            scroll_id = response.get('_scroll_id')
            hits = response['hits']['hits']

        if scroll_id:
            es.clear_scroll(scroll_id=scroll_id)

        print(f"\n✅ Total _id fetched: {len(all_ids)}")