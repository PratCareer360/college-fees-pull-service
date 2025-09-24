import os, json
from elasticsearch import Elasticsearch,TransportError

from elasticsearch.exceptions import NotFoundError
from django.db.models import QuerySet
from django.core.cache import cache
from django.conf import settings



class CollegeDetailCachingHelper:

	def __init__(self, *args, **kwargs):
		self.es = Elasticsearch(os.getenv('ES_URL'), timeout=9000)
		self.index = 'college_course_cache'
		self.key_prefix = 'college_detail_'

	def _get_college_from_redis_by_key(self, key, **kwargs):
		
		if kwargs.get('flag'):
			cache.delete(f'{self.key_prefix}_{key}')
		
		data = cache.get(f'{self.key_prefix}_{key}')
		print(f'{self.key_prefix}_{key}','------->>>>>>')
		return data

	def _create_or_update_college_from_redis_by_key(self, key, response, **kwargs):
		data = response
		if type(data) in [list, QuerySet]:
			data = {'data':list(response)}
		cache.set(f'{self.key_prefix}_{key}', data, settings.MAX_CACHE_TIMEOUT)
		return data



	def _get_college_from_es_by_key(self, key,**kwargs):
		if kwargs.get('flag'):
			print('in flag function-> deletion of es data for a specific key--------------\n\n')
		# First We try to fetch the data from redis cache, if it is not available then we get from ES
			print(f'{self.key_prefix}_{key}')
			try:
				x = self._delete_college_key_from_es(key)
			except:
				print('document previously not present')
		data = cache.get(f'{self.key_prefix}_{key}')

		if not data:
			query = {
			    'query': {
			        'bool': {
			            'must': [
			                        {'match': {'_id': f'{self.key_prefix}_{key}'}}
			                    ]
			            }
			        }
			}
			

			try:
				data = self.es.search(index=self.index, body=query)
				if data and data.get('hits'):
					#Fetch from ES
					data = data['hits']['hits'][0]['_source']
					#Set in redis
					cache.set(f'{self.key_prefix}_{key}', data, settings.MAX_CACHE_TIMEOUT)
					return data
			except (NotFoundError, IndexError):
				return None
			except Exception as e:
				print(e)
		return data


	def _create_or_update_college_from_es_by_key(self, key, response, **kwargs ):
		if response:
			if not self.es.indices.exists(index=self.index):
				test = self.es.indices.create(
					index=self.index,
					ignore=[400, 404]
				)
			data = response
			
			if type(data) in [list, QuerySet]:
				data = {'data':list(response)}
			
			data['key'] = f'{self.key_prefix}_{key}'
			try:
    			# whatever causes the exception here
				self.es.index(index=self.index, id=f'{self.key_prefix}_{key}', body=data)
			except TransportError as e:
				print(e.info)
			
			#Update in Redis
			cache.set(f'{self.key_prefix}_{key}', data, settings.MAX_CACHE_TIMEOUT)

	def _delete_college_key_from_es(self, key):
		#Delete from Redis First
		cache.delete(f'{self.key_prefix}_{key}')
		#Then Delete from ElasticSearch
		self.es.delete(index=self.index, id=f'{self.key_prefix}_{key}')


	def _delete_college_keys_by_id(self, college_id):
		query = {
		   "query": {
		      "match_phrase_prefix": {
		         "key": f'{self.key_prefix}__institute_{college_id}'
		      }
		   }
		}
		#Delete Keys from ElasticSearch
		self.es.delete_by_query(index=self.index, body=query)
		print('deleting cache from es')



