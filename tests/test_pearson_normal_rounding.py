"""One fixed source-bound numerical demonstration using existing AXIOM profiles.

No new math profile, external process, producer or historical trace replay.
"""
import copy
from fractions import Fraction
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from axiom.exact import digest, encoded
from axiom.rational_check import RATIONAL_SCHEMA, check_assertion_bytes
from axiom.bernstein_certificate import INTERVAL_SCHEMA, CERT_SCHEMA, certificate_verification_report

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'examples/pearson-normal-rounding'
REPORTS={
 'pearson-positive-sign':'700a1f295828a5cfe06d913d882acde7f93467efc7aefaf947341a0a09cda1d7',
 'pearson-negative-sign':'181a546e4dd8bc7077d4cbd06aca4dd32456d965f074183d08e8130e396e486a',
 'pearson-square-three-quarters':'de54a4d85f32dfa2e9ca0083f2ba86330f1d9b2442a102ee10d2f8fda241996b',
 'pearson-normal-lower':'839e4a7923b17b658c5d1acacb5b31a9a9781725e180860e2e309f6aff33ca3b',
 'pearson-normal-upper':'5eaf9ea5f4c5c419aa05c8c2519e6d71773ea5d1ad37ac252600c9bb197ff5d0',
 'pearson-adjacent-higher-false-lower':'960212c1dc5627ceeae2d12abb5cb011a4904af6f52a4c2f592c2d6f6977b324',
}


def decode(bits):
    """Independent exact bit-field decoder, not struct float or Library code."""
    value=int(bits,16); sign=-1 if value>>63 else 1
    exponent=(value>>52)&2047; mantissa=value&((1<<52)-1)
    if exponent==2047: raise ValueError('nonfinite')
    if exponent: mantissa+=1<<52;shift=exponent-1023-52
    else: shift=-1074
    return Fraction(sign*mantissa*(1<<shift)) if shift>=0 else Fraction(sign*mantissa,1<<(-shift))


def w(n,d=1):return {'num':int(n),'den':int(d)}

def expr_const(n):return {'op':'const','value':w(n)}

def expr_add(*args):return {'op':'add','args':list(args)}

def expr_mul(*args):return {'op':'mul','args':list(args)}

def expr_pow(a,n):return {'op':'pow','base':a,'exponent':n}

def singleton(name,value):return {'name':name,'min':w(value),'max':w(value),'step':w(1)}


