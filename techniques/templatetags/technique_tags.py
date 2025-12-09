from django import template

register = template.Library()


@register.filter
def get_rank_style(rank):
    """Return Tailwind CSS classes for rank badge styling"""
    rank_styles = {
        'S': 'bg-yellow-500/10 text-yellow-500 border-yellow-500/20',
        'A': 'bg-red-500/10 text-red-500 border-red-500/20',
        'B': 'bg-blue-500/10 text-blue-500 border-blue-500/20',
        'C': 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20',
        'D': 'bg-neutral-500/10 text-neutral-400 border-neutral-500/20',
        'E': 'bg-neutral-800/50 text-neutral-500 border-neutral-700/50',
    }
    return rank_styles.get(str(rank).upper(), rank_styles['E'])
