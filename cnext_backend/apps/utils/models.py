from django.db import models
from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from django.conf import settings
from utils.managers import SoftDeletableManager

class CronTask(models.Model):
	name = models.CharField(max_length=255)
	start_on = models.DateTimeField()
	end_on = models.DateTimeField(null=True, blank=True)
	output = models.TextField(null=True, blank=True)

	class Meta:
		db_table = 'cnext_cron_task'
		verbose_name_plural = 'Cron Tasks'

	def __str__(self):
		return '%s - %s' % (self.id, self.name)


class TimeMixin(models.Model):
	"""
	TimeStamped Model
	An abstract base class model that provides default
	``added_on`` and ``updated_on`` fields.
	"""
	added_on = models.DateTimeField(auto_now_add=True)
	updated_on = models.DateTimeField(auto_now=True)

	class Meta:
		abstract = True


class AuthMixin(models.Model):
	"""
	Auth Stamped Model
	An abstract base class model that provides default
	``added_by`` and ``updated_by`` fields.
	"""
	added_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="%(app_label)s_%(class)s_added_by")
	updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="%(app_label)s_%(class)s_updated_by")

	class Meta:
		abstract = True


class SoftDeleteMixin(models.Model):
	"""
	An abstract base class model with a ``is_deleted`` field that
	marks entries that are not going to be used anymore, but are
	kept in db for any reason.
	Default manager returns only not-removed entries.
	"""
	is_deleted = models.BooleanField(default=False)
	deleted_on = models.DateTimeField(auto_now=True)

	class Meta:
		abstract = True

	objects = SoftDeletableManager()

	def delete(self, using=None, soft=True, *args, **kwargs):
		"""
		Soft delete object (set its ``is_deleted`` field to True).
		Actually delete object if setting ``soft`` to False.
		"""
		if soft:
			self.is_deleted = True
			self.save(using=using)
		else:
			return super(SoftDeleteMixin, self).delete(using=using, *args, **kwargs)