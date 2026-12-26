import contextlib
import copy
from decimal import Decimal
from fractions import Fraction
import io
import json
from pathlib import Path
import random
import unittest
from unittest.mock import patch

from axiom.exact import digest, encoded
from axiom.rounding_quotient import main, quotient_intervals, verify

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/'examples/rounding-quotient'


class RoundingQuotientTest(unittest.TestCase):
    def setUp(self):
        self.source=(FIXTURE/'codata-source-values.json').read_bytes()
        self.claim=(FIXTURE/'published-overlap-claim.json').read_bytes()
        self.oracle=json.loads((FIXTURE/'frozen-oracle.json').read_bytes())

    def run_verify(self, claim=None, source=None):
        c=self.claim if claim is None else claim; s=self.source if source is None else source
        return verify(c,s,claim_sha256=digest(c),source_values_sha256=digest(s))

    def test_exact_frozen_intervals_and_witness(self):
        self.assertEqual(digest(self.source),self.oracle['source_values_sha256'])
        for c in self.oracle['cases']:
            with self.subTest(case=c['case']):
                o=quotient_intervals(c['p'],c['e'],c['r'])
                self.assertEqual(o['quotient_interval'],c['quotient_interval'])
                self.assertEqual(o['reported_interval'],c['reported_interval'])
                self.assertEqual(o['relation']=='OVERLAP',c['overlap'])
                lo=max(Fraction(o['quotient_interval'][0]),Fraction(o['reported_interval'][0]));hi=min(Fraction(o['quotient_interval'][1]),Fraction(o['reported_interval'][1]))
                if c['overlap']:
                    self.assertLessEqual(lo,Fraction(o['overlap_witness']));self.assertLessEqual(Fraction(o['overlap_witness']),hi);self.assertIsNone(o['disjoint_gap'])
                else:
                    self.assertEqual(Fraction(o['disjoint_gap']),lo-hi);self.assertGreater(lo-hi,0);self.assertIsNone(o['overlap_witness'])
        self.assertEqual(quotient_intervals('4.7','1.0','1e1')['overlap_witness'],'5')

    def test_actual_three_reports_and_inprocess_cli(self):
        expected={'published-overlap':('ACCEPTED','2f709c697e840bf34ffd91bf4a2df92afe6711a43e7e34b373bfe7ea88523e91'),
                  'synthetic-false-overlap':('REJECTED','dbebfd10024a0e298c4d2be2c04db13751a83920cba0e10b78ef2f56ced85c92'),
                  'synthetic-disjoint':('ACCEPTED','33fd25af68ae59f77265336d748cb0cef1ba862b2aa1372607c9a6468356b1e8')}
        for case,(status,pin) in expected.items():
            c=FIXTURE/(case+'-claim.json');r=FIXTURE/(case+'-report.json')
            claim=c.read_bytes();saved=r.read_bytes()
            with patch('builtins.open',side_effect=AssertionError('no file')),patch('subprocess.Popen',side_effect=AssertionError('no process')):
                actual=self.run_verify(claim)
            self.assertEqual(actual['status'],status);self.assertEqual(encoded(actual)+b'\n',saved);self.assertEqual(digest(saved),pin)
            for k in ('measurement_uncertainty_propagated','covariance_used','measurement_replication','source_table_rechecked','source_identity_authenticated','scientific_truth_established','canonical_promotion_authorized'):
                self.assertIs(actual[k],False)
            args=[str(c),str(FIXTURE/'codata-source-values.json'),'--claim-sha256',digest(claim),'--source-values-sha256',digest(self.source),'--expect-status',status,'--compare-report',str(r),'--report-sha256',pin]
            out=io.StringIO();err=io.StringIO()
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err),patch('subprocess.Popen',side_effect=AssertionError('no process')):
                self.assertEqual(main(args),0)
            self.assertEqual(out.getvalue().encode(),saved);self.assertEqual(err.getvalue(),'')
            args[-1]='0'*64;out=io.StringIO()
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(io.StringIO()): self.assertEqual(main(args),2)
            self.assertEqual(out.getvalue(),'')

    def test_invalid_decimal_and_units_even_repinned(self):
        doc=json.loads(self.source);c=json.loads(self.claim)
        variants=[('unit','g'),('value','0.0'),('value','-1.0'),('value','01.0'),('value','1e9999'),('value','1'*25),('value',1.0),('last_printed_unit','1e-40'),('standard_uncertainty','NaN'),('line',True)]
        for key,value in variants:
            with self.subTest(key=key,value=value):
                d=copy.deepcopy(doc);d['rows'][0][key]=value;s=encoded(d);cl=dict(c,source_values_sha256=digest(s))
                with self.assertRaises(ValueError): self.run_verify(encoded(cl),s)
        for value in ('0','0.0','-1','1e99','1e-99','1.','NaN',' 1.0','1E-1','1.0e-00','+1','1.0'*30):
            with self.subTest(value=value),self.assertRaises(ValueError): quotient_intervals('1.0',value,'1.0')
        for mod in ({'synthetic_ratio':'1836.152674426'}, {'mode':'SYNTHETIC_RATIO_CONTROL','synthetic_ratio':'1836.152673426'}, {'mode':'SYNTHETIC_RATIO_CONTROL','synthetic_ratio':'1836.1526744260'}, {'expected_relation':'UNKNOWN'}, {'unknown':True}):
            with self.subTest(mod=mod),self.assertRaises(ValueError): self.run_verify(encoded(dict(c,**mod)))

    def test_source_pins_and_metadata_scope(self):
        doc=json.loads(self.source);doc['rows'][0]['standard_uncertainty']='1e-10';s=encoded(doc)
        # Old claim pin cannot accept changed source, even if caller repins source.
        with self.assertRaises(ValueError): self.run_verify(source=s)
        c=json.loads(self.claim);c['source_values_sha256']=digest(s);new=self.run_verify(encoded(c),s);old=self.run_verify()
        # Uncertainty text retained but does not affect exact display calculation.
        for k in ('relation','quotient_interval','reported_interval','overlap_witness','central_ratio','central_minus_reported'): self.assertEqual(new[k],old[k])
        with self.assertRaises(ValueError): verify(self.claim,self.source,claim_sha256='0'*64,source_values_sha256=digest(self.source))
        with self.assertRaises(ValueError): verify(self.claim,self.source,claim_sha256=digest(self.claim),source_values_sha256='0'*64)

    def test_independent_integer_cross_product_randomized(self):
        rng=random.Random(74117)
        def pair(s):
            t=Decimal(s).as_tuple();return int(''.join(map(str,t.digits))),t.exponent
        for _ in range(120):
            p,e,r=[str(Decimal(rng.randint(1,1000)).scaleb(rng.randint(-6,6))) for i in range(3)]
            # Decimal str may use uppercase E, normalize only exponent glyph.
            p,e,r=[x.lower() for x in (p,e,r)]
            pv,pe=pair(p);ev,ee=pair(e);rv,re=pair(r);scale=min(pe,ee,0)
            a=pv*10**(pe-scale);da=10**(pe-scale);b=ev*10**(ee-scale);db=10**(ee-scale)
            ql,qh=(2*a-da,2*b+db),(2*a+da,2*b-db)
            rl,rh=(2*rv-1,2),(2*rv+1,2)
            if re<0: rl=(rl[0],rl[1]*10**(-re));rh=(rh[0],rh[1]*10**(-re))
            else: rl=(rl[0]*10**re,rl[1]);rh=(rh[0]*10**re,rh[1])
            le=lambda x,y:x[0]*y[1]<=y[0]*x[1]
            actual=quotient_intervals(p,e,r)
            self.assertEqual(actual['relation']=='OVERLAP',le(ql,rh)and le(rl,qh))
            self.assertEqual([Fraction(z) for z in actual['quotient_interval']],[Fraction(*ql),Fraction(*qh)])
            self.assertEqual([Fraction(z) for z in actual['reported_interval']],[Fraction(*rl),Fraction(*rh)])
