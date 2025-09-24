from pymongo import MongoClient
from cnext_backend.settings.base import MONGO,MAX_POOL_SIZE,MIN_POOL_SIZE
#from cnext_backend.services.common_service import Singleton


class MongoUtils():

    def __init__(self):
        # options = {"server":
        #     {"socketOptions":
        #         {
        #             "socketTimeoutMS": 1000,
        #             "connectTimeoutMS": 36000
        #         }
        #     }
        # };
        self.client = MongoClient(MONGO['default']["URI"], connectTimeoutMS=5000, socketTimeoutMS=5000,maxPoolSize=MAX_POOL_SIZE,minPoolSize=MIN_POOL_SIZE)
        DB_NAME = MONGO['default']["DB"]
        self.db = self.client[DB_NAME]

    def prepare_filter_data(self, request):
        filter_dic = {}
        filter_dic['mark_status'] = {"$in": ['punv', 'pv', 'pvm', 'pvrej']}
        sorting = request.GET.get('sorting',0)
        if request.GET.get('degrees'):
            degree_ids = self.convert_string_to_id(request, 'degrees')
            if degree_ids:
                filter_dic['degree_id'] = {"$in": degree_ids}
        
        if request.GET.get('streams'):
            stream_ids = self.convert_string_to_id(request, 'streams')
            if stream_ids:
                filter_dic['stream_id'] = {"$in": stream_ids}
        
        if request.GET.get('branches'):
            branch_ids = self.convert_string_to_id(request, 'branches')
            if branch_ids:
                filter_dic['branch_id'] = {"$in": branch_ids}
        
        if request.GET.get('rating'):
            ratings = self.convert_string_to_id(request, 'rating')
            if ratings:
                filter_dic['overall_rating'] = {"$in": [i*20 for i in ratings]}
        
        if request.GET.get('college_id'):
            clg_ids = self.convert_string_to_id(request, 'college_id')
            if clg_ids:
                filter_dic['college_id'] = {"$in": clg_ids}
        
        if request.GET.get('study_modes'):
            study_modes = self.convert_string_to_id(request, 'study_modes')
            if study_modes:
                filter_dic['study_mode'] = {"$in": study_modes}
        
        return filter_dic


    def get_degree_filter_data(self, request):
        filter = self.prepare_filter_data(request)
        print(filter,"---------------")
        if request.GET.get('degrees'):
            filter.pop('degree_id')
        aa = self.db['college_reviews'].aggregate([
            {'$match': filter},
            {"$group": {'_id': {'degree_id': "$degree_id", 'degree_name': "$degree_name"} }}
        ])
        deg_data = list()
        for item in aa:
            cc = 0
            item = item['_id']
            if 'degree_id' in item.keys() and 'degree_name' in item.keys():
                temp_dict = {
                    "id": item['degree_id'],
                    "label": item['degree_name'],
                    "value": item['degree_name'],
                    "deg_count": cc
                }
                deg_data.append(temp_dict)
        request.session['mng_degree_filter'] = deg_data
        return deg_data

    def get_stream_filter_data(self, request):
        filter = self.prepare_filter_data(request)
        if request.GET.get('streams'):
            filter.pop('stream_id')
        aa = self.db['college_reviews'].aggregate([
            {'$match': filter},
            {"$group": {'_id': {'stream_id': "$stream_id", 'stream_name': "$stream_name"} }}
        ])
        stream_data = list()
        for item in aa:
            cc = 0
            item = item['_id']
            if 'stream_id' in item.keys() and 'stream_name' in item.keys():
                temp_dict = {
                    "id": item['stream_id'],
                    "label": item['stream_name'],
                    "value": item['stream_name'],
                    "stream_count": cc
                }
                stream_data.append(temp_dict)
        request.session['mng_stream_filter'] = stream_data
        return stream_data

    def get_studymode_filter_data(self, request):
        filter = self.prepare_filter_data(request)
        if request.GET.get('study_modes'):
            filter.pop('study_mode')
        aa = self.db['college_reviews'].aggregate([
            {'$match': filter},
            {"$group": {'_id': {'study_mode': "$study_mode", 'study_mode': "$study_mode"} }}
        ])
        study_mode_data = list()
        study_mode_wiki = {
            1: 'Part time',
            2:'Full time',
            3: 'Distance',
            4: 'Online'
        }
        
        for item in aa:
            cc = 0
            item = item['_id']
            if 'study_mode' in item.keys() and item.get('study_mode') is not None:
                temp_dict = {
                    "id": item['study_mode'],
                    "label": study_mode_wiki.get(item['study_mode']),
                    "value": study_mode_wiki.get(item['study_mode']),
                    "study_mode_count": cc
                }
                study_mode_data.append(temp_dict)
        request.session['mng_study_mode_filter'] = study_mode_data
        return study_mode_data

    def get_branch_filter_data(self, request):
        filter = self.prepare_filter_data(request)
        if request.GET.get('branches'):
            filter.pop('branch_id')
        aa = self.db['college_reviews'].aggregate([
            {'$match': filter},
            {"$group": {'_id': {'branch_id': "$branch_id", 'branch_name': "$branch_name"} }}
        ])
        branch_data = list()
        for item in aa:
            cc = 0
            item = item['_id']
            if 'branch_id' in item.keys() and 'branch_name' in item.keys():
                temp_dict = {
                    "id": item['branch_id'],
                    "label": item['branch_name'],
                    "value": item['branch_name'],
                    "branch_count": cc
                }
                branch_data.append(temp_dict)
        request.session['mng_branch_filter'] = branch_data
        return branch_data

    def get_college_review_data(self, request):
        print('reee--')
        filter_dict = self.prepare_filter_data(request)
        filter_dict['mark_status'] = {"$in": ['punv', 'pv', 'pvm', 'pvrej']}
        count = self.db['college_reviews'].count_documents(filter_dict)
        page = int(request.GET.get('page',1))
        sorting = int(request.GET.get('sorting',0))
        qq = self.db['college_reviews'].find(filter_dict).sort('date',-1).limit(20).skip(20*(page-1))
        if sorting==1:
            qq = self.db['college_reviews'].find(filter_dict).sort("overall_rating",-1).limit(20).skip(20*(page-1))
        if sorting==2:
            qq = self.db['college_reviews'].find(filter_dict).sort("overall_rating",1).limit(20).skip(20*(page-1))
        if sorting==3:
            qq = self.db['college_reviews'].find(filter_dict).sort("detail_length",-1).limit(20).skip(20*(page-1))
        if sorting==4:
            qq = self.db['college_reviews'].find(filter_dict).sort("votes",-1).limit(20).skip(20*(page-1))
        if sorting==5:
            filter_dict.update({'mark_status': {"$in": ['pv']}})
            qq = self.db['college_reviews'].find(filter_dict).limit(20).skip(20*(page-1))
        

        return qq,count

    def convert_string_to_id(self, request, key):
        id_list = [int(id) for id in request.GET.get(key, '').split(',') if id.strip().isdigit()]
        return id_list


    def mongo_db_find_one(self, collection_name, where_clause):
        result = self.db[collection_name].find_one(where_clause)
        return result
    def mongo_db_find(self, collection_name, where_clause):
        result = self.db[collection_name].find(where_clause)
        return result
    def mongo_db_insert_one(self, collection_name, set_data):
        result = self.db[collection_name].insert_one(set_data)
        return str(result)
    def mongo_db_update(self, collection_name, filter=dict(), update_data=dict()):
        set_data = {"$set": update_data}
        result = self.db[collection_name].update_one(filter, set_data)
        return result.matched_count
    def mongo_db_delete(self, collection_name, where_clause):
        result = self.db[collection_name].delete_many(where_clause)
        return result.deleted_count
    

    def apply_sorting(self):
        filter_sorting = [
            {"label": "latest", "value": "latest", "id": 0},
            {"label": "Rating High to Low", "value": "Rating High to Low", "id": 1},
            {"label": "Rating Low to High", "value": "Rating Low to High","id": 2},
            {"label": "Detailed", "value": "Detailed","id": 3},
            {"label": "Most Helpful", "value": "Most Helpful","id": 4},
            {"label": "Verified", "value": "Verified","id": 5},
        ]
        return filter_sorting

    def get_rating(self):
        ratings = [{'id': i, 'label': i*20, 'value': i*20} for i in range(5, 0, -1)]
        return ratings