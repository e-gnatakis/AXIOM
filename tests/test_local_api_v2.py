"""Frozen actual stable certificate-native report pins and v1 exact transport parity."""
import base64
from copy import deepcopy
from pathlib import Path
import socketserver
import threading
import unittest
from unittest.mock import patch

from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom import polynomial_identity,identity_certificate,bernstein_interval,bernstein_certificate
from axiom import bernstein_box,box_certificate,rational_function_identity,rational_function_certificate
from axiom.local_api import client_formal_capabilities,client_verify_certificate,verify_certificate_request
from test_local_api import TOKEN,serve,raw_response,parse_response,post,request,CASES as V1_CASES

ROOT=Path(__file__).resolve().parents[1]/"examples/formal-plans/artifacts"
CASES=[
 ("identity-certificate","identity","ACCEPTED","9ad7f706a6a1dee51e7d9156fb5d687bfee49dd494c1656de10244637e8a749e",
  polynomial_identity.IDENTITY_SCHEMA,identity_certificate.CERT_SCHEMA),
 ("interval-certificate","interval","ACCEPTED","1187cdc9a5ec5708feb529395275961516b343e0fea63c83dfdd8e9c0ff8007e",
  bernstein_interval.INTERVAL_SCHEMA,bernstein_certificate.CERT_SCHEMA),
 ("box-certificate","box-proof","ACCEPTED","09ff45c99636e92bf4227a1a08b5de982246f0bf209fd4f465caea83bac44e28",
  bernstein_box.BOX_SCHEMA,box_certificate.CERT_SCHEMA),
 ("box-certificate","box-refutation","REJECTED","02c6bfcd682725983451c8dc9e27754fd8fccec776f2f74f11bee7b6f1b1b7da",
  bernstein_box.BOX_SCHEMA,box_certificate.CERT_SCHEMA),
 ("rational-function-certificate","function","ACCEPTED","06bd1e2784d00d0a93f67f852a1cea24b3ce393048acf096046f509d599d6ae2",
  rational_function_identity.FUNCTION_SCHEMA,rational_function_certificate.CERT_SCHEMA),
]
V1_CAPS="40551466c1e01c0740191ce13403a7ebdafd3671a8bf6f2d0a74f162a9b049db"
V1_REPORTS=[
 "c212e0bf02c8393a3e9647da5660f5c8787189a3a35dc841ac1bd68c56056193",
 "2ce9e7fba144e90f190b348c8fd56dfcc014f6d8b40ba75b7ec26eeacb6d82a9",
 "656bb6f2b561663adcfe8a84ac2aaa071d119c00f4f309b856d903cd49a891b0",
 "8f89c021ae7222ae5e0cba83b5664ade0db8cc2d9913a228e086cfb893dd0c5e",
 "df84b6e656da73f5c7882a2be7a0d5e93c617d433c293b4f2fed6cef0a0a00a1",
 "5b89cf02e51ebf419f3c31b27fcf1ed005a7215451b816153fe6aef081f4c80e",
 "a8c3d54bafb62c88503c9bc15a318ba1485773c8832f101f8086552094dcd07f",
]

def b64(raw):return base64.b64encode(raw).decode("ascii")

def cert_request(case):
    method,path,status,_,schema,cs=case
    root=ROOT/path;src=(root/"assertion.json").read_bytes();cert=(root/"certificate.json").read_bytes()
    return {"format":"AXIOM-LOCAL-VERIFY-REQUEST/0.2","method":method,
            "assertion_b64":b64(src),"assertion_sha256":digest(src),"schema_sha256":digest(schema.read_bytes()),
            "certificate_b64":b64(cert),"certificate_sha256":digest(cert),
            "certificate_schema_sha256":digest(cs.read_bytes()),"expected_status":status}

def post_v2(port,body,extra=b"",host=None,token=TOKEN):
    return post(port,body,extra,host,token).replace(b"POST /v1/verify HTTP/1.1",b"POST /v2/verify HTTP/1.1",1)

