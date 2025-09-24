

class RedisConstant:
    def __init__(self):
        pass

    def review_listing_filter_keys(self, cache_key=''):
        keys = dict()
        keys['review_listing_college_course'] = "review_list_college_course"
        keys['review_listing_degree_filter'] = "review_listing_degree_filter"
        keys['review_listing_branch_filter'] = "review_listing_branch_filter"
        keys['review_listing_study_mode_filter'] = "review_listing_study_mode_filter"
        keys['review_listing_course_degree_domain'] = "review_listing_course_degree_domain"
        keys['review_listing__stream_filter'] = "review_listing__stream_filter"
        return keys.get(cache_key, None) if cache_key else keys