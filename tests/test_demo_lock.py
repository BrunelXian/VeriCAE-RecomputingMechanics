"""Keep the fixed reference regression distinct from the extensible case importer."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src import regression
from src.dispatch import read
from src.series import scan

ROOT=Path(__file__).resolve().parents[1]


class DemoGuard(unittest.TestCase):
    def test_exact_frozen_data_and_printed_rows(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        with TemporaryDirectory(dir=ROOT/'tmp') as tmp:
            root=Path(tmp)
            fixed=regression.demo_inputs(ROOT/'inputs',root/'check.json')
            self.assertFalse(read(root/'check.json')['changed'])
            self.assertEqual(len(fixed),6)
            tests=regression.scans(scan,fixed['C3'])
            self.assertEqual(regression.fingerprint(tests),regression.SCAN_LOCK)
            for key,item in fixed.items():
                (root/(key+'.json')).write_text(json.dumps(item,sort_keys=True),encoding='utf-8-sig')
            self.assertEqual(fixed,regression.demo_inputs(root,root/'same.json'))
            for key,path,value in [('B01',['params','q'],1.1),('B02',['params','T_inf'],289),
                              ('C1',['rows',2,'extension'],False),('C2',['atol'],4.9e-7),
                              ('C3',['rows',0,'n30',0],.8506781),('decisions',['atol'],'5e-7')]:
                f=root/(key+'.json')
                raw=f.read_bytes()
                data=read(f)
                cursor=data
                for p in path[:-1]:
                    cursor=cursor[p]
                cursor[path[-1]]=value
                f.write_text(json.dumps(data),encoding='utf8')
                log=root/('error-'+key+'.json')
                with self.assertRaisesRegex(ValueError,'fixed demo inputs changed'):
                    regression.demo_inputs(root,log)
                self.assertEqual(read(log)['changed'],[key])
                f.write_bytes(raw)
