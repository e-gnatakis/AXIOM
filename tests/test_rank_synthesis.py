"""Independent rank and Cramer oracle; actual in-process synthesis and certificate replay."""
from contextlib import redirect_stdout,redirect_stderr
from fractions import Fraction as F
import io
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError
from axiom import rank_synthesis as producer,matrix_rank as checker
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from test_matrix_rank import rank_oracle,det_oracle,rat,matrix,unpack

ROOT=Path(__file__).resolve().parents[1]
CASE_ROOT=ROOT/'examples/rank-synthesis'
SCHEMA=checker.ASSERTION_SCHEMA.read_bytes();ES=checker.EVIDENCE_SCHEMA.read_bytes()
FROZEN_PIN='a074e86dbd76f8ddbeb9988aa46613e3ee48526c1d120d13812eebfa32ba0c99'

def raw(obj):return encoded(obj)+b'\n'

def cramer(a,I,J):
    B=[[a[i][j] for j in J] for i in I];den=det_oracle(B);r=len(J);u=[[row[j] for j in J] for row in a];v=[]
    for k in range(r):
        x=[]
        for j in range(len(a[0])):
            C=[[a[I[i]][j] if q==k else B[i][q] for q in range(r)] for i in range(r)]
            x.append(det_oracle(C)/den)
        v.append(x)
    return matrix(u),matrix(v),rat(den)


def assertion(a,claim):
    return raw({'format':checker.FORMAT,'claim_id':'independent-random','field':'Q','matrix':matrix(a),'claimed_rank':claim})

