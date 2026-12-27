from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src.lineage import chain,stamp
from src.dispatch import digest,write
from src.bundle import _name,files_under,pack,audit
from zipfile import ZipFile

class Provenance(unittest.TestCase):
    def setUp(self):
        tmp=Path(__file__).resolve().parents[1]/'tmp'
        tmp.mkdir(exist_ok=True)
        self.base=Path(self.enterContext(TemporaryDirectory(dir=tmp)))
        first=self.base/'initial.json'
        write(first,dict(tasks=dict(name='opened')))
        write(self.base/'name/ticket.json',{})
        self.h=digest(first)

    def test_append_changes_and_duplicate_objective(self):
        path=self.base/'amended.json'
        write(path,dict(before=self.h,tasks=dict(name='opened',new='reason')))
        write(self.base/'new/ticket.json',{})
        tasks,issues,versions=chain(self.base)
        self.assertEqual(list(tasks),['name','new'])
        self.assertEqual(issues['new'],'amended.json')
        write(self.base/'amended2.json',dict(previous=digest(path),tasks=dict(name='other',new='reason',more='x')))
        with self.assertRaisesRegex(ValueError,'objective changed'):
            chain(self.base)

    def test_chronology_and_digest(self):
        with self.assertRaises(ValueError):
            stamp('2026-12-27T02:00:00')
        self.assertLess(stamp('2026-12-27T02:00:00+08:00'),stamp('2026-12-26T19:00:00Z'))
        write(self.base/'amended.json',dict(previous='bad',tasks=dict(name='opened',other='x')))
        with self.assertRaisesRegex(ValueError,'out of sequence'):
            chain(self.base)

    def test_skipping_supplement_and_extra_ticket(self):
        write(self.base/'orphan/ticket.json',{})
        with self.assertRaisesRegex(ValueError,'ticket set'):
            chain(self.base)
        write(self.base/'amended2.json',dict(previous=self.h,tasks={}))
        with self.assertRaisesRegex(ValueError,'missing amendment'):
            chain(self.base)

    def test_public_runs_reject_unsupported_archive_members(self):
        prefix='runs/B01/trial/'
        for i,extra in enumerate(('state.sqlite-journal','state.sqlite-wal','state.sqlite-shm',
                                  'run.ps1','nested.zip','diff.patch','stamp.flag','commands.ndjson')):
            filename=prefix+extra
            with self.subTest(extra=extra):
                with self.assertRaisesRegex(ValueError,'unapproved extension'):
                    _name(filename)
                with self.assertRaisesRegex(ValueError,'unapproved extension'):
                    pack(self.base/f'output-{i}.zip',{'RUN_INDEX.json':'{}', filename:b''})
                archive=self.base/f'input-{i}.zip'
                with ZipFile(archive,'x') as z:
                    z.writestr('RUN_INDEX.json','{}')
                    z.writestr(filename,b'')
                with self.assertRaisesRegex(ValueError,'unapproved extension'):
                    audit(archive)
        with self.assertRaisesRegex(ValueError,'full study archives'):
            pack(self.base/'unsupported.zip',{'LOCAL_REVIEW.json':'{}','RUN_INDEX.json':'{}'})
        (self.base/'state.sqlite-journal').touch()
        with self.assertRaisesRegex(ValueError,'active database'):
            list(files_under(self.base))
