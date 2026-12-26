from pathlib import Path

JSON_DIR = Path('data_sources/json/feats')
MARKDOWN_DIR = Path('data_sources/extracted/feats')
SOURCES = (
    'general_feats',
    'first_level_feats',
    'technique_feats',
    'weaponry_feats',
    'meta_chakra_feats',
    'class_based_feats',
    'item_creation_feats',
    'clan_feats',
    'd20_modern',
)


def warn_extra_files(warn):
    for path in sorted(JSON_DIR.glob('*.json')):
        if path.stem not in SOURCES:
            warn(f'Ignoring unregistered file: {path}')