class PearsonNormalEvidenceTest(unittest.TestCase):
    def setUp(self):
        raw=(BASE/'frozen-proof-design.json').read_bytes()
        self.assertEqual(digest(raw),'2c63cbed84af5e5c233bb498c8f4a7a4e35d5d25112a2be4809194b3586decea')
        self.plan=json.loads(raw);self.cases={r['claim_id']:r for r in self.plan['assertions']}
        self.rs=RATIONAL_SCHEMA.read_bytes();self.s=INTERVAL_SCHEMA.read_bytes();self.cs=CERT_SCHEMA.read_bytes()

    def test_exact_pinned_source_to_all_six_native_statements(self):
        f=(BASE/'library-frozen-cases.json').read_bytes();r=(BASE/'library-result.json').read_bytes()
        self.assertEqual(digest(f),self.plan['frozen_input_sha256']);self.assertEqual(digest(r),self.plan['actual_result_sha256'])
        src={x['case_id']:x for x in json.loads(f)['cases']};report={x['case_id']:x for x in json.loads(r)['synthetic_vector_cases']}
        pairs={}
        for name,tag in [('irrational-root','pearson-positive-sign'),('irrational-negative','pearson-negative-sign')]:
            x,y=([decode(i) for i in src[name][k]] for k in ('x_bits','y_bits'));n=len(x)
            # Independent centered representation (multiply by n to clear the mean).
            xc=[n*a-sum(x) for a in x];yc=[n*b-sum(y) for b in y]
            C=sum(a*b for a,b in zip(xc,yc))/n;Vx=sum(a*a for a in xc)/n;Vy=sum(b*b for b in yc)/n
            self.assertTrue(all(v.denominator==1 for v in (C,Vx,Vy)))
            self.assertGreater(Vx,0);self.assertGreater(Vy,0);self.assertEqual(C*C/(Vx*Vy),Fraction(3,4))
            actual=report[name]['actual_bits'];mag=int(actual,16)&((1<<63)-1);self.assertEqual(mag>>52,1022);M=(1<<52)+(mag&((1<<52)-1))
            self.assertEqual(C<0,bool(int(actual,16)>>63));self.assertEqual(actual,self.plan['source_cases'][name]['actual_bits'])
            self.assertEqual((int(C),int(Vx),int(Vy),M),(self.plan['source_cases'][name]['C'],self.plan['source_cases'][name]['Vx'],self.plan['source_cases'][name]['Vy'],self.plan['source_cases'][name]['M']))
            pairs[name]=(C,Vx,Vy,M)
            assertion={'format':'AXIOM-FINITE-RATIONAL-ASSERTION/0.1','claim_id':tag,'variables':[singleton(k,v) for k,v in zip(('C','Vx','Vy'),(C,Vx,Vy))],
                        'assumptions':[{'op':'gt','terms':{k:w(1)},'rhs':w(0)} for k in ('Vx','Vy')],
                        'conclusion':{'op':'gt' if C>0 else 'lt','terms':{'C':w(1)},'rhs':w(0)}}
            self.assertEqual(encoded(assertion)+b'\n',(BASE/(tag+'-assertion.json')).read_bytes())
        C,Vx,Vy,M=pairs['irrational-root'];Cn,Vxn,Vyn,Mn=pairs['irrational-negative'];self.assertEqual((C*C,Vx*Vy,M),(Cn*Cn,Vxn*Vyn,Mn))
        name='pearson-square-three-quarters';assertion={'format':'AXIOM-FINITE-RATIONAL-ASSERTION/0.1','claim_id':name,'variables':[singleton('C_squared',C*C),singleton('variance_product',Vx*Vy)],'assumptions':[],'conclusion':{'op':'eq','terms':{'C_squared':w(1),'variance_product':w(-3,4)},'rhs':w(0)}}
        self.assertEqual(encoded(assertion)+b'\n',(BASE/(name+'-assertion.json')).read_bytes())
        # Independently derive exact midpoint *values* from neighboring raw bits,
        # then verify the scaled integer margin and exact AST encoding.
        for name,m,lower in [('pearson-normal-lower',M,True),('pearson-normal-upper',M,False),('pearson-adjacent-higher-false-lower',M+1,True)]:
            bits=(1022<<52)+(m-(1<<52));q=decode(f'{bits:016x}');neighbor=decode(f'{bits+(-1 if lower else 1):016x}');mid=(q+neighbor)/2
            margin=((Fraction(3,4)-mid*mid) if lower else (mid*mid-Fraction(3,4)))*(1<<108)-1
            self.assertEqual(margin.denominator,1);self.assertEqual(margin,self.plan['margins_after_subtract_one'][name])
            if m==M+1:self.assertEqual(f'{bits:016x}',self.plan['adjacent_higher_bits'])
            high,low=divmod(int(mid*(1<<54)),1<<27);midexpr=expr_add(expr_mul(expr_const(high),expr_const(1<<27)),expr_const(low))
            c3=expr_mul(expr_const(3),expr_const(4),expr_pow(expr_const(1<<26),4));sq=expr_pow(midexpr,2)
            poly=expr_add(c3,expr_mul(expr_const(-1),sq),expr_const(-1)) if lower else expr_add(sq,expr_mul(expr_const(-1),c3),expr_const(-1))
            assertion={'format':'AXIOM-POLYNOMIAL-NONNEGATIVITY/0.1','claim_id':name,'variable':'t','interval':{'lower':w(0),'upper':w(1)},'polynomial':poly}
            self.assertEqual(encoded(assertion)+b'\n',(BASE/(name+'-assertion.json')).read_bytes())

    def test_actual_existing_native_and_independent_certificate_reports(self):
        for n,row in self.cases.items():
            with self.subTest(case=n):
                raw=(BASE/(n+'-assertion.json')).read_bytes();self.assertEqual(digest(raw),row['assertion_sha256']);expected=(BASE/(n+'-report.json')).read_bytes();self.assertEqual(digest(expected),REPORTS[n]);cert=None if row['kind']=='finite-rational' else (BASE/(n+'-certificate.json')).read_bytes()
                with patch('subprocess.Popen',side_effect=AssertionError('no external process')),patch('subprocess.run',side_effect=AssertionError('no external process')),patch('axiom.bernstein_certificate.produce_interval',side_effect=AssertionError('no producer')):
                    if cert is None:
                        got=check_assertion_bytes(raw,row['assertion_sha256'],row['expected_status'],schema_raw=self.rs);self.assertEqual(got['status'],row['expected_status'])
                    else:
                        self.assertEqual(digest(cert),row['certificate_sha256']);got=certificate_verification_report(raw,self.s,cert,self.cs,row['assertion_sha256'],digest(self.s),digest(self.cs),row['certificate_sha256']);self.assertEqual(got['status'],'CERTIFICATE_VALID');self.assertEqual(got['verified_outcome'],row['expected_status'])
                self.assertEqual(encoded(got)+b'\n',expected);self.assertFalse(got['canonical_promotion_authorized'])

    def test_refuse_coordinated_forged_coefficients_and_negative_witness(self):
        for n,key in [('pearson-normal-lower','root_bernstein_coefficients'),('pearson-adjacent-higher-false-lower','counterexample')]:
            raw=(BASE/(n+'-assertion.json')).read_bytes();cert=json.loads((BASE/(n+'-certificate.json')).read_bytes())
            if key=='root_bernstein_coefficients':cert[key][0]['num']+=1;cert['leaves'][0]['coefficients'][0]['num']+=1
            else:cert[key]['value']['num']+=1
            edited=encoded(cert)+b'\n'
            with self.subTest(n=n),self.assertRaises(ValueError):
                certificate_verification_report(raw,self.s,edited,self.cs,digest(raw),digest(self.s),digest(self.cs),digest(edited))