class FormalAPITests(unittest.TestCase):
    def test_exact_v1_transport_unchanged(self):
        with serve() as port:
            raw=raw_response(port,(f"GET /v1/capabilities HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {TOKEN}\r\nConnection: close\r\n\r\n").encode())
            self.assertEqual(parse_response(raw)[0],200)
            self.assertEqual(digest(raw.split(b"\r\n\r\n",1)[1]),V1_CAPS)
            for case,pin in zip(V1_CASES,V1_REPORTS):
                raw=raw_response(port,post(port,encoded(request(case))))
                self.assertEqual(parse_response(raw)[0],200)
                self.assertEqual(digest(raw.split(b"\r\n\r\n",1)[1]),pin)

    def test_actual_four_certificate_profiles_and_negative_semantics(self):
        with serve() as port:
            caps=client_formal_capabilities(port,TOKEN)
            self.assertEqual(set(caps["methods"]),{case[0] for case in CASES})
            self.assertFalse(caps["production_readiness_established"])
            for case in CASES:
                req=cert_request(case)
                status,body=parse_response(raw_response(port,post_v2(port,encoded(req))))
                self.assertEqual(status,200)
                self.assertEqual(body["format"],"AXIOM-LOCAL-VERIFY-RESPONSE/0.2")
                self.assertEqual(body["certificate_status"],"CERTIFICATE_VALID")
                self.assertEqual(body["decision_status"],case[2])
                self.assertEqual(body["report"]["status"],"CERTIFICATE_VALID")
                self.assertEqual(body["report"]["verified_outcome"],case[2])
                self.assertEqual(body["report_sha256"],case[3])
                self.assertEqual(encoded(body["report"])+b"\n",(ROOT/case[1]/"report.json").read_bytes())
                self.assertFalse(body["canonical_promotion_authorized"])
                self.assertFalse(body["producer_authenticated"])
                self.assertEqual(client_verify_certificate(port,TOKEN,req),(ROOT/case[1]/"report.json").read_bytes())

    def test_wrong_version_pair_scope_and_auth_raw(self):
        req=cert_request(CASES[0]);body=encoded(req)
        with serve() as port,patch("axiom.local_api.verify_certificate_request",side_effect=AssertionError("bad route/framing reached certificate verifier")) as backend:
            controls=[post_v2(port,body,b"Content-Length: 1\r\n"),
                      post_v2(port,body,b"malformed\r\nTransfer-Encoding: chunked\r\n"),
                      post_v2(port,body,b"Origin: https://untrusted.invalid\r\n"),
                      post_v2(port,body,b"Authorization: Bearer "+TOKEN.encode()+b"\r\n"),
                      post_v2(port,body,host="untrusted.invalid"),post_v2(port,body,token="untrusted"),
                      post_v2(port,body).replace(b"/v2/verify",b"/v3/verify"),
                      post_v2(port,body).replace(b"/v2/verify",b"/v2/verify?extra=yes")]
            for raw in controls:
                code,data=parse_response(raw_response(port,raw))
                self.assertGreaterEqual(code,400)
                self.assertNotIn("report",data)
            backend.assert_not_called()
        with serve() as port:
            for raw in (post(port,body),post_v2(port,encoded(request(V1_CASES[0])))):
                code,data=parse_response(raw_response(port,raw))
                self.assertEqual(code,400)
                self.assertNotIn("report",data)

    def test_actual_repin_malformed_certificate_and_unresolved_rejected(self):
        with serve() as port:
            for case in CASES:
                req=cert_request(case)
                cert=load_json(base64.b64decode(req["certificate_b64"]))
                if case[0]=="identity-certificate":value=cert["left_terms"][0]["coefficient"]
                elif case[0]=="interval-certificate":value=cert["root_bernstein_coefficients"][0]
                elif case[0]=="box-certificate":value=cert["root_tensor_coefficients"][0][0]
                else:value=cert["operand_terms"]["left_numerator"][0]["coefficient"]
                value["num"]+=1
                raw=encoded(cert)+b"\n";req["certificate_b64"]=b64(raw);req["certificate_sha256"]=digest(raw)
                code,data=parse_response(raw_response(port,post_v2(port,encoded(req))))
                self.assertEqual(code,400)
                self.assertNotIn("report",data)
            # Actual unresolved Library producer report is not a certificate,
            # even with the precise hash and all independently expected pins.
            req=cert_request(CASES[2]);root=ROOT/"box-nonproof"
            source=(root/"assertion.json").read_bytes();nonproof=(root/"report.json").read_bytes()
            req.update(assertion_b64=b64(source),assertion_sha256=digest(source),
                       certificate_b64=b64(nonproof),certificate_sha256=digest(nonproof))
            code,data=parse_response(raw_response(port,post_v2(port,encoded(req))))
            self.assertEqual(code,400);self.assertNotIn("report",data)
            req["expected_status"]="INCONCLUSIVE"
            code,data=parse_response(raw_response(port,post_v2(port,encoded(req))))
            self.assertEqual(code,400);self.assertNotIn("report",data)
            req=cert_request(CASES[0]);req["expected_status"]="REJECTED"
            code,data=parse_response(raw_response(port,post_v2(port,encoded(req))))
            self.assertEqual(code,409);self.assertNotIn("report",data)

    def test_method_pins_bounds_no_external_runtime(self):
        original=cert_request(CASES[0])
        with serve() as port,patch("axiom.local_api.identity_certificate.certificate_verification_report",side_effect=AssertionError("bad pins reached native")):
            for key,value in (("method","lean"),("assertion_sha256","0"*64),("schema_sha256","0"*64),
                              ("certificate_sha256","0"*64),("certificate_schema_sha256","0"*64),
                              ("certificate_b64",None),("certificate_b64","!!!"),("expected_status","INCONCLUSIVE")):
                req=dict(original);req[key]=value
                code,data=parse_response(raw_response(port,post_v2(port,encoded(req))))
                self.assertGreaterEqual(code,400);self.assertNotIn("report",data)
            req=dict(original);huge=b"a"*(256*1024+1);req.update(certificate_b64=b64(huge),certificate_sha256=digest(huge))
            code,data=parse_response(raw_response(port,post_v2(port,encoded(req))))
            self.assertGreaterEqual(code,400);self.assertNotIn("report",data)
        with patch("subprocess.Popen",side_effect=AssertionError("pure certificate must not launch process")), \
             patch("subprocess.run",side_effect=AssertionError("pure certificate must not launch subprocess")):
            for case in CASES:
                self.assertEqual(verify_certificate_request(cert_request(case))["report_sha256"],case[3])

    def test_forged_well_framed_certificate_response_native_parity(self):
        req=cert_request(CASES[0]);actual=verify_certificate_request(req)
        actual["report"]["independent_integer_operations"]+=1
        actual["report_sha256"]=digest(encoded(actual["report"])+b"\n")
        payload=encoded(actual)+b"\n"
        head=(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+
              str(len(payload)).encode()+b"\r\nConnection: close\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n\r\n")
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                received=bytearray()
                while b"\r\n\r\n" not in received:received.extend(self.request.recv(4096))
                headers,body=bytes(received).split(b"\r\n\r\n",1)
                length=int(next(l.split(b": ",1)[1] for l in headers.split(b"\r\n") if l.startswith(b"Content-Length: ")))
                while len(body)<length:body+=self.request.recv(4096)
                self.request.sendall(head+payload)
        with socketserver.TCPServer(("127.0.0.1",0),Handler) as server:
            thread=threading.Thread(target=server.handle_request,daemon=True);thread.start()
            with self.assertRaisesRegex(ValueError,"LOCAL_NATIVE_REPORT_PARITY_MISMATCH"):
                client_verify_certificate(server.server_address[1],TOKEN,req)
            thread.join(timeout=3)

    def test_native_cli_entrypoint_on_live_v2_no_process_launch(self):
        import io,os
        from contextlib import redirect_stdout,redirect_stderr
        from axiom.local_api import main
        with serve() as port,patch.dict(os.environ,{"AXIOM_LOCAL_TOKEN":TOKEN}):
            def invoke(args):
                sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding="utf-8")
                with redirect_stdout(out):
                    code=main(args);out.flush();raw=sink.getvalue()
                out.detach()
                return code,raw
            code,raw=invoke(["formal-capabilities","--port",str(port)])
            self.assertEqual(code,0)
            self.assertEqual(set(load_json(raw)["methods"]),{case[0] for case in CASES})
            case=CASES[3];req=cert_request(case);root=ROOT/case[1]
            args=["verify-certificate","--port",str(port),"--method",case[0],str(root/"assertion.json"),
                  "--input-sha256",req["assertion_sha256"],"--schema-sha256",req["schema_sha256"],
                  "--certificate",str(root/"certificate.json"),"--certificate-sha256",req["certificate_sha256"],
                  "--certificate-schema-sha256",req["certificate_schema_sha256"],"--expect-status",case[2]]
            code,raw=invoke(args)
            self.assertEqual(code,0)
            self.assertEqual(raw,(root/"report.json").read_bytes())
            self.assertEqual(load_json(raw)["verified_outcome"],"REJECTED")
            err=io.StringIO()
            with patch.dict(os.environ,{"AXIOM_LOCAL_TOKEN":"different-fixture-token-1234567890-ABCDE"}),redirect_stderr(err):
                with self.assertRaises(SystemExit) as exc:invoke(args)
            self.assertEqual(exc.exception.code,2);self.assertNotIn(TOKEN,err.getvalue())

    def test_stable_rational_function_refutation_certificate(self):
        # Reconstruct the already independently checked #53 certificate from
        # its exact stable public assertion and native producer; no subprocess.
        src=(ROOT.parent.parent/"rational-function-identity/off-by-one.json").read_bytes()
        s=rational_function_identity.FUNCTION_SCHEMA.read_bytes()
        cs=rational_function_certificate.CERT_SCHEMA.read_bytes()
        actual=rational_function_identity.verify(src,s)
        certificate={k:actual[k] for k in ("claim_id","variables","status","domain","operand_terms",
                                         "cross_difference_terms","denominator_product_terms","domain_witness")}
        certificate.update(format=rational_function_certificate.FORMAT,assertion_sha256=digest(src),
                           assertion_schema_sha256=digest(s),certificate_schema_sha256=digest(cs))
        raw=encoded(certificate)+b"\n"
        self.assertEqual(digest(raw),"c52ff0b0f407b917e9ed60bcf67dffc93dc17e82db4387687e3d821643c50c60")
        req={"format":"AXIOM-LOCAL-VERIFY-REQUEST/0.2","method":"rational-function-certificate",
             "assertion_b64":b64(src),"assertion_sha256":digest(src),"schema_sha256":digest(s),
             "certificate_b64":b64(raw),"certificate_sha256":digest(raw),"certificate_schema_sha256":digest(cs),
             "expected_status":"REJECTED"}
        with serve() as port:
            report=client_verify_certificate(port,TOKEN,req)
            self.assertEqual(digest(report),"b522b194cd761a2c7051cb80f502afe98c24813096ac89f6763674fd2369dca6")
            self.assertEqual(load_json(report)["verified_outcome"],"REJECTED")
            self.assertFalse(load_json(report)["equal_defined_domains_established"])

    def test_v2_literal_access_token_reflection_guard(self):
        from test_local_api import raw_response
        from axiom.local_api import create_server
        case=CASES[0];req=cert_request(case)
        # Caller token coincides with a report digest; authorization can be
        # valid, but no response may reflect the literal configured token.
        synthetic=case[3]
        server=create_server(0,synthetic)
        thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.01},daemon=True);thread.start()
        try:
            raw=raw_response(server.server_address[1],post_v2(server.server_address[1],encoded(req),token=synthetic))
            status,data=parse_response(raw)
            self.assertEqual(status,400)
            self.assertEqual(data["code"],"TOKEN_IN_RESPONSE")
            self.assertNotIn(synthetic,raw.decode("ascii"))
        finally:
            server.shutdown();server.server_close();thread.join(timeout=3)
