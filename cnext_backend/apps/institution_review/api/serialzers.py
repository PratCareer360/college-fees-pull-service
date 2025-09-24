import re
from rest_framework import serializers
from institutions.models import CollegeReviewMedia, CollegeReviewUserVote, CollegeReview
from cnext_backend.services.logging_service import Logger

logger = Logger(__name__)



class VoteReviewSerialzer(serializers.ModelSerializer):

    class Meta:
        model = CollegeReviewUserVote
        fields = ['review_id', 'uid']


class WriteReviewSerializer(serializers.ModelSerializer):

    class Meta:
        model = CollegeReview
        fields = ('id', 'graduation_year', 'college_id', 'college_course', 'uid', 'ici',
                  'utm_source', 'utm_medium', 'utm_campaign', 'mark_status', 'referral_code')


class ReviewSerializer(serializers.ModelSerializer):

    class Meta:
        model = CollegeReview
        fields = "__all__"


class DraftReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = CollegeReview
        fields = ['infra_rating', 'faculty_rating', 'placement_rating', 'affordability_rating', 'college_life_rating', 'recommend_this_college',
                  'college_infra', 'academics', 'placements', 'value_for_money', 'campus_life', 'anything_else', 'overall_rating', 'referral_code', 'mark_status']

    def validate(self, attrs):
        for k, v in attrs.items():
            if k in ['infra_rating', 'faculty_rating', 'placement_rating', 'affordability_rating', 'college_life_rating']:
                if v not in [0, 20, 40, 60, 80, 100]:
                    raise serializers.ValidationError(
                        f"Rating is required for {k}")
            # if k in ['college_infra', 'academics', 'placements']:
            #     if len(v) < 200:
            #         raise serializers.ValidationError(
            #             f"Description for {k} should be atleast 200 characters long")
                # if len(v) > 500:
                #     raise serializers.ValidationError(
                #         f"Description for {k} should not be more than 500 characters long")
            # if k in ['value_for_money', 'campus_life']:
            #     if len(v) > 500:
            #         raise serializers.ValidationError(
            #                 f"Description for {k} should not be more than 500 characters long")

        if attrs.get('anything_else') and len(attrs.get('anything_else')) > 500:
            raise serializers.ValidationError(
                f"anything_else field should not be more than 500 characters long")
        return attrs


class PreviewReviewSerializer(serializers.ModelSerializer):

    class Meta:
        model = CollegeReview
        fields = ["title", "post_anonymously", "mark_status"]

    def validate(self, attrs):
        if not attrs.get('title') or len(attrs.get('title')) == 0:
            raise serializers.ValidationError(
                {'title': "Title is required and cannot be empty"})
        if len(attrs.get('title')) > 60:
            raise serializers.ValidationError(
                {'title': "Title cannot be more than 60 characters long"})
        return attrs


class SubmitReviewSerializer(serializers.ModelSerializer):

    class Meta:
        model = CollegeReview
        fields = ["facebook_link", "linkedin_link", "mark_status"]

    def validate(self, attrs):
        try:
            fb_url = attrs['facebook_link']
        except KeyError:
            fb_url = None
        try:
            li_url = attrs['linkedin_link']
        except KeyError:
            li_url = None
        fb_regex = r"(?:https?:\/\/)?(?:www\.)?(mbasic.facebook|m\.facebook|facebook|fb)\.(com|me)\/(?:(?:\w\.)*#!\/)?(?:pages\/)?(?:[\w\-\.]*\/)*([\w\-\.]*)"
        li_regex = r"(http(s)?:\/\/)?([\w]+\.)?linkedin\.com\/(pub|in|profile)"

        fb_match = re.search(
            fb_regex, fb_url, re.IGNORECASE) if fb_url else True
        li_match = re.search(
            li_regex, li_url, re.IGNORECASE) if li_url else True

        if not fb_match:
            raise serializers.ValidationError(
                {"facebook_link": "enter valid facebook profile url"})
        if not li_match:
            raise serializers.ValidationError(
                {"linkedin_link": "enter valid linkedin profile url"})
        return attrs


class SubmitPhoneSerializer(serializers.ModelSerializer):

    class Meta:
        model = CollegeReview
        fields = ['id', 'paytm_gpay_mobile']

    def validate(self, attrs):
        if attrs['paytm_gpay_mobile'][0] not in [6,7,8,9]:
            raise serializers.ValidationError("Invalid phone number")
        if not attrs['paytm_gpay_mobile']:
            raise serializers.ValidationError("Phone number can not be empty")
        if not str(attrs['paytm_gpay_mobile']).isdigit():
            raise serializers.ValidationError(
                "Mobile number can only have digits from 0-9")
        if len(str(attrs['paytm_gpay_mobile'])) != 10:
            raise serializers.ValidationError(
                "Phone number should contain 10 digits")
        return attrs


class ReviewMediaSerializer(serializers.ModelSerializer):
    media_path = serializers.ListField(
        child=serializers.FileField(allow_empty_file=False, use_url=False)
    )

    def create(self, validated_data):
        review = validated_data['review_id']
        type = validated_data['media_type']
        file = validated_data.pop('media_path')
        image_list = []
        media_detail = {}
        existing_images = CollegeReviewMedia.objects.filter(review_id=review,media_type='review_image').values_list('id','media_path')
        media_detail = dict(existing_images)
        existing_images_names = [item.split('/')[-1] for item in media_detail.values()]
        for img in file:
            if str(img).replace(" ", "_").replace("(", "").replace(")", "") in existing_images_names:
                logger.log_error("duplicate image found")
            else:
                photo = CollegeReviewMedia.objects.create(
                    media_path=img, review_id=review, media_type=type, status=1)
                imageurl = f'{photo.media_path.url}'
                image_list.append(imageurl)
                media_detail.update({photo.id:str(photo.media_path)})
        return image_list, media_detail

    class Meta:
        model = CollegeReviewMedia
        fields = ['media_path', 'review_id', 'media_type']