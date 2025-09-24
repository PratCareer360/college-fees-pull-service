from dataclasses import field
from rest_framework import serializers

from rest_framework.settings import api_settings
from rest_framework.utils.field_mapping import get_nested_relation_kwargs
import ast, urllib, re
from collections import defaultdict, OrderedDict
from copy import deepcopy
from django.db.models import Q, Max, Min, Count, Sum
from django.conf import settings

from django.contrib.auth import get_user_model

from rest_framework.authtoken.models import Token
from rest_framework_simplejwt import serializers as jwt_serializers
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken


from rest_framework.reverse import reverse
from datetime import datetime

from django.templatetags.static import static
from mainsite.models import Country

from mainsite.models import (
    Country,
    States,
    Cities,
    CityDistrict,
    CityPincodes,
    Domain,
    Location,
    Currency,
)


class DomainSerializer(serializers.ModelSerializer):
    class Meta:
        model = Domain
        fields = (
            'id', 'name','display_name'
        )





class CountrySerializer(serializers.ModelSerializer):

    class Meta:

        model = Country

        fields = (
            'id','name','iso_code','synonyms','status'
        )


class StateSerializer(serializers.ModelSerializer):

    countre = CountrySerializer()

    model = States
    fields = (
        'id','name','country_id','iso_code','synonyms','is_group','is_ut','status'
    )


class CitySerializer(serializers.ModelSerializer):

    # state = StateSerializer()
    
    class Meta:
        model = Cities
        fileds = (
            'id','name','synonyms','is_district','is_virtual','status'
        )

class CityDistrictSerializer(serializers.ModelSerializer):

    # city = CitySerializer()

    class Meta:
        model = CityDistrict
        fields = (
            'id','parent_city_id','city_id'
        )


class CityPincodesSerializer(serializers.ModelSerializer):

    city = CitySerializer
    class Meta:
        model = CityPincodes
        fields = (
            'id','city','pincodes'
        )

class LocationSerializer(serializers.ModelSerializer):

    # city = CitySerializer() 
    # state = StateSerializer()
    # country = CountrySerializer()
    
    class Meta:
        model = Location
        fields = (
            'id','city','state','country','place_id','loc_string','lat','lng','from_google','status'
        )

class CurrencySerializer(serializers.ModelSerializer):

    country = CountrySerializer()

    class Meta:
        model = Currency
        fields = (
            'id','name','country','short_name','icon'
        )





