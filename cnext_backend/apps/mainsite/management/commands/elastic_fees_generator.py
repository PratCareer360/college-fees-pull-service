from django.core.management.base import BaseCommand
import requests
import json
import os

class Command(BaseCommand):
    help = '''Creates New Elastic 'college_fees' (College Fees) index in Elasticsearch with mappings and settings.
              (To be run once when we need to create new elastic)'''

    def handle(self, *args, **kwargs):
        es_base_url = os.getenv("ES_URL")
        ELASTIC_INDEX_NAME="college_fees"
        if not es_base_url:
            self.stderr.write("ES_URL not found in environment variables.")
            return
        
        print(f"This is my Elastic URL: {es_base_url}, Doc Index Of Elastic is: {ELASTIC_INDEX_NAME}")

        es_url = f"{es_base_url.rstrip('/')}/{ELASTIC_INDEX_NAME}?include_type_name=true"
        
        payload = {
            "mappings": {
                "_doc": {
                    "properties": {
                        "key": {
                            "type": "text",
                            "fields": {
                                "keyword": {
                                    "type": "keyword",
                                    "ignore_above": 256
                                }
                            }
                        }
                    }
                }
            },
            "settings": {
                "index": {
                    "mapping": {
                        "total_fields": {
                            "limit": 3500
                        }
                    },
                    "number_of_shards": 1,
                    "number_of_replicas": 1,
                    "routing": {
                        "allocation": {
                            "include": {
                                "_tier_preference": "data_content"
                            }
                        }
                    }
                }
            }
        }

        headers = {
            "Content-Type": "application/json"
        }

        try:
            response = requests.put(es_url, headers=headers, data=json.dumps(payload))
            if response.status_code in (200, 201):
                self.stdout.write(self.style.SUCCESS(
                    f"Index {ELASTIC_INDEX_NAME} created successfully"
                ))
            else:
                self.stderr.write(
                    f"Failed to create index {ELASTIC_INDEX_NAME}: {response.status_code} - {response.text}"
                )
        except Exception as e:
            self.stderr.write(f"Error: {e}")
