import datetime
import json
from collections import defaultdict
from functools import partial
from urllib.parse import urlparse

from django.conf import settings
from django.db import transaction
from django.utils import timezone

import boto3
from botocore.exceptions import ClientError
from mainsite.models import CloudfrontLambdaUrls, CloudfrontCachePurgeRequests
import threading
from datetime import datetime
from time import sleep
from threading import Thread

class JSONWithDatetimeEncoder(json.JSONEncoder):
	def default(self, o):
		o = o.isoformat() if isinstance(o, datetime) else json.JSONEncoder.default(self, o)
		return o


class JSONWithDatetimeDecoder(json.JSONDecoder):
	def decode(self, s):
		o = json.JSONDecoder.decode(self, s)
		return self.handleObj(o)
	
	def handleObj(self, o):
		if isinstance(o, dict):
			keys = list(o.keys())
			for key in keys:
				val = o[key]
				o[key] = self.handleObj(val)
			return o
		if isinstance(o, list):
			c = []
			for val in o:
				c.append(self.handleObj(val))
			return c
		if isinstance(o, six.string_types):
			try:
				return dateutil.parser.parse(o)
			except:
				pass
		return o


class ThreadWithReturnValue(Thread):
	def __init__(self, group=None, target=None, name=None,
	             args=(), kwargs={}, Verbose=None):
		Thread.__init__(self, group, target, name, args, kwargs)
		self._return = None
	
	def run(self):
		if self._target is not None:
			self._return = self._target(*self._args, **self._kwargs)
	
	def join(self, *args, **kwargs):
		Thread.join(self, *args, **kwargs)
		return self._return


def start_new_thread_decor_with_return_value(function):
	def decorator(*args, **kwargs):
		t = ThreadWithReturnValue(target=function, args=args, kwargs=kwargs)
		t.daemon = True
		t.start()
		return t
	
	return decorator


# @start_new_thread_decor_with_return_value
def cdn_purge_urls(path_list, entity_type=None, entity_id=None, article_type=None, *args, **kwargs):
	entity_type = '' if entity_type is None else entity_type
	entity_id = 0 if entity_id is None else entity_id
	article_type = '' if article_type is None else article_type
	
	client = get_boto_client_partial()
	cloudfront = client("cloudfront")
	path_list = set(path_list)
	clean_paths = clean_path_list(path_list)
	suffix_patterns = filter_suffix_patterns(clean_paths)
	path_patterns = add_url_prefix(suffix_patterns)
	
	if article_type and article_type in ['news', "news_domain"]:
		distribution_id = 'E375PB84CAEEK9'
	else:
		distribution_id = settings.AWS_DISTRIBUTION_ID
	
	cdn_requests_log_obj = CloudfrontCachePurgeRequests.objects.create(
		urls=json.dumps(path_patterns), entity_type=entity_type, entity_id=entity_id
	)
	
	try:
		print("Clearing Cloudfront for %s"%(','.join(path_patterns)))
		response = cloudfront.create_invalidation(
			DistributionId=distribution_id,
			InvalidationBatch={
				'Paths': {
					'Quantity': len(path_patterns),
					'Items': path_patterns
				},
				'CallerReference': 'my-references-{}'.format(datetime.now())
			}
		)
		#  print(response, '********************')
		cdn_requests_log_obj.response = json.dumps(response, cls=JSONWithDatetimeEncoder)
		cdn_requests_log_obj.save()

		# try:
		# 	# We need to request the page once invalidation state id completed
		# 	invalidation_id = response['Invalidation']['Id']
		# 	waiter = cloudfront.get_waiter('invalidation_completed')
		# 	waiter.wait(
		# 	    DistributionId=distribution_id,
		# 	    Id=invalidation_id,
		# 	    WaiterConfig={
		# 	        'Delay': 20,
		# 	        'MaxAttempts': 30
		# 	    }
		# 	)
		# 	print("Invalidation Status", response['Invalidation']['Status'])
		# 	if response['Invalidation']['Status'] == "Completed":
		# 		req = requests.get(f"https://www.careers360.com{path_patterns.rstrip('*')}")
		# 		print("req_status....", req.status_code)
		# except Exception as e:
		# 	print("Errorr......", e)
		# 	pass

	# Display an error if something goes wrong.
	except ClientError as e:
		#  print(e.response['Error']['Message'], '************', e.response)
		cdn_requests_log_obj.response = json.dumps(e.response, cls=JSONWithDatetimeEncoder)
		cdn_requests_log_obj.save()
		response = False
	
	existing_urls = set(CloudfrontLambdaUrls.objects.filter(url__in=path_list, status=0).values_list('url', flat=True))
	path_list = path_list - existing_urls
	if not path_list:
		return True
	
	cdn_url_refresh_list = [CloudfrontLambdaUrls(url=x) for x in path_list]
	CloudfrontLambdaUrls.objects.bulk_create(cdn_url_refresh_list)
	
	return response


def cdn_url_triggerer():
	all_regions = settings.AWS_REGION_NAMES
	res = []
	for region_name in all_regions:
		res.append(cdn_url_triggerer_by_region(region_name=region_name))
	
	for x in res:
		x.join()
	return True


