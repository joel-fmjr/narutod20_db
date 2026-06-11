"""
OpenAPI schema configuration for Technique API endpoints.

Separates API documentation from view logic for cleaner code.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)

# ViewSet-level schema configuration
technique_viewset_schema = extend_schema_view(
    list=extend_schema(
        summary='List techniques',
        description=(
            'List all Naruto D20 techniques with filtering, ordering, '
            'and pagination support.'
        ),
        parameters=[
            OpenApiParameter(
                name='name',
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
                enum=['E', 'D', 'C', 'B', 'A', 'S', 'SS', 'Epic'],
            ),
            OpenApiParameter(
                name='cost',
                type=OpenApiTypes.INT,
                description='Filter by chakra cost',
            ),
            OpenApiParameter(
                name='ordering',
                type=OpenApiTypes.STR,
                description=(
                    'Order results by field (e.g., name, type, rank). '
                    'Prefix with - for descending order.'
                ),
            ),
        ],
    ),
    retrieve=extend_schema(
        summary='Retrieve technique',
        description='Get detailed information about a specific technique by ID.',
    ),
)


# Custom action schema configuration
filter_options_schema = extend_schema(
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
                        'description': 'Complexities in game order: E < D < C < B < A < S < SS < Epic',
                        'items': {
                            'type': 'string',
                            'enum': ['E', 'D', 'C', 'B', 'A', 'S', 'SS', 'Epic'],
                        },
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
