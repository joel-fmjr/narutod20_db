from rest_framework import serializers

from apps.techniques.models import SourceBook, Technique


class SourceBookSerializer(serializers.ModelSerializer):
    class Meta:
        model = SourceBook
        fields = ['slug', 'name']


class TechniqueListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list view with only table fields"""

    type = serializers.CharField(source='technique_type', read_only=True)
    source_book = SourceBookSerializer(read_only=True)

    class Meta:
        model = Technique
        fields = [
            'id',
            'name',
            'source_book',
            'type',
            'subtype',
            'rank',
            'complexity',
            'cost',
            'learn_dc',
            'page',
        ]


class TechniqueSerializer(serializers.ModelSerializer):
    """Complete serializer with all fields for detail view"""

    type = serializers.CharField(source='technique_type', read_only=True)
    range = serializers.CharField(source='range_value', read_only=True)
    save = serializers.CharField(source='save_value', read_only=True)
    source_book = SourceBookSerializer(read_only=True)

    class Meta:
        model = Technique
        fields = [
            'id',
            'name',
            'japanese_name',
            'english_name',
            'source_book',
            'type',
            'subtype',
            'descriptors',
            'requirements',
            'rank',
            'complexity',
            'page',
            'learn_dc',
            'learn_successes',
            'perform_requirement',
            'perform_dc',
            'time',
            'components',
            'range',
            'target',
            'area',
            'effect',
            'duration',
            'save',
            'chakra_resistance',
            'cost',
            'description',
            'mastery',
            'empower',
            'material_focus',
            'defensive_maneuver',
            'expendable_component',
            'scribe',
            'xp_cost',
            'seal_slots',
        ]
        # Exclude raw_text as it's internal only
