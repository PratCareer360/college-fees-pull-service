import csv
import requests
import threading
from django.conf import settings
from django.core.management.base import BaseCommand

from institutions.models import College, CollegeReview, CollegeCourse

class Command(BaseCommand):

	help = "Generate cached instances for college detail page"

	def handle(self, *args, **options):

		college_id = 5487
		new_college_id = 55713

		count = 0

		college_reviews = CollegeReview.objects.filter(college_id=college_id)
		for college_review in college_reviews:
			college_review_obj = CollegeReview.objects.filter(id=college_review.id).values()[0]

			college_course_id = None

			if college_review_obj['college_course_id'] == 317588:
				college_course_id = 512147

			if college_review_obj['college_course_id'] == 87449:
				college_course_id = 512141

			if college_review_obj['college_course_id'] == 87454:
				college_course_id = 512142

			if college_review_obj['college_course_id'] == 87451:
				college_course_id = 512144

			if college_review_obj['college_course_id'] == 87455:
				college_course_id = 512143

			if college_review_obj['college_course_id'] == 87450:
				college_course_id = 512150

			college_review_obj.pop('id')
			college_review_obj['college_id'] = new_college_id
			college_review_obj['college_course_id'] = college_course_id

			if college_review_obj['college_course_id']:
				new_college_review = CollegeReview.objects.create(**college_review_obj)

				count = count + 1

				print("college_id...", new_college_review.college_id)
				print("college_course_id...", new_college_review.college_course.id)


		print("Created....", count)


			



