import boto3, os, uuid
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework import status
from cnext_backend import settings
from cnext_backend.settings import MEDIA_ROOT_PATH_CONSTANT as MEDIA_PREFIX
from cnext_backend.apps.institution_review.helpers.review_helper import get_graduation_year_range,data_sync_helper, send_review_submission_mail, ReviewDataHelper
import cnext_backend.apps.institution_review.helpers.review_helper as review_helper
from cnext_backend.apps.institutions.helpers.college_helper import get_client_ip,get_user_ip
from cnext_backend.apps.utils.aws_helper import S3Helper
from users.models import User
from cnext_backend.apps.utils.helpers.custom_permission import ApiKeyPermission
from cnext_backend.apps.utils.helpers.response import SuccessResponse, ErrorResponse
import datetime
from institution_review.api.serialzers import *
from institutions.models import College, CollegeCourse, CollegeReview, CollegeReviewMedia, SocialMediaGallary
from utils.helpers.response import SuccessResponse, ErrorResponse
from django.db.models import OuterRef, Subquery
from mainsite.models import Domain
from cnext_backend.services.logging_service import Logger
from rest_framework.parsers import MultiPartParser
logger = Logger(__name__)
class GetCollegeCourseAPI(APIView):
    permission_classes = (
        ApiKeyPermission,
    )

    def __init__(self):
        self.grad_year_range = get_graduation_year_range()

    def get(self, request, version, fomat=None):
        context = {}
        search = review_helper.SearchHelper()
        college_query = request.GET.get('college_query')
        college_id = request.GET.get('college_id').split(',') if request.query_params.get(
            'college_id') else []
        for col_id in college_id:
            # check if college id is a valid integer
            if col_id.isdigit() is False:
                return ErrorResponse(message="Invalid college_id", status=400)

        page_type = request.GET.get('page_type') if request.GET.get('page_type') else None

        if college_query and not college_id:
            context['colleges'] = search.college_query_helper(college_query,page_type)
            context['grad_year_range'] = self.grad_year_range

        if page_type=='review_listing' and college_id:
            context['colleges'] = search.get_college_list(college_id)

        if college_id and not college_query  and not page_type:
            if len(college_id) == 1:
                context['colleges'], context['course_list'] = search.college_course_helper(
                    college_id)
                context['grad_year_range'] = self.grad_year_range
            elif len(college_id) > 1:
                context['colleges'] = search.get_college_list(college_id)
        if not college_id and not college_query:
            context['colleges'] = search.get_college_list(college_id)
            context['grad_year_range'] = self.grad_year_range
        if college_id and college_query:
            context = {}
            college_with_courses = CollegeCourse.objects.values_list('college_id' , flat=True).distinct()
            selected_colleges = list(College.objects.filter(id__in=college_with_courses).filter(
                id__in=college_id, status=1, published='published').values('id', 'name'))
            search_colleges = list(search.college_query_helper(college_query,page_type))
            context['colleges'] = {x['id']:x for x in selected_colleges + search_colleges}.values()
            
            

        return SuccessResponse(context, status=status.HTTP_200_OK)


class ReviewFilterAPI(APIView):
    permission_classes = (
        ApiKeyPermission,
    )

    def get(self, request, version, format=None):
        context = dict()
        filter_data = review_helper.ReviewFilterHelper(request)
        # filter_data.apply_filter()
        context['sorting'] = filter_data.apply_sorting()
        context['rating'] = filter_data.get_rating()
        context['streams'] = filter_data.get_stream()
        context['degrees'] = filter_data.get_degrees()
        context['branches'] = filter_data.get_branches()
        context['study_modes'] = filter_data.get_studymode()
        return SuccessResponse(context, status=status.HTTP_200_OK)


class WriteReview(APIView):
    permission_classes = (
        ApiKeyPermission,
    )

    def post(self, request, version, format=None):
        try:
            device = request.headers.get('device-type',None)
            graduattion_year = request.data['graduation_year']
            request.data.update(
                {'graduation_year': datetime.date(graduattion_year, 1, 1)})
            
            if request.data['college_id']==0 or request.data['college_course']==0:
                return ErrorResponse(message="college_id or college_course can not be 0", status=status.HTTP_400_BAD_REQUEST)
            
            if not CollegeCourse.objects.filter(id=request.data['college_course'],college__id=request.data['college_id']).exists():
                return ErrorResponse(message="College and course are not related.Please enter valid college_id and course_id combination", status=status.HTTP_400_BAD_REQUEST)
            
            serializer = WriteReviewSerializer(data=request.data)

            device_type = device
            
            if not device_type and request.user_agent.is_pc:
                device_type = "desktop"
            elif not device_type and  request.user_agent.is_mobile:
                device_type = "mobile"
    
            if serializer.is_valid():

                serializer.save(ip=get_user_ip(request),
                                mark_status='draft', uid=request.user.id, device_type=device_type)
            return SuccessResponse(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)


