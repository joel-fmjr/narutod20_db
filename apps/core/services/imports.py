import json
import shutil
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory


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
