"""
Time the API and count its queries against the profiling database.

    PROFILE_TOOLS=false DEBUG=false .venv/bin/python scripts/profile_api.py

Requests go through the whole Django stack but skip the network and Gunicorn.
Pass --json FILE to keep the results.
"""

import argparse
import json
import os
import statistics
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault(
    'DJANGO_SETTINGS_MODULE', 'naruto_techniques.settings_profile'
)

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402

T = '/api/techniques/'
F = '/api/feats/'
CASES = {
    'techniques: list': T,
    'techniques: page of 100': f'{T}?page_size=100',
    'techniques: last page': f'{T}?page=55',
    'techniques: name search': f'{T}?search=katon',
    'techniques: type and rank': f'{T}?type__in=Ninjutsu,Genjutsu&rank_min=5',
    'techniques: component': f'{T}?components=H',
    'techniques: cost range': f'{T}?cost_min=5&cost_max=10',
    'techniques: order by cost': f'{T}?ordering=cost',
    'techniques: order by complexity': f'{T}?ordering=-complexity',
    'techniques: detail': f'{T}{{technique}}/',
    'techniques: filter options': f'{T}filter_options/',
    'feats: list': F,
    'feats: page of 100': f'{F}?page_size=100',
    'feats: name search': f'{F}?search=chakra',
    'feats: requirement': f'{F}?requirement_type=ability_score',
    'feats: detail': f'{F}{{feat}}/',
    'feats: filter options': f'{F}filter_options/',
}


class QueryLog:
    def __init__(self):
        self.rows = []

    def __call__(self, execute, sql, params, many, context):
        start = perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            self.rows.append((sql, (perf_counter() - start) * 1000))


def measure(client, url, runs):
    totals, sql_times = [], []
    for run in range(runs + 3):
        log = QueryLog()
        with connection.execute_wrapper(log):
            start = perf_counter()
            response = client.get(url, secure=True, HTTP_HOST='localhost')
            elapsed = (perf_counter() - start) * 1000
        if response.status_code != 200:
            raise SystemExit(f'{url} returned {response.status_code}')
        # The first requests pay for imports, caches and query plans.
        if run >= 3:
            totals.append(elapsed)
            sql_times.append(sum(ms for _, ms in log.rows))
    data = response.json()
    return {
        'url': url,
        'queries': len(log.rows),
        'repeated': max(Counter(sql for sql, _ in log.rows).values()),
        'median_ms': statistics.median(totals),
        'p95_ms': statistics.quantiles(totals, n=20)[18],
        'sql_ms': statistics.median(sql_times),
        'bytes': len(response.content),
        'matches': data.get('count'),
        'sql': [{'sql': s, 'ms': ms} for s, ms in log.rows],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs', type=int, default=50)
    parser.add_argument('--json', type=Path)
    options = parser.parse_args()
    if settings.DEBUG or 'silk' in settings.INSTALLED_APPS:
        print('Warning: DEBUG or the profiling tools inflate these timings.')

    client = Client()
    ids = {
        key: client.get(url, secure=True, HTTP_HOST='localhost').json()[
            'results'
        ][0]['id']
        for key, url in (('technique', T), ('feat', F))
    }
    results = {}
    print(
        f'{"case":34}{"queries":>8}{"median":>9}{"p95":>9}{"SQL":>8}'
        f'{"Python":>8}{"KB":>7}{"matches":>9}'
    )
    for name, url in CASES.items():
        row = measure(client, url.format(**ids), options.runs)
        results[name] = row
        print(
            f'{name:34}{row["queries"]:8}{row["median_ms"]:9.2f}'
            f'{row["p95_ms"]:9.2f}{row["sql_ms"]:8.2f}'
            f'{row["median_ms"] - row["sql_ms"]:8.2f}'
            f'{row["bytes"] / 1024:7.1f}{str(row["matches"] or "-"):>9}'
        )
    if options.json:
        options.json.write_text(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
