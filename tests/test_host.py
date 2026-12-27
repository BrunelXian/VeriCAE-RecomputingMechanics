"""Checks at the hand-off between an external host and the project."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from src.dispatch import digest,read,write,ticket,now
from src.host import receive,verify_receipt,validate_delivery


class Host(unittest.TestCase):
    def setUp(self):
        tmp=Path(__file__).resolve().parents[1]/'tmp'
        tmp.mkdir(exist_ok=True)
        self.env=TemporaryDirectory(dir=tmp)
        self.addCleanup(self.env.cleanup)
        self.base=Path(self.env.name)/'P01'/'r'
        self.unit=self.base/'one'
        self.out=self.unit/'out'
        self.delivery=self.out/'delivery.json'
        self.t=ticket('P01','r','C','one',1,'measure',[],[],self.out,'1 minute','submit','stop')
        write(self.unit/'ticket.json',self.t)
        self.f=self.out/'raw.json'
        write(self.f,dict(n=31))
        self.doc={key:self.t[key] for key in ('paper','run','claim','task','attempt','instance')}
        self.doc.update(status='completed',artifacts=['raw.json'],evidence='raw.json',method='sample',
            values=[31],units='1',anomalies=[],gaps=[],assumptions=[],hypothesis='bound',next='review',
            commands=[dict(command='test',exit_code=0)],sha256={'raw.json':digest(self.f).upper()})

    def accept(self):
        return receive(self.base,'one','test-fixture',now(),'check')

    def test_roundtrip_and_duplicate(self):
        write(self.delivery,self.doc)
        r=self.accept()
        self.assertEqual(verify_receipt(self.unit),r)
        self.assertEqual((self.unit/r['accepted']).read_bytes(),self.delivery.read_bytes())
        with self.assertRaises(FileExistsError):
            self.accept()
        (self.unit/r['accepted']).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'snapshot mismatch'):
            verify_receipt(self.unit)

    def test_no_manifest_substitution(self):
        write(self.delivery,self.doc)
        self.f.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'worker manifest'):
            self.accept()
        self.assertFalse((self.unit/'receipt.json').exists())

    def test_no_delayed_modification(self):
        write(self.delivery,self.doc)
        self.accept()
        self.f.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'dependency changed'):
            verify_receipt(self.unit)

    def amendment(self,change):
        write(self.delivery,self.doc)
        r=self.accept()
        (self.unit/'accepted'/'version1.json').write_bytes(self.delivery.read_bytes())
        new=[dict(command='finish',exit_code=0)]
        data={**self.doc,'commands':self.doc['commands']+new,**change}
        self.delivery.write_text(json.dumps(data),encoding='utf8')
        with self.assertRaisesRegex(ValueError,'dependency changed'):
            verify_receipt(self.unit)
        write(self.unit/'command_appendix.json',dict(commands=new,receipt=digest(self.unit/'receipt.json'),
              original_sha256=r['files']['delivery.json'],new_sha256=digest(self.delivery)))

    def test_one_appendix(self):
        self.amendment({})
        self.assertEqual(verify_receipt(self.unit)['status'],'done')

    def test_results_cannot_be_amended(self):
        self.amendment(dict(values=[33]))
        with self.assertRaisesRegex(ValueError,'only appended'):
            verify_receipt(self.unit)

    def test_nonprocess_status(self):
        for code in [None,'unknown (UI, no process status)','未知']:
            self.doc['commands']=[dict(cmd='inspect',exit_code=code)]
            self.assertEqual(validate_delivery(self.t,self.doc),'done')
        for bad in [dict(cmd='test',exit_code=True),dict(exit_code=0),dict(command='test',exit_code='0')]:
            self.doc['commands']=[bad]
            with self.assertRaises(ValueError):
                validate_delivery(self.t,self.doc)