class CollegeFeeOverviewCachingHelper:

	def __init__(self, *args, **kwargs):
		self.es = Elasticsearch(os.getenv('ES_URL'), timeout=9000)
		self.index = settings.ES_FEE_INDEX
		self.key_prefix = 'college_fees_'
		self.flag = kwargs.get('flag', 0)

	def _get_college_from_redis_by_key(self, key, **kwargs):
		
		if kwargs.get('flag'):
			cache.delete(f'{self.key_prefix}_{key}')
		
		data = cache.get(f'{self.key_prefix}_{key}')
		print(f'{self.key_prefix}_{key}','------->>>>>>')
		return data

	def _create_or_update_college_from_redis_by_key(self, key, response, **kwargs):
		data = response
		if type(data) in [list, QuerySet]:
			data = {'data':list(response)}
		cache.set(f'{self.key_prefix}_{key}', data, settings.MAX_CACHE_TIMEOUT)
		return data



	def _get_college_from_es_by_key(self, key,**kwargs):
		data = None
		if not data:
			query = {
			    'query': {
			        'bool': {
			            'must': [
			                        {'match': {'_id': f'{self.key_prefix}_{key}'}}
			                    ]
			            }
			        }
			}

			try:
				data = self.es.search(index=self.index, body=query)
				if data and data.get('hits'):
					#Fetch from ES
					data = data['hits']['hits'][0]['_source']
					#Set in redis
					cache.set(f'{self.key_prefix}_{key}', data, settings.MAX_CACHE_TIMEOUT)
					return data
			except (NotFoundError, IndexError):
				return None
			except Exception as e:
				print(e)

		return data


	def _create_or_update_college_from_es_by_key(self, key, response, **kwargs ):
		if response:
			if not self.es.indices.exists(index=self.index):
				test = self.es.indices.create(
					index=self.index,
					ignore=[400, 404]
				)
			data = response
			
			if type(data) in [list, QuerySet]:
				data = {'data':list(response)}
			
			data['key'] = f'{self.key_prefix}_{key}'
			try:
    			# whatever causes the exception here
				self.es.index(index=self.index, id=f'{self.key_prefix}_{key}', body=data)
			except TransportError as e:
				print(e)


			
			#Update in Redis
			cache.set(f'{self.key_prefix}_{key}', data, settings.MAX_CACHE_TIMEOUT)

	def _delete_college_key_from_es(self, key):
		#Delete from Redis First
		cache.delete(f'{self.key_prefix}_{key}')
		#Then Delete from ElasticSearch
		self.es.delete(index=self.index, id=f'{self.key_prefix}_{key}')


	def _delete_college_keys_by_id(self, college_id):
		query = {
		   "query": {
		      "match_phrase_prefix": {
		         "key": f'{self.key_prefix}__institute_{college_id}'
		      }
		   }
		}
		#Delete Keys from ElasticSearch
		self.es.delete_by_query(index=self.index, body=query)
		print('deleting cache from es')

	def extract_id(self, s):
		return int(s.split("__")[-1])


	def _find_colleges_in_compare(self, college_id):
		query = {
			"query": {
				"bool": {
				"must": [
					{
					"match": {
						"fee_section.fee_comparison.table.college_id": college_id
					}
					}
				]
				}
			},
			"size": 1000,
			"from": 0
			}
		data = self.es.search(index=self.index, body=query)
		ids_to_be_updated = []
		for hit in data["hits"]["hits"]:
			ids_to_be_updated.append(self.extract_id(hit['_id']))
			
		return data










