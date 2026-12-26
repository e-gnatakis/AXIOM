"""Independent exact matrix-rank oracle, literal frozen cases and actual CLI replay."""
from contextlib import redirect_stdout, redirect_stderr
from fractions import Fraction as F
import io
from itertools import permutations
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from axiom import matrix_rank as checker
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json

ROOT=Path(__file__).resolve().parents[1]/'examples/matrix-rank'
SCHEMA=checker.ASSERTION_SCHEMA.read_bytes();ES=checker.EVIDENCE_SCHEMA.read_bytes()
FROZEN_PIN='8c0151e8890fae21995d13902b572cb8fff27fff2ac94c3cf82236aaf5185fc3'

def rat(x):return {'num':F(x).numerator,'den':F(x).denominator}
def matrix(rows):return [[rat(x) for x in row] for row in rows]
def unpack(rows):return [[F(x['num'],x['den']) for x in row] for row in rows]
def raw(obj):return encoded(obj)+b'\n'

def rank_oracle(a):
    """Independent rational Gauss-Jordan, no Bareiss or certificate logic."""
    a=[[F(x) for x in row] for row in a];m=len(a);n=len(a[0]);r=0
    for j in range(n):
        p=next((k for k in range(r,m) if a[k][j]),None)
        if p is None:continue
        a[p],a[r]=a[r],a[p];pivot=a[r][j];a[r]=[x/pivot for x in a[r]]
        for i in range(m):
            if i!=r:
                q=a[i][j];a[i]=[x-q*y for x,y in zip(a[i],a[r])]
        r+=1
        if r==m:break
    return r


def det_oracle(a):
    """Independent Leibniz permutation sum on small minors."""
    n=len(a);out=F(0)
    for p in permutations(range(n)):
        sign=(-1)**sum(p[i]>p[j] for i in range(n) for j in range(i+1,n));product=F(sign)
        for i,j in enumerate(p):product*=a[i][j]
        out+=product
    return out


def fixture(name):
    return (ROOT/(name+'.json')).read_bytes(),(ROOT/(name+'-evidence.json')).read_bytes()


def claim_and_evidence(a,claim,r,rows,cols,u,v):
    ar=raw({'format':checker.FORMAT,'claim_id':'independent-control','field':'Q','matrix':matrix(a),'claimed_rank':claim})
    ev=raw({'format':checker.EVIDENCE_FORMAT,'assertion_sha256':digest(ar),'rank':r,'minor_rows':rows,'minor_columns':cols,
            'left_factor':matrix(u),'right_factor':matrix(v)})
    return ar,ev

