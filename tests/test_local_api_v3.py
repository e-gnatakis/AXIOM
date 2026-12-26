"""Frozen public mappings and native bytes; real loopback, no subprocess."""
import base64
import csv
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from axiom import annual_claim, palmer_claim
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.local_api import (client_source_capabilities, client_verify_source, local_source_request,
                             verify_source_request)
from test_local_api import TOKEN, serve, post, raw_response, parse_response
from test_local_api_v2 import CASES as V2_CASES, cert_request, post_v2

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'examples/local-source-api/source-provenance.json'
CASES = load_json(MANIFEST.read_bytes())['cases']
NATIVE_PINS = ['4a397fd26dcba74ac8779e95260d7a98bed456b41d9cc84db4139cafe9f2f129',
               '4380acf2b4ae5117416453de303152fe81e9160bdd8063931be4ffa9d6944f9f',
               '27b1826dc4ec56ed7a478092a1e184e5e9870bf407d09ca6d9425a884a2a53ac',
               '207fb6cbaced60be71b0a22c4dead3d3d330ad3b176b7b187196dbc9ada74234',
               '9a47af6c8a32d794ac2aca765de76f541ba33ebf9a13bfbfdbf2c1096a0a06de',
               '57afe51448d98c200e6487f7c98539e2c3052deef56370cb7110950a8e01e69e']
V2_PINS = ['a6e8e8abf134af2ebd09658f36a63b173fb9ecc0c037d693e5ea9cb6dab95a08',
           'abe6f025cbdb16dbacb8503edbddb9059fd62cfae84cfb801e495f4b992f7351',
           'c0b0ea5c5a79d71a775d98ca1e2e0eae189ea38bd5319eb2bc1ac4c4128d22e0',
           '5cbc64019c0066205c3c125e19fc0fcee90903aca51822d907fe3cf24711ae87',
           '52a4553e506788d4368c4ed7b5aad60880b2d8306481d965f6a1a5a3390eda09']

def req(case):
    pins={k:v for k,v in case.items() if k.endswith('_sha256') and k!='report_sha256'}
    return local_source_request(SimpleNamespace(**pins, method=case['method'], expect_status=case['status'],
                                              **{k: ROOT/case[k] for k in ('mapping','source','assertion')}))

def repin(request, name, raw):
    request[name+'_b64']=base64.b64encode(raw).decode('ascii')
    request[name+'_sha256']=digest(raw)

def post_v3(port, body, extra=b'', token=TOKEN):
    return post(port, body, extra=extra, token=token).replace(b'POST /v1/verify HTTP/1.1',b'POST /v3/verify HTTP/1.1',1)

