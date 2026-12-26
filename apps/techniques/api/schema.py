"""
OpenAPI schema configuration for Technique API endpoints.

Separates API documentation from view logic for cleaner code.
"""

from drf_spectacular import utils
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse

from apps.techniques.api import filters
from apps.techniques.constants import COMPLEXITY_ORDER

# ViewSet-level schema configuration
technique_viewset_schema = utils.extend_schema_view(
    list=utils.extend_schema(
        summary='List techniques',
        description=(
            'List all Naruto D20 techniques with filtering, ordering, '
            'and pagination support.'
        ),
        parameters=[
            OpenApiParameter(
                name='search',
                type=OpenApiTypes.STR,
                description=(
                    'Filter by technique name '
                    '(case-insensitive partial match)'
                ),
            ),
            OpenApiParameter(
                name='type',
                type=OpenApiTypes.STR,
                description=(
                    'Filter by technique type '
                    '(e.g., Ninjutsu, Taijutsu, Genjutsu)'
                ),
            ),
            OpenApiParameter(
                name='subtype',
                type=OpenApiTypes.STR,
                description='Filter by technique subtype',
            ),
            OpenApiParameter(
                name='source_book',
                type=OpenApiTypes.STR,
                description='Filter by source book slug',
            ),
            OpenApiParameter(
                name='source_book__in',
                type=OpenApiTypes.STR,
                description='Filter by comma-separated source book slugs',
            ),
            OpenApiParameter(
                name='rank',
                type=OpenApiTypes.INT,
                description='Filter by rank (exact match)',
            ),
            OpenApiParameter(
                name='rank_min',
                type=OpenApiTypes.INT,
                description='Minimum rank (inclusive)',
            ),
            OpenApiParameter(
                name='rank_max',
                type=OpenApiTypes.INT,
                description='Maximum rank (inclusive)',
            ),
            OpenApiParameter(
                name='complexity',
                type=OpenApiTypes.STR,
                description='Filter by complexity level (game order: E < D < C < B < A < S < SS < Epic)',
                enum=list(COMPLEXITY_ORDER),
            ),
            OpenApiParameter(
                name='cost',
                type=OpenApiTypes.DOUBLE,
                description='Exact numeric chakra cost. Non-numeric costs do not match numeric filters.',
            ),
            OpenApiParameter(
                name='cost_min',
                type=OpenApiTypes.DOUBLE,
                description='Minimum numeric chakra cost (inclusive).',
            ),
            OpenApiParameter(
                name='cost_max',
                type=OpenApiTypes.DOUBLE,
                description='Maximum numeric chakra cost (inclusive).',
            ),
            OpenApiParameter(
                name='cost_gt',
                type=OpenApiTypes.DOUBLE,
                description='Numeric chakra cost greater than this value.',
            ),
            OpenApiParameter(
                name='cost_lt',
                type=OpenApiTypes.DOUBLE,
                description='Numeric chakra cost less than this value.',
            ),
            OpenApiParameter(
                name='ordering',
                type=OpenApiTypes.STR,
                description=(
                    f'Comma-separated fields in priority order ({", ".join(filters.ORDERING_FIELDS)}). '
                    'Prefix a field with - for descending order, e.g. complexity,-cost,name. '
                    'Unknown fields are ignored and the first occurrence wins. '
                    'Non-numeric costs and unknown complexities sort last in either direction. '
                    'Ties and the default order use name, source book name and ID.'
                ),
            ),
            OpenApiParameter(
                name='order_by',
                type=OpenApiTypes.STR,
                enum=list(filters.LEGACY_ORDERING_FIELDS),
                description='Legacy single field. Overrides ordering. Invalid fields use the default order.',
            ),
            OpenApiParameter(
                name='direction',
                type=OpenApiTypes.STR,
                enum=['asc', 'desc'],
                description='Legacy direction for order_by. Defaults to ascending.',
            ),
        ],
    ),
    retrieve=utils.extend_schema(
        summary='Retrieve technique',
        description='Get detailed information about a specific technique by ID.',
    ),
)


# Custom action schema configuration
filter_options_schema = utils.extend_schema(
    summary='Get filter options',
    description=(
        'Returns all available filter options for building '
        'dynamic filter dropdowns (types, subtypes, ranks, complexities, components).'
    ),
    responses={
        200: OpenApiResponse(
            description='Filter options',
            response={
                'type': 'object',
                'properties': {
                    'all_types': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'all_subtypes': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'all_ranks': {
                        'type': 'array',
                        'items': {'type': 'integer'},
                    },
                    'all_complexities': {
                        'type': 'array',
                        'description': (
                            'Nonblank levels in game order (E through Epic), '
                            'followed by unrecognized labels in alphabetical order.'
                        ),
                        'items': {'type': 'string'},
                    },
                    'all_components': {
                        'type': 'array',
                        'items': {'type': 'string'},
                    },
                    'all_source_books': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'properties': {
                                'slug': {'type': 'string'},
                                'name': {'type': 'string'},
                            },
                            'required': ['slug', 'name'],
                        },
                    },
                },
            },
        )
    },
)