class MatrixRankTests(unittest.TestCase):
    def test_prefrozen_cases_and_exact_reports(self):
        freeze=(ROOT/'frozen-oracle.json').read_bytes();self.assertEqual(digest(freeze),FROZEN_PIN)
        for c in load_json(freeze)['cases']:
            name=c['case'];ar,ev=fixture(name);self.assertEqual(digest(ar),c['assertion_sha256']);self.assertEqual(digest(ev),c['evidence_sha256'])
            a=unpack(load_json(ar)['matrix']);self.assertEqual(rank_oracle(a),c['oracle_rank'])
            e=load_json(ev);r=e['rank'];u=unpack(e['left_factor']);v=unpack(e['right_factor'])
            self.assertEqual(all(sum((u[i][k]*v[k][j] for k in range(r)),F(0))==a[i][j]
                                 for i in range(len(a)) for j in range(len(a[0]))),c['oracle_factorization_exact'])
            if r<=4:self.assertEqual(rat(det_oracle([[a[i][j] for j in e['minor_columns']] for i in e['minor_rows']])),c['oracle_minor_determinant'])
            result=checker.verify(ar,SCHEMA,ev,ES);self.assertEqual(result['status'],c['expected_status'])
            self.assertEqual(raw(result),(ROOT/(name+'-report.json')).read_bytes())
            if result['certificate_status']=='CERTIFICATE_VALID':
                self.assertEqual(result['verified_rank'],c['oracle_rank']);self.assertEqual(result['minor_determinant'],c['oracle_minor_determinant'])
                self.assertTrue(result['rank_established']);self.assertEqual(result['claim_established'],result['status']=='ACCEPTED')
            else:
                self.assertIsNone(result['verified_rank']);self.assertIsNone(result['minor_determinant']);self.assertFalse(result['rank_established'])
            for k in ('scientific_truth_established','producer_authenticated','canonical_promotion_authorized','numerical_conditioning_assessed','solver_completeness_claimed'):
                self.assertIs(result[k],False)
            if name=='resource-full-rank':
                self.assertTrue(all(abs(row[i])>sum(abs(x) for j,x in enumerate(row) if i!=j) for i,row in enumerate(a)))
                self.assertEqual(result['certificate_status'],'RESOURCE_LIMIT');self.assertEqual(result['reason'],'intermediate_bit_limit')
                self.assertEqual(result['arithmetic_operations'],469)

    def test_random_independent_rank_and_minor_oracle(self):
        rng=random.Random(20261226)
        for iteration in range(100):
            m,n=rng.randint(1,8),rng.randint(1,8);r=rng.randint(0,min(m,n,5))
            rows=sorted(rng.sample(range(m),r));cols=sorted(rng.sample(range(n),r))
            val=lambda:F(rng.randint(-6,6),rng.randint(1,4))
            u=[[val() for _ in range(r)] for _ in range(m)];v=[[val() for _ in range(n)] for _ in range(r)]
            # Nontrivial diagonal minor with row permutation and signs; exact upper rank factor.
            for i,rr in enumerate(rows):u[rr]=[F(int(j==(r-1-i))) for j in range(r)]
            for j,cc in enumerate(cols):
                for i in range(r):v[i][cc]=F((i+1)*(-1 if i%2 else 1),i+2) if i==j else F(0)
            a=[[sum((u[i][k]*v[k][j] for k in range(r)),F(0)) for j in range(n)] for i in range(m)]
            independent=rank_oracle(a);self.assertEqual(independent,r)
            claim=r if iteration%2==0 else (r+1 if r<min(m,n) else r-1)
            ar,ev=claim_and_evidence(a,claim,r,rows,cols,u,v)
            result=checker.verify(ar,SCHEMA,ev,ES)
            self.assertEqual(result['verified_rank'],independent)
            self.assertEqual(result['status'],'ACCEPTED' if claim==r else 'REJECTED')
            self.assertEqual(result['minor_determinant'],rat(det_oracle([[a[i][j] for j in cols] for i in rows])))

    def test_maximum_dimensions_small_exact_full_rank(self):
        a=[[F(0) if j!=7-i else F(i+1,i+2) for j in range(8)] for i in range(8)]
        u=[[F(int(i==j)) for j in range(8)] for i in range(8)]
        ar,ev=claim_and_evidence(a,8,8,list(range(8)),list(range(8)),u,a)
        self.assertEqual(rank_oracle(a),8)
        out=checker.verify(ar,SCHEMA,ev,ES);self.assertEqual(out['status'],'ACCEPTED')
        self.assertEqual(out['verified_rank'],8);self.assertEqual(out['minor_determinant'],{'num':1,'den':9})
        self.assertLess(out['arithmetic_operations'],checker.MAX_OPERATIONS)

    def test_malformed_vs_mathematically_invalid_evidence(self):
        ar,ev=fixture('rectangular-rank-two');a=load_json(ar);e=load_json(ev)
        bad=[lambda x:x.update(rank=True),lambda x:x.update(rank=3.0),lambda x:x.update(rank=9),
             lambda x:x.update(minor_rows=[1,0]),lambda x:x.update(minor_rows=[0,0]),lambda x:x.update(minor_rows=[0,8]),
             lambda x:x.update(minor_columns=[0,1.0]),lambda x:x.update(minor_rows=[0]),
             lambda x:x['left_factor'][0].pop(),lambda x:x['right_factor'].pop(),
             lambda x:x['left_factor'][0].__setitem__(0,{'num':2,'den':2}),
             lambda x:x['left_factor'][0].__setitem__(0,{'num':0,'den':2}),
             lambda x:x['left_factor'][0].__setitem__(0,{'num':1,'den':-1}),
             lambda x:x['left_factor'][0].__setitem__(0,{'num':True,'den':1}),
             lambda x:x['left_factor'][0].__setitem__(0,{'num':10**9+1,'den':1}),
             lambda x:x.update(path='/tmp/forbidden'),lambda x:x.update(assertion_sha256='0'*64)]
        for mutate in bad:
            candidate=load_json(ev);mutate(candidate)
            with self.assertRaises((ValueError,ValidationError)):checker.verify(ar,SCHEMA,raw(candidate),ES)
        for mutate in (lambda x:x.update(claimed_rank=4),lambda x:x.update(claimed_rank=True),lambda x:x.update(field='R'),
                       lambda x:x['matrix'][0].pop(),lambda x:x.update(matrix=[]),lambda x:x.update(matrix=x['matrix']*3)):
            candidate=load_json(ar);mutate(candidate);rr=raw(candidate);e=load_json(ev);e['assertion_sha256']=digest(rr)
            with self.assertRaises((ValueError,ValidationError)):checker.verify(rr,SCHEMA,raw(e),ES)
        for name in ('invalid-singular-minor','invalid-factor','invalid-zero-factor'):
            ar,ev=fixture(name);out=checker.verify(ar,SCHEMA,ev,ES);self.assertEqual(out['status'],'INCONCLUSIVE');self.assertEqual(out['certificate_status'],'INVALID_EVIDENCE')
        self.assertEqual(checker.verify(ar,SCHEMA,None,ES)['certificate_status'],'NO_EVIDENCE')
        with self.assertRaises(ValueError):checker.verify(ar,SCHEMA,b'x'*(checker.MAX_INPUT+1),ES)

    def test_resource_limit_never_partial_proof(self):
        ar,ev=fixture('rectangular-rank-two')
        with patch.object(checker,'MAX_OPERATIONS',2):
            r=checker.verify(ar,SCHEMA,ev,ES);self.assertEqual(r['certificate_status'],'RESOURCE_LIMIT');self.assertEqual(r['reason'],'operation_limit');self.assertIsNone(r['verified_rank']);self.assertFalse(r['rank_established'])
        with patch('subprocess.Popen',side_effect=AssertionError('rank verifier launched process')),patch('pathlib.Path.open',side_effect=AssertionError('rank verifier read file')):
            self.assertEqual(checker.verify(ar,SCHEMA,ev,ES)['status'],'ACCEPTED')

    def test_actual_in_process_cli_replay_and_repin(self):
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):code=checker.main(args);out.flush();data=sink.getvalue()
            out.detach();return code,data
        for name,status in [('rectangular-rank-two','ACCEPTED'),('rectangular-false-rank-three','REJECTED'),('resource-full-rank','INCONCLUSIVE')]:
            a,e=fixture(name);ap=ROOT/(name+'.json');ep=ROOT/(name+'-evidence.json');rp=ROOT/(name+'-report.json');report=rp.read_bytes()
            args=[str(ap),'--input-sha256',digest(a),'--schema-sha256',digest(SCHEMA),'--evidence',str(ep),'--evidence-sha256',digest(e),
                  '--evidence-schema-sha256',digest(ES),'--expect-status',status,'--compare-report',str(rp),'--report-sha256',digest(report)]
            self.assertEqual(invoke(args),(0,report))
            with tempfile.TemporaryDirectory() as work:
                forged=load_json(report);forged['verified_rank']=7;candidate=Path(work)/'forged.json';candidate.write_bytes(raw(forged));bad=args[:-3]+[str(candidate),'--report-sha256',digest(candidate.read_bytes())]
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2)

if __name__=='__main__':unittest.main()
