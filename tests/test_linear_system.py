"""Independent exact system rank/augmented-rank oracle, literal frozen evidence and CLI replay."""
from contextlib import redirect_stdout,redirect_stderr
from fractions import Fraction as F
import io
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from axiom import linear_system as checker,matrix_rank,rank_synthesis
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from test_matrix_rank import rank_oracle,rat,matrix,unpack

ROOT=Path(__file__).resolve().parents[1]/'examples/linear-system'
SCHEMA=checker.ASSERTION_SCHEMA.read_bytes();ES=checker.EVIDENCE_SCHEMA.read_bytes()
RS=matrix_rank.ASSERTION_SCHEMA.read_bytes();RES=matrix_rank.EVIDENCE_SCHEMA.read_bytes()
FROZEN_PIN='8c47d40b87a53c25a591e25f2edd8d40e2978c2d89752d5be2c91e5a155d0a78'

def raw(obj):return encoded(obj)+b'\n'
def vec(x):return [rat(v) for v in x]
def unvec(x):return [F(v['num'],v['den']) for v in x]
def matvec(a,x):return [sum((F(v)*F(w) for v,w in zip(row,x)),F(0)) for row in a]
def fact_oracle(a,b):
    ra=rank_oracle(a);aug=rank_oracle([list(row)+[b[i]] for i,row in enumerate(a)])
    return 'INCONSISTENT' if ra<aug else 'UNIQUE' if ra==len(a[0]) else 'MULTIPLE_SOLUTIONS'
def run(ar,ev):return checker.verify(ar,SCHEMA,ev,ES,RS,RES)
def fixture(name):
    p=ROOT/(name+'.json');e=ROOT/(name+'-evidence.json');return p.read_bytes(),e.read_bytes() if e.exists() else None

def claim(a,b,mode):return raw({'format':checker.FORMAT,'claim_id':'independent-control','field':'Q','matrix':matrix(a),'rhs':vec(b),'claim':mode})
def evidence(ar,kind,**extra):return raw({'format':checker.EVIDENCE_FORMAT,'assertion_sha256':digest(ar),'kind':kind,**extra})

