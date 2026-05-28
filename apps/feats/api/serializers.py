from rest_framework import serializers

from apps.feats.models import Feat


class FeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feat
        fields = [
            'id',
            'name',
            'prerequisite',
            'benefit',
            'special',
            'normal',
        ]
