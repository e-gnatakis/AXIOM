import contextlib
import csv
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from fractions import Fraction

from axiom.exact import digest, encoded
from axiom.palmer_flipper import SOURCE_SHA, SCHEMA_SHA, RATIONAL_SCHEMA, parse_samples, summarize, verify_bytes, main

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'examples/palmer-flipper';SOURCE=ROOT/'examples/local-source-api/penguins_raw.csv'
REPORTS={'adelie-mean':'69c6e5584ced054c16b397d94d3956bba14457a6d08b83fb7dfc8d70f384a397',
'chinstrap-mean':'e18c8e0189fd8e47d3170de317f459864f5df76abae96b818bc70edc14e3f68c',
'gentoo-mean':'5486c9c42ae97ee305378940c88b5847c5fdd9228cc9bf5cae4da9d8c66efba1',
'chinstrap-minus-adelie':'38a049ae66d16db8faae2f2bf4cde97d9939a795a1156088488d5c2127e4acdd',
'gentoo-minus-adelie':'0b7fa84056b4cf91b848b2ddb83b22df1f60c9a7951b876444276f18944b8965',
'gentoo-minus-chinstrap':'e1afd3732956a760b9d0c55d9c6ee44abece5fab817c7eda935404aab1604d92',
'gentoo-minus-chinstrap-false':'f7c1eee7260997e97b58c02606afe6fd2121284f9bfaf89caf6301824de67eda'}


