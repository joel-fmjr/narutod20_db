import json
import shutil
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from apps.core.models import SourceBook


@dataclass
class BatchFile:
    path: Path
    book: str
    rows: list[dict]


def warn_extra_files(sources, directory, warn):
    registered = {source.output for source in sources}
    for path in sorted(set(directory.glob('*.json')) - registered):
        warn(f'Ignoring unregistered file: {path}')


def read_batch(filename, all_files, book, *, sources, directory, warn):
    """Read registered sources, or one file whose book must be known."""
    if all_files:
        if filename or book:
            raise ValueError(
                '--all cannot be combined with a filename or --source-book.'
            )
        warn_extra_files(sources, directory, warn)
        files = [(source.output, source.book) for source in sources]
    else:
        path = Path(filename)
        if path.parent == Path('.') and not str(filename).startswith('./'):
            path = directory / path
        registered = next(
            (s for s in sources if s.output.name == path.name), None
        )
        if registered:
            if book and book != registered.book:
                raise ValueError(f'{path.name} belongs to {registered.book}.')
            book = registered.book
        if not book:
            raise ValueError(
                f'Unregistered file {path.name} requires --source-book SLUG.'
            )
        files = [(path, book)]

    batch = []
    for path, slug in files:
        try:
            rows = json.loads(path.read_text(encoding='utf-8'))
        except (ValueError, OSError) as exc:
            raise ValueError(f'{path}: {exc}') from exc
        batch.append(BatchFile(path, slug, rows))
    return batch


def get_books(slugs):
    slugs = set(slugs)
    books = SourceBook.objects.in_bulk(slugs, field_name='slug')
    missing = slugs - books.keys()
    if missing:
        raise ValueError(
            f'Source book not seeded: {", ".join(sorted(missing))}'
        )
    return books


@dataclass
class ImportReport:
    new: int = 0
    updated: int = 0
    unchanged: int = 0

    def __str__(self):
        total = self.new + self.updated + self.unchanged
        return (
            f'total={total} new={self.new} updated={self.updated} '
            f'unchanged={self.unchanged} errors=0'
        )


@contextmanager
def staged_outputs(batch, directory):
    """Keep the previous files until publication and the DB commit both succeed."""
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as temp:
        staged = Path(temp)
        originals = {}
        for file in batch:
            (staged / file.path.name).write_text(
                json.dumps(file.rows, ensure_ascii=False, indent=2),
                encoding='utf-8',
            )

        def publish():
            for file in batch:
                target = file.path
                backup = None
                if target.exists():
                    backup = staged / (target.name + '.bak')
                    shutil.copy2(target, backup)
                (staged / target.name).replace(target)
                originals[target] = backup

        try:
            yield publish
        except BaseException:
            for target, backup in originals.items():
                if backup is None:
                    target.unlink(missing_ok=True)
                else:
                    backup.replace(target)
            raise
