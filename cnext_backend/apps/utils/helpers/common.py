import threading

import requests
import time
import os
import base64
import logging
import collections

from django.shortcuts import get_object_or_404
from django.core.cache import cache
from django.db import connections
from django.conf import settings

from bs4 import BeautifulSoup

def dictfetchall(cursor):
    """
    Return all rows from a cursor as a dict
    :param cursor:
    :return: cursor queryset to list of dict
    """
    columns = [col[0] for col in cursor.description]
    return [
        dict(zip(columns, row))
        for row in cursor.fetchall()
    ]
    
def get_data_from_django(query, query_kwargs):
    """
    common function to fetch data from django
    :param query:
    :return: return django data from query
    """
    
    cursor = connections['default'].cursor()
    
    cursor.execute(query, query_kwargs)
    data = dictfetchall(cursor)
    cursor.close()
    return data

def create_cache_key_prefix(key, key_prefix, version):
    if key is not None and key_prefix is not None:
        return ":".join([key_prefix, str(version), key])

def get_profile_picture_url(profile_picture):
    if profile_picture and 'https' not in profile_picture:
        profile_picture = f"{settings.CDN_MEDIA_DIR}{profile_picture}"
    return profile_picture

def remove_tags_from_string(string):
    soup = BeautifulSoup(string, "html.parser")
    placements = soup.text[:550]
    placements = f"{placements}..." if len(string) else None
    return placements