class SourceAPITests(unittest.TestCase):
    def test_six_native_frozen_and_actual_loopback(self):
        expected_values=[53878,53878,{'num':49250,'den':73},{'num':7000,'den':17},
                         {'num':2848425,'den':3538},{'num':2848425,'den':3538}]
        with serve() as port:
            self.assertEqual(set(client_source_capabilities(port,TOKEN)['methods']),{c['method'] for c in CASES})
            for case,pin,value in zip(CASES,NATIVE_PINS,expected_values):
                request=req(case)
                self.assertEqual(pin,case['report_sha256'])
                frozen=(ROOT/case['report']).read_bytes()
                self.assertEqual(digest(frozen),pin)
                status,body=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertEqual(status,200)
                self.assertEqual(body['decision_status'],case['status'])
                self.assertEqual(body['mapping_status'],'MATCHES_PINNED_ASSERTION')
                self.assertEqual(body['report_sha256'],pin)
                report=body['report'];self.assertEqual(encoded(report)+b'\n',frozen)
                self.assertEqual(report.get('actual_difference_millippm',report.get('sample',{}).get('actual_difference_g')),value)
                for flag in ('producer_authenticated','scientific_truth_established','canonical_promotion_authorized'):
                    self.assertIs(body[flag],False);self.assertIs(report[flag],False)
                self.assertIs(report['causal_inference_performed'],False)
                self.assertEqual(client_verify_source(port,TOKEN,request),frozen)
                module=annual_claim if case['method']=='annual-mean-difference' else palmer_claim
                args=SimpleNamespace(claim=ROOT/case['mapping'],source=ROOT/case['source'],assertion=ROOT/case['assertion'],
                                     claim_sha256=case['mapping_sha256'],source_sha256=case['source_sha256'],
                                     assertion_sha256=case['assertion_sha256'],mapping_schema_sha256=case['mapping_schema_sha256'],
                                     assertion_schema_sha256=case['assertion_schema_sha256'],expect_status=case['status'])
                self.assertEqual(encoded(module.verify(args))+b'\n',frozen)

    def test_v2_exact_wrapper_and_capability_bytes(self):
        with serve() as port:
            raw=raw_response(port,(f'GET /v2/capabilities HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {TOKEN}\r\nConnection: close\r\n\r\n').encode())
            self.assertEqual(parse_response(raw)[0],200)
            self.assertEqual(digest(raw.split(b'\r\n\r\n',1)[1]),'740b2e77ab9a4f972640c60e08c01e0a41fc29d9d285add27dd6bcccc1944eb9')
            for case,pin in zip(V2_CASES,V2_PINS):
                raw=raw_response(port,post_v2(port,encoded(cert_request(case))))
                self.assertEqual(parse_response(raw)[0],200)
                self.assertEqual(digest(raw.split(b'\r\n\r\n',1)[1]),pin)

    def test_repinned_source_assertion_and_mapping_inconsistency(self):
        with serve() as port:
            for case in (CASES[0],CASES[2]):
                request=req(case);source=(ROOT/case['source']).read_bytes()
                if case is CASES[0]:
                    # Change one selected annual by 0.01 ppm: exact mean remains integral millippm.
                    lines=source.splitlines(keepends=True)
                    idx=next(i for i,line in enumerate(lines) if line.startswith(b'1980,'))
                    fields=lines[idx].split(b',');fields[1]=b'339.99';lines[idx]=b','.join(fields);source=b''.join(lines)
                else:
                    # Change one observed mass, preserving valid source syntax.
                    import io
                    rows=list(csv.reader(io.StringIO(source.decode(),newline='')))
                    index=next(i for i,row in enumerate(rows[1:],1) if row[2]==palmer_claim.SPECIES[0] and row[13]=='MALE' and row[12]!='NA')
                    rows[index][12]=str(int(rows[index][12])+1)
                    out=io.StringIO(newline='');csv.writer(out).writerows(rows);source=out.getvalue().encode()
                repin(request,'source',source)
                mapping=load_json((ROOT/case['mapping']).read_bytes());mapping['source_sha256']=digest(source)
                repin(request,'mapping',encoded(mapping)+b'\n')
                code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertEqual(code,400);self.assertNotIn('report',data)
                request=req(case);assertion=load_json((ROOT/case['assertion']).read_bytes());assertion['claim_id']+='-forged'
                repin(request,'assertion',encoded(assertion)+b'\n')
                code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertEqual(code,400);self.assertNotIn('report',data)
                request=req(case);mapping=load_json((ROOT/case['mapping']).read_bytes());mapping['source_sha256']='0'*64
                repin(request,'mapping',encoded(mapping)+b'\n')
                code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertEqual(code,400);self.assertNotIn('report',data)

    def test_repinned_malformed_csv(self):
        with serve() as port:
            for case,mutate in ((CASES[0], lambda b: b+b"1980,339.00,0.10\n"),
                                (CASES[2], lambda b: b.replace(b"Not enough blood for isotopes.",b'Not enough "blood" for isotopes.',1))):
                request=req(case);old=(ROOT/case['source']).read_bytes();source=mutate(old);self.assertNotEqual(source,old)
                repin(request,'source',source)
                mapping=load_json((ROOT/case['mapping']).read_bytes());mapping['source_sha256']=digest(source)
                repin(request,'mapping',encoded(mapping)+b'\n')
                code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertEqual(code,400);self.assertNotIn('report',data)

    def test_native_cli_entrypoint_on_live_v3_no_process_launch(self):
        import io, os
        from contextlib import redirect_stdout, redirect_stderr
        from axiom.local_api import main
        def invoke(args):
            sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding='utf-8')
            with redirect_stdout(out):
                code=main(args);out.flush();raw=sink.getvalue()
            out.detach();return code,raw
        with serve() as port,patch.dict(os.environ,{'AXIOM_LOCAL_TOKEN':TOKEN}):
            self.assertEqual(invoke(['source-capabilities','--port',str(port)])[0],0)
            for case in (CASES[0],CASES[-1]):
                args=['verify-source','--port',str(port),'--method',case['method'],'--expect-status',case['status']]
                for name in ('mapping','source','assertion'):
                    args += ['--'+name,str(ROOT/case[name]),'--'+name+'-sha256',case[name+'_sha256']]
                args += ['--mapping-schema-sha256',case['mapping_schema_sha256'],'--assertion-schema-sha256',case['assertion_schema_sha256']]
                self.assertEqual(invoke(args),(0,(ROOT/case['report']).read_bytes()))
            err=io.StringIO()
            with patch.dict(os.environ,{'AXIOM_LOCAL_TOKEN':'different-fixture-token-1234567890-ABCDE'}),redirect_stderr(err):
                with self.assertRaises(SystemExit) as exc:invoke(args)
            self.assertEqual(exc.exception.code,2);self.assertNotIn(TOKEN,err.getvalue())

    def test_forged_well_framed_source_report_rejected_by_client(self):
        import socketserver, threading
        request=req(CASES[0]);actual=verify_source_request(request)
        actual['report']['actual_difference_millippm']+=1
        actual['report_sha256']=digest(encoded(actual['report'])+b'\n');payload=encoded(actual)+b'\n'
        head=(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '+str(len(payload)).encode()+
              b'\r\nConnection: close\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n\r\n')
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                received=bytearray()
                while b'\r\n\r\n' not in received:received.extend(self.request.recv(4096))
                headers,body=bytes(received).split(b'\r\n\r\n',1)
                length=int(next(l.split(b': ',1)[1] for l in headers.split(b'\r\n') if l.startswith(b'Content-Length: ')))
                while len(body)<length:body+=self.request.recv(4096)
                self.request.sendall(head+payload)
        with socketserver.TCPServer(('127.0.0.1',0),Handler) as server:
            thread=threading.Thread(target=server.handle_request,daemon=True);thread.start()
            with self.assertRaisesRegex(ValueError,'LOCAL_NATIVE_REPORT_PARITY_MISMATCH'):
                client_verify_source(server.server_address[1],TOKEN,request)
            thread.join(timeout=3)

    def test_bad_pins_paths_bounds_and_expected_status(self):
        original=req(CASES[0])
        with serve() as port,patch('axiom.local_api.annual_claim.verify_bytes',side_effect=AssertionError('bad input reaches native')):
            for key in ('mapping_sha256','source_sha256','assertion_sha256','mapping_schema_sha256','assertion_schema_sha256'):
                request=dict(original,**{key:'0'*64});code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertGreaterEqual(code,400);self.assertNotIn('report',data)
            for key,value in (('path','/tmp/no'),('method','lean'),('expected_status','INCONCLUSIVE'),('source_b64','!!!'),('format','AXIOM-LOCAL-VERIFY-REQUEST/0.2')):
                request=dict(original,**{key:value});code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertGreaterEqual(code,400);self.assertNotIn('report',data)
            for key,limit in (('mapping',16384),('source',262144),('assertion',16384)):
                request=dict(original);repin(request,key,b'a'*(limit+1));code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
                self.assertGreaterEqual(code,400);self.assertNotIn('report',data)
        with serve() as port:
            request=dict(original,expected_status='REJECTED');code,data=parse_response(raw_response(port,post_v3(port,encoded(request))))
            self.assertEqual(code,409);self.assertNotIn('report',data)

    def test_native_byte_core_no_file_or_process(self):
        for case in CASES:
            module=annual_claim if case['method']=='annual-mean-difference' else palmer_claim
            assertion_schema=module.FINITE_SCHEMA if module is annual_claim else module.RATIONAL_SCHEMA
            args=SimpleNamespace(claim_sha256=case['mapping_sha256'],source_sha256=case['source_sha256'],
                                 assertion_sha256=case['assertion_sha256'],mapping_schema_sha256=case['mapping_schema_sha256'],
                                 assertion_schema_sha256=case['assertion_schema_sha256'],expect_status=case['status'])
            artifacts=[(ROOT/case[k]).read_bytes() for k in ('mapping','source','assertion')]
            artifacts += [module.MAPPING_SCHEMA.read_bytes(),assertion_schema.read_bytes()]
            with patch('pathlib.Path.open',side_effect=AssertionError('byte core read file')), \
                 patch('builtins.open',side_effect=AssertionError('byte core opened file')), \
                 patch('subprocess.Popen',side_effect=AssertionError('byte core launched process')), \
                 patch('subprocess.run',side_effect=AssertionError('byte core launched subprocess')):
                self.assertEqual(digest(encoded(module.verify_bytes(*artifacts,args))+b'\n'),case['report_sha256'])

    def test_raw_auth_and_framing_precede_mapping(self):
        body=encoded(req(CASES[0]))
        with serve() as port,patch('axiom.local_api.verify_source_request',side_effect=AssertionError('invalid route/framing reached mapping')):
            for raw in (post_v3(port,body,extra=b'Content-Length: 1\r\n'),post_v3(port,body,extra=b'malformed\r\nOrigin: https://untrusted.invalid\r\n'),
                        post_v3(port,body,extra=b'Authorization: Bearer '+TOKEN.encode()+b'\r\n'),post_v3(port,body,token='wrong'),
                        post_v3(port,body).replace(b'/v3/verify',b'/v3/verify?path=x')):
                code,data=parse_response(raw_response(port,raw));self.assertGreaterEqual(code,400);self.assertNotIn('report',data)

if __name__=='__main__':unittest.main()
