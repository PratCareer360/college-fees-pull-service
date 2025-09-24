import json
import boto3
from botocore.exceptions import ClientError
from functools import partial
from cnext_backend import settings
from datetime import datetime

from cnext_backend.apps.institution_review.dao import CloudFrontDao

class CloudFrontService:

    def __init__(self, *args, **kwargs):
        self.path_list = kwargs.get('path_list')
        self.entity_type = kwargs.get('entity_type')
        self.distribution_id =  kwargs.get('distribution_id')
    
    # def get_boto_client_partial(self):
    #     client = partial(
    #         boto3.session.Session().client,
    #         aws_access_key_id = settings.AWS_ACCESS_KEY_ID,
    #         aws_secret_access_key = settings.AWS_SECRET_ACCESS_KEY
    #     )
    #     return client

    def get_boto_client_partial(self):
        """
        Usage:
        client = get_boto_client_partial()
        cloudfront = client("cloudfront")
        """
        return boto3.client

    def json_with_datetime_encoder(self, response):
        def default(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")

        return json.dumps(response, default=default)

    def cdn_purge_urls(self, *args, **kwargs):
        response = False
        entity_type = '' if self.entity_type is None else self.entity_type
        client = self.get_boto_client_partial()
        cloudfront = client("cloudfront")
        distribution_id = kwargs.get('distribution_id')
        cdn_dao = CloudFrontDao(path_list=self.path_list, entity_type=entity_type)
        
        if not distribution_id:
            distribution_id = settings.AWS_DISTRIBUTION_ID
        
        cdn_requests_log_obj = cdn_dao.create_cdn_cache_request()
        
        try:
            response = cloudfront.create_invalidation(
                DistributionId=self.distribution_id,
                InvalidationBatch={
                    'Paths': {
                        'Quantity': len(self.path_list),
                        'Items': self.path_list
                    },
                    'CallerReference': 'my-references-{}'.format(datetime.now())
                }
            )
            cdn_requests_log_obj.response = self.json_with_datetime_encoder(response)
            cdn_requests_log_obj.save()
            
        except ClientError as e:
            cdn_requests_log_obj.response = self.json_with_datetime_encoder(response)
            cdn_requests_log_obj.save()
            response = False

        existing_urls = set(cdn_dao.get_cdn_lambda_urls())
        path_list = set(self.path_list) - existing_urls
        
        if not path_list:
            response = True
            return response
        
        cdn_url_refresh_list = cdn_dao.create_cdn_lambda_urls(path_list)
        return response