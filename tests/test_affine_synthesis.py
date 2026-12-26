"""Independent exact solution-family oracle and atomic decisive synthesis bundle replay."""
from contextlib import redirect_stdout,redirect_stderr
from fractions import Fraction as F
import io
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from axiom import affine_synthesis as producer,affine_basis,linear_system,matrix_rank,rank_synthesis
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from test_affine_basis import oracle,rank,product
from test_linear_system import fact_oracle,claim,matvec,unvec,unpack,vec,raw

ROOT=Path(__file__).resolve().parents[1];CASES=ROOT/'examples/affine-synthesis'
SCHEMAS=[p.read_bytes() for p in (linear_system.ASSERTION_SCHEMA,linear_system.EVIDENCE_SCHEMA,affine_basis.ASSERTION_SCHEMA,affine_basis.EVIDENCE_SCHEMA,matrix_rank.ASSERTION_SCHEMA,matrix_rank.EVIDENCE_SCHEMA)]
S,SE,BS,BE,RS,RE=SCHEMAS
FROZEN_PIN='602da69a6a0999d03079b10a2b3550ecc4625018b9dcdbfbcc0d58567ceb326b'

def synth(source):return producer.synthesize(source,*SCHEMAS)

def expected_source(claim,fact):return 'ACCEPTED' if claim==fact or claim=='CONSISTENT' and fact!='INCONSISTENT' else 'REJECTED'