class LinearSystemTests(unittest.TestCase):
    def test_prefrozen_seventeen_exact_reports(self):
        freeze=(ROOT/'frozen-oracle.json').read_bytes();self.assertEqual(digest(freeze),FROZEN_PIN)
        for c in load_json(freeze)['cases']:
            name=c['case'];ar,ev=fixture(name);self.assertEqual(digest(ar),c['assertion_sha256']);self.assertEqual(None if ev is None else digest(ev),c['evidence_sha256'])
            doc=load_json(ar);a=unpack(doc['matrix']);b=unvec(doc['rhs']);self.assertEqual(rank_oracle(a),c['oracle_rank']);self.assertEqual(rank_oracle([row+[b[i]] for i,row in enumerate(a)]),c['oracle_augmented_rank']);self.assertEqual(fact_oracle(a,b),c['oracle_fact'])
            if ev is not None:
                e=load_json(ev)
                if 'solution' in e:self.assertEqual(vec(matvec(a,unvec(e['solution']))),c['oracle_solution_product'])
                if 'other_solution' in e:self.assertEqual(vec(matvec(a,unvec(e['other_solution']))),c['oracle_other_product'])
                if 'dual' in e:
                    y=unvec(e['dual']);self.assertEqual(vec(matvec(list(zip(*a)),y)),c['oracle_dual_matrix_product']);self.assertEqual(rat(sum(x*y_i for x,y_i in zip(b,y))),c['oracle_dual_rhs_product'])
            result=run(ar,ev);self.assertEqual(result['status'],c['expected_status']);self.assertEqual(raw(result),(ROOT/(name+'-report.json')).read_bytes())
            self.assertEqual(result['claim_established'],result['status']=='ACCEPTED')
            for k in ('scientific_truth_established','producer_authenticated','canonical_promotion_authorized','numerical_conditioning_assessed','full_solution_family_established','solver_completeness_claimed'):self.assertIs(result[k],False)
            if name=='particular-not-unique-proof':self.assertEqual(result['established_fact'],'CONSISTENT');self.assertEqual(result['status'],'INCONCLUSIVE')
            if 'rank_assertion_sha256' in c:
                rank_raw=checker.derive_rank_assertion(ar,SCHEMA,RS);self.assertEqual(rank_raw,(ROOT/(name+'-rank-assertion.json')).read_bytes());self.assertEqual(digest(rank_raw),c['rank_assertion_sha256'])
                rank_ev=raw(load_json(ev)['rank_evidence']);self.assertEqual(digest(rank_ev),c['rank_evidence_sha256']);rank_report=matrix_rank.verify(rank_raw,RS,rank_ev,RES)
                self.assertEqual(digest(raw(rank_report)),result['rank_report_sha256'])
                if name=='resource-rank-not-unique-proof':self.assertEqual(rank_report['certificate_status'],'RESOURCE_LIMIT');self.assertIsNone(result['established_fact'])
                if name=='lower-rank-not-unique-proof':self.assertEqual(rank_report['status'],'REJECTED');self.assertIsNone(result['established_fact'])

    def test_random_particular_and_dual_independent_oracle(self):
        rng=random.Random(652026)
        for i in range(60):
            m,n=rng.randint(1,5),rng.randint(1,5);val=lambda:F(rng.randint(-6,6),rng.randint(1,4));a=[[val() for _ in range(n)] for _ in range(m)];x=[val() for _ in range(n)];b=matvec(a,x)
            self.assertNotEqual(fact_oracle(a,b),'INCONSISTENT');mode=('CONSISTENT','INCONSISTENT','UNIQUE')[i%3];ar=claim(a,b,mode);ev=evidence(ar,'particular_solution',solution=vec(x));out=run(ar,ev)
            self.assertEqual(out['status'],('ACCEPTED','REJECTED','INCONCLUSIVE')[i%3]);self.assertEqual(out['established_fact'],'CONSISTENT');self.assertEqual(out['witness']['matrix_product'],vec(b))
        for i in range(40):
            n=rng.randint(1,5);row=[F(rng.randint(-5,5),rng.randint(1,4)) for _ in range(n)];k=F(rng.choice([-3,-2,1,2]),rng.randint(1,3));a=[row,[k*v for v in row]];b=[F(1,2),k*F(1,2)+1];y=[-k,F(1)]
            self.assertEqual(fact_oracle(a,b),'INCONSISTENT');mode=('CONSISTENT','INCONSISTENT','UNIQUE')[i%3];ar=claim(a,b,mode);ev=evidence(ar,'inconsistency_dual',dual=vec(y));out=run(ar,ev)
            self.assertEqual(out['status'],'ACCEPTED' if mode=='INCONSISTENT' else 'REJECTED');self.assertEqual(out['witness']['dual_matrix_product'],vec([0]*n));self.assertEqual(out['witness']['dual_rhs_product'],rat(1))

    def test_random_two_solutions_and_full_column_rank(self):
        rng=random.Random(652027)
        for i in range(40):
            n=rng.randint(2,5);m=rng.randint(1,5);a0=[[F(rng.randint(-5,5),rng.randint(1,4)) for _ in range(n-1)] for _ in range(m)]
            factors=[F(rng.randint(-3,3),2) for _ in range(n-1)];a=[row+[sum(x*y for x,y in zip(row,factors))] for row in a0];x=[F(rng.randint(-5,5),2) for _ in range(n)];z=[x[j]-factors[j] for j in range(n-1)]+[x[-1]+1];b=matvec(a,x)
            self.assertEqual(matvec(a,z),b);self.assertEqual(fact_oracle(a,b),'MULTIPLE_SOLUTIONS');mode=('CONSISTENT','INCONSISTENT','UNIQUE')[i%3];ar=claim(a,b,mode)
            out=run(ar,evidence(ar,'two_distinct_solutions',solution=vec(x),other_solution=vec(z)));self.assertEqual(out['status'],'ACCEPTED' if mode=='CONSISTENT' else 'REJECTED');self.assertEqual(out['established_fact'],'MULTIPLE_SOLUTIONS')
        for i in range(40):
            n=rng.randint(1,5);m=rng.randint(n,8);rows=sorted(rng.sample(range(m),n));a=[[F(rng.randint(-4,4),rng.randint(1,4)) for _ in range(n)] for _ in range(m)]
            for j,k in enumerate(rows):a[k]=[F(int(q==(n-1-j))) for q in range(n)]
            x=[F(rng.randint(-5,5),2) for _ in range(n)];b=matvec(a,x);self.assertEqual(fact_oracle(a,b),'UNIQUE');mode=('CONSISTENT','INCONSISTENT','UNIQUE')[i%3];ar=claim(a,b,mode)
            rank_raw=checker.derive_rank_assertion(ar,SCHEMA,RS);rank_ev={'format':matrix_rank.EVIDENCE_FORMAT,'assertion_sha256':digest(rank_raw),'rank':n,'minor_rows':rows,'minor_columns':list(range(n)),'left_factor':matrix(a),'right_factor':matrix([[int(j==k) for k in range(n)] for j in range(n)])}
            out=run(ar,evidence(ar,'unique_solution',solution=vec(x),rank_evidence=rank_ev));self.assertEqual(out['status'],'REJECTED' if mode=='INCONSISTENT' else 'ACCEPTED');self.assertEqual(out['established_fact'],'UNIQUE');self.assertEqual(out['rank_verifier_status'],'CERTIFICATE_VALID')

    def test_malformed_nested_evidence_preflight_and_resource(self):
        ar,ev=fixture('unique-overdetermined')
        malformed=[lambda e:e.update(assertion_sha256='0'*64),lambda e:e.update(kind='unknown'),lambda e:e.update(path='/tmp/not-allowed'),lambda e:e['solution'].pop(),
                   lambda e:e['solution'].__setitem__(0,{'num':True,'den':1}),lambda e:e['solution'].__setitem__(0,{'num':2,'den':2}),
                   lambda e:e['rank_evidence'].update(assertion_sha256='0'*64),lambda e:e['rank_evidence'].update(rank=True),
                   lambda e:e['rank_evidence'].update(minor_rows=[0,0]),lambda e:e['rank_evidence']['right_factor'][0].pop()]
        for mutate in malformed:
            e=load_json(ev);e['solution']=[{'num':0,'den':1},{'num':0,'den':1}];mutate(e)
            with patch.object(matrix_rank,'verify',side_effect=AssertionError('malformed nested evidence reached rank checker')),self.assertRaises((ValueError,ValidationError)):
                run(ar,raw(e))
        for mutate in (lambda a:a.update(field='R'),lambda a:a.update(claim='UNKNOWN'),lambda a:a['rhs'].pop(),lambda a:a['matrix'][0].pop(),lambda a:a.update(matrix=[])):
            doc=load_json(ar);mutate(doc);candidate=raw(doc);e=load_json(ev);e['assertion_sha256']=digest(candidate)
            with self.assertRaises((ValueError,ValidationError)):run(candidate,raw(e))
        ar,ev=fixture('particular-consistent')
        with patch.object(matrix_rank,'MAX_OPERATIONS',1):
            out=run(ar,ev);self.assertEqual(out['status'],'INCONCLUSIVE');self.assertIs(out['claim_established'],False);self.assertIsNone(out['witness']);self.assertEqual(out['evidence_status'],'RESOURCE_LIMIT')
        with patch('subprocess.Popen',side_effect=AssertionError('linear system launched process')),patch('pathlib.Path.open',side_effect=AssertionError('pure checker read file')):
            self.assertEqual(run(ar,ev)['status'],'ACCEPTED')

    def test_actual_rank_derivation_and_synthesis_interoperability(self):
        ar,ev=fixture('unique-overdetermined');rank_raw=checker.derive_rank_assertion(ar,SCHEMA,RS);actual=rank_synthesis.synthesize(rank_raw,RS,RES)
        self.assertEqual(actual['status'],'ACCEPTED');self.assertEqual(actual['verified_rank'],2)
        e=load_json(ev);e['rank_evidence']=actual['evidence'];out=run(ar,raw(e));self.assertEqual(out['status'],'ACCEPTED');self.assertEqual(out['established_fact'],'UNIQUE')
        wide,_=fixture('two-solutions-refute-unique')
        with self.assertRaisesRegex(ValueError,'full column rank'):checker.derive_rank_assertion(wide,SCHEMA,RS)
        original=matrix_rank.verify
        def forged(*args):
            result=original(*args);result['verified_rank']=1;return result
        with patch.object(matrix_rank,'verify',side_effect=forged),self.assertRaisesRegex(ValueError,'invariant'):
            run(ar,ev)

    def test_actual_cli_replay_derived_rank_and_repinned_forgery(self):
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):code=checker.main(args);out.flush();data=sink.getvalue()
            out.detach();return code,data
        for name,status in [('unique-overdetermined','ACCEPTED'),('dual-refutes-consistent','REJECTED'),('two-solutions-refute-unique','REJECTED'),('particular-not-unique-proof','INCONCLUSIVE'),('resource-rank-not-unique-proof','INCONCLUSIVE')]:
            ar,ev=fixture(name);ap=ROOT/(name+'.json');ep=ROOT/(name+'-evidence.json');rp=ROOT/(name+'-report.json');report=rp.read_bytes()
            common=[str(ap),'--input-sha256',digest(ar),'--schema-sha256',digest(SCHEMA),'--rank-schema-sha256',digest(RS)]
            args=['verify',*common,'--evidence',str(ep),'--evidence-sha256',digest(ev),'--evidence-schema-sha256',digest(ES),'--rank-evidence-schema-sha256',digest(RES),'--expect-status',status,'--compare-report',str(rp),'--report-sha256',digest(report)]
            self.assertEqual(invoke(args),(0,report))
            if name=='unique-overdetermined':self.assertEqual(invoke(['rank-assertion',*common]),(0,(ROOT/(name+'-rank-assertion.json')).read_bytes()))
            with tempfile.TemporaryDirectory() as work:
                forged=load_json(report);forged['established_fact']='UNIQUE';forged['claim_established']=not forged['claim_established'];p=Path(work)/'forged.json';p.write_bytes(raw(forged));bad=args[:-3]+[str(p),'--report-sha256',digest(p.read_bytes())]
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2)

if __name__=='__main__':unittest.main()
