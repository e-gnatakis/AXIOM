"""Independent original-source bundle replay, actual alternative proofs and coordinated forgery controls."""
from contextlib import redirect_stdout,redirect_stderr
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from axiom import affine_bundle as checker,affine_basis,linear_system,matrix_rank,affine_synthesis,rank_synthesis,system_synthesis
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from test_linear_system import fact_oracle,unvec,unpack

ROOT=Path(__file__).resolve().parents[1];CASES=ROOT/'examples/affine-bundle';OLD=ROOT/'examples/affine-synthesis'
SCHEMAS=[p.read_bytes() for p in (linear_system.ASSERTION_SCHEMA,linear_system.EVIDENCE_SCHEMA,affine_basis.ASSERTION_SCHEMA,affine_basis.EVIDENCE_SCHEMA,matrix_rank.ASSERTION_SCHEMA,matrix_rank.EVIDENCE_SCHEMA)]
S,SE,BS,BE,RS,RE=SCHEMAS
FROZEN_PIN='806066d445f44250b6b87ea31d3567918d5bc26b9b6a661a539a969223e92bd9'

def raw(obj):return encoded(obj)+b'\n'
def run(source,bundle):return checker.verify(source,bundle,*SCHEMAS)
def repin(bundle,field,value):bundle[field]=value;bundle[field+'_sha256']=digest(raw(value))