class DraftReviewsAPI(APIView):
    permission_classes = (
        ApiKeyPermission,)

    def get(self, request, version, review_id, format=None):
        try:
            context = dict()
            review = CollegeReview.objects.get(pk=review_id)
            if review.uid != request.user.id:
                return ErrorResponse(message="You cannot view reviews of other users", status=status.HTTP_400_BAD_REQUEST)
            if not review:
                return ErrorResponse(message="Review Does not exsist", status=status.HTTP_400_BAD_REQUEST)

            draft = review_helper.DraftReviewHelper(review_id)
            context['review_data'] = draft.draft_review_data()
            return SuccessResponse(context, status=status.HTTP_200_OK)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, version, review_id, format=None):
        try:
            review = CollegeReview.objects.get(pk=review_id)
            if review.uid != request.user.id:
                return ErrorResponse(message="You cannot update reviews of other users", status=status.HTTP_400_BAD_REQUEST)
            if not review:
                return ErrorResponse(message="Review Does not exsist", status=status.HTTP_400_BAD_REQUEST)
            serializer = DraftReviewSerializer(review, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return SuccessResponse(serializer.data, status=status.HTTP_200_OK)
            return ErrorResponse(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)


class PreviewReviewAPI(APIView):
    permission_classes = (
        ApiKeyPermission,)
    parser_classes = (MultiPartParser, )
    def get(self, request, version, review_id, format=None):
        try:
            context = dict()
            review = CollegeReview.objects.get(pk=review_id)
            if review.uid != request.user.id:
                return ErrorResponse(message="You cannot view reviews of other users", status=status.HTTP_400_BAD_REQUEST)
            if not review:
                return ErrorResponse(message="Review Does not exsist", status=status.HTTP_200_OK)

            draft = review_helper.DraftReviewHelper(review_id)
            context['review_data'] = draft.draft_review_data()
            return SuccessResponse(context, status=status.HTTP_200_OK)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, review_id, version, format=None):
        try:
            # reward_prices = {30: 30, 40: 40, 50: 50, 60: 60}
            review = CollegeReview.objects.get(pk=review_id)
            if review.uid != request.user.id:
                return ErrorResponse(message="You cannot update reviews of other users", status=status.HTTP_400_BAD_REQUEST)
            if not review:
                return ErrorResponse(message="Review Does not exsist", status=status.HTTP_404_NOT_FOUND)
            draft = review_helper.DraftReviewHelper(review_id)
            if not review.own_referral_code:
                review.own_referral_code = draft.generate_unique_referral_code()
            # if not review.reward_money:
            #     reward_money = random.choice(list(reward_prices.values()))
            #     review.reward_money = int(reward_money) if reward_money else 0
            request_data = request.data.copy()
            request_data['review_id'] = review_id
            # existing_images = CollegeReviewMedia.objects.filter(review_id=review_id,media_type='review_image').values_list('media_path', flat=True)
            # existing_images_names = [item.split('/')[-1] for item in existing_images]
            serializer = PreviewReviewSerializer(review, data=request_data)

            # file_serializer = ReviewMediaSerializer(data=request_data)
            # if request.data.getlist('media_path'):
            #     webp_helper = review_helper.ImageToWebp()
            #     path = "../media_colleges/colleges/reviews/"
            #     for file in request_data.getlist('media_path'):
            #         if str(file).replace(" ", "_").replace("(", "").replace(")", "") in existing_images_names:
            #             logger.log_error("duplicate image found")
            #         else:
            #             temp = webp_helper.upload_image(file, path)
            #             file = temp
            # media_detail = {}
            # if file_serializer.is_valid():
            #     file_serializer.save()
            #     media_detail = file_serializer.__dict__['instance'][1]
            # else:
            #     print(file_serializer.errors)
            media_list = request_data['media_list']
            if media_list:
                if isinstance(media_list,str):
                    media_list = media_list.split(",")
                media_list = list(set(media_list))
            obj_list = list()
            s3_helper = S3Helper()
            if serializer.is_valid():
                for item in media_list:
                    item = s3_helper.check_aws_path(item, MEDIA_PREFIX)
                    obj_list.append(CollegeReviewMedia(media_path=item,review_id=review_id,media_type="review_image",status=1))
                CollegeReviewMedia.objects.bulk_create(obj_list)
                self.perform_update(serializer)
                context = serializer.data
                # context['media_list'] = media_detail
                return SuccessResponse(context, status=status.HTTP_200_OK)
            return ErrorResponse(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, review_id, version, format=None):
        try:
            media_id = request.GET.get('media_id')
            key = request.GET.get('key')

            if not key and not media_id:
                return ErrorResponse(message="key or media_id is required as query param", status=status.HTTP_400_BAD_REQUEST)
            
            if media_id:
                review_media_obj = CollegeReviewMedia.objects.filter(
                    id=media_id, review_id=review_id).first()
            if key:
                review_media_obj = CollegeReviewMedia.objects.filter(
                    media_path=key, review_id=review_id).first()
            if review_media_obj:
                review_media_obj.delete()
            return SuccessResponse({'message': 'ok'}, status=status.HTTP_200_OK)
        except Exception as e:
                context = {'message': str(e)}
                return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)
        
    def perform_update(self, serializer):
        instance = serializer.save()
        res = send_review_submission_mail(instance)
        if res == 200:
            serializer.save(wmailer_status=1)