class CollegeMaxAndMinFeeAggregator:

	def __init__(self,college_id, *args, **kwargs):
		self.es = Elasticsearch(os.getenv('ES_URL'), timeout=9000)
		self.index = 'cnext_course_2'
		self.key_prefix = 'cnext_course'
		self.college_id = college_id

	def _get_college_from_redis_by_key(self, key, **kwargs):
		if kwargs.get('flag'):
			cache.delete(f'{self.key_prefix}_{key}')
		data = cache.get(f'{self.key_prefix}_{key}')
		print(f'{self.key_prefix}_{key}','------->>>>>>')
		return data

	def fee_range_converter(self,min_fee, max_fee):
		if not min_fee and not max_fee:
			return None
		
		def convert_to_scale(amount):
			if amount >= 10000000:  
				return f"{amount / 10000000:.2f}C"
			elif amount >= 100000:  
				return f"{amount / 100000:.2f}L"
			elif amount >= 1000: 
				return f"{amount / 1000:.2f}K"
			else:  
				return f"{amount:.2f}"
		if min_fee == max_fee:
			min_fee_str = convert_to_scale(min_fee)
			return f"{min_fee_str}"
		min_fee_str = convert_to_scale(min_fee)
		max_fee_str = convert_to_scale(max_fee)
		return f"{min_fee_str} to {max_fee_str}"

	def get_course_fee(self):
		max_fee , min_fee = self._get_college_fee_from_es_by_key("gn","2")
		course_fee = self.fee_range_converter(min_fee, max_fee)
		return course_fee
	
	def _get_college_fee_from_es_by_key(self,fee_category, crendetial,**kwargs):
		data = None
		if not data:
			query = {
				"query": {
						"bool": {
							"must": [
								{"match": {"college_id": self.college_id}},
								{"match": {"fee_category": fee_category}}
							],
							"must_not": [
								{"match": {"credential": crendetial}}
							]
						}
					},
				"aggs": {
					"min_fee": { "min": { "field": "fee" }},
					"max_fee": { "max": { "field": "fee" }},
					"avg_fee": { "avg": { "field": "fee" }},
					"count_fee": { "value_count": { "field": "fee" }}
				},
				"size": 0  
			}

			try:
				data = self.es.search(index=self.index, body=query)
				min_fee = data['aggregations']['min_fee']['value']
				max_fee = data['aggregations']['max_fee']['value']
				
				return  max_fee,min_fee
				
			except (NotFoundError, IndexError):
				return None,None
			except Exception as e:
				print(e)

		return None, None


	def _create_or_update_college_from_es_by_key(self, key, response, **kwargs ):
		if response:
			if not self.es.indices.exists(index=self.index):
				test = self.es.indices.create(
					index=self.index,
					ignore=[400, 404]
				)
			data = response
			
			if type(data) in [list, QuerySet]:
				data = {'data':list(response)}
			
			data['key'] = f'{self.key_prefix}_{key}'
			try:
    			# whatever causes the exception here
				self.es.index(index=self.index, id=f'{self.key_prefix}_{key}', body=data)
			except TransportError as e:
				print(e)


			
			#Update in Redis
			cache.set(f'{self.key_prefix}_{key}', data, settings.MAX_CACHE_TIMEOUT)

	def _delete_college_key_from_es(self, key):
		#Delete from Redis First
		cache.delete(f'{self.key_prefix}_{key}')
		#Then Delete from ElasticSearch
		self.es.delete(index=self.index, id=f'{self.key_prefix}_{key}')


	def _delete_college_keys_by_id(self, college_id):
		query = {
		   "query": {
		      "match_phrase_prefix": {
		         "key": f'{self.key_prefix}__institute_{college_id}'
		      }
		   }
		}
		#Delete Keys from ElasticSearch
		self.es.delete_by_query(index=self.index, body=query)
		print('deleting cache from es')

	def extract_id(self, s):
		return int(s.split("__")[-1])


	def _find_colleges_in_compare(self, college_id):
		query = {
			"query": {
				"bool": {
				"must": [
					{
					"match": {
						"fee_section.fee_comparison.table.college_id": college_id
					}
					}
				]
				}
			},
			"size": 1000,
			"from": 0
			}
		data = self.es.search(index=self.index, body=query)
		ids_to_be_updated = []
		for hit in data["hits"]["hits"]:
			ids_to_be_updated.append(self.extract_id(hit['_id']))
			
		print(ids_to_be_updated)
		return data

	def _get_multiple_college_fees_from_es(self, college_ids, fee_category, credential):
		query = {
			"size": 0,
			"query": {
				"bool": {
					"must": [
						{"terms": {"college_id": college_ids}},
						{"match": {"fee_category": fee_category}}
					],
					"must_not": [
						{"match": {"credential": credential}}
					]
				}
			},
			"aggs": {
				"by_college": {
					"terms": {
						"field": "college_id",
						"size": len(college_ids)
					},
					"aggs": {
						"min_fee": { "min": { "field": "fee" }},
						"max_fee": { "max": { "field": "fee" }}
					}
				}
			}
		}

		try:
			data = self.es.search(index=self.index, body=query)
			result = {}
			for bucket in data['aggregations']['by_college']['buckets']:
				college_id = bucket['key']
				min_fee = bucket['min_fee']['value']
				max_fee = bucket['max_fee']['value']
				result[college_id] = {
					"min_fee": min_fee,
					"max_fee": max_fee
				}
			return result
		except Exception as e:
			print(f"Error fetching fees: {e}")
			return {}





