import datetime, requests
from django.db.models import Q



class UserService:
	"""
	Handles User Functions
	"""
	def __init__(self, *args, **kwargs):
		self.request = kwargs.get('request')
		user = None
		if self.request:
			user = self.request.user
		else:
			user = kwargs.get('user')
		self.user = user