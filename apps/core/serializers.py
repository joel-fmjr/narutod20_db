from rest_framework import serializers

from .models import SourceBook


class SourceBookSerializer(serializers.ModelSerializer):
    class Meta:
        model = SourceBook
        fields = ['slug', 'name']
