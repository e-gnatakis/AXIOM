"""Independent exact rank/augmented-rank and row transform oracles, actual evidence replay."""
from contextlib import redirect_stdout,redirect_stderr
from fractions import Fraction as F
import io
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from axiom import system_synthesis as producer,linear_system as checker,matrix_rank,rank_synthesis
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from test_matrix_rank import rank_oracle
from test_linear_system import fact_oracle,claim,matvec,unvec,unpack,vec,raw

ROOT=Path(__file__).resolve().parents[1];CASES=ROOT/'examples/system-synthesis'
SCHEMA=checker.ASSERTION_SCHEMA.read_bytes();ES=checker.EVIDENCE_SCHEMA.read_bytes();RS=matrix_rank.ASSERTION_SCHEMA.read_bytes();RES=matrix_rank.EVIDENCE_SCHEMA.read_bytes()
FROZEN_PIN='150a7d0acb276629ae3a829f1f5893ecf2fdb9fcfa362dc7b476546cbfa402cd'

def synth(ar):return producer.synthesize(ar,SCHEMA,ES,RS,RES)
def recheck(ar,ev):return checker.verify(ar,SCHEMA,ev,ES,RS,RES)

class SystemSynthesisTests(unittest.TestCase):
    def assert_nonproof(self,report):
        self.assertEqual(report['status'],'INCONCLUSIVE');self.assertFalse(report['claim_established'])
        for k in ('established_fact','evidence','evidence_sha256','verification_report','verification_report_sha256'):self.assertIsNone(report[k])

    def assert_decisive(self,ar,report,fact):
        e=report['evidence'];er=raw(e);actual=recheck(ar,er);self.assertEqual(actual,report['verification_report'])
        self.assertEqual(digest(er),report['evidence_sha256']);self.assertEqual(digest(raw(actual)),report['verification_report_sha256']);self.assertEqual(actual['status'],report['status']);self.assertEqual(actual['evidence_status'],'VALID')
        d=load_json(ar);a=unpack(d['matrix']);b=unvec(d['rhs']);kind=e['kind']
        if kind=='inconsistency_dual':
            y=unvec(e['dual']);self.assertEqual(matvec(list(zip(*a)),y),[0]*len(a[0]));self.assertNotEqual(sum(v*w for v,w in zip(b,y)),0);self.assertEqual(fact,'INCONSISTENT')
        else:
            x=unvec(e['solution']);self.assertEqual(matvec(a,x),b);self.assertNotEqual(fact,'INCONSISTENT')
            if kind=='two_distinct_solutions':
                z=unvec(e['other_solution']);self.assertNotEqual(x,z);self.assertEqual(matvec(a,z),b);self.assertEqual(fact,'MULTIPLE_SOLUTIONS')
            if kind=='unique_solution':
                rank_raw=checker.derive_rank_assertion(ar,SCHEMA,RS);rank_report=matrix_rank.verify(rank_raw,RS,raw(e['rank_evidence']),RES)
                self.assertEqual(rank_report['verified_rank'],len(a[0]));self.assertEqual(actual['rank_report_sha256'],digest(raw(rank_report)));self.assertEqual(fact,'UNIQUE')
        self.assertEqual(report['claim_established'],report['status']=='ACCEPTED')
        for k in ('scientific_truth_established','producer_authenticated','canonical_promotion_authorized','numerical_conditioning_assessed','full_solution_family_established','solver_completeness_claimed'):self.assertIs(report[k],False)

    def test_prefrozen_fifteen_exact_reports_and_actual_witnesses(self):
        manifest=(CASES/'frozen-oracle.json').read_bytes();self.assertEqual(digest(manifest),FROZEN_PIN)
        for c in load_json(manifest)['cases']:
            ar=(ROOT/c['assertion']).read_bytes();self.assertEqual(digest(ar),c['assertion_sha256']);d=load_json(ar);a=unpack(d['matrix']);b=unvec(d['rhs']);self.assertEqual(rank_oracle(a),c['oracle_rank']);self.assertEqual(rank_oracle([row+[b[i]] for i,row in enumerate(a)]),c['oracle_augmented_rank']);self.assertEqual(fact_oracle(a,b),c['oracle_fact'])
            report=synth(ar);self.assertEqual(report['status'],c['expected_status']);self.assertEqual(raw(report),(CASES/(c['case']+'-report.json')).read_bytes())
            if c['expected_status']=='INCONCLUSIVE':
                self.assert_nonproof(report);self.assertFalse((CASES/(c['case']+'-evidence.json')).exists())
                if 'literal-exhaustion' in c['case']:self.assertEqual(report['reason'],'witness_literal_limit')
                else:self.assertEqual(report['reason'],'elimination_bit_limit')
            else:
                self.assert_decisive(ar,report,c['oracle_fact']);self.assertEqual(report['evidence']['kind'],c['expected_kind'])
                for key in ('solution','other_solution','dual'):
                    if key in c:self.assertEqual(report['evidence'][key],c[key])
                self.assertEqual(raw(report['evidence']),(CASES/(c['case']+'-evidence.json')).read_bytes())

    def test_random_system_oracle_and_original_row_transform(self):
        rng=random.Random(662026)
        for i in range(160):
            m,n=rng.randint(1,5),rng.randint(1,5);val=lambda:F(rng.randint(-5,5),rng.randint(1,4));a=[[val() for _ in range(n)] for _ in range(m)]
            if i%2==0:b=matvec(a,[val() for _ in range(n)])
            else:b=[val() for _ in range(m)]
            fact=fact_oracle(a,b);mode=('CONSISTENT','INCONSISTENT','UNIQUE')[i%3];ar=claim(a,b,mode)
            work,pivots=producer.reduce_augmented(a,b,m,n,rank_synthesis.Budget());self.assertEqual(len(pivots),rank_oracle(a))
            # Independently multiply each row of E by original A and b, not
            # another execution of the synthesis elimination algorithm.
            for row in work:
                e=row[n+1:];self.assertEqual(matvec(list(zip(*a)),e),row[:n]);self.assertEqual(sum(x*y for x,y in zip(b,e)),row[n])
            out=synth(ar);expected='ACCEPTED' if fact==mode or (mode=='CONSISTENT' and fact!='INCONSISTENT') else 'REJECTED'
            self.assertEqual(out['status'],expected);self.assert_decisive(ar,out,fact)

    def test_maximum_dimensions_small_exact_unique_system(self):
        a=[[F(i+1,i+2) if j==7-i else F(0) for j in range(8)] for i in range(8)]
        x=[F(i-3,2) for i in range(8)];b=matvec(a,x);ar=claim(a,b,'UNIQUE');out=synth(ar)
        self.assertEqual(out['status'],'ACCEPTED');self.assertEqual(out['evidence']['solution'],vec(x));self.assertEqual(out['rank_synthesis_status'],'ACCEPTED')
        self.assert_decisive(ar,out,'UNIQUE')

    def test_actual_nested_rank_gate_limit_no_candidate(self):
        ar=(CASES/'rank-synthesis-gate-limit.json').read_bytes();doc=load_json(ar);a=unpack(doc['matrix']);b=unvec(doc['rhs']);self.assertEqual(fact_oracle(a,b),'UNIQUE')
        self.assertTrue(all(abs(row[i])>sum(abs(v) for j,v in enumerate(row) if i!=j) for i,row in enumerate(a)))
        observed=[];original=rank_synthesis.synthesize
        def observe(*args):
            report=original(*args);observed.append(report);return report
        with patch.object(rank_synthesis,'synthesize',side_effect=observe),patch.object(checker,'verify',side_effect=AssertionError('unverified rank candidate reached system checker')):
            out=synth(ar)
        self.assertEqual(len(observed),1);self.assertEqual(observed[0]['status'],'INCONCLUSIVE');self.assertEqual(observed[0]['reason'],'independent_verifier_inconclusive')
        self.assertEqual(out['reason'],'independent_rank_synthesis_inconclusive');self.assertEqual(out['elimination_operations'],1508);self.assert_nonproof(out)
        self.assertEqual(raw(out),(CASES/'rank-synthesis-gate-limit-report.json').read_bytes())
        self.assertFalse((CASES/'rank-synthesis-gate-limit-evidence.json').exists())

    def test_mandatory_independent_system_checker_and_limits(self):
        ar=(ROOT/'examples/linear-system/particular-consistent.json').read_bytes();original=checker.verify
        with patch.object(checker,'verify',wraps=checker.verify) as verifier:
            self.assertEqual(synth(ar)['status'],'ACCEPTED');self.assertEqual(verifier.call_count,1)
        def forged(*args):
            report=original(*args);report['established_fact']='UNIQUE';return report
        with patch.object(checker,'verify',side_effect=forged),self.assertRaisesRegex(ValueError,'binding invariant'):
            synth(ar)
        with patch.object(matrix_rank,'MAX_OPERATIONS',1):
            out=synth(ar);self.assert_nonproof(out);self.assertEqual(out['reason'],'independent_system_verifier_inconclusive')
        with patch.object(rank_synthesis,'MAX_OPERATIONS',1):
            out=synth(ar);self.assert_nonproof(out);self.assertEqual(out['reason'],'elimination_operation_limit')
        with patch('subprocess.Popen',side_effect=AssertionError('system synthesis launched process')),patch('pathlib.Path.open',side_effect=AssertionError('pure synthesis opened file')):
            self.assertEqual(synth(ar)['status'],'ACCEPTED')

    def test_malformed_assertion_and_size(self):
        ar=(ROOT/'examples/linear-system/unique-overdetermined.json').read_bytes()
        for mutate in (lambda d:d.update(field='R'),lambda d:d.update(claim='UNKNOWN'),lambda d:d.update(matrix=[]),lambda d:d['rhs'].pop(),
                       lambda d:d['matrix'][0].pop(),lambda d:d['matrix'][0].__setitem__(0,{'num':2,'den':2}),lambda d:d.update(path='/tmp/not-allowed')):
            d=load_json(ar);mutate(d)
            with self.assertRaises((ValueError,ValidationError)):synth(raw(d))
        with self.assertRaises(ValueError):producer.synthesize(ar,SCHEMA,b'x'*(checker.MAX_INPUT+1),RS,RES)

    def test_actual_cli_replay_publish_no_overwrite_and_nonproof(self):
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):code=producer.main(args);out.flush();data=sink.getvalue()
            out.detach();return code,data
        for name,ap,status in [('unique-overdetermined',ROOT/'examples/linear-system/unique-overdetermined.json','ACCEPTED'),('dual-refutes-consistent',ROOT/'examples/linear-system/dual-refutes-consistent.json','REJECTED'),('two-solutions-refute-unique',ROOT/'examples/linear-system/two-solutions-refute-unique.json','REJECTED'),('particular-literal-exhaustion',CASES/'particular-literal-exhaustion.json','INCONCLUSIVE'),('rank-synthesis-gate-limit',CASES/'rank-synthesis-gate-limit.json','INCONCLUSIVE')]:
            ar=ap.read_bytes();rp=CASES/(name+'-report.json');report=rp.read_bytes()
            with tempfile.TemporaryDirectory() as work:
                output=Path(work)/'evidence.json';args=[str(ap),'--input-sha256',digest(ar),'--schema-sha256',digest(SCHEMA),'--evidence-schema-sha256',digest(ES),'--rank-schema-sha256',digest(RS),'--rank-evidence-schema-sha256',digest(RES),'--expect-status',status,'--evidence-output',str(output),'--compare-report',str(rp),'--report-sha256',digest(report)]
                self.assertEqual(invoke(args),(0,report))
                if status=='INCONCLUSIVE':self.assertFalse(output.exists())
                else:
                    self.assertEqual(output.read_bytes(),(CASES/(name+'-evidence.json')).read_bytes());self.assertEqual(recheck(ar,output.read_bytes())['status'],status)
                    with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(args)
                    self.assertEqual(exc.exception.code,2);self.assertEqual(output.read_bytes(),(CASES/(name+'-evidence.json')).read_bytes())
                forged=load_json(report);forged['claim_established']=not forged['claim_established'];p=Path(work)/'forged.json';p.write_bytes(raw(forged));bad=args[:-3]+[str(p),'--report-sha256',digest(p.read_bytes())]
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2)
                if status=='INCONCLUSIVE':self.assertFalse(output.exists())
                self.assertFalse(any(x.name.startswith('.axiom-evidence-') for x in Path(work).iterdir()))

if __name__=='__main__':unittest.main()
