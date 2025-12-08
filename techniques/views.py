from django.views.generic import ListView
from django.views import View
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from .models import Technique


class TechniqueListView(ListView):
    model = Technique
    template_name = 'techniques/technique_list.html'
    context_object_name = 'page_obj'
    paginate_by = 100
    ordering = 'name'
    allow_empty = True

    def get_queryset(self):
        queryset = super().get_queryset()

        # Apply filters using custom queryset methods
        technique_type = self.request.GET.get('type')
        subtype = self.request.GET.get('subtype')
        rank = self.request.GET.get('rank')
        rank_min = self.request.GET.get('rank_min')
        rank_max = self.request.GET.get('rank_max')
        complexity = self.request.GET.get('complexity')
        complexity_min = self.request.GET.get('complexity_min')
        complexity_max = self.request.GET.get('complexity_max')
        search = self.request.GET.get('search')

        if technique_type:
            queryset = queryset.by_type(technique_type)
        if subtype:
            queryset = queryset.by_subtype(subtype)

        # Rank filtering (exact, range, or min/max)
        if rank:
            queryset = queryset.by_rank(rank)
        elif rank_min and rank_max:
            queryset = queryset.filter(rank__gte=rank_min, rank__lte=rank_max)
        elif rank_min:
            queryset = queryset.filter(rank__gte=rank_min)
        elif rank_max:
            queryset = queryset.filter(rank__lte=rank_max)

        # Complexity filtering (exact, range, or min/max)
        if complexity:
            queryset = queryset.by_complexity(complexity)
        elif complexity_min and complexity_max:
            # For letter grades, we need to handle ordering properly
            queryset = queryset.filter(complexity__gte=complexity_max, complexity__lte=complexity_min)
        elif complexity_min:
            queryset = queryset.filter(complexity__lte=complexity_min)
        elif complexity_max:
            queryset = queryset.filter(complexity__gte=complexity_max)

        if search:
            queryset = queryset.search_name(search)

        return queryset

    def get_ordering(self):
        order_by = self.request.GET.get('order_by', 'name')
        direction = self.request.GET.get('direction', 'asc')

        valid_order_fields = ['name', 'type', 'subtype', 'rank', 'complexity', 'cost', 'learn_dc']

        if order_by not in valid_order_fields:
            return self.ordering

        # Map 'type' to 'technique_type' for ordering
        order_field = 'technique_type' if order_by == 'type' else order_by

        return f'-{order_field}' if direction == 'desc' else order_field

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Add filter options
        context['all_types'] = Technique.objects.all_types()
        context['all_subtypes'] = Technique.objects.all_subtypes()
        context['all_ranks'] = Technique.objects.all_ranks()
        context['all_complexities'] = Technique.objects.all_complexities()

        # Add current filter/sort values
        context['current_type'] = self.request.GET.get('type', '')
        context['current_subtype'] = self.request.GET.get('subtype', '')

        # Rank filters
        rank_param = self.request.GET.get('rank', '')
        context['current_rank'] = int(rank_param) if rank_param else ''
        context['current_rank_min'] = self.request.GET.get('rank_min', '')
        context['current_rank_max'] = self.request.GET.get('rank_max', '')

        # Complexity filters
        context['current_complexity'] = self.request.GET.get('complexity', '')
        context['current_complexity_min'] = self.request.GET.get('complexity_min', '')
        context['current_complexity_max'] = self.request.GET.get('complexity_max', '')

        context['current_search'] = self.request.GET.get('search', '')
        context['current_order'] = self.request.GET.get('order_by', 'name')
        context['current_direction'] = self.request.GET.get('direction', 'asc')

        return context


class TechniqueDetailView(View):
    def get(self, request, technique_id):
        technique = get_object_or_404(Technique, id=technique_id)

        data = {
            'id': technique.id,
            'name': technique.name,
            'japanese_name': technique.japanese_name,
            'english_name': technique.english_name,
            'type': technique.technique_type,
            'subtype': technique.subtype,
            'descriptors': technique.descriptors,
            'requirements': technique.requirements,
            'rank': technique.rank,
            'complexity': technique.complexity,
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
            'defensive_maneuver': technique.defensive_maneuver,
            'expendable_component': technique.expendable_component,
            'scribe': technique.scribe,
            'xp_cost': technique.xp_cost,
            'seal_slots': technique.seal_slots,
        }

        return JsonResponse(data)