class SubmitReviewAPI(APIView):
    permission_classes = (
        ApiKeyPermission,)
    parser_classes = (MultiPartParser, )
    def get(self, request, version, review_id, format=None):
        try:
            context = dict()
            review = CollegeReview.objects.filter(id=review_id).values(
                'uid', 'college_course__course_name', 'college_course__college__name', 'own_referral_code', 'reward_money', 'college_id').first()
            if review['uid'] != request.user.id:
                return ErrorResponse(message="You cannot view reviews of other users", status=status.HTTP_400_BAD_REQUEST)
            if not review:
                return ErrorResponse(message="Review Does not exsist", status=status.HTTP_404_NOT_FOUND)
            sr_helper = review_helper.SubmitReviewHelper()
            context['review_data'] = review
            context['college_slug'] = f"/{sr_helper.get_slug_from_college_id(review['college_id'])}/reviews"
            return SuccessResponse(context, status=status.HTTP_200_OK)

        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, review_id, version, format=None):
        try:
            review = CollegeReview.objects.get(pk=review_id)
            if not review:
                return ErrorResponse(message="Review Does not exsist", status=status.HTTP_404_NOT_FOUND)
            if review.uid != request.user.id:
                return ErrorResponse(message="You cannot submit reviews of other users", status=status.HTTP_400_BAD_REQUEST)
            # file_serializer = ReviewMediaSerializer(data=request.data)

            # if request.data.getlist('media_path'):
            #     webp_helper = review_helper.ImageToWebp()
            #     path = "../media_colleges/colleges/reviews/"
            #     for file in request.data.getlist('media_path'):
            #         temp = webp_helper.upload_image(file, path)
            #         file = temp

            # if file_serializer.is_valid():
            #     file_serializer.save()
            # else:
            #     print(file_serializer.errors)
            media_list = request.data['media_list']
            if media_list:
                if isinstance(media_list,str):
                    media_list = media_list.split(",")
                media_list = list(set(media_list))
            obj_list = list()
            s3_helper = S3Helper()
            serializer = SubmitReviewSerializer(review, data=request.data)
            if serializer.is_valid():
                for item in media_list:
                    item = s3_helper.check_aws_path(item, MEDIA_PREFIX)
                    obj_list.append(CollegeReviewMedia(media_path=item,review_id=review_id,media_type="auth_image",status=1))
                CollegeReviewMedia.objects.bulk_create(obj_list)
                serializer.save()
                return SuccessResponse(serializer.data, status=status.HTTP_200_OK)
            return ErrorResponse(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, review_id, version, format=None):
        media_id = request.GET.get('media_id')
        review_media_obj = CollegeReviewMedia.objects.filter(
            id=media_id, review_id=review_id).first()
        if review_media_obj:
            try:
                review_media_obj.delete()
                return SuccessResponse({'message': 'ok'}, status=status.HTTP_200_OK)
            except Exception as e:
                context = {'message': str(e)}
                return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)


