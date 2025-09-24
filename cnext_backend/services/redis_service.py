from cnext_backend import settings
import redis
import pickle

from cnext_backend.services.common_service import Singleton

class RedisCachingService(metaclass=Singleton):

    def __init__(self, *args, **kwargs):
        self.cache_key_prefix = kwargs.get('cache_key_prefix')
        self.cache_key_suffix = kwargs.get('cache_key_suffix')
        self.cache_db = kwargs.get('cache_db')
        self.cache_host = kwargs.get('cache_host')
        r = redis.from_url(f"redis://{self.cache_host}:6379/{self.cache_db}")
        self.redis_client = r

    def _get_key(self, key):
        cache_key_full = f"{key}"
        if self.cache_key_prefix:
            cache_key_full = f"{self.cache_key_prefix}_{key}"

        if self.cache_key_suffix:
            cache_key_full = f"{self.cache_key_prefix}_{key}_{self.cache_key_suffix}"

        return cache_key_full

    def _get_object_from_redis_by_key(self, key, **kwargs):
        cache_key_full = f"{key}"
        if self.cache_key_prefix:
            cache_key_full = f"{self.cache_key_prefix}_{key}"

        if self.cache_key_suffix:
            cache_key_full = f"{self.cache_key_prefix}_{key}_{self.cache_key_suffix}"

        data = self.redis_client.get(cache_key_full)
        if data is not None:
            try:
                data = pickle.loads(data)
            except Exception as e:
                print(f"JSON Decode Error:{e}")
        return data
    
    def _create_or_update_object_from_redis_by_key(self, key, data):
        cache_key_full = f"{key}"
        if self.cache_key_prefix:
            cache_key_full = f"{self.cache_key_prefix}_{key}"

        if self.cache_key_suffix:
            cache_key_full = f"{self.cache_key_prefix}_{key}_{self.cache_key_suffix}"
        print(cache_key_full)
        if data is not None:
            try:
                data = pickle.dumps(data)
            except Exception as e:
                print(f"JSON Decode Error:{e}")
        self.redis_client.set(cache_key_full, data, settings.MAX_CACHE_TIMEOUT)
        return True


    def _delete_object_from_redis_by_key(self, key, **kwargs):
        cache_key_full = f"{key}"
        if self.cache_key_prefix:
            cache_key_full = f"{self.cache_key_prefix}{key}"

        if self.cache_key_suffix:
            cache_key_full = f"{self.cache_key_prefix}_{key}_{self.cache_key_suffix}"
        print("redis key to delete {}".format(cache_key_full))
        self.redis_client.delete(cache_key_full)
        return True