class RankSynthesisTests(unittest.TestCase):
    def assert_nonproof(self,report):
        self.assertEqual(report['status'],'INCONCLUSIVE')
        for k in ('verified_rank','evidence','evidence_sha256','verification_report','verification_report_sha256'):self.assertIsNone(report[k])
        self.assertFalse(report['rank_established']);self.assertFalse(report['claim_established'])

    def assert_decisive(self,ar,report,expected_rank):
        e=report['evidence'];er=raw(e);actual=checker.verify(ar,SCHEMA,er,ES)
        self.assertEqual(actual,report['verification_report']);self.assertEqual(digest(er),report['evidence_sha256'])
        self.assertEqual(digest(raw(actual)),report['verification_report_sha256'])
        self.assertEqual(actual['verified_rank'],expected_rank);self.assertEqual(report['verified_rank'],expected_rank)
        self.assertEqual(actual['certificate_status'],'CERTIFICATE_VALID');self.assertEqual(actual['status'],report['status'])
        self.assertTrue(report['rank_established']);self.assertEqual(report['claim_established'],report['status']=='ACCEPTED')
        a=unpack(load_json(ar)['matrix']);I,J=e['minor_rows'],e['minor_columns']
        self.assertEqual(I,sorted(set(I)));self.assertEqual(J,sorted(set(J)));self.assertEqual(len(I),expected_rank);self.assertEqual(len(J),expected_rank)
        u,v,det=cramer(a,I,J);self.assertEqual(e['left_factor'],u);self.assertEqual(e['right_factor'],v);self.assertEqual(actual['minor_determinant'],det)

    def test_prefrozen_eight_exact_reports_and_real_evidence(self):
        freeze=(CASE_ROOT/'frozen-oracle.json').read_bytes();self.assertEqual(digest(freeze),FROZEN_PIN)
        for c in load_json(freeze)['cases']:
            ar=(ROOT/c['assertion']).read_bytes();self.assertEqual(digest(ar),c['assertion_sha256']);a=unpack(load_json(ar)['matrix']);self.assertEqual(rank_oracle(a),c['oracle_rank'])
            report=producer.synthesize(ar,SCHEMA,ES);self.assertEqual(raw(report),(CASE_ROOT/(c['case']+'-report.json')).read_bytes());self.assertEqual(report['status'],c['expected_status'])
            if c['expected_status']=='INCONCLUSIVE':
                self.assert_nonproof(report);self.assertFalse((CASE_ROOT/(c['case']+'-evidence.json')).exists())
                if c['case']=='rank-one-literal-exhaustion':
                    self.assertEqual(report['reason'],'factor_literal_limit');self.assertEqual(c['right_factor'][0][1]['num'],10**18)
                else:self.assertEqual(report['reason'],'elimination_bit_limit')
            else:
                self.assert_decisive(ar,report,c['oracle_rank']);self.assertEqual(raw(report['evidence']),(CASE_ROOT/(c['case']+'-evidence.json')).read_bytes())
                for key in ('minor_rows','minor_columns','left_factor','right_factor'):self.assertEqual(report['evidence'][key],c[key])
                self.assertEqual(report['verification_report']['minor_determinant'],c['oracle_minor_determinant'])
            for k in ('scientific_truth_established','producer_authenticated','canonical_promotion_authorized','numerical_conditioning_assessed','solver_completeness_claimed'):self.assertIs(report[k],False)

    def test_random_independent_rank_and_cramer_factor_oracles(self):
        rng=random.Random(9262026)
        for i in range(120):
            m,n=rng.randint(1,5),rng.randint(1,5);rank=rng.randint(0,min(m,n,4))
            val=lambda:F(rng.randint(-6,6),rng.randint(1,4))
            u=[[val() for _ in range(rank)] for _ in range(m)];v=[[val() for _ in range(n)] for _ in range(rank)]
            a=[[sum((u[x][k]*v[k][y] for k in range(rank)),F(0)) for y in range(n)] for x in range(m)]
            independent=rank_oracle(a);claim=independent if i%2==0 else (independent+1 if independent<min(m,n) else independent-1)
            ar=assertion(a,claim);report=producer.synthesize(ar,SCHEMA,ES)
            self.assertEqual(report['status'],'ACCEPTED' if independent==claim else 'REJECTED')
            self.assert_decisive(ar,report,independent)

    def test_actual_maximum_dimensions_small_exact_full_rank(self):
        a=[[F(i+1,i+2) if j==7-i else F(0) for j in range(8)] for i in range(8)]
        ar=assertion(a,8);report=producer.synthesize(ar,SCHEMA,ES)
        self.assertEqual(report['status'],'ACCEPTED');self.assertEqual(report['verified_rank'],rank_oracle(a))
        e=report['evidence'];self.assertEqual(e['minor_rows'],list(range(8)));self.assertEqual(e['minor_columns'],list(range(8)))
        self.assertEqual(e['left_factor'],matrix(a));self.assertEqual(e['right_factor'],matrix([[int(i==j) for j in range(8)] for i in range(8)]))
        self.assertEqual(checker.verify(ar,SCHEMA,raw(e),ES)['minor_determinant'],{'num':1,'den':9})

    def test_actual_independent_verifier_limit_does_not_publish_candidate(self):
        ar=(CASE_ROOT/'independent-verifier-limit.json').read_bytes();a=unpack(load_json(ar)['matrix']);self.assertEqual(rank_oracle(a),8)
        self.assertTrue(all(abs(row[i])>sum(abs(v) for j,v in enumerate(row) if i!=j) for i,row in enumerate(a)))
        observed=[];original=checker.verify
        def observe(*args):
            result=original(*args);observed.append(result);return result
        with patch.object(checker,'verify',side_effect=observe):report=producer.synthesize(ar,SCHEMA,ES)
        self.assertEqual(len(observed),1);self.assertEqual(observed[0]['certificate_status'],'RESOURCE_LIMIT')
        self.assertEqual(observed[0]['reason'],'intermediate_bit_limit');self.assertEqual(report['reason'],'independent_verifier_inconclusive')
        self.assert_nonproof(report);self.assertEqual(raw(report),(CASE_ROOT/'independent-verifier-limit-report.json').read_bytes())
        self.assertFalse((CASE_ROOT/'independent-verifier-limit-evidence.json').exists())

    def test_independent_verifier_is_mandatory_and_binding_must_match(self):
        ar=(CASE_ROOT/'pivot-swap-nontrivial-factor.json').read_bytes();original=checker.verify
        with patch.object(checker,'verify',wraps=checker.verify) as verifier:
            self.assertEqual(producer.synthesize(ar,SCHEMA,ES)['status'],'ACCEPTED');self.assertEqual(verifier.call_count,1)
        def forged(*args):
            actual=original(*args);actual['verified_rank']=1;return actual
        with patch.object(checker,'verify',side_effect=forged),self.assertRaisesRegex(ValueError,'binding invariant'):
            producer.synthesize(ar,SCHEMA,ES)
        with patch.object(producer,'MAX_OPERATIONS',1):
            result=producer.synthesize(ar,SCHEMA,ES);self.assert_nonproof(result);self.assertEqual(result['reason'],'elimination_operation_limit')
        with patch('subprocess.Popen',side_effect=AssertionError('rank synthesis launched process')),patch('pathlib.Path.open',side_effect=AssertionError('pure synthesis opened file')):
            self.assertEqual(producer.synthesize(ar,SCHEMA,ES)['status'],'ACCEPTED')

    def test_malformed_assertions_fail_closed(self):
        ar=(CASE_ROOT/'pivot-swap-nontrivial-factor.json').read_bytes()
        for mutate in (lambda x:x.update(claimed_rank=9),lambda x:x.update(claimed_rank=True),lambda x:x.update(field='R'),lambda x:x.update(matrix=[]),
                       lambda x:x['matrix'][0].pop(),lambda x:x['matrix'][0].__setitem__(0,{'num':2,'den':2}),lambda x:x.update(path='/tmp/not-allowed')):
            a=load_json(ar);mutate(a)
            with self.assertRaises((ValueError,ValidationError)):producer.synthesize(raw(a),SCHEMA,ES)
        with self.assertRaises(ValueError):producer.synthesize(ar,SCHEMA,b'x'*(checker.MAX_INPUT+1))

    def test_actual_cli_replay_publish_no_overwrite_and_nonproof(self):
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):code=producer.main(args);out.flush();data=sink.getvalue()
            out.detach();return code,data
        for name,status in [('pivot-swap-nontrivial-factor','ACCEPTED'),('pivot-swap-false-rank','REJECTED'),('rank-one-literal-exhaustion','INCONCLUSIVE'),('independent-verifier-limit','INCONCLUSIVE')]:
            ap=CASE_ROOT/(name+'.json');rp=CASE_ROOT/(name+'-report.json');ar=ap.read_bytes();report=rp.read_bytes()
            with tempfile.TemporaryDirectory() as work:
                output=Path(work)/'evidence.json';args=[str(ap),'--input-sha256',digest(ar),'--schema-sha256',digest(SCHEMA),'--evidence-schema-sha256',digest(ES),
                 '--expect-status',status,'--evidence-output',str(output),'--compare-report',str(rp),'--report-sha256',digest(report)]
                self.assertEqual(invoke(args),(0,report))
                if status=='INCONCLUSIVE':self.assertFalse(output.exists())
                else:
                    self.assertEqual(output.read_bytes(),(CASE_ROOT/(name+'-evidence.json')).read_bytes())
                    self.assertEqual(checker.verify(ar,SCHEMA,output.read_bytes(),ES)['status'],status)
                    with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(args)
                    self.assertEqual(exc.exception.code,2);self.assertEqual(output.read_bytes(),(CASE_ROOT/(name+'-evidence.json')).read_bytes())
                forged=load_json(report);forged['verified_rank']=7;candidate=Path(work)/'forged.json';candidate.write_bytes(raw(forged));bad=args[:-3]+[str(candidate),'--report-sha256',digest(candidate.read_bytes())]
                with redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:invoke(bad)
                self.assertEqual(exc.exception.code,2)
                if status=='INCONCLUSIVE':self.assertFalse(output.exists())
                self.assertFalse(any(x.name.startswith('.axiom-evidence-') for x in Path(work).iterdir()))

if __name__=='__main__':unittest.main()
