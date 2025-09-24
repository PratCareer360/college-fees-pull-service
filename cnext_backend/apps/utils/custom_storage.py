from django.conf import settings
from django.contrib.staticfiles.storage import ManifestFilesMixin
from storages.backends.s3boto3 import S3Boto3Storage
import os

class StaticStorage(S3Boto3Storage):
	location = settings.STATICFILES_LOCATION

class MediaStorage(S3Boto3Storage):
	location = settings.MEDIAFILES_LOCATION

	def __init__(self, *args, **kwargs):
		kwargs['custom_domain'] = settings.AWS_S3_CUSTOM_DOMAIN
		super(MediaStorage, self).__init__(*args, **kwargs)

class S3ManifestStorage(ManifestFilesMixin, StaticStorage):
	ignore_patterns = ['*.txt', '*.log', '*.md']

	def __init__(self, *args, **kwargs):
		kwargs['custom_domain'] = settings.AWS_S3_CUSTOM_DOMAIN
		super(S3ManifestStorage, self).__init__(*args, **kwargs)


	def get_files(self, *args, **kwargs):
		all_files = super().get_files(*args, **kwargs)
		# Filter out files that match ignore patterns
		filtered_files = {
			path: all_files[path]
			for path in all_files
			if not any(self.matches_ignore_pattern(path))
		}
		return filtered_files


	def matches_ignore_pattern(self, path):
		from fnmatch import fnmatch
		return any(fnmatch(path, pattern) for pattern in self.ignore_patterns)