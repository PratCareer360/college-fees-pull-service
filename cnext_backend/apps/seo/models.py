from django.db import models
from users.models import User
from django.utils import timezone



class ActiveAliasManager(models.Manager):
    def get_queryset(self):
        # Return only records with status_code = 200
        return super().get_queryset().filter(status_code=200)



class UrlAlias(models.Model):
    ACTIVE = 1
    INACTIVE = 2

    STATUS_CHOICES = [
        (ACTIVE, 'Active'),
        (INACTIVE, 'Inactive'),
    ]

    id = models.AutoField(primary_key=True)
    url_meta_pattern_id = models.IntegerField(null=False)
    source = models.CharField(max_length=255, null=True)
    alias = models.CharField(max_length=255, null=True)
    created = models.IntegerField("Created", default=0)
    updated = models.IntegerField("Updated", default=0)
    created_by = models.IntegerField(null=False, blank=False)
    updated_by = models.IntegerField(null=False, blank=False)
    status = models.SmallIntegerField(choices=STATUS_CHOICES, null=False, blank=False)
    facet_flag = models.IntegerField(null=False, blank=False)
    push_to_sitemap = models.IntegerField(null=True, blank=True, default=1)
    h1_tag = models.CharField(max_length=255, null=True)
    status_code = models.IntegerField(null=True, blank=True)
    domain = models.IntegerField(null=True, blank=True)

#     objects = ActiveAliasManager()
#     all_objects = models.Manager()


    class Meta:
        db_table = 'base_url_alias'
        managed = False

class Synonyms(models.Model):
    synonym = models.CharField(max_length=255)
    type = models.CharField(max_length=255, null=True)
    created = models.DateTimeField(default=timezone.now)
    created_by = models.IntegerField(default=None, null=False, blank=False)
    updated = models.DateTimeField(default=timezone.now)
    updated_by = models.IntegerField(default=None, null=False, blank=False)
    status = models.BooleanField(default=True)
    class Meta:
        db_table = 'synonyms'
        managed = False
        indexes = [
            models.Index(fields=['synonym', ]),
            ]
    def __str__(self):
        return self.synonym

class MetaTags(models.Model):

    STATUS_CHOICES = [
        (1, 'Active'),
        (2, 'In Active')
    ]

    ROBOT_CHOICES = [
        (1, 'Index'),
        (2, 'No Index'),
        (3, 'Follow'),
        (4, 'No Follow'),
    ]
    id = models.AutoField(primary_key=True)
    domain_id = models.SmallIntegerField(blank=False, null=False, default=0)
    page_url = models.CharField(max_length=255, null=True, blank=True)
    title = models.CharField(max_length=255, null=False, blank=False)
    meta_desc = models.TextField(null=True, blank=True)
    meta_abstract = models.TextField(null=True, blank=True)
    meta_robots = models.SmallIntegerField(choices=ROBOT_CHOICES, blank=True, null=True)
    meta_generator = models.CharField(max_length=255, null=True, blank=True)
    meta_keywords = models.TextField(max_length=500, null=True, blank=True)
    meta_og_title = models.CharField(max_length=255, null=True, blank=True)
    meta_og_type = models.CharField(max_length=255, null=True, blank=True)
    meta_og_locale = models.CharField(max_length=255, null=True, blank=True)
    meta_og_site_name = models.CharField(max_length=255, null=True, blank=True)
    meta_og_image_width = models.CharField(max_length=255, null=True, blank=True)
    meta_og_image_height = models.CharField(max_length=255, null=True, blank=True)
    meta_og_description = models.TextField(null=True, blank=True)
    meta_og_url = models.CharField(max_length=255, null=True, blank=True)
    created = models.IntegerField(("Created"), default=0)
    updated = models.IntegerField(("Updated"), default=0)
    created_by = models.IntegerField(null=False, blank=False)
    updated_by = models.IntegerField(null=False, blank=False)
    status = models.SmallIntegerField(choices=STATUS_CHOICES, null=False, blank=False)
    meta_og_image = models.CharField(max_length=255, null=True, blank=True)
    twitter_card = models.CharField(max_length=255, null=True, blank=True)
    twitter_title = models.CharField(max_length=255, null=True, blank=True)
    twitter_desc = models.TextField(max_length=255, null=True, blank=True)
    twitter_url = models.CharField(max_length=255, null=True, blank=True)
    twitter_image = models.CharField(max_length=255, null=True, blank=True)
    twitter_image_width = models.CharField(max_length=255, null=True, blank=True)
    twitter_image_height = models.CharField(max_length=255, null=True, blank=True)
    
    class Meta:
        db_table = 'base_meta_tag'
        managed = False

