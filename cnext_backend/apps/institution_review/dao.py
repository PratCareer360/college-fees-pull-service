from mainsite.models import CloudfrontCachePurgeRequests, CloudfrontLambdaUrls

class CloudFrontDao:
    def __init__(self, *args, **kwargs):
        self.path_list = kwargs.get('path_list')
        self.entity_type = kwargs.get('entity_type')
    def create_cdn_cache_request(self):
        cdn_requests = CloudfrontCachePurgeRequests.objects.create(
            urls=self.path_list, entity_type=self.entity_type
        )
        return cdn_requests
    def get_cdn_lambda_urls(self):
        cdn_lambda_urls = CloudfrontLambdaUrls.objects.filter(url__in=self.path_list, status=0).values_list('url', flat=True)
        return cdn_lambda_urls
    def create_cdn_lambda_urls(self, path_list):
        cdn_url_refresh_list =  [CloudfrontLambdaUrls(url=x) for x in path_list]
        CloudfrontLambdaUrls.objects.bulk_create(cdn_url_refresh_list)
        return cdn_url_refresh_list