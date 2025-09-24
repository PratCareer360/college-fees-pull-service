#!/usr/bin/python
# -*- coding: utf-8 -*-
from __future__ import absolute_import

import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cnext_backend.settings')

from django.conf import settings

app = Celery('cnext_backend')

app.config_from_object(settings.CELERY)




app.conf.update(
    # Specific to fees processing service
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=100,
    worker_max_memory_per_child=256000,  # 256MB
    task_time_limit=3600,  # 1 hour
    task_soft_time_limit=3500,
    
    # Route fee processing tasks to fees_processing_queue
    task_routes={
        'institutions.tasks.update_college_fees_data_func': {'queue': 'fees_processing_queue'},
        'institutions.tasks.process_related_colleges_batch': {'queue': 'fees_processing_queue'},
    },
)

app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)