class Keywords(models.Model):
    entity_id = models.IntegerField()
    entity_type = models.CharField(max_length=255)
    keyword = models.CharField(max_length=255)
    display_name = models.CharField(max_length=255)
    created = models.DateTimeField(default=timezone.now)
    created_by = models.IntegerField(default=None, null=False, blank=False)
    updated = models.DateTimeField(default=timezone.now)
    updated_by = models.IntegerField(default=None, null=False, blank=False)
    status = models.BooleanField(default=True)

    class Meta:
        db_table = 'keywords'
        indexes = [
            models.Index(fields=['id', ]),
            models.Index(fields=['entity_id', ]),
            models.Index(fields=['keyword', ]),
            models.Index(fields=['display_name', ]),
            models.Index(fields=['entity_type', ]),
            models.Index(fields=['status', ]),
        ]
        managed = False

    def __str__(self):
        return self.keyword

class UrlMetaPatterns(models.Model):
    
    STATUS_CHOICES = [
        (1, 'Active'),
        (2, 'In Active'),
    ]
    id = models.AutoField(primary_key=True)
    type = models.CharField(max_length=255, null=False)
    system_url = models.CharField(max_length=255, null=False, blank=True)
    alias_pattern = models.CharField(max_length=255, null=False, blank=True)
    page_title = models.CharField(max_length=255, null=True, blank=True)
    meta_keywords = models.CharField(max_length=255, null=True, blank=True)
    meta_desc = models.TextField(max_length=255, null=True, blank=True)
    meta_abstract = models.TextField(max_length=255, null=True, blank=True)
    meta_generator = models.CharField(max_length=255, null=True, blank=True)
    meta_og_title = models.CharField(max_length=255, null=True, blank=True)
    meta_og_type = models.CharField(max_length=255, null=True, blank=True)
    meta_og_locale = models.CharField(max_length=255, null=True, blank=True)
    meta_og_site_name = models.CharField(max_length=255, null=True, blank=True)
    meta_og_image_width = models.CharField(max_length=255, null=True, blank=True)
    meta_og_image_height = models.CharField(max_length=255, null=True, blank=True)
    meta_og_description = models.TextField(max_length=255, null=True, blank=True)
    meta_og_url = models.CharField(max_length=255, null=True, blank=True)
    created = models.IntegerField(("Created"), default=0)
    updated = models.IntegerField(("Updated"), default=0)
    created_by = models.IntegerField(null=False, blank=False, default=1)
    updated_by = models.IntegerField(null=False, blank=False, default=1)
    meta_og_image = models.CharField(max_length=255, null=True, blank=True)
    twitter_card = models.CharField(max_length=255, null=True, blank=True)
    twitter_title = models.CharField(max_length=255, null=True, blank=True)
    twitter_desc = models.TextField(max_length=255, null=True, blank=True)
    twitter_url = models.CharField(max_length=255, null=True, blank=True)
    twitter_image = models.CharField(max_length=255, null=True, blank=True)
    twitter_image_width = models.CharField(max_length=255, null=True, blank=True)
    twitter_image_height = models.CharField(max_length=255, null=True, blank=True)
    status = models.SmallIntegerField(choices=STATUS_CHOICES, null=False, blank=False)
    class Meta:
        db_table = 'base_url_meta_pattern'
        managed = False