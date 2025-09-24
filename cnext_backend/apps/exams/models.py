from django.db import models
from datetime import datetime
from django.utils import timezone
from django.core.validators import FileExtensionValidator,ValidationError
from django.utils import timezone
from httplib2 import FailedToDecompressContent
from mainsite.models import States,Cities, Language, Domain
from utils.models import TimeMixin, AuthMixin
from seo.models import Synonyms
from users.models import User

CURRENT_YEAR = datetime.today().year

class Exam(models.Model):
    """
    Model for the Basic Details Tab of Exam
    """
    exam_name = models.CharField(max_length=255)
    exam_short_name = models.CharField(max_length=255, blank=True)
    instance_month = models.IntegerField(null=True, blank=True, default=0)
    instance_year = models.PositiveIntegerField(default=CURRENT_YEAR)
    exam_category = models.CharField(max_length=255, blank=True)
    type_of_exam = models.CharField(max_length=255, blank=True)
    exam_reference = models.CharField(max_length=255, null=True, blank=True)
    exam_conducting_body = models.CharField(max_length=255, null=True, blank=True)
    ecb_logo = models.ImageField(upload_to='exam_pics/', null=True, blank=True)
    exam_featured_image = models.ImageField(upload_to='exam_pics/featured/', null=True, blank=True)
    status = models.CharField(max_length=255, null=True, blank=True)
    domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING, null=True, blank=True, related_name='exams')
    created = models.DateTimeField(default=timezone.now, blank=True)
    created_by = models.IntegerField(default=None, null=False, blank=True)
    updated = models.DateTimeField(default=timezone.now, blank=True)
    updated_by = models.IntegerField(default=None, null=False, blank=True)
    push_to_google = models.BooleanField(default=False)
    old_name = models.CharField(max_length=255, null=True, blank=True)
    adm_client = models.IntegerField(null=False, blank=True, default=0)
    google_json = models.TextField(null=True, blank=True)
    is_preparation = models.BooleanField(default=0)

    def validate_file_extension(value):
        """
        Validation on the file type to be uploaded (here: pdf)
        """
        if not value.name.endswith('.pdf'):
            raise ValidationError('Upload only pdf files.')

    exam_brochure = models.FileField(
       upload_to='private/brochures/exam_brochure_uploaded/{}/{}/{}/'.format(
           datetime.today().year,
           datetime.today().month,
           datetime.today().day),
       validators=[validate_file_extension],
       null=True,
       max_length=255,
       blank=True)
    preferred_education_level_id = models.IntegerField(null=True, default=None, blank=True)
    freq_of_conduct = models.CharField(max_length=255, null=True, blank=True)
    exam_result_validity = models.IntegerField(null=True, blank=True)
    state_of_exam = models.ForeignKey(States, on_delete=models.DO_NOTHING, null=True, blank=True)
    competition_type = models.CharField(max_length=255, null=True, blank=True)
    about_exam = models.CharField(max_length=2, null=True, blank=True)

    no_of_seats = models.PositiveIntegerField(null=True, blank=True)
    exam_duration = models.CharField(max_length=255, blank=True, null=True)
    parent_exam_id = models.PositiveIntegerField(default=0, null=True, blank=True)
    ling_medium_of_exam = models.ManyToManyField(
        Language,
        related_name="exams",
        blank=True,
        db_table="exam_medium_mapping"
    )
    synonyms = models.ManyToManyField(
        Synonyms,
        related_name="exams",
        blank=True,
        db_table="exam_synonym_mapping"
    )
    counselling_grading_type = models.CharField(max_length=255, null=True, blank=True)
    instance_id = models.IntegerField(null=True, default=None, blank=True)
    super_parent_id = models.IntegerField(null=True, default=None, blank=True)
    exam_of_counselling = models.ManyToManyField(
        "self",
        related_name="exams",
        blank=True,
        db_table="counselling_exam_mapping",
        symmetrical=False
    )
    next_in_series = models.IntegerField(null=True, blank=True, default=None)
    old_nid = models.IntegerField(null=True, default=None, blank=True)
    created_brochure = models.CharField(max_length=255, null=True, blank=True)
    admission_year = models.IntegerField(blank=True, null=True, default=None)
    closing_status = models.IntegerField(blank=True, null=True, default=0)
    reviewed = models.DateTimeField(default=timezone.now, blank=True)
    unpublished_reason = models.CharField(max_length=255, blank=True, null=True)
    unpublished_reason_other = models.CharField(max_length=255, blank=True, null=True)
    parent_sub_exam_id = models.IntegerField(null=True, default=None, blank=True)
    syllabus_url=models.URLField(null=True,blank=True)
    exam_center_url=models.URLField(null=True,blank=True)
    exam_dates_url = models.URLField(null=True, blank=True)
    unpublish_timestamp = models.DateTimeField(default=None, blank=True)
    push_topics = models.SmallIntegerField(default=None,blank=True)
    push_to_paytm = models.BooleanField(default=False)
    move_to_top = models.BooleanField(default=False)
    syllabus = models.TextField(blank=True, null=True)
    move_to_top_order = models.IntegerField(blank=True, null=True, default=0)

    class Meta:
        db_table = 'exams'
        verbose_name = 'Exam'
        verbose_name_plural = 'Exams'
        indexes = [
            models.Index(fields=['exam_name', ]),
            models.Index(fields=['exam_short_name', ]),
            models.Index(fields=['exam_reference', ]),
            models.Index(fields=['exam_category', ]),
            models.Index(fields=['type_of_exam', ]),
            models.Index(fields=['preferred_education_level_id', ]),
            models.Index(fields=['status', ]),
            models.Index(fields=['parent_exam_id', ]),
            models.Index(fields=['super_parent_id', ]),
        ]
        managed = False

    @property
    def display_name(self):
        exam_type = self.type_of_exam
        display_name = self.exam_short_name if self.exam_short_name else self.exam_name
        if exam_type == '':
            parentexam_id = self.parent_exam_id
            parent_exam = Exam.objects.get(id=parentexam_id)
            if parent_exam.exam_short_name:
                display_name = "%s %s" % (parent_exam.exam_short_name, self.exam_name)
            else:
                display_name = "%s %s" % (parent_exam.exam_name, self.exam_name)
        
        return display_name

    def __str__(self):
        return self.exam_name

    def save(self, *args, **kwargs):
        """
        Save Exam names with instance month and instance year
        """
        if self.type_of_exam != "":
            if self.admission_year is None:
                self.admission_year = self.instance_year
        super(Exam, self).save(*args, **kwargs)

