import uuid
from django.db import models
from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from django.conf import settings
from django.urls import reverse
from jsonfield import JSONField, JSONCharField
from django.utils.safestring import mark_safe
from django.utils import timezone
import calendar
import time


class Country(models.Model):
    name = models.CharField(max_length=255)
    iso_code = models.CharField(max_length=255, null=True, blank=True)
    
    synonyms = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=255, null=True, blank=True)
    country_code = models.IntegerField(null=True,blank=True)
    seo_name = models.CharField(max_length=255)
    created = models.DateTimeField(default=timezone.now, blank=True)
    updated = models.DateTimeField(default=timezone.now, blank=True)

    class Meta:
        db_table = 'countries'
        managed = False
    
    def __str__(self):
        return self.name


class States(models.Model):
    name = models.CharField(max_length=255)
    country_id = models.IntegerField(null=True, blank=True)
    iso_code = models.CharField(max_length=255, null=True, blank=True)
    synonyms = models.CharField(max_length=255, null=True, blank=True)
    is_group = models.CharField(max_length=255, null=True, blank=True)
    is_ut = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=255, null=True, blank=True)
    created = models.DateTimeField(default=timezone.now, blank=True)
    updated = models.DateTimeField(default=timezone.now, blank=True)

    class Meta:
        db_table = 'states'
        managed = False

    def __str__(self):
        return self.name


class Cities(models.Model):
    name = models.CharField(max_length=255)
    synonyms = models.CharField(max_length=255, null=True, blank=True)
    is_district = models.BooleanField(default=False)
    is_virtual = models.BooleanField(default=False)
    status = models.CharField(max_length=255, null=True, blank=True)
    created = models.DateTimeField(default=timezone.now, blank=True)
    updated = models.DateTimeField(default=timezone.now, blank=True)


    class Meta:
        db_table = 'cities'
        managed = False

    def __str__(self):
        return self.name


class CityDistrict(models.Model):
    parent_city_id = models.IntegerField(null=True, blank=True)
    city_id = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = 'city_districts'
        managed = False


class CityPincodes(models.Model):
    city_id = models.IntegerField(null=True, blank=True)
    pincodes = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = 'city_pincodes'
        managed = False


class Location(models.Model):
    city = models.ForeignKey("Cities", db_constraint=False, on_delete=models.DO_NOTHING)
    state = models.ForeignKey("States", db_constraint=False, on_delete=models.DO_NOTHING)
    country = models.ForeignKey("Country", db_constraint=False, on_delete=models.DO_NOTHING)
    place_id = models.CharField(max_length=255, null=True, blank=True)
    loc_string = models.CharField(max_length=255, null=True, blank=True)
    lat = models.FloatField(max_length=255, null=True, blank=True)
    lng = models.FloatField(max_length=255, null=True, blank=True)
    from_google = models.BooleanField(null=False, blank=True)
    status = models.CharField(max_length=255, null=True, blank=True)
    created = models.DateTimeField(default=timezone.now, blank=True)
    updated = models.DateTimeField(default=timezone.now, blank=True)

    class Meta:
        db_table = 'location'
        managed = False


class Domain(models.Model):
    name = models.CharField(max_length=100, null=True, blank=True)
    is_stream = models.BooleanField(default=False)
    weight = models.IntegerField(default=0)
    description = models.TextField()
    cdn_enabled = models.BooleanField(default=False)
    display_status = models.BooleanField(default=False)
    old_domain_name = models.CharField(max_length=255)
    old_domain_ids = models.IntegerField(null=False, blank=False)
    published = models.CharField(max_length=255)

    class Meta:
        db_table = 'domain'
        verbose_name = 'domain'
        verbose_name_plural = 'domains'
        managed = False

    def __str__(self):
        return f'{self.id} - {self.name}'