class PalmerFlipperTest(unittest.TestCase):
    def setUp(self):
        self.source=SOURCE.read_bytes();self.schema=RATIONAL_SCHEMA.read_bytes()
        self.oracle=json.loads((BASE/'frozen-oracle.json').read_bytes())
        self.claim=(BASE/'adelie-mean-claim.json').read_bytes();self.assertion=(BASE/'adelie-mean-assertion.json').read_bytes()

    def verify(self,claim=None,source=None,assertion=None,schema=None,status='ACCEPTED'):
        c=self.claim if claim is None else claim; s=self.source if source is None else source
        a=self.assertion if assertion is None else assertion;sc=self.schema if schema is None else schema
        return verify_bytes(c,s,a,sc,claim_sha256=digest(c),source_sha256=digest(s),assertion_sha256=digest(a),assertion_schema_sha256=digest(sc),expect_status=status)

    def test_exact_frozen_native_seven_reports(self):
        self.assertEqual(digest((BASE/'frozen-oracle.json').read_bytes()),'4a4a4d284ed205140dc83cc855d2e0dea39090c4fa45fc8ca376a55fbb8bf47a')
        for c in self.oracle['cases']:
            with self.subTest(case=c['claim_id']):
                n=c['claim_id'];claim=(BASE/(n+'-claim.json')).read_bytes();a=(BASE/(n+'-assertion.json')).read_bytes()
                self.assertEqual(digest(claim),c['claim_sha256']);self.assertEqual(digest(a),c['assertion_sha256'])
                with patch('builtins.open',side_effect=AssertionError('no file')),patch('subprocess.Popen',side_effect=AssertionError('no process')):
                    r=self.verify(claim,assertion=a,status=c['expected_status'])
                self.assertEqual(r['sample'],self.oracle['sample']);self.assertEqual(r['status'],c['expected_status'])
                raw=encoded(r)+b'\n';self.assertEqual(digest(raw),REPORTS[n]);self.assertEqual(raw,(BASE/(n+'-report.json')).read_bytes())
                self.assertFalse(r['population_inference_performed']);self.assertFalse(r['canonical_promotion_authorized'])

    def test_independent_csv_selection_and_exact_cross_products(self):
        rows=list(csv.DictReader(io.StringIO(self.source.decode())));self.assertEqual(len(rows),344)
        stats=summarize(parse_samples(self.source));self.assertEqual(stats['included_rows'],342)
        self.assertEqual(sum(r['included_missing_sex_rows'] for r in stats['species']),9)
        values={r['species']:[int(x['Flipper Length (mm)']) for x in rows if x['Species']==r['species'] and x['Flipper Length (mm)']!='NA'] for r in stats['species']}
        means={k:Fraction(sum(v),len(v)) for k,v in values.items()}
        for c in self.oracle['cases']:
            claim=json.loads((BASE/(c['claim_id']+'-claim.json')).read_bytes());a,b=claim['minuend_species'],claim['subtrahend_species']
            actual=means[a]-(means[b] if b else 0);expected=Fraction(claim['expected_mm']['num'],claim['expected_mm']['den'])
            self.assertEqual(actual==expected,c['expected_status']=='ACCEPTED')

    def test_malformed_csv_all_rows_and_fixed_source(self):
        original=self.source
        for label,s in [('wrong unit',original.replace(b'Flipper Length (mm)',b'Flipper Length (cm)',1)),
                        ('zero',original.replace(b',181,3750,',b',0,3750,',1)),
                        ('float',original.replace(b',181,3750,',b',181.0,3750,',1)),
                        ('sex',original.replace(b',3750,MALE,',b',3750,unknown,',1)),
                        ('bare quote',original.replace(b'Not enough blood for isotopes.',b'Not enough "blood" for isotopes.',1)),
                        ('duplicate sample',original+original.splitlines()[1]+b'\n'),
                        ('duplicate individual',original.replace(b',N1A2,',b',N1A1,',1))]:
            with self.subTest(label=label):
                with self.assertRaises((ValueError,csv.Error)):parse_samples(s)
                with self.assertRaises(ValueError):self.verify(source=s)
        # Valid CSV changed row remains outside this fixed source snapshot, even repinned.
        changed=original.replace(b',181,3750,',b',182,3750,',1);self.assertEqual(len(parse_samples(changed)),344)
        c=json.loads(self.claim);c['source_sha256']=digest(changed)
        with self.assertRaises(ValueError):self.verify(encoded(c),source=changed)

    def test_claim_and_archive_misbindings(self):
        c=json.loads(self.claim)
        for change in ({'unit':'g'},{'metric':'contrast','subtrahend_species':c['minuend_species']},{'expected_mm':{'num':2,'den':2}},{'expected_mm':{'num':True,'den':1}},{'unknown':0},{'minuend_species':'Gentoo'},{'source_sha256':'0'*64}):
            with self.subTest(change=change),self.assertRaises(ValueError):self.verify(encoded(dict(c,**change)))
        a=json.loads(self.assertion);a['variables'][0]['min']['num']+=1
        with self.assertRaises(ValueError):self.verify(assertion=encoded(a))
        with self.assertRaises(ValueError):self.verify(schema=b'{}')

    def test_inprocess_cli_and_failed_report_pin(self):
        claim=BASE/'gentoo-minus-chinstrap-false-claim.json';a=BASE/'gentoo-minus-chinstrap-false-assertion.json';report=BASE/'gentoo-minus-chinstrap-false-report.json'
        args=['--claim',str(claim),'--claim-sha256',digest(claim.read_bytes()),'--source',str(SOURCE),'--source-sha256',SOURCE_SHA,'--assertion',str(a),'--assertion-sha256',digest(a.read_bytes()),'--assertion-schema-sha256',SCHEMA_SHA,'--expect-status','REJECTED','--compare-report',str(report),'--report-sha256',REPORTS['gentoo-minus-chinstrap-false']]
        out=io.StringIO()
        with contextlib.redirect_stdout(out),patch('subprocess.Popen',side_effect=AssertionError('no process')):self.assertEqual(main(args),0)
        self.assertEqual(out.getvalue().encode(),report.read_bytes())
        args[-1]='0'*64;out=io.StringIO()
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(io.StringIO()):self.assertEqual(main(args),2)
        self.assertEqual(out.getvalue(),'')