class ExamArticleMapping(models.Model):
    """
    Article Mapping for an Exam
    """
    details_about = models.ForeignKey("ExamDetails", on_delete=models.DO_NOTHING)
    article_mapped = models.URLField(null=True, blank=True)
    details_about_description = models.TextField(null=True, blank=True)
    exam = models.ForeignKey(Exam, on_delete=models.DO_NOTHING)
    attop = models.BooleanField()
    
    class Meta:
        db_table = 'exam_article_mapping'
        verbose_name = 'ExamArticleMapping'
        verbose_name_plural = 'ExamArticleMappings'
        indexes = [
            models.Index(fields=['article_mapped', ]),
            models.Index(fields=['details_about', ]),
        ]
        managed = False


class ExamDetails(models.Model):
    """
    Model for exam details about for step 4
    """
    name = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'exam_details_about'
        verbose_name = 'ExamDetail'
        verbose_name_plural = 'ExamDetails'
        managed = False

    def __str__(self):
        return self.name


class ExamDates(models.Model):
    """
    Applications for Exam
    """
    ADVERTISEMENT_DATE = 1
    APPLICATION_DATE = 2
    LATE_FEE_APPLICATION_DATE = 3 
    APPLICATION_CORRECTION_DATE = 4
    CHOICE_OF_EXAM_CITY = 5
    ADMIN_CARD_PRE_EXAM_TRAINING = 6
    ADMIT_CARD_DATE = 7
    SLOT_BOOKING_DATE = 8
    EXAM_DATE = 9
    ANSWER_KEY_DATE = 10 
    SCORE_CARD_DATE = 11
    RESULT_DATE = 12
    COUNSELLING_DATE = 13
    INTERVIEW_DATE = 14 
    OTHERS = 15

    DATE_TYPE =(
        (None, '-- Select Date Type --'),
        (1, 'Advertisement Date'),
        (2, 'Application Date'),
        (3, 'Late Fee Application Date'),
        (4, 'Application Correction Date'),
        (5, 'Choice of Exam City'),
        (6, 'Admit Card(Pre Exam Training)'),
        (7, 'Admit Card Date'),
        (8, 'Slot Booking Date'),
        (9, 'Exam Date'),
        (10, 'Answer Key Date'),
        (11, 'Score Card Date'),
        (12, 'Result Date'),
        (13, 'Counselling Date'),
        (14, 'Interview Date'),
        (15, 'Others')
    )

    date_type = models.CharField(max_length=255, blank=True, null=True, choices=DATE_TYPE)
    date_name = models.CharField(max_length=255, blank=True, null=True)
    mode = models.CharField(max_length=255, blank=True, null=True)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    tentative = models.CharField(max_length=255, blank=True, null=True)
    exam = models.ForeignKey(Exam, on_delete=models.DO_NOTHING)

    class Meta:
        db_table = 'exam_dates'
        verbose_name = 'ExamDate'
        verbose_name_plural = 'ExamDates'
        indexes = [
            models.Index(fields=['date_type', ]),
            models.Index(fields=['mode', ]),
            models.Index(fields=['tentative', ]),
        ]
        managed = False



class ExamStream(models.Model):
    exam_id = models.IntegerField(null=True, blank=True)
    stream_id = models.IntegerField(null=True, blank=True)
    move_to_top = models.BooleanField(default=False)
    move_to_top_order = models.IntegerField(blank=True, null=True, default=0)


    class Meta:
       db_table = 'exam_streams'
       verbose_name = 'exam_stream'
       verbose_name_plural = 'exam_streams'
       managed=False

    def __str__(self):
        return str(self.id)


class UserExam(models.Model):

	user = models.ForeignKey(User, on_delete=models.DO_NOTHING, db_constraint=False, db_column='uid')
	# exam = models.ForeignKey("exams.ParentExam",null=True,blank=True,on_delete=models.SET_NULL, db_constraint=False, db_column='exam_id')
	exam_id = models.IntegerField(default = 1)

	class Meta:
		db_table = 'user_exams'
		verbose_name_plural = "UserExams"
		managed = False

	def __str__(self):
		return '%s (%s)' % (self.id,self.user)