class AffineSynthesisTests(unittest.TestCase):
    def assert_nonproof(self,report):
        self.assertEqual(report['status'],'INCONCLUSIVE');self.assertEqual(report['source_claim_status'],'INCONCLUSIVE');self.assertFalse(report['source_claim_established'])
        self.assertFalse(report['full_solution_family_established']);self.assertIsNone(report['established_system_fact']);self.assertIsNone(report['basis_applicable'])
        for k in producer.ARTIFACT_FIELDS:self.assertIsNone(report[k])

    def assert_decisive(self,source,report,fact):
        doc=load_json(source);a=unpack(doc['matrix']);b=unvec(doc['rhs']);self.assertEqual(report['source_sha256'],digest(source));self.assertEqual(report['source_claim'],doc['claim']);self.assertEqual(report['source_claim_status'],expected_source(doc['claim'],fact));self.assertEqual(report['source_claim_established'],report['source_claim_status']=='ACCEPTED');self.assertEqual(report['established_system_fact'],fact)
        if fact=='INCONSISTENT':
            self.assertEqual(report['status'],'INCONSISTENT_VERIFIED');self.assertIs(report['basis_applicable'],False);self.assertFalse(report['full_solution_family_established'])
            for k in producer.ARTIFACT_FIELDS[:6]:self.assertIsNone(report[k])
            e=report['inconsistency_evidence'];er=raw(e);actual=linear_system.verify(source,S,er,SE,RS,RE);self.assertEqual(actual,report['inconsistency_verification_report']);self.assertEqual(digest(er),report['inconsistency_evidence_sha256']);self.assertEqual(digest(raw(actual)),report['inconsistency_verification_report_sha256']);self.assertEqual(actual['established_fact'],'INCONSISTENT')
            y=unvec(e['dual']);self.assertEqual(matvec(list(zip(*a)),y),[0]*len(a[0]));self.assertNotEqual(sum(v*w for v,w in zip(b,y)),0)
        else:
            self.assertEqual(report['status'],'BASIS_VERIFIED');self.assertIs(report['basis_applicable'],True);self.assertTrue(report['full_solution_family_established'])
            for k in producer.ARTIFACT_FIELDS[6:]:self.assertIsNone(report[k])
            d=report['basis_assertion'];ar=raw(d);er=raw(report['basis_evidence']);self.assertEqual(d['claim_id'],'generated-affine-basis-'+digest(source));self.assertEqual(d['matrix'],doc['matrix']);self.assertEqual(d['rhs'],doc['rhs']);self.assertEqual(digest(ar),report['basis_assertion_sha256']);self.assertEqual(digest(er),report['basis_evidence_sha256'])
            actual=affine_basis.verify(ar,BS,er,BE,RS,RE);self.assertEqual(actual,report['basis_verification_report']);self.assertEqual(digest(raw(actual)),report['basis_verification_report_sha256']);self.assertEqual(actual['status'],'ACCEPTED');self.assertTrue(actual['full_solution_family_established'])
            x=unvec(d['particular']);N=unpack(d['nullspace_basis']);self.assertTrue(oracle(a,b,x,N));self.assertEqual(rank(N),len(a[0])-rank(a));self.assertEqual(fact,'UNIQUE' if len(N[0])==0 else 'MULTIPLE_SOLUTIONS')
        for k in ('scientific_truth_established','producer_authenticated','canonical_promotion_authorized','numerical_conditioning_assessed','solver_completeness_claimed'):self.assertIs(report[k],False)

    def test_prefrozen_eighteen_exact_reports_and_source_dispositions(self):
        manifest=(CASES/'frozen-oracle.json').read_bytes();self.assertEqual(digest(manifest),FROZEN_PIN)
        for c in load_json(manifest)['cases']:
            source=(ROOT/c['source']).read_bytes();d=load_json(source);a=unpack(d['matrix']);b=unvec(d['rhs']);self.assertEqual(digest(source),c['source_sha256']);self.assertEqual(rank(a),c['oracle_rank_a']);self.assertEqual(rank([row+[b[i]] for i,row in enumerate(a)]),c['oracle_rank_augmented']);self.assertEqual(fact_oracle(a,b),c['oracle_fact'])
            report=synth(source);self.assertEqual(report['status'],c['expected_family_status']);self.assertEqual(report['source_claim_status'],c['expected_source_claim_status']);self.assertEqual(raw(report),(CASES/(c['case']+'-report.json')).read_bytes())
            if report['status']=='INCONCLUSIVE':
                self.assert_nonproof(report);self.assertFalse((CASES/(c['case']+'-basis-evidence.json')).exists());self.assertFalse((CASES/(c['case']+'-inconsistency-evidence.json')).exists())
                if 'literal-exhaustion' in c['case']:self.assertEqual(report['reason'],'witness_literal_limit')
                if c['case']=='actual-rank-gate-limit':self.assertEqual(report['reason'],'independent_rank_a_synthesis_not_verified');self.assertEqual(report['rank_a_synthesis_reason'],'independent_verifier_inconclusive')
            else:
                self.assert_decisive(source,report,c['oracle_fact'])
                if report['status']=='BASIS_VERIFIED':
                    self.assertEqual(report['basis_assertion_sha256'],c['expected_generated_assertion_sha256']);self.assertEqual(raw(report['basis_assertion']),(CASES/(c['case']+'-basis-assertion.json')).read_bytes());self.assertEqual(raw(report['basis_evidence']),(CASES/(c['case']+'-basis-evidence.json')).read_bytes())
                    self.assertEqual(report['basis_assertion']['particular'],c['particular']);self.assertEqual(report['basis_assertion']['nullspace_basis'],c['nullspace_basis'])
                else:
                    self.assertEqual(report['inconsistency_evidence']['dual'],c['dual']);self.assertEqual(raw(report['inconsistency_evidence']),(CASES/(c['case']+'-inconsistency-evidence.json')).read_bytes())

    def test_random_original_system_oracle_and_complete_basis(self):
        rng=random.Random(682026)
        for i in range(140):
            m,n=rng.randint(1,5),rng.randint(1,5);val=lambda:F(rng.randint(-5,5),rng.randint(1,4));a=[[val() for _ in range(n)] for _ in range(m)]
            if i%2==0:b=matvec(a,[val() for _ in range(n)])
            else:b=[val() for _ in range(m)]
            fact=fact_oracle(a,b);source=claim(a,b,('CONSISTENT','INCONSISTENT','UNIQUE')[i%3]);out=synth(source);self.assert_decisive(source,out,fact)

    def test_actual_rank_a_gate_and_rank_n_gate_no_partial_bundle(self):
        source=(ROOT/'examples/system-synthesis/rank-synthesis-gate-limit.json').read_bytes();observed=[];original=rank_synthesis.synthesize
        def observe(*args):
            result=original(*args);observed.append(result);return result
        with patch.object(rank_synthesis,'synthesize',side_effect=observe),patch.object(affine_basis,'verify',side_effect=AssertionError('unverified rank candidate reached whole family verifier')):
            out=synth(source)
        self.assertEqual(len(observed),1);self.assertEqual(observed[0]['reason'],'independent_verifier_inconclusive');self.assert_nonproof(out)
        source=(CASES/'nullity-two.json').read_bytes();calls=[]
        def stop_n(rr,*args):
            actual=original(rr,*args);calls.append(actual)
            if len(calls)==2:return {'status':'INCONCLUSIVE','reason':'synthetic_rank_n_nonproof'}
            return actual
        with patch.object(rank_synthesis,'synthesize',side_effect=stop_n),patch.object(affine_basis,'verify',side_effect=AssertionError('missing rank N gate reached final verifier')):
            out=synth(source)
        self.assertEqual(len(calls),2);self.assertEqual(out['rank_a_synthesis_status'],'ACCEPTED');self.assertEqual(out['reason'],'independent_rank_n_synthesis_not_verified');self.assert_nonproof(out)

    def test_independent_family_and_inconsistency_verifiers_mandatory(self):
        source=(CASES/'nullity-two.json').read_bytes();original=affine_basis.verify
        with patch.object(affine_basis,'verify',wraps=original) as verifier:
            self.assertEqual(synth(source)['status'],'BASIS_VERIFIED');verifier.assert_called_once()
        def unproved(*args):
            result=original(*args);result['status']='INCONCLUSIVE';result['full_solution_family_established']=False;return result
        with patch.object(affine_basis,'verify',side_effect=unproved):out=synth(source)
        self.assert_nonproof(out);self.assertEqual(out['reason'],'independent_basis_verifier_not_accepted')
        def forged(*args):
            result=original(*args);result['basis_columns']=1;return result
        with patch.object(affine_basis,'verify',side_effect=forged),self.assertRaisesRegex(ValueError,'binding invariant'):synth(source)
        source=(ROOT/'examples/linear-system/dual-inconsistent.json').read_bytes()
        with patch.object(linear_system,'verify',wraps=linear_system.verify) as verifier:
            self.assertEqual(synth(source)['status'],'INCONSISTENT_VERIFIED');verifier.assert_called_once()
        with patch.object(matrix_rank,'MAX_OPERATIONS',1):out=synth(source)
        self.assert_nonproof(out);self.assertEqual(out['reason'],'independent_inconsistency_verifier_inconclusive')
        with patch.object(rank_synthesis,'MAX_OPERATIONS',1):out=synth(source)
        self.assert_nonproof(out);self.assertEqual(out['reason'],'elimination_operation_limit')
        with patch('subprocess.Popen',side_effect=AssertionError('affine synthesis launched process')),patch('pathlib.Path.open',side_effect=AssertionError('pure synthesis opened file')):
            self.assertEqual(synth(source)['status'],'INCONSISTENT_VERIFIED')

    def test_source_identity_and_actual_maximum_dimensions(self):
        n=8;I=[[F(int(i==j)) for j in range(n)] for i in range(n)];zero=[[F(0)]*n for _ in range(n)]
        for a,b,fact in ((I,[F(i-3,2) for i in range(n)],'UNIQUE'),(zero,[F(0)]*n,'MULTIPLE_SOLUTIONS')):
            source=claim(a,b,'UNIQUE');out=synth(source);self.assert_decisive(source,out,fact)
            self.assertEqual(len(out['basis_assertion']['nullspace_basis'][0]),0 if fact=='UNIQUE' else n)
        a=(ROOT/'examples/linear-system/unique-overdetermined.json').read_bytes();b=load_json(a);b['claim']='INCONSISTENT';b=raw(b);x=synth(a);y=synth(b)
        self.assertNotEqual(x['basis_assertion_sha256'],y['basis_assertion_sha256']);self.assertEqual(x['basis_assertion']['matrix'],y['basis_assertion']['matrix']);self.assertEqual(x['basis_assertion']['rhs'],y['basis_assertion']['rhs']);self.assertEqual(y['source_claim_status'],'REJECTED')
        with self.assertRaises((ValueError,ValidationError)):
            affine_basis.verify(raw(y['basis_assertion']),BS,raw(x['basis_evidence']),BE,RS,RE)

    def test_malformed_source_and_size(self):
        source=(CASES/'nullity-two.json').read_bytes()
        for mutate in (lambda d:d.update(field='R'),lambda d:d.update(claim='UNKNOWN'),lambda d:d.update(matrix=[]),lambda d:d['rhs'].pop(),
                       lambda d:d['matrix'][0].pop(),lambda d:d['matrix'][0].__setitem__(0,{'num':2,'den':2}),lambda d:d.update(path='/tmp/not-allowed')):
            d=load_json(source);mutate(d)
            with self.assertRaises((ValueError,ValidationError)):synth(raw(d))
        with self.assertRaises(ValueError):producer.synthesize(source,S,SE,b'x'*(linear_system.MAX_INPUT+1),BE,RS,RE)

    def test_actual_cli_atomic_bundle_replay_and_original_expectation(self):
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):code=producer.main(args);out.flush();data=sink.getvalue()
            out.detach();return code,data
        for name,sp,status,original in [('nullity-two',CASES/'nullity-two.json','BASIS_VERIFIED','ACCEPTED'),('nullity-two-refutes-unique',CASES/'nullity-two-refutes-unique.json','BASIS_VERIFIED','REJECTED'),('dual-refutes-consistent',ROOT/'examples/linear-system/dual-refutes-consistent.json','INCONSISTENT_VERIFIED','REJECTED'),('basis-literal-exhaustion',CASES/'basis-literal-exhaustion.json','INCONCLUSIVE','INCONCLUSIVE')]:
            source=sp.read_bytes();rp=CASES/(name+'-report.json');report=rp.read_bytes()
            with tempfile.TemporaryDirectory() as work:
                bundle=Path(work)/'bundle.json';args=[str(sp),'--input-sha256',digest(source),'--schema-sha256',digest(S),'--system-evidence-schema-sha256',digest(SE),'--basis-schema-sha256',digest(BS),'--basis-evidence-schema-sha256',digest(BE),'--rank-schema-sha256',digest(RS),'--rank-evidence-schema-sha256',digest(RE),'--expect-status',status,'--expect-source-status',original,'--bundle-output',str(bundle),'--compare-report',str(rp),'--report-sha256',digest(report)]
                self.assertEqual(invoke(args),(0,report))
                if status=='INCONCLUSIVE':self.assertFalse(bundle.exists())
                else:
                    self.assertEqual(bundle.read_bytes(),report);self.assert_decisive(source,load_json(bundle.read_bytes()),fact_oracle(unpack(load_json(source)['matrix']),unvec(load_json(source)['rhs'])))
                    with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(args)
                    self.assertEqual(exc.exception.code,2);self.assertEqual(bundle.read_bytes(),report)
                failed=Path(work)/'not-published.json';bad=args.copy();bad[bad.index('--bundle-output')+1]=str(failed);bad[bad.index('--expect-source-status')+1]='REJECTED' if original!='REJECTED' else 'ACCEPTED'
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2);self.assertFalse(failed.exists())
                forged=load_json(report);forged['source_claim_established']=not forged['source_claim_established'];p=Path(work)/'forged.json';p.write_bytes(raw(forged));bad=args[:-3]+[str(p),'--report-sha256',digest(p.read_bytes())];bad[bad.index('--bundle-output')+1]=str(failed)
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2);self.assertFalse(failed.exists());self.assertFalse(any(x.name.startswith('.axiom-evidence-') for x in Path(work).iterdir()))

if __name__=='__main__':unittest.main()
