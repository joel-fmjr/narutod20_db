from rest_framework import serializers

from .models import Feat


class FeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feat
        fields = [
            'id',
            'name',
            'prerequisite',
            'benefit',
            'special',
        ]
