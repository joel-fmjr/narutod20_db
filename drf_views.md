# Plano de Migração: Django Views para DRF ViewSets

## Objetivo
Migrar as views Django tradicionais (`TechniqueListView` e `TechniqueDetailView`) para Django REST Framework ViewSets, mantendo todas as funcionalidades de filtragem complexa e ordenação mostradas na interface atual.

## Resumo Executivo
- **Escopo**: Implementação completa de API DRF com ViewSets
- **Compatibilidade**: 100% backward compatible - frontend atual continuará funcionando
- **Correções**: Fix do bug de filtro de complexity (min/max invertidos)
- **Novos recursos**: Implementação de filtros de COST (atualmente ausente)
- **Risco**: Baixo - todas as mudanças são aditivas

## Funcionalidades a Implementar

### Filtragem Complexa
- **NAME**: Busca por texto (substring, case-insensitive)
- **TYPE**: Filtro exato por tipo de técnica
- **SUBTYPE**: Filtro exato por subtipo
- **RANK**: Suporte a 4 modos:
  - Exato: `?rank=5`
  - Range: `?rank_min=3&rank_max=7`
  - Maior ou igual: `?rank_min=5`
  - Menor ou igual: `?rank_max=5`
- **COMPLEXITY**: Suporte a 4 modos com ordenação de letras (E < D < C < B < A < S < SS):
  - Exato: `?complexity=B`
  - Range: `?complexity_min=C&complexity_max=A`
  - Maior ou igual: `?complexity_min=C` (retorna C, B, A, S, SS)
  - Menor ou igual: `?complexity_max=C` (retorna E, D, C)
  - **BUG A CORRIGIR**: Atualmente min/max estão invertidos em `views.py:50-54`
- **COST**: NOVA funcionalidade - filtros similares ao RANK:
  - Exato: `?cost=5`
  - Range: `?cost_min=3&cost_max=8`

### Ordenação
- **Campos ordenáveis**: name, type, subtype, rank, complexity, cost, learn_dc
- **Formatos suportados**:
  - Legacy: `?order_by=name&direction=asc|desc`
  - DRF padrão: `?ordering=name` ou `?ordering=-name`
- **Ordenação especial**: Complexity requer ordenação customizada (E < D < C < B < A < S < SS)
- **Default**: Ordenar por name ascending

## Arquivos Críticos

### Arquivos a Modificar
1. `/home/joel/projetos/naruto/techniques_db/naruto_techniques/settings.py` - Adicionar DRF configs
2. `/home/joel/projetos/naruto/techniques_db/techniques/views.py` - Adicionar ViewSet (manter views existentes)
3. `/home/joel/projetos/naruto/techniques_db/techniques/urls.py` - Adicionar DRF router

### Arquivos a Criar
1. `/home/joel/projetos/naruto/techniques_db/techniques/serializers.py` - Serializers com mapeamento de db_column
2. `/home/joel/projetos/naruto/techniques_db/techniques/filters.py` - FilterSet e OrderingFilter customizados

## Implementação Detalhada

### Etapa 1: Configurar DRF (settings.py)

Adicionar a `INSTALLED_APPS`:
```python
'rest_framework',
'django_filters',
```

Adicionar configuração REST_FRAMEWORK:
```python
REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
        'rest_framework.renderers.BrowsableAPIRenderer',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 100,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
}
```

### Etapa 2: Criar Serializers (serializers.py)

**Dois serializers**:
- `TechniqueListSerializer`: Leve, apenas campos da tabela
- `TechniqueSerializer`: Completo, todos os campos

**Mapeamentos críticos** (db_column):
- `type = serializers.CharField(source='technique_type')`
- `range = serializers.CharField(source='range_value')`
- `save = serializers.CharField(source='save_value')`

**Campos excluídos**: `raw_text` (apenas interno)

### Etapa 3: Criar Filtros (filters.py)

**TechniqueFilter (django_filters.FilterSet)**:
- `search`: CharFilter com método customizado para busca em name
- `type`: CharFilter mapeado para technique_type (iexact)
- `subtype`: CharFilter (iexact)
- `rank`, `rank_min`, `rank_max`: NumberFilter (exact, gte, lte)
- `complexity`, `complexity_min`, `complexity_max`: CharFilter com métodos customizados
- `cost`, `cost_min`, `cost_max`: Métodos customizados usando CAST SQL

**Métodos críticos**:
- `filter_complexity_min/max`: Implementar ordenação de letras corretamente (FIX DO BUG)
  - Mapping: E=1, D=2, C=3, B=4, A=5, S=6, SS=7
  - complexity_min=C retorna [C, B, A, S, SS]
  - complexity_max=C retorna [E, D, C]
- `filter_cost_min/max`: Usar `queryset.extra()` com CAST AS REAL para comparação numérica

**TechniqueOrderingFilter**:
- Suportar formato legacy: `?order_by=name&direction=asc`
- Suportar formato DRF: `?ordering=-name`
- Mapeamento: type → technique_type
- Ordenação especial para complexity usando Case/When annotation

### Etapa 4: Criar ViewSet (views.py)