class AffineBundleTests(unittest.TestCase):
    def test_prefrozen_original_and_alternate_bundle_actual_proof_replay(self):
        manifest=(CASES/'frozen-oracle.json').read_bytes();self.assertEqual(digest(manifest),FROZEN_PIN)
        for c in load_json(manifest)['cases']:
            source=(ROOT/c['source']).read_bytes();bundle=(ROOT/c['bundle']).read_bytes();self.assertEqual(digest(source),c['source_sha256']);self.assertEqual(digest(bundle),c['bundle_sha256'])
            doc=load_json(source);fact=fact_oracle(unpack(doc['matrix']),unvec(doc['rhs']));d=load_json(bundle)
            if c['expected_verification']!='VERIFIED':
                if 'native_verification_report_sha256' in c:
                    # Coordinated wrong-source controls really carry a valid
                    # native proof for another assertion, not random corrupt data.
                    proof=affine_basis.verify(raw(d['basis_assertion']),BS,raw(d['basis_evidence']),BE,RS,RE)
                    self.assertEqual(proof['status'],'ACCEPTED');self.assertEqual(digest(raw(proof)),c['native_verification_report_sha256'])
                with patch.object(affine_basis,'verify',side_effect=AssertionError('wrong source reached native')),patch.object(linear_system,'verify',side_effect=AssertionError('nonproof reached native')),self.assertRaises(ValueError):
                    run(source,bundle)
                self.assertFalse((CASES/(c['case']+'-verification.json')).exists())
                continue
            out=run(source,bundle);self.assertEqual(raw(out),(CASES/(c['case']+'-verification.json')).read_bytes());self.assertEqual(out['status'],'VERIFIED_DECISIVE_BUNDLE');self.assertEqual(out['bundle_kind'],c['family_status']);self.assertEqual(out['source_claim_status'],c['source_claim_status']);self.assertEqual(out['native_verification_report_sha256'],c['native_verification_report_sha256']);self.assertEqual(out['established_system_fact'],fact)
            self.assertTrue(out['original_source_binding_verified']);self.assertTrue(out['native_report_byte_match']);self.assertEqual(out['full_solution_family_established'],c['family_status']=='BASIS_VERIFIED')
            for k in ('producer_execution_replayed','producer_authenticated','scientific_truth_established','canonical_promotion_authorized','numerical_conditioning_assessed','solver_completeness_claimed'):self.assertIs(out[k],False)
            self.assertEqual(out['source_sha256'],digest(source));self.assertEqual(out['bundle_sha256'],digest(bundle))

    def test_no_synthesis_execution_or_file_reads_in_pure_verifier(self):
        source=(OLD/'nullity-two.json').read_bytes();bundle=(CASES/'alternate-valid-basis.json').read_bytes()
        dual=(ROOT/'examples/linear-system/dual-inconsistent.json').read_bytes();dual_bundle=(OLD/'dual-inconsistent-report.json').read_bytes()
        with patch.object(affine_synthesis,'synthesize',side_effect=AssertionError('producer replayed')),patch.object(rank_synthesis,'synthesize',side_effect=AssertionError('rank producer replayed')),patch.object(system_synthesis,'reduce_augmented',side_effect=AssertionError('elimination replayed')),patch('pathlib.Path.open',side_effect=AssertionError('pure verifier read file')),patch('builtins.open',side_effect=AssertionError('pure verifier opened file')),patch('subprocess.Popen',side_effect=AssertionError('verifier launched process')):
            self.assertTrue(run(source,bundle)['full_solution_family_established']);self.assertEqual(run(dual,dual_bundle)['established_system_fact'],'INCONSISTENT')
        # Unauthenticated producer stats may vary on a legitimate alternate
        # proof: they do not prove execution or control the native decision.
        changed=load_json(bundle);changed['elimination_operations']=8192
        out=run(source,raw(changed));self.assertEqual(out['source_claim_status'],'ACCEPTED');self.assertFalse(out['producer_execution_replayed']);self.assertFalse(out['producer_authenticated'])

    def test_coordinated_repinned_forged_native_report_and_actual_invalid_certificate(self):
        source=(OLD/'nullity-two.json').read_bytes();bundle=(OLD/'nullity-two-report.json').read_bytes();d=load_json(bundle)
        saved=d['basis_verification_report'];saved['full_solution_family_established']=False;repin(d,'basis_verification_report',saved)
        with self.assertRaisesRegex(ValueError,'saved affine proof differs'):run(source,raw(d))
        d=load_json(bundle);ev=d['basis_evidence'];ev['rank_n_evidence']['right_factor'][0][0]={'num':2,'den':1};repin(d,'basis_evidence',ev)
        actual=affine_basis.verify(raw(d['basis_assertion']),BS,raw(ev),BE,RS,RE);self.assertEqual(actual['status'],'INCONCLUSIVE');repin(d,'basis_verification_report',actual)
        # Every embedded artifact has the exact new valid hash and native
        # report matches actual nonproof. Decisive outer claim still fails.
        with self.assertRaisesRegex(ValueError,'saved affine proof differs'):run(source,raw(d))
        dual_source=(ROOT/'examples/linear-system/dual-inconsistent.json').read_bytes();d=load_json((OLD/'dual-inconsistent-report.json').read_bytes());e=d['inconsistency_evidence'];e['dual'][0]={'num':0,'den':1};repin(d,'inconsistency_evidence',e)
        actual=linear_system.verify(dual_source,S,raw(e),SE,RS,RE);self.assertEqual(actual['status'],'INCONCLUSIVE');repin(d,'inconsistency_verification_report',actual)
        with self.assertRaisesRegex(ValueError,'saved inconsistency proof differs'):run(dual_source,raw(d))
        # Even a previously valid bundle is not accepted if today's actual
        # verifier cannot finish under its resource budget.
        with patch.object(matrix_rank,'MAX_OPERATIONS',1),self.assertRaisesRegex(ValueError,'saved affine proof differs'):run(source,bundle)

    def test_outer_metadata_partial_and_source_repin_rejected(self):
        source=(OLD/'nullity-two.json').read_bytes();bundle=(OLD/'nullity-two-report.json').read_bytes()
        mutations=[lambda d:d.pop('basis_evidence'),lambda d:d.update(basis_evidence=None),lambda d:d.update(basis_assertion_sha256='0'*64),
                   lambda d:d.update(basis_verification_report_sha256='0'*64),lambda d:d.update(source_sha256='0'*64),lambda d:d.update(source_schema_sha256='0'*64),
                   lambda d:d.update(basis_schema_sha256='0'*64),lambda d:d.update(rank_evidence_schema_sha256='0'*64),lambda d:d.update(source_claim_id='other'),
                   lambda d:d.update(source_claim_status='REJECTED',source_claim_established=False),lambda d:d.update(established_system_fact='UNIQUE'),
                   lambda d:d.update(source_claim_established=1),lambda d:d.update(shape=[3.0,4]),lambda d:d.update(elimination_operations=True),
                   lambda d:d.update(elimination_operations=8193),lambda d:d.update(producer_authenticated=True),lambda d:d.update(scientific_truth_established=True),
                   lambda d:d.update(full_solution_family_established=False),lambda d:d.update(inconsistency_evidence={}),lambda d:d.update(rank_n_synthesis_status=None),
                   lambda d:d.update(reason='fake'),lambda d:d.update(status='INCONCLUSIVE'),lambda d:d.update(path='/tmp/not-allowed')]
        for mutate in mutations:
            d=load_json(bundle);mutate(d)
            with self.assertRaises((ValueError,ValidationError)):run(source,raw(d))
        with self.assertRaisesRegex(ValueError,'noncanonical'):run(source,bundle+b'\n')
        mutated=source+b'\n';d=load_json(bundle);d['source_sha256']=digest(mutated)
        with self.assertRaisesRegex(ValueError,'differs from pinned original'):run(mutated,raw(d))
        with self.assertRaises(ValueError):run(source,b'x'*(checker.MAX_BUNDLE+1))

    def test_actual_cli_replay_and_expected_outcome_no_write(self):
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):code=checker.main(args);out.flush();data=sink.getvalue()
            out.detach();return code,data
        for name,sp,bp,kind,st in [('nullity-two-refutes-unique',OLD/'nullity-two-refutes-unique.json',OLD/'nullity-two-refutes-unique-report.json','BASIS_VERIFIED','REJECTED'),('alternate-valid-basis',OLD/'nullity-two.json',CASES/'alternate-valid-basis.json','BASIS_VERIFIED','ACCEPTED'),('dual-inconsistent',ROOT/'examples/linear-system/dual-inconsistent.json',OLD/'dual-inconsistent-report.json','INCONSISTENT_VERIFIED','ACCEPTED')]:
            source=sp.read_bytes();bundle=bp.read_bytes();rp=CASES/(name+'-verification.json');report=rp.read_bytes()
            args=[str(sp),str(bp),'--input-sha256',digest(source),'--bundle-sha256',digest(bundle),'--schema-sha256',digest(S),'--system-evidence-schema-sha256',digest(SE),'--basis-schema-sha256',digest(BS),'--basis-evidence-schema-sha256',digest(BE),'--rank-schema-sha256',digest(RS),'--rank-evidence-schema-sha256',digest(RE),'--expect-family-status',kind,'--expect-source-status',st,'--compare-report',str(rp),'--report-sha256',digest(report)]
            self.assertEqual(invoke(args),(0,report))
            for field,value in (('--input-sha256','0'*64),('--bundle-sha256','0'*64),('--expect-source-status','ACCEPTED' if st=='REJECTED' else 'REJECTED')):
                bad=args.copy();bad[bad.index(field)+1]=value
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2)
            with tempfile.TemporaryDirectory() as work:
                forged=load_json(report);forged['producer_execution_replayed']=True;p=Path(work)/'forged.json';p.write_bytes(raw(forged));bad=args[:-3]+[str(p),'--report-sha256',digest(p.read_bytes())]
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2);self.assertEqual(list(Path(work).iterdir()),[p])

if __name__=='__main__':unittest.main()
