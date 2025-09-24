# from django_redis import get_redis_connection

# class Redis:

#     def __init__(self):
#         pass

#     def set_key(self, key=None, value=None, bucket='default'):
#         """set redis key"""
#         try:
#             get_redis_connection(bucket).set(key, value)
#         except Exception as exception:
#             print(exception.__str__())


#     def get_key(self, key, bucket='default'):
#         """get a key from redis"""
#         try:
#             val = get_redis_connection(bucket).get(key).decode()
#             return val
#         except Exception as exception:
#             print(exception.__str__())

#     def delete_key(self, key, bucket='default'):
#         """delete data from redis"""
#         try:
#             val = get_redis_connection(bucket).delete(key)
#             return val
#         except Exception as exception:
#             #print(exception.__str__())
#             pass