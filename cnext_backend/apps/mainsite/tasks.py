import datetime
from celery import shared_task
from django.core.files import File
from django.core.files.temp import NamedTemporaryFile
from django.db.utils import IntegrityError
from pprint import pprint
from django.conf import settings
from bs4 import BeautifulSoup
from io import BytesIO
import re
import os, tempfile, json, csv, ast
import mimetypes
import requests
import hashlib
from users.models import User
from django.core.mail import EmailMultiAlternatives
from django.template import Context
from django.template.loader import render_to_string
from django.urls import reverse
from django.shortcuts import get_object_or_404
from django.core.mail import send_mail
from django.http import HttpResponse
import urllib
from rest_framework.authtoken.models import Token
from user_agents import parse
from django.db.models import Sum

from cnext_backend.services.task_service import TaskService
from cnext_backend.services.mailer_service import MailerService
from django.core.management import call_command
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True)
def test_task(self):
	task_service  = TaskService()
	task_service.task_test()


# mainsite/tasks.py

from celery import shared_task
from django.core.management import call_command
from celery.exceptions import Retry
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True)  # <- this is important
def generate_create_alias_compare(self):
    try:
        logger.info("Celery task started: generate_create_alias_compare")
        call_command('create_alias_compare')
        logger.info("Celery task completed: generate_create_alias_compare")
    except Exception as e:
        logger.exception("Celery task failed: generate_create_alias_compare")
        raise self.retry(exc=e, countdown=10)  
        