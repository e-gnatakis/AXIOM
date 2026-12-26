"""Independent exact affine family oracles, direct and rank refutations, actual CLI replay."""
from contextlib import redirect_stdout,redirect_stderr
from fractions import Fraction as F
import io
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from axiom import affine_basis as checker,matrix_rank,rank_synthesis
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from test_matrix_rank import rank_oracle,matrix,unpack,rat
from test_linear_system import vec,unvec,matvec,raw

ROOT=Path(__file__).resolve().parents[1]/'examples/affine-basis'
SCHEMA=checker.ASSERTION_SCHEMA.read_bytes();ES=checker.EVIDENCE_SCHEMA.read_bytes();RS=matrix_rank.ASSERTION_SCHEMA.read_bytes();RES=matrix_rank.EVIDENCE_SCHEMA.read_bytes()
FROZEN_PIN='acccf50738e9c0a2bb1a010e4249f3ac457c0ee4e04866c0f4dd0e088bfc22c3'

def rank(a):return rank_oracle(a) if a and a[0] else 0
def product(a,N):return [[sum(x*y for x,y in zip(row,col)) for col in zip(*N)] for row in a]
def claim(a,b,x,N):return raw({'format':checker.FORMAT,'claim_id':'independent-control','field':'Q','matrix':matrix(a),'rhs':vec(b),'particular':vec(x),'nullspace_basis':matrix(N)})
def cert(rr,r,I,J,U,V):return {'format':matrix_rank.EVIDENCE_FORMAT,'assertion_sha256':digest(rr),'rank':r,'minor_rows':I,'minor_columns':J,'left_factor':matrix(U),'right_factor':matrix(V)}
def evidence(ar,A=None,N=None):return raw({'format':checker.EVIDENCE_FORMAT,'assertion_sha256':digest(ar),'rank_a_evidence':A,'rank_n_evidence':N})
def run(ar,ev):return checker.verify(ar,SCHEMA,ev,ES,RS,RES)
def fixture(name):
    p=ROOT/(name+'.json');e=ROOT/(name+'-evidence.json');return p.read_bytes(),e.read_bytes() if e.exists() else None

def oracle(a,b,x,N):return matvec(a,x)==b and not any(v for row in product(a,N) for v in row) and rank(N)==len(N[0]) and len(N[0])==len(a[0])-rank(a)