class SubmitPhoneNumber(APIView):
    permission_classes = (
        ApiKeyPermission,)

    def put(self, request, version, format=None):
        try:
            review_id = request.data['id']
            review = CollegeReview.objects.get(pk=review_id)
            if not review:
                return ErrorResponse(message="Review Does not exsist", status=status.HTTP_404_NOT_FOUND)
            serializer = SubmitPhoneSerializer(review, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return SuccessResponse(serializer.data, status=status.HTTP_200_OK)
            return ErrorResponse(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)


class DraftReviewListAPI(APIView):
    permission_classes = (
        ApiKeyPermission,)

    def get(self, request, version, format=None):
        try:
            user_id = request.query_params.get('user_id')
            if not User.objects.filter(id=user_id).exists():
                return ErrorResponse(message="User does not exsist", status=status.HTTP_400_BAD_REQUEST)
            context = dict()
            logo_subquery = SocialMediaGallary.objects.filter(
                college_id=OuterRef('college_id'))
            draft_reviews = CollegeReview.objects.filter(uid=user_id, mark_status='draft').annotate(college_logo=Subquery(
                logo_subquery.values('logo'))).values('id', 'college_course__college__name', 'college_course__course_name', 'college_logo')
            for review in draft_reviews:
                data = review
                review.update(
                    {"college_logo": f"{settings.CDN_MEDIA_DIR}{data['college_logo']}"})
            context['user_draft_reviews'] = draft_reviews
            return SuccessResponse(context, status=status.HTTP_200_OK)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)


class ReviewData(APIView):
    permission_classes = (ApiKeyPermission,)

    def get(self, request, version, format=None):
        page = int(request.GET.get('page', 1))
        helper = ReviewDataHelper()
        review_data = helper.get_review_data(request, page=page)
        return SuccessResponse(review_data, status=status.HTTP_200_OK)


class WriteReviewBreadcrumb(APIView):
    permission_classes = (ApiKeyPermission,)

    def get(self, request, version, format=None):
        breadcrumb_list, meta_tags = review_helper.get_breadcrumb(
            request, version, format=None)
        context = {"breadcrumbs": breadcrumb_list,
                   "meta_tags": meta_tags}
        return SuccessResponse(context, status=status.HTTP_200_OK)


class MyReviewVotes(APIView):
    permission_classes = (ApiKeyPermission,)

    def get(self, request, version, format=None):
        uid_str = request.GET.get('uid')
        review_ids=request.query_params.get('review_id').split(',') if request.query_params.get('review_id') else ['0']
        # try:
        # uid = int(uid_str)
        my_votes_list = review_helper.get_my_review_votes(request,review_ids)
        return SuccessResponse(my_votes_list, status=status.HTTP_200_OK)
        # except Exception as e:
        #     context = {'message': str(e)}
        #     return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)
        # except Exception as e:
        #     return ErrorResponse(message="Invalid 'uid' parameter. Please provide a valid integer value.", status=status.HTTP_400_BAD_REQUEST)



class ReviewVote(APIView):
    permission_classes = (ApiKeyPermission,)
    votes = review_helper.ReviewVoteHelper()

    def get(self,request, version, format=None):
        review_id = request.query_params.get('review_id')
        vote_count = self.votes.get_vote_count(review_id)
        return SuccessResponse(vote_count, status=status.HTTP_200_OK)

    def post(self,request, version, format=None):
        try:
            review_id = request.data['review_id']
            vote_obj = self.votes.create_vote(review_id,request)
            if not vote_obj.exists():
                serializer = VoteReviewSerialzer(data=request.data)
                if serializer.is_valid():
                    serializer.save(ip=get_client_ip(request),value=1)
            else:
                serializer_n = VoteReviewSerialzer(vote_obj.first(),data=request.data)
                if serializer_n.is_valid():
                    if vote_obj.first().value ==1:
                        serializer_n.save(ip=get_client_ip(request),value=-1)
                    elif vote_obj.first().value ==-1:
                        serializer_n.save(ip=get_client_ip(request),value=1)
            context = self.votes.get_vote_count(review_id)
            return SuccessResponse(context, status=status.HTTP_200_OK)
        except Exception as e:
            context = {'message':str(e)}
            return SuccessResponse(context,status=status.HTTP_400_BAD_REQUEST)
        
class ReviewDataSyncAPI(APIView):
    permission_classes = (ApiKeyPermission,)

    def post(self,request, version, format=None):
        try:
            review_id = request.data['review_id']
            context = data_sync_helper(review_id)
            return SuccessResponse(context, status=status.HTTP_200_OK)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)

class MediaUploadAPI(APIView):
    permission_classes = (ApiKeyPermission,IsAuthenticated)

    def get(self,request, version,ext,filename, format=None):
        try:
            if ext not in ['jpg','jpeg','png']:
                return ErrorResponse(message="extension not allowed", status=status.HTTP_404_NOT_FOUND)
            file_name = f"{MEDIA_PREFIX}/colleges/reviews/image_{uuid.uuid4()}.{ext}"
            upload_details = S3Helper().get_presigned_upload_url(file_name)
            return SuccessResponse(upload_details, status=status.HTTP_200_OK)
        except Exception as e:
            context = {'message': str(e)}
            return ErrorResponse(context, status=status.HTTP_400_BAD_REQUEST)
