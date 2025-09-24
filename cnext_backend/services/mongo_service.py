from pymongo import MongoClient
from cnext_backend.settings.base import MONGO,MAX_POOL_SIZE,MIN_POOL_SIZE
#from cnext_backend.services.common_service import Singleton


class MongoUtils():
    def __init__(self, MONGO_CON=None, DB_NAME=None):
        self.client = MongoClient(MONGO_CON,maxPoolSize=MAX_POOL_SIZE,minPoolSize=MIN_POOL_SIZE) if MONGO_CON else MongoClient(MONGO['default']["URI"])
        DB_NAME = DB_NAME if DB_NAME else MONGO['default']["DB"]
        self.db = self.client[DB_NAME]
    def mongo_db_find_one(self, collection_name, where_clause):
        result = self.db[collection_name].find_one(where_clause)
        return result
    def mongo_db_find(self, collection_name, where_clause):
        result = self.db[collection_name].find(where_clause)
        return result
    def mongo_db_insert_one(self, collection_name, set_data):
        result = self.db[collection_name].insert_one(set_data)
        return str(result)
    def mongo_db_update(self, collection_name, filter=dict(), update_data=dict(),upsert=False):
        set_data = {"$set": update_data}
        result = self.db[collection_name].update_many(filter, set_data,upsert=upsert)
        return result.matched_count
    def mongo_db_delete(self, collection_name, where_clause):
        result = self.db[collection_name].delete_many(where_clause)
        return result.deleted_count
    def mongo_db_insert_many(self, collection_name, data_list):
        result = self.db[collection_name].insert_many(data_list)
        return str(result)