class Language(models.Model):
    name = models.CharField(max_length=100, null=True, blank=True)
    iso_code1 = models.CharField(max_length=24, null=True, blank=True)
    iso_code2 = models.CharField(max_length=24, null=True, blank=True)
    status = models.BooleanField(default=False)
    
    class Meta:
        verbose_name = 'languages'
        verbose_name_plural = 'languages'
        db_table = 'languages'
        managed = False

    def __str__(self):
        return self.name


class Currency(models.Model):
    name = models.CharField(max_length=255)
    country_id = models.IntegerField(null=True, blank=True)
    short_name = models.CharField(max_length=255, null=True, blank=True)
    icon = models.ImageField(upload_to='currency/image', null=True, blank=True)

    class Meta:
        db_table = 'currency'
        managed = False
    
    def __str__(self):
        return self.name


class UrlRedirections(models.Model):
    current_timestamp = calendar.timegm(time.gmtime())

    STATUS_CHOICES = [
        (1, 'Active'),
        (2, 'In Active'),
    ]

    id = models.AutoField(primary_key=True)
    source_domain_id = models.SmallIntegerField(blank=False, null=False, default=None)
    source = models.CharField(max_length=255, null=False, blank=False)
    destination_domain_id = models.SmallIntegerField(blank=False, null=False, default=None)
    destination = models.CharField(max_length=255, null=False, blank=False)
    created = models.IntegerField(("Created"), default=0)
    updated = models.IntegerField(("Updated"), default=0)
    created_by = models.IntegerField(null=False, blank=False)
    updated_by = models.IntegerField(null=False, blank=False)
    status = models.SmallIntegerField(choices=STATUS_CHOICES, null=False, blank=False)
    class Meta:
        db_table = 'base_url_redirections'
        managed = False

    def save(self, *args, **kwargs):
        current_timestamp = calendar.timegm(time.gmtime())
        if not self.id:
            self.created = current_timestamp
        self.updated = current_timestamp

        super(UrlRedirections, self).save(*args, **kwargs)

class CityStates(models.Model):
    city_id = models.IntegerField(null=True, blank=True)
    state_id = models.IntegerField(null=True, blank=True)
    created = models.DateTimeField(default=timezone.now, blank=True)
    created_by = models.IntegerField(null=True, blank=True)
    updated = models.DateTimeField(default=timezone.now, blank=True)
    updated_by = models.IntegerField(null=True, blank=True)
    status = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'city_states'
        managed = False


class CloudfrontLambdaUrls(models.Model):
    #  NOT_TRIGGERED, OK, NOT_FOUND, INCOMPLETE = range(4)
    NOT_TRIGGERED, OK, NOT_FOUND = range(3)
    STATUS_CHOICES = (
        (NOT_TRIGGERED, 'Not Triggered'),
        (OK, 'Ok'),
        (NOT_FOUND, 'Not Found')
    )

    url = models.TextField(null=True, blank=True)
    status = models.IntegerField(choices=STATUS_CHOICES, default=0, null=True, blank=True)
    response = models.TextField(null=True, blank=True)
    created_on = models.DateTimeField(auto_now_add=True)
    updated_on = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'cloudfront_lambda_urls'
        managed = False
        
        
class CloudfrontCachePurgeRequests(models.Model):
    urls = models.TextField(null=True, blank=True)
    entity_type = models.CharField(max_length=255, null=True, blank=True)
    entity_id = models.IntegerField(null=True, blank=True)
    response = models.TextField(null=True, blank=True)
    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'cloudfront_cache_purge_requests'
        managed = False


class BaseHit(models.Model):
    view_date = models.DateTimeField(auto_now_add=True)
    entity_id = models.IntegerField(null=True, blank=True)
    entity_type = models.CharField(max_length=255, null=True, blank=True)
    ip = models.CharField(max_length=255, null=True, blank=True)
    device_type = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "base_hit"
        managed = False

class CnextCachingApi(models.Model):
    name = models.CharField(max_length=255, null=True, blank=True)
    url = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "cnext_caching_api"
        managed = False