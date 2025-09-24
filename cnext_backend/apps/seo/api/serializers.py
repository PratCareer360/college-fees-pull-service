from rest_framework import serializers
from seo.models import Synonym, Keyword


class SynonymsSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = Synonym
        fields = ("id", "name","slug")

class KeywordSerializer(serializers.ModelSerializer):

    class Meta:
        model = Keyword
        fields = ('id','name','icon',"slug","show_on_frontend")