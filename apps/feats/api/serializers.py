from rest_framework import serializers

from apps.feats.models import Feat, FeatRequirement


class SimpleFeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feat
        fields = ['id', 'name']


class FeatPrerequisiteSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    required_feat = SimpleFeatSerializer()
    raw_text = serializers.CharField()
    order = serializers.IntegerField()


class FeatRequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeatRequirement
        fields = [
            'id',
            'type',
            'name',
            'value',
            'raw_text',
            'order',
        ]


class FeatSerializer(serializers.ModelSerializer):
    prerequisite_feats = FeatPrerequisiteSerializer(
        source='feat_prerequisite_links',
        many=True,
        read_only=True,
    )
    requirements = FeatRequirementSerializer(many=True, read_only=True)

    class Meta:
        model = Feat
        fields = [
            'id',
            'name',
            'prerequisite',
            'prerequisite_feats',
            'requirements',
            'benefit',
            'special',
            'normal',
        ]
