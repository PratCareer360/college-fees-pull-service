from rest_framework import authentication, status
from rest_framework.response import Response
from rest_framework.reverse import reverse
from rest_framework.views import APIView
from utils.helpers.response import SuccessResponse, ErrorResponse, UnauthorizedResponse

from products.models import SellableProductGroup
from django.core.paginator import Paginator
from seo.api.serializers import SynonymsSerializer, KeywordSerializer
from seo.models import Synonym, Keyword
from content.models import ArticleSynonymMapping
from content.api.serializers import ArticleSerializer
from django.db.models.functions import Length
from utils.helpers.custom_permission import ApiKeyPermission


class CMSSynonymsListAPI(APIView):
	
	"""
	List of Synonyms with status active
	"""
	
	permission_classes=(
		ApiKeyPermission,
	)
	
	def get(self, request, version, format=None):
		
		synonyms = Synonym.objects.filter(status=1).order_by('-id')
		if request.query_params.get('name'):
			synonyms = synonyms.filter(name__icontains=request.query_params.get('name')).order_by(Length('name').asc())

		synonyms = synonyms[:30]
		
		serializer = SynonymsSerializer(synonyms, many=True)
		return SuccessResponse(serializer.data, status=status.HTTP_200_OK)

class CMSKeywordListAPI(APIView):

	"""
	List of Keywords with status active

	End-Point : api/<int:version>/cms/keywords/

	GET :
		Query-Params : keyword , page_number, page_size
		-> /api/1/cms/keywords/?page_number=1&page_size=20&keyword=jee
	"""
	
	permission_classes=(
		ApiKeyPermission,
	)
	
	def get(self, request, version, format=None):

		partial_keyword = request.query_params.get('keyword')
		keyword = Keyword.objects.filter(name__icontains=partial_keyword)
		page_number = request.query_params.get('page_number', 1)
		page_size = request.query_params.get('page_size', 20)
		paginator = Paginator(keyword, page_size)
		serializer = KeywordSerializer(paginator.page(page_number), many=True, context={'request': request})
		return SuccessResponse(serializer.data, status=status.HTTP_200_OK)
		