@start_new_thread_decor_with_return_value
def cdn_url_triggerer_by_region(region_name=None, *args, **kwargs):
	if not region_name:
		return False
	
	client = get_boto_client_partial()
	lambda_client = client("lambda", region_name=region_name)
	
	now = timezone.make_aware(datetime.datetime.now())
	time_with_buffer = now + datetime.timedelta(minutes=-1)
	cdn_lambda_urls_qs = list(CloudfrontLambdaUrls.objects.filter(status=0, created_on__lt=time_with_buffer))
	urls = {str(x.id): x.url for x in cdn_lambda_urls_qs}
	if not urls:
		return True
	
	payload = json.dumps(urls)
	try:
		response = lambda_client.invoke(
			FunctionName='lambdaGetUrlData',
			InvocationType='RequestResponse',
			LogType='None',
			Payload=payload,
		)
		
		response_dump = response['Payload'].read().decode()
		
		response_json = json.loads(response_dump)
		response_db = response_json
		response_json = json.loads(response_json.get('body') or "{}")
		response_db = response_json or response_db
	
	except:
		response_db = response_json = dict()
	
	if region_name == 'us-west-1':
		with transaction.atomic():
			for x in cdn_lambda_urls_qs:
				individual_resp = response_json.get(str(x.id)) or {}
				status_200 = (individual_resp and (individual_resp.get('smartphone') == 200)) or False  # noqa
				status_404 = False
				if not status_200:
					status_404 = (individual_resp and (individual_resp.get('smartphone') == 404)) or False  # noqa
				
				if status_200:
					x.status = CloudfrontLambdaUrls.OK
				elif status_404:
					x.status = CloudfrontLambdaUrls.NOT_FOUND
				else:
					x.status = 2
				
				response_db = individual_resp or response_db
				x.response = json.dumps(response_db)
				x.save()
	
	return True


# def get_boto_client_partial():
# 	"""
# 	Usage:
# 	client = get_boto_client_partial()
# 	cloudfront = client("cloudfront")
# 	"""
# 	client = partial(
# 		boto3.session.Session().client,
# 		aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
# 		aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
# 	)
# 	return client

def get_boto_client_partial():
    """
    Usage:
    client = get_boto_client_partial()
    cloudfront = client("cloudfront")
    """
    return boto3.client

def clean_path_list(path_list):
	url_prefix = f'/{settings.URL_PREFIX}'
	
	clean_paths = []
	for url in path_list:
		parsed_url = urlparse(url)
		path = parsed_url.path
		path = '/' + path.lstrip('/')
		path = '/' + path[len(url_prefix):] if path.startswith(url_prefix) else path
		clean_paths.append(path)
	
	return clean_paths


def add_url_prefix(path_patterns):
	url_prefix = settings.URL_PREFIX
	
	clean_paths = []
	for url in path_patterns:
		parsed_url = urlparse(url)
		path = parsed_url.path
		path = path.lstrip('/')
		if url_prefix:
			path = path if path.startswith(url_prefix) else url_prefix + path
		path = '/' + path

		# We are adding /* to capture all kind of urls for this pattern
		path = path.rstrip('/') +'*'

		clean_paths.append(path)
	
	return clean_paths


def seperate_root_and_normal_paths(path_list, clean_paths):
	root_and_normal_paths = defaultdict(list)
	
	for full_url, clean_path in zip(path_list, clean_paths):
		if clean_path in ('/', f'/{settings.URL_PREFIX}'):
			root_and_normal_paths['root_paths'].append(full_url)
		else:
			root_and_normal_paths['normal_paths'].append(clean_path)
	
	return dict(root_and_normal_paths)


def filter_suffix_patterns(path_list, suffix='/amp'):
	unique_paths = defaultdict(int)
	
	for url in path_list:
		parsed_url = urlparse(url)
		path = parsed_url.path
		has_suffix = path.endswith(suffix)
		wo_suffix_path = path[:-len(suffix)] if has_suffix else path
		if wo_suffix_path in unique_paths:
			unique_paths[wo_suffix_path] += 1
		else:
			unique_paths[wo_suffix_path] = 0
	
	path_patterns = [f'{path}*' if cnt else path for path, cnt in unique_paths.items()]
	return path_patterns


def filter_prefix_patterns(path_list, prefix='hi/'):
	unique_paths = defaultdict(int)
	
	for url in path_list:
		parsed_url = urlparse(url)
		path = parsed_url.path
		wo_prefix_path = '/' + path[len(f'/{prefix}'):] if path.startswith(f'/{prefix}') else path
		if wo_prefix_path in unique_paths:
			unique_paths[wo_prefix_path] += 1
		else:
			unique_paths[wo_prefix_path] = 0
	
	path_patterns = [f'/*{path}' if cnt else path for path, cnt in unique_paths.items()]
	return path_patterns

# def get_invalidation_status(invalidate_id):
# 	cloudfront = client("cloudfront")
# 	res = cloudfront.get_invalidation(DistributionId=settings.AWS_DISTRIBUTION_ID, Id=invalidate_id)
# 	return res['Invalidation']['Status']
