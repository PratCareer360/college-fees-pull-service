from django.db import models
from datetime import date
from django.utils import timezone
from mainsite.models import Language


class Article(models.Model):
	"""
	Article main form
	"""
	type = models.CharField(max_length=45, blank=True, null=True, default=None)
	alias_type = models.CharField(max_length=255, blank=True, null=True, default=None)
	relate_to = models.CharField(max_length=45, blank=True, null=True, default=None)
	title = models.CharField(max_length=255, blank=True, null=True, default=None)
	cta_title = models.CharField(max_length=255, blank=True, null=True, default=None)
	article_image_dir_path = 'article_images/' + str(date.today().year) + '/' + str(date.today().month) + '/' \
                             + str(date.today().day) + '/'
	article_image = models.ImageField(
        'Image',
        upload_to=article_image_dir_path,
        null=True,
        blank=True,
        default=None
    )
	story = models.TextField(null=True, blank=False)
	domain = models.IntegerField(default=None, null=False, blank=False)
	secondary_domain = models.IntegerField(default=None, null=False, blank=False)
	cnextsynonyms = models.IntegerField(default=None, null=True, blank=True)
	is_slug = models.IntegerField(default=None, null=True, blank=True)
	slug = models.CharField(max_length=255, blank=True, null=True, default=None)
	page_title = models.CharField(max_length=255, blank=True, null=True, default=None)
	page_description = models.TextField(max_length=500, blank=True, null=True, default=None)
	article_keywords = models.TextField(max_length=500, blank=True, null=True, default=None)
	status = models.CharField(max_length=45, blank=True, null=True, default=None)
	toc_status = models.IntegerField(null=True, blank=True, default=0)
	app_notification = models.IntegerField(default=0, null=False, blank=True)
	author = models.IntegerField(default=None, null=False, blank=False)
	created = models.DateTimeField(default=timezone.now)
	created_by = models.IntegerField(default=None, null=False, blank=False)
	updated = models.DateTimeField(default=timezone.now)
	updated_by = models.IntegerField(default=None, null=False, blank=False)
	author_name = models.CharField(max_length=255, blank=True, null=True, default=None)
	additional_author_name = models.CharField(max_length=500, blank=True, null=True, default=None)
	old_nid = models.IntegerField(null=True, default=None, blank=True)
	no_of_hits = models.IntegerField(null=True, default=None, blank=True)
	featured = models.BooleanField(default=0)
	mark_as = models.BooleanField(default=0)
	year = models.IntegerField(null=True, default=None, blank=True)
	study_mode = models.IntegerField(null=True, default=None, blank=True)
	web_push_content = models.TextField(max_length=500, blank=True, null=True, default=None)
	web_push = models.BooleanField(default=0)
	web_push_title = models.CharField(max_length=255, blank=True, null=True)
	web_push_detail = models.TextField(max_length=500, blank=True, null=True, default=None)
	related_english_aid = models.IntegerField(default=None, blank=True, null=True)
	caption = models.CharField(max_length=255, blank=True, null=True, default=None)
	degree_domain = models.PositiveIntegerField(default=None, blank=True, null=True)
	sub_heading = models.TextField(max_length=1000, blank=True, null=True, default=None)
	synopsis = models.TextField(default=None,blank=True, null=True)
	foreign_entity_id = models.IntegerField(default=0, blank=True, null=True)
	content_subscription_type = models.IntegerField(default=None, blank=True, null=True)
	foreign_entity_type = models.CharField(max_length=255, blank=True, null=True, default=None)
	image_credit = models.CharField(max_length=255, blank=True, null=True, default=None)
	source = models.CharField(max_length=255, blank=True, null=True, default=None)
	by_line = models.CharField(max_length=255, blank=True, null=True, default=None)
	breaking_new = models.BooleanField(default=0)
	push_to_ndtv = models.BooleanField(default=0)
	city_id = models.IntegerField(default=None, blank=True, null=True)
	short_headline = models.CharField(max_length=255, blank=True, null=True, default=None)
	ndtv_written_by = models.TextField(max_length=500, blank=True, null=True, default=None)
	ndtv_reported_by = models.TextField(max_length=500, blank=True, null=True, default=None)
	ndtv_authored_by = models.TextField(max_length=500, blank=True, null=True, default=None)
	ndtv_translators = models.TextField(max_length=500, blank=True, null=True, default=None)
	sponsored = models.BooleanField(default=0)
	sponsor_expiry_date = models.DateField(blank=True, null=True, default=None)
	published = models.DateTimeField(blank=True, null=True, default=None)
	country = models.CharField(max_length=150, blank=True, null=True, default=None)
	written_by_id = models.IntegerField(blank=True, null=True, default=None)
	written_by = models.CharField(max_length=150, blank=True, null=True, default=None)
	reported_by_id = models.IntegerField(blank=True, null=True, default=None)
	reported_by = models.CharField(max_length=150, blank=True, null=True, default=None)
	pathfinderarticle_main = models.BooleanField(default=0)
	live_blog = models.IntegerField(default=0)
	live_blog_description = models.TextField( blank=True, null=True, default=None)
	live_blog_start_date = models.DateTimeField(blank=True, null=True)
	live_blog_end_date = models.DateTimeField(blank=True, null=True)
	ndtv_article_id = models.IntegerField(blank=True, null=True, default=None)
	last_updated = models.DateTimeField(default=timezone.now)
	show_amp_tag = models.BooleanField(default=1)
	next_story_id = models.CharField(max_length=255, blank=True, null=True, default=None)
	article_pdf_path = models.CharField(max_length=255, blank=True, null=True, default=None)
	download_guide = models.BooleanField(default=0)
	additional_author_name = models.CharField(max_length=500,blank=True, null=True, default=None)
	author_profile = models.CharField(max_length=255,blank=True, null=True, default=None)
	sponsored_text = models.CharField(max_length=255, blank=True, null=True, default=None)
	language = models.ForeignKey(Language, related_name='article', on_delete=models.DO_NOTHING)
	
	class Meta:
		
		verbose_name = 'article'
		verbose_name_plural = 'article'
		db_table = 'article'
		indexes = [
            models.Index(fields=['title', ]),
            models.Index(fields=['relate_to', ]),
            models.Index(fields=['status', ]),
            models.Index(fields=['sponsored', ]),
        ]
		managed = False


class ArticleEntities(models.Model):
	"""
	Article entities model
	"""

	article = models.ForeignKey(Article, on_delete=models.DO_NOTHING, null=True)
	relate_to = models.CharField(max_length=45, blank=True, null=True, default=None)
	entity_id = models.IntegerField(default=None, null=True, blank=True)
	sub_entity_type = models.CharField(max_length=45, blank=True, null=True, default=None)
	
	class Meta:
		managed = False
		verbose_name = 'Article Entities'
		verbose_name_plural = 'Article Entities'
		db_table = 'article_entities'

	def __str__(self):
		return self.relate_to
		


class OldArticleKeywordMapping(models.Model):
    """
    Model for Article Keyword Mapping.
    """
    article = models.ForeignKey(Article, on_delete=models.DO_NOTHING)
    keywords = models.ForeignKey('seo.Keywords', on_delete=models.DO_NOTHING)
    synonym_id = models.IntegerField(default=0,blank=True,null=True)
    class Meta:
        managed = False
        verbose_name = 'article_keyword_mapping'
        verbose_name_plural = 'article_keyword_mapping'
        db_table = 'article_keyword_mapping'
