import requests
from datetime import datetime
from django.conf import settings
from django.urls import reverse
from django.utils.html import strip_tags
from users.models import User
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string


class MailerService:
	"""
	Handles Mailing Functions
	"""
	def __init__(self, *args, **kwargs):
		self.request = kwargs.get('request')
		user = None
		if self.request:
			user = self.request.user
		else:
			user = kwargs.get('user')
		self.user = user

	# def send_mail(self, template_name, ctx, subject, text_content, to,pdf_name ,pdf_name_2=None,attachment2=None,attachment=None,bcc=[]):
	# 	from_email = settings.EMAIL_FROM
	# 	html_content = render_to_string(template_name, ctx)
	# 	msg = EmailMultiAlternatives(subject, text_content, from_email, [to],bcc=bcc)
		
	# 	if attachment:
	# 		msg.attach(pdf_name, attachment, 'application/pdf')
	# 	if attachment2:
	# 		msg.attach(pdf_name_2,attachment2,'application/pdf')

	# 	msg.attach_alternative(html_content, "text/html")
	# 	msg.send()