class AffineBasisTests(unittest.TestCase):
    def test_prefrozen_fifteen_exact_reports_and_source_bindings(self):
        freeze=(ROOT/'frozen-oracle.json').read_bytes();self.assertEqual(digest(freeze),FROZEN_PIN)
        for c in load_json(freeze)['cases']:
            name=c['case'];ar,ev=fixture(name);d=load_json(ar);a=unpack(d['matrix']);b=unvec(d['rhs']);x=unvec(d['particular']);N=unpack(d['nullspace_basis'])
            self.assertEqual(digest(ar),c['assertion_sha256']);self.assertEqual(None if ev is None else digest(ev),c['evidence_sha256'])
            self.assertEqual(rank(a),c['oracle_rank_a']);self.assertEqual(rank([row+[b[i]] for i,row in enumerate(a)]),c['oracle_rank_augmented']);self.assertEqual(rank(N),c['oracle_rank_n']);self.assertEqual(len(a[0])-rank(a),c['oracle_nullity'])
            self.assertEqual(vec(matvec(a,x)),c['oracle_particular_product']);self.assertEqual(matrix(product(a,N)),c['oracle_direction_product']);self.assertEqual(oracle(a,b,x,N),c['oracle_basis_claim_true'])
            out=run(ar,ev);self.assertEqual(out['status'],c['expected_status']);self.assertEqual(raw(out),(ROOT/(name+'-report.json')).read_bytes());self.assertEqual(out['full_solution_family_established'],out['status']=='ACCEPTED')
            self.assertEqual(out['basis_claim_established'],out['status']=='ACCEPTED');self.assertEqual(out['refutation'] is not None,out['status']=='REJECTED')
            if out['status']=='ACCEPTED':self.assertTrue(c['oracle_basis_claim_true'])
            if out['status']=='REJECTED':self.assertFalse(c['oracle_basis_claim_true'])
            for k in ('scientific_truth_established','producer_authenticated','canonical_promotion_authorized','numerical_conditioning_assessed','solver_completeness_claimed'):self.assertIs(out[k],False)
            if ev is not None:
                for key in ('A','N'):
                    low=key.lower();rkey='rank_'+low+'_assertion_sha256'
                    if rkey not in c:continue
                    rr=checker.derive_rank_assertion(ar,SCHEMA,key,RS);self.assertEqual(rr,(ROOT/(name+'-rank-'+low+'-assertion.json')).read_bytes());self.assertEqual(digest(rr),c[rkey])
                    er=raw(load_json(ev)['rank_'+low+'_evidence']);self.assertEqual(digest(er),c['rank_'+low+'_evidence_sha256'])
                    actual=matrix_rank.verify(rr,RS,er,RES);state=out['rank_'+low];self.assertEqual(state['report_sha256'],digest(raw(actual)))
                    self.assertEqual(state['decision_status'],actual['status'])
            if name=='resource-rank-a-nonproof':self.assertEqual(out['rank_a']['state'],'RESOURCE_LIMIT');self.assertIsNone(out['refutation'])
            if name=='empty-basis-lower-rank-refutation':self.assertEqual(out['rank_n']['state'],'EMPTY_BASIS')

    def test_random_complete_affine_basis_and_original_products(self):
        rng=random.Random(672026)
        for iteration in range(100):
            m,n=rng.randint(1,8),rng.randint(1,8);r=rng.randint(0,min(m,n));k=n-r;rows=sorted(rng.sample(range(m),r));val=lambda:F(rng.randint(-4,4),rng.randint(1,3))
            C=[[val() for _ in range(k)] for _ in range(r)];U=[[val() for _ in range(r)] for _ in range(m)]
            for j,i in enumerate(rows):U[i]=[F(int(q==j)) for q in range(r)]
            V=[[F(int(i==j)) for j in range(r)]+C[i] for i in range(r)]
            a=[[sum((U[i][t]*V[t][j] for t in range(r)),F(0)) for j in range(n)] for i in range(m)]
            N=[[-v for v in row] for row in C]+[[F(int(i==j)) for j in range(k)] for i in range(k)]
            # Invertible upper triangular mixing gives alternative basis, not
            # merely the canonical free-variable identity columns.
            if k:
                M=[[F(0) if j<i else F(1) if i==j else val() for j in range(k)] for i in range(k)]
                N=product(N,M)
            x=[val() for _ in range(n)];b=matvec(a,x);self.assertTrue(oracle(a,b,x,N));self.assertEqual(rank(a),r);self.assertEqual(rank(N),k)
            ar=claim(a,b,x,N);rr=checker.derive_rank_assertion(ar,SCHEMA,'A',RS);A=cert(rr,r,rows,list(range(r)),U,V)
            B=None
            if k:
                rr=checker.derive_rank_assertion(ar,SCHEMA,'N',RS);B=cert(rr,k,list(range(r,n)),list(range(k)),N,[[int(i==j) for j in range(k)] for i in range(k)])
            out=run(ar,evidence(ar,A,B));self.assertEqual(out['status'],'ACCEPTED');self.assertTrue(out['full_solution_family_established']);self.assertEqual(out['particular_product'],vec(b));self.assertEqual(out['direction_product'],matrix(product(a,N)))
            if k:self.assertEqual(out['rank_n']['verified_rank'],k)
            else:self.assertEqual(out['rank_n']['state'],'EMPTY_BASIS')

    def test_maximum_dimension_empty_and_full_basis_and_actual_rank_n_nonproof(self):
        n=8;I=[[F(int(i==j)) for j in range(n)] for i in range(n)];zero=[[F(0)]*n for _ in range(n)];x=[F(0)]*n;b=[F(0)]*n
        for a,N,r,k in ((I,[[] for _ in range(n)],n,0),(zero,I,0,n)):
            ar=claim(a,b,x,N);rr=checker.derive_rank_assertion(ar,SCHEMA,'A',RS)
            A=cert(rr,r,list(range(r)),list(range(r)),a if r else [[] for _ in range(n)],I if r else [])
            B=None
            if k:
                rr=checker.derive_rank_assertion(ar,SCHEMA,'N',RS);B=cert(rr,n,list(range(n)),list(range(n)),N,I)
            out=run(ar,evidence(ar,A,B));self.assertEqual(out['status'],'ACCEPTED');self.assertTrue(out['full_solution_family_established'])
        dense=unpack(load_json((ROOT.parent/'matrix-rank/resource-full-rank.json').read_bytes())['matrix']);self.assertEqual(rank(dense),8)
        ar=claim(zero,b,x,dense);rr=checker.derive_rank_assertion(ar,SCHEMA,'A',RS);A=cert(rr,0,[],[],[[] for _ in range(n)],[])
        rr=checker.derive_rank_assertion(ar,SCHEMA,'N',RS);B=cert(rr,n,list(range(n)),list(range(n)),dense,I)
        out=run(ar,evidence(ar,A,B));self.assertEqual(out['status'],'INCONCLUSIVE');self.assertEqual(out['rank_a']['decision_status'],'ACCEPTED');self.assertEqual(out['rank_n']['state'],'RESOURCE_LIMIT');self.assertFalse(out['full_solution_family_established']);self.assertIsNone(out['refutation'])

    def test_random_direct_refutations_without_rank_evidence(self):
        rng=random.Random(672027)
        for i in range(40):
            m,n=rng.randint(1,5),rng.randint(1,5);a=[[F(rng.randint(-4,4),rng.randint(1,4)) for _ in range(n)] for _ in range(m)];a[0][0]=F(1);x=[F(0)]*n;b=[F(0)]*m
            if i%2==0:x[0]=1;N=[[] for _ in range(n)]
            else:N=[[F(int(j==0))] for j in range(n)]
            self.assertFalse(oracle(a,b,x,N));out=run(claim(a,b,x,N),None);self.assertEqual(out['status'],'REJECTED');self.assertFalse(out['full_solution_family_established']);self.assertEqual(out['refutation']['kind'],'particular_residual' if i%2==0 else 'nonnull_direction')

    def test_single_actual_rank_refutation_even_if_other_missing_or_invalid(self):
        ar,ev=fixture('dependent-directions-rank-refutation');e=load_json(ev);e['rank_a_evidence']=None
        out=run(ar,raw(e));self.assertEqual(out['status'],'REJECTED');self.assertEqual(out['refutation'],{'kind':'verified_rank_mismatch','matrix':'N','expected':2,'actual':1});self.assertEqual(out['rank_a']['state'],'NOT_PROVIDED')
        e=load_json(ev);e['rank_a_evidence']['right_factor'][0][0]={'num':2,'den':1}
        out=run(ar,raw(e));self.assertEqual(out['status'],'REJECTED');self.assertEqual(out['rank_a']['state'],'INVALID_EVIDENCE');self.assertEqual(out['rank_n']['decision_status'],'REJECTED')
        ar,ev=fixture('invalid-rank-n-certificate');self.assertEqual(run(ar,ev)['status'],'INCONCLUSIVE')

    def test_structural_preflight_even_when_direct_failure_and_caps(self):
        ar,ev=fixture('complete-nullity-two');doc=load_json(ar);doc['particular']=[{'num':0,'den':1}]*4;bad_ar=raw(doc);e=load_json(ev);e['assertion_sha256']=digest(bad_ar)
        for key in ('A','N'):
            rr=checker.derive_rank_assertion(bad_ar,SCHEMA,key,RS);e['rank_'+key.lower()+'_evidence']['assertion_sha256']=digest(rr)
        with patch.object(matrix_rank,'verify',side_effect=AssertionError('rank verifier reached direct refutation')):
            out=run(bad_ar,raw(e));self.assertEqual(out['status'],'REJECTED');self.assertEqual(out['rank_a']['state'],'NOT_RUN');self.assertEqual(out['rank_n']['state'],'NOT_RUN')
        for mutate in (lambda d:d.update(assertion_sha256='0'*64),lambda d:d['rank_a_evidence'].update(assertion_sha256='0'*64),lambda d:d['rank_n_evidence'].update(rank=True),lambda d:d['rank_n_evidence'].update(minor_rows=[2,2]),lambda d:d['rank_a_evidence']['right_factor'][0].pop(),lambda d:d.update(extra=True)):
            candidate=load_json(raw(e));mutate(candidate)
            with patch.object(matrix_rank,'verify',side_effect=AssertionError('malformed rank evidence reached backend')),self.assertRaises((ValueError,ValidationError)):
                run(bad_ar,raw(candidate))
        for mutate in (lambda d:d['nullspace_basis'][0].pop(),lambda d:d['nullspace_basis'].pop(),lambda d:d['particular'].pop(),lambda d:d['rhs'].pop(),lambda d:d.update(field='R'),lambda d:d['matrix'][0].__setitem__(0,{'num':2,'den':2})):
            candidate=load_json(ar);mutate(candidate)
            with self.assertRaises((ValueError,ValidationError)):run(raw(candidate),None)
        zero,ze=fixture('unique-empty-basis');candidate=load_json(ze);candidate['rank_n_evidence']=load_json(ev)['rank_n_evidence']
        with self.assertRaises(ValueError):run(zero,raw(candidate))
        with patch.object(matrix_rank,'MAX_OPERATIONS',1):
            out=run(ar,ev);self.assertEqual(out['status'],'INCONCLUSIVE');self.assertEqual(out['direct_status'],'RESOURCE_LIMIT');self.assertIsNone(out['particular_product']);self.assertIsNone(out['direction_product']);self.assertIsNone(out['refutation'])
        with patch('subprocess.Popen',side_effect=AssertionError('affine basis launched process')),patch('pathlib.Path.open',side_effect=AssertionError('pure checker read file')):
            self.assertEqual(run(ar,ev)['status'],'ACCEPTED')

    def test_actual_rank_synthesis_interoperability_and_forged_binding(self):
        ar,ev=fixture('alternative-complete-basis');certs=[]
        for key in ('A','N'):
            rr=checker.derive_rank_assertion(ar,SCHEMA,key,RS);out=rank_synthesis.synthesize(rr,RS,RES);self.assertEqual(out['status'],'ACCEPTED');certs.append(out['evidence'])
        out=run(ar,evidence(ar,*certs));self.assertEqual(out['status'],'ACCEPTED');self.assertTrue(out['full_solution_family_established'])
        original=matrix_rank.verify
        def forged(*args):
            out=original(*args);out['verified_rank']=1;return out
        with patch.object(matrix_rank,'verify',side_effect=forged),self.assertRaisesRegex(ValueError,'invariant'):
            run(ar,ev)
        zero,_=fixture('unique-empty-basis');impossible,_=fixture('impossible-dimension-direct')
        with self.assertRaisesRegex(ValueError,'empty basis'):checker.derive_rank_assertion(zero,SCHEMA,'N',RS)
        with self.assertRaisesRegex(ValueError,'dimension bound'):checker.derive_rank_assertion(impossible,SCHEMA,'A',RS)

    def test_actual_cli_replay_derivation_and_repinned_forgery(self):
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):code=checker.main(args);out.flush();data=sink.getvalue()
            out.detach();return code,data
        for name,status in [('complete-nullity-two','ACCEPTED'),('dependent-directions-rank-refutation','REJECTED'),('invalid-direction-direct','REJECTED'),('resource-rank-a-nonproof','INCONCLUSIVE')]:
            ar,ev=fixture(name);ap=ROOT/(name+'.json');ep=ROOT/(name+'-evidence.json');rp=ROOT/(name+'-report.json');report=rp.read_bytes();common=[str(ap),'--input-sha256',digest(ar),'--schema-sha256',digest(SCHEMA),'--rank-schema-sha256',digest(RS)]
            args=['verify',*common,'--evidence-schema-sha256',digest(ES),'--rank-evidence-schema-sha256',digest(RES),'--expect-status',status]
            if ev is not None:args+=['--evidence',str(ep),'--evidence-sha256',digest(ev)]
            args+=['--compare-report',str(rp),'--report-sha256',digest(report)];self.assertEqual(invoke(args),(0,report))
            if name=='complete-nullity-two':
                for key in ('A','N'):self.assertEqual(invoke(['rank-assertion',*common,'--matrix',key]),(0,(ROOT/(name+'-rank-'+key.lower()+'-assertion.json')).read_bytes()))
            with tempfile.TemporaryDirectory() as work:
                forged=load_json(report);forged['full_solution_family_established']=not forged['full_solution_family_established'];p=Path(work)/'forged.json';p.write_bytes(raw(forged));bad=args[:-3]+[str(p),'--report-sha256',digest(p.read_bytes())]
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2)

if __name__=='__main__':unittest.main()
