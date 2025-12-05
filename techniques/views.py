from django.shortcuts import render
from django.http import JsonResponse
from django.core.paginator import Paginator
from .models import Technique


def technique_list(request):
    techniques = Technique.objects.all()

    # Filtering
    type_filter = request.GET.get('type', '')
    subtype_filter = request.GET.get('subtype', '')
    rank_filter = request.GET.get('rank', '')
    search = request.GET.get('search', '')

    if type_filter:
        techniques = techniques.filter(technique_type__iexact=type_filter)
    if subtype_filter:
        techniques = techniques.filter(subtype__iexact=subtype_filter)
    if rank_filter:
        techniques = techniques.filter(rank_letter__iexact=rank_filter)
    if search:
        techniques = techniques.filter(name__icontains=search)

    # Ordering
    order_by = request.GET.get('order_by', 'name')
    direction = request.GET.get('direction', 'asc')

    valid_order_fields = ['name', 'type', 'subtype', 'rank_number', 'rank_letter']
    # Map 'type' to 'technique_type' for ordering
    if order_by == 'type':
        order_field = 'technique_type'
    else:
        order_field = order_by

    if order_by in valid_order_fields:
        if direction == 'desc':
            order_field = f'-{order_field}'
        techniques = techniques.order_by(order_field)

    # Pagination
    paginator = Paginator(techniques, 50)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    # Get distinct values for filters
    all_types = Technique.objects.values_list(
        'technique_type', flat=True
    ).distinct().exclude(technique_type='').order_by('technique_type')
    all_subtypes = Technique.objects.values_list('subtype', flat=True).distinct().exclude(subtype='').order_by('subtype')
    all_ranks = Technique.objects.values_list('rank_letter', flat=True).distinct().exclude(rank_letter='').order_by('rank_letter')

    context = {
        'page_obj': page_obj,
        'all_types': all_types,
        'all_subtypes': all_subtypes,
        'all_ranks': all_ranks,
        'current_type': type_filter,
        'current_subtype': subtype_filter,
        'current_rank': rank_filter,
        'current_search': search,
        'current_order': order_by.lstrip('-'),
        'current_direction': direction,
    }

    return render(request, 'techniques/technique_list.html', context)


def technique_detail(request, technique_id):
    try:
        technique = Technique.objects.get(id=technique_id)
        data = {
            'id': technique.id,
            'name': technique.name,
            'japanese_name': technique.japanese_name,
            'english_name': technique.english_name,
            'type': technique.technique_type,
            'subtype': technique.subtype,
            'tags': technique.tags,
            'requirements': technique.requirements,
            'rank_number': technique.rank_number,
            'rank_letter': technique.rank_letter,
            'learn_dc': technique.learn_dc,
            'learn_successes': technique.learn_successes,
            'perform_requirement': technique.perform_requirement,
            'perform_dc': technique.perform_dc,
            'time': technique.time,
            'components': technique.components,
            'range': technique.range_value,
            'target': technique.target,
            'area': technique.area,
            'effect': technique.effect,
            'duration': technique.duration,
            'save': technique.save_value,
            'chakra_resistance': technique.chakra_resistance,
            'cost': technique.cost,
            'description': technique.description,
            'mastery': technique.mastery,
            'empower': technique.empower,
            'material_focus': technique.material_focus,
        }
        return JsonResponse(data)
    except Technique.DoesNotExist:
        return JsonResponse({'error': 'Technique not found'}, status=404)