**TechniqueViewSet (ReadOnlyModelViewSet)**:
```python
queryset = Technique.objects.all()
serializer_class = TechniqueSerializer
filterset_class = TechniqueFilter
filter_backends = [TechniqueOrderingFilter]
ordering_fields = ['name', 'type', 'subtype', 'rank', 'complexity', 'cost', 'learn_dc']
ordering = ['name']
```

**Métodos**:
- `get_serializer_class()`: Retorna TechniqueListSerializer para list, TechniqueSerializer para retrieve
- `@action filter_options()`: Endpoint customizado `/api/techniques/filter_options/` retornando opções para dropdowns

**MANTER views existentes** (TechniqueListView, TechniqueDetailView) para backward compatibility

### Etapa 5: Atualizar URLs (urls.py)

```python
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r'techniques', views.TechniqueViewSet, basename='technique')

urlpatterns = [
    # NOVO: DRF API
    path('api/', include(router.urls)),

    # EXISTENTE: Manter para compatibilidade
    path('', views.TechniqueListView.as_view(), name='list'),
    path('api/technique/<int:technique_id>/', views.TechniqueDetailView.as_view(), name='detail'),
]
```

**Endpoints resultantes**:
- `/` - HTML page (existente)
- `/api/technique/<id>/` - JSON detail legacy (existente)
- `/api/techniques/` - DRF list (NOVO)
- `/api/techniques/<id>/` - DRF detail (NOVO)
- `/api/techniques/filter_options/` - Filter options (NOVO)

## Testes de Validação

### Filtragem
- [ ] `?search=fireball` - Busca por texto
- [ ] `?type=Ninjutsu` - Filtro de tipo
- [ ] `?type=Ninjutsu&subtype=Fire` - Filtros combinados
- [ ] `?rank=5` - Rank exato
- [ ] `?rank_min=3&rank_max=7` - Range de rank
- [ ] `?complexity=B` - Complexity exato
- [ ] `?complexity_min=C&complexity_max=A` - Range de complexity (VERIFICAR BUG CORRIGIDO)
- [ ] `?complexity_min=C` - Min complexity (deve retornar C, B, A, S, SS)
- [ ] `?cost_min=3&cost_max=8` - Range de cost (NOVA FUNCIONALIDADE)

### Ordenação
- [ ] `?order_by=name&direction=asc` - Formato legacy ascending
- [ ] `?order_by=name&direction=desc` - Formato legacy descending
- [ ] `?order_by=complexity&direction=asc` - Complexity ordenado corretamente (E→D→C→B→A→S→SS)
- [ ] `?ordering=name` - Formato DRF ascending
- [ ] `?ordering=-name` - Formato DRF descending

### Backward Compatibility
- [ ] `/` - Página HTML carrega corretamente
- [ ] Click em technique → AJAX para `/api/technique/1/` funciona
- [ ] Todos os filtros existentes funcionam
- [ ] Toda ordenação existente funciona

### Novos Endpoints
- [ ] `/api/techniques/` - Retorna lista paginada
- [ ] `/api/techniques/1/` - Retorna technique individual
- [ ] `/api/techniques/filter_options/` - Retorna opções de filtros

## Considerações Especiais

### Bug Fix: Complexity Filtering
**Problema atual** (views.py:50-54):
```python
elif complexity_min and complexity_max:
    queryset = queryset.filter(complexity__gte=complexity_max, complexity__lte=complexity_min)
```
Os parâmetros estão invertidos! complexity_min compara com max e vice-versa.

**Solução**: Implementar ordenação correta no FilterSet usando lista de complexities válidas baseada em mapping numérico.

### Cost Filtering
Campo `cost` é CharField mas contém valores numéricos (alguns com "." no final como "16.").

**Solução**: Usar `queryset.extra()` com `CAST(cost AS REAL)` para comparação numérica:
```python
queryset.extra(where=["CAST(cost AS REAL) >= %s"], params=[float(value)])
```

### Field Name Mappings
Model usa db_column para evitar shadowing de built-ins:
- Python: `technique_type`, `range_value`, `save_value`
- Database/JSON: `type`, `range`, `save`

Serializers devem usar `source=` para mapear corretamente.

## Estratégia de Rollback

Se houver problemas:
1. Comentar `path('api/', include(router.urls))` em urls.py
2. Remover `rest_framework` e `django_filters` de INSTALLED_APPS
3. Reiniciar servidor

Aplicação volta ao estado original instantaneamente (sem migrations).

## Próximos Passos Futuros

1. **Migrar frontend para usar novos endpoints DRF**
   - Atualizar fetch de `/api/technique/{id}/` para `/api/techniques/{id}/`
   - Implementar UI de filtro de COST
   - Usar metadata de paginação

2. **API Versioning**
   - Implementar `/api/v1/` e `/api/v2/` quando necessário

3. **Performance**
   - Adicionar caching para filter_options
   - Implementar select_related/prefetch_related conforme necessário

4. **Frontend SPA**
   - Migrar para React/Vue consumindo API DRF
   - Remover views HTML tradicionais
