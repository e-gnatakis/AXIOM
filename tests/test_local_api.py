"""Frozen actual loopback protocol controls and pinned native report parity."""
import base64
import errno
from contextlib import contextmanager,redirect_stderr,redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import socket
import socketserver
import threading
import sys
import time
import unittest
from unittest.mock import patch

from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.resolution import ASSERTION_SCHEMA as CNF_SCHEMA,EVIDENCE_SCHEMA as CNF_EVIDENCE
from axiom.linear_implication import ASSERTION_SCHEMA as LINEAR_SCHEMA,EVIDENCE_SCHEMA as LINEAR_EVIDENCE
from axiom.local_api import create_server,client_verify,client_capabilities,client_exchange,verify_request,MAX_BODY,LoopbackServer

ROOT=Path(__file__).resolve().parents[1]/"examples"
# Synthetic test-only token; never a user credential.
TOKEN="fixture-only-token-1234567890-abcdefghijkl"
CASES=[
 ("resolution","resolution/distributed-contradiction","ACCEPTED","b15ec2b065e0152f9d39fb94f5d445a4026dbf6c751da348e8b0976cc831e4d1"),
 ("resolution","resolution/satisfiable","REJECTED","d3ccf161220ad245340e414904ef8afd9f3455a0b877c2d469c4640aca0bd1fe"),
 ("resolution","resolution/no-evidence","INCONCLUSIVE","14de6501a3e4f2a9857ea310558ebdade55f8d027cfeeee52d9c55425419ba75"),
 ("linear-implication","linear-implication/rational-weights","ACCEPTED","185f3889ebe85b9c9d9cf9d502c3f8084123280d483bb4084d44b59c25395f50"),
 ("linear-implication","linear-implication/counterexample","REJECTED","476079e91c580b400c33981fa66e0c02310ed93176b8c43e0b80542e22d98e34"),
 ("linear-implication","linear-implication/contradictory-premises","INCONCLUSIVE","68d107f7dede496c43b1edcf7ff2d2ab61e4ea19daf5744e36ed6896f99fd295"),
 ("linear-implication","linear-implication/no-evidence","INCONCLUSIVE","4aca15a79d850bc04a94249f6bfe28f24f61596bdc84e8dbbe3073123d4ccb68"),
]
def request(case):
    method,path,status,_=case
    src=(ROOT/(path+".json")).read_bytes();ep=ROOT/(path+".evidence.json")
    ev=ep.read_bytes() if ep.exists() else None
    schema,es=(CNF_SCHEMA,CNF_EVIDENCE) if method=="resolution" else (LINEAR_SCHEMA,LINEAR_EVIDENCE)
    return {"format":"AXIOM-LOCAL-VERIFY-REQUEST/0.1","method":method,
            "assertion_b64":base64.b64encode(src).decode("ascii"),"assertion_sha256":digest(src),
            "schema_sha256":digest(schema.read_bytes()),
            "evidence_b64":None if ev is None else base64.b64encode(ev).decode("ascii"),
            "evidence_sha256":None if ev is None else digest(ev),
            "evidence_schema_sha256":digest(es.read_bytes()),"expected_status":status}

@contextmanager
def serve():
    server=create_server(0,TOKEN)
    thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.01},daemon=True);thread.start()
    try:yield server.server_address[1]
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)

def raw_response(port,data,half_close=True):
    with socket.create_connection(("127.0.0.1",port),timeout=3) as sock:
        sock.sendall(data)
        early_close=False
        if half_close:
            try:sock.shutdown(socket.SHUT_WR)
            except OSError as exc:
                # A rejecting peer may send its response then close with unread
                # request bytes before our optional test half-close. Linux can
                # report ENOTCONN or ECONNRESET here; this is not itself proof
                # of rejection. Require a complete explicit error below.
                if exc.errno not in (errno.ENOTCONN,errno.ECONNRESET):raise
                early_close=True
        chunks=[]
        while True:
            try:part=sock.recv(65536)
            except ConnectionResetError:break
            if not part:break
            chunks.append(part)
        raw=b"".join(chunks)
        if early_close:
            status,body=parse_response(raw)
            assert 400<=status<500 and isinstance(body,dict) and set(body)=={"format","code"}
            assert body["format"]=="AXIOM-LOCAL-ERROR/0.1" and isinstance(body["code"],str) and body["code"]
        return raw

def parse_response(raw):
    head,body=raw.split(b"\r\n\r\n",1)
    lines=head.split(b"\r\n");status=int(lines[0].split(b" ")[1])
    headers=dict(line.split(b": ",1) for line in lines[1:])
    assert int(headers[b"Content-Length"])==len(body)
    assert headers[b"Connection"]==b"close"
    assert b"Access-Control-Allow-Origin" not in headers
    return status,load_json(body)

def post(port,body,extra=b"",host=None,token=TOKEN):
    host=host if host is not None else f"127.0.0.1:{port}"
    return (f"POST /v1/verify HTTP/1.1\r\nHost: {host}\r\nAuthorization: Bearer {token}\r\n"
            f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n".encode()+extra+b"\r\n"+body)

class LocalAPITests(unittest.TestCase):
    def test_real_early_reject_close_precedes_test_half_close(self):
        closed=threading.Event();original_close=LoopbackServer.close_request;connect=socket.create_connection
        seen=[]
        def close_after(self,request):
            original_close(self,request);closed.set()
        class DelayedHalfClose:
            def __init__(self,sock):self.sock=sock
            def __enter__(self):return self
            def __exit__(self,*args):self.sock.close()
            def __getattr__(self,key):return getattr(self.sock,key)
            def shutdown(self,mode):
                if not closed.wait(3):raise AssertionError("peer did not close before test half-close")
                try:return self.sock.shutdown(mode)
                except OSError as exc:
                    seen.append(exc.errno);raise
        with serve() as port,patch.object(LoopbackServer,"close_request",close_after),              patch("socket.create_connection",side_effect=lambda *a,**kw:DelayedHalfClose(connect(*a,**kw))),              patch("axiom.local_api.verify_request",side_effect=AssertionError("malformed request reached native")) as backend:
            # Enough buffered body bytes remain unread when the unsupported
            # header is rejected, reproducing the real TCP early-close race.
            status,body=parse_response(raw_response(port,post(port,b"x"*8192,b"Origin: https://untrusted.invalid\r\n")))
            self.assertEqual(status,400);self.assertEqual(body,{"format":"AXIOM-LOCAL-ERROR/0.1","code":"UNSUPPORTED_HEADER"})
            backend.assert_not_called()
        self.assertTrue(closed.is_set())
        # Linux CI's observed behavior is an actual shutdown error; other
        # operating systems may permit half-close after a peer FIN.
        if sys.platform.startswith("linux"):self.assertTrue(seen)
        self.assertTrue(all(x in (errno.ENOTCONN,errno.ECONNRESET) for x in seen))

    def test_early_close_requires_complete_explicit_rejection(self):
        def response(status,body):
            payload=encoded(body)+b"\n"
            return (f"HTTP/1.1 {status} status\r\nContent-Length: {len(payload)}\r\nConnection: close\r\n\r\n".encode()+payload)
        rejected=response(400,{"format":"AXIOM-LOCAL-ERROR/0.1","code":"UNSUPPORTED_HEADER"})
        succeeded=response(200,{"format":"AXIOM-LOCAL-VERIFY-RESPONSE/0.1","report":{}})
        class ClosedPeer:
            def __init__(self,payload,error):self.payload=payload;self.error=error
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def sendall(self,data):pass
            def shutdown(self,mode):raise OSError(self.error,"synthetic half-close failure")
            def recv(self,n):result=self.payload;self.payload=b"";return result
        for error in (errno.ENOTCONN,errno.ECONNRESET):
            with patch("socket.create_connection",return_value=ClosedPeer(rejected,error)):
                self.assertEqual(raw_response(1,b"request"),rejected)
            for payload in (b"",rejected[:-1],succeeded,response(400,{"report":{}}),response(500,{"format":"AXIOM-LOCAL-ERROR/0.1","code":"LOCAL_CHECK_FAILED"})):
                with patch("socket.create_connection",return_value=ClosedPeer(payload,error)),self.assertRaises((AssertionError,ValueError)):
                    raw_response(1,b"request")
        with patch("socket.create_connection",return_value=ClosedPeer(rejected,errno.EINVAL)),self.assertRaises(OSError) as exc:
            raw_response(1,b"request")
        self.assertEqual(exc.exception.errno,errno.EINVAL)

    def test_actual_native_report_parity(self):
        buffer=io.StringIO()
        with redirect_stdout(buffer),redirect_stderr(buffer),serve() as port:
            caps=client_capabilities(port,TOKEN)
            self.assertEqual(set(caps["methods"]),{"resolution","linear-implication"})
            self.assertFalse(caps["production_readiness_established"])
            for case in CASES:
                req=request(case)
                status,body=parse_response(raw_response(port,post(port,encoded(req)+b"\n")))
                self.assertEqual(status,200)
                self.assertEqual(body["decision_status"],case[2])
                self.assertEqual(body["report_sha256"],case[3])
                self.assertEqual(digest(encoded(body["report"])+b"\n"),case[3])
                self.assertFalse(body["producer_authenticated"])
                self.assertFalse(body["scientific_truth_established"])
                self.assertFalse(body["production_readiness_established"])
                direct=client_verify(port,TOKEN,req)
                self.assertEqual(digest(direct),case[3])
        self.assertNotIn(TOKEN,buffer.getvalue())

    def test_raw_request_framing_auth_and_no_dispatch(self):
        body=encoded(request(CASES[0]))+b"\n"
        with serve() as port,patch("axiom.local_api.verify_request",side_effect=AssertionError("malformed framing reached verifier")) as backend:
            good=post(port,body)
            headers={
                "duplicate-length":post(port,body,b"content-length: "+str(len(body)).encode()+b"\r\n"),
                "duplicate-auth":post(port,body,b"AUTHORIZATION: Bearer "+TOKEN.encode()+b"\r\n"),
                "hidden-transfer":post(port,body,b"x-malformed\r\nTransfer-Encoding: chunked\r\n"),
                "hidden-origin":post(port,body,b"x-malformed\r\nOrigin: https://untrusted.invalid\r\n"),
                "space-before-colon":post(port,body,b"Transfer-Encoding : chunked\r\n"),
                "folded":post(port,body,b" Content-Length: 1\r\n"),
                "transfer-encoding":post(port,body,b"Transfer-Encoding: chunked\r\n"),
                "content-encoding":post(port,body,b"Content-Encoding: gzip\r\n"),
                "expect":post(port,body,b"Expect: 100-continue\r\n"),
                "origin":post(port,body,b"Origin: https://untrusted.invalid\r\n"),
                "invalid-host":post(port,body,host="evil.invalid"),
                "duplicate-host":post(port,body,f"host: 127.0.0.1:{port}\r\n".encode()),
                "bad-token":post(port,body,token="untrusted-not-the-token"),
                "missing-token":good.replace(f"Authorization: Bearer {TOKEN}\r\n".encode(),b""),
                "noncanonical-length":good.replace(f"Content-Length: {len(body)}".encode(),f"Content-Length: 0{len(body)}".encode()),
                "oversized-length":good.replace(f"Content-Length: {len(body)}".encode(),f"Content-Length: {MAX_BODY+1}".encode()),
                "missing-length":good.replace(f"Content-Length: {len(body)}\r\n".encode(),b""),
                "surplus":good+b"GET /v1/capabilities HTTP/1.1\r\n\r\n",
                "short-body":good[:-10],
                "bare-lf":good.replace(b"\r\n",b"\n"),
                "double-space":good.replace(b"POST /v1/verify",b"POST  /v1/verify"),
                "unknown-path":good.replace(b"/v1/verify",b"/v1/verify?extra=yes"),
                "control":post(port,body,b"User-Agent: bad\x00value\r\n"),
                "unknown-header":post(port,body,b"X-Forwarded-Host: evil.invalid\r\n"),
                "tab-spacing":good.replace(b"Host: ",b"Host:\t"),
                "negative-length":good.replace(f"Content-Length: {len(body)}".encode(),b"Content-Length: -1"),
                "plus-length":good.replace(f"Content-Length: {len(body)}".encode(),b"Content-Length: +1"),
                "embedded-space-length":good.replace(f"Content-Length: {len(body)}".encode(),b"Content-Length: 1 1"),
                "invalid-content-type":good.replace(b"application/json",b"text/plain"),
                "zero-length":good.replace(f"Content-Length: {len(body)}".encode(),b"Content-Length: 0"),
            }
            for name,data in headers.items():
                with self.subTest(name=name):
                    raw=raw_response(port,data)
                    status,response=parse_response(raw)
                    self.assertGreaterEqual(status,400)
                    self.assertFalse("report" in response)
                    self.assertNotIn(TOKEN,raw.decode("ascii"))
            self.assertEqual(backend.call_count,0)

    def test_bad_request_bytes_and_pins_never_reach_native(self):
        original=request(CASES[0])
        mutations=[]
        for key,value in (("method","lean"),("assertion_sha256","0"*64),("schema_sha256","0"*64),
                          ("evidence_schema_sha256","0"*64),("evidence_sha256","0"*64),
                          ("assertion_b64","!!!"),("evidence_b64",None),("expected_status","SAT"),
                          ("format","AXIOM-LOCAL-VERIFY-REQUEST/9.9")):
            bad=dict(original);bad[key]=value;mutations.append(encoded(bad))
        bad=dict(original);bad["path"]="/private/path";mutations.append(encoded(bad))
        bad=dict(original);bad["assertion_b64"]="Zh==";bad["assertion_sha256"]=digest(b"f");mutations.append(encoded(bad))
        mutations += [b'{"method":"resolution","method":"linear-implication"}',b'{"method":NaN}',b'[]']
        with serve() as port,patch("axiom.local_api.resolution.verify",side_effect=AssertionError("bad request reached native verifier")) as native:
            for body in mutations:
                status,report=parse_response(raw_response(port,post(port,body)))
                self.assertGreaterEqual(status,400)
                self.assertFalse("report" in report)
            self.assertEqual(native.call_count,0)
        # Expected-status mismatch after genuine native execution is not a
        # success report, and cannot be changed by interpreting HTTP 200.
        altered=dict(original);altered["expected_status"]="REJECTED"
        with serve() as port:
            code,data=parse_response(raw_response(port,post(port,encoded(altered))))
            self.assertEqual(code,409)
            self.assertNotIn("report",data)

    def test_absolute_body_deadline_slow_trickle(self):
        body=encoded(request(CASES[0]))
        with patch("axiom.local_api.BODY_SECONDS",0.15),serve() as port,patch("axiom.local_api.verify_request",side_effect=AssertionError("slow body reached verifier")):
            raw=post(port,body);head,_=raw.split(b"\r\n\r\n",1)
            with socket.create_connection(("127.0.0.1",port),timeout=3) as sock:
                sock.sendall(head+b"\r\n\r\n")
                for byte in body[:5]:
                    try:sock.sendall(bytes([byte]))
                    except (BrokenPipeError,ConnectionResetError):break
                    time.sleep(0.06)
                chunks=[]
                while True:
                    try:part=sock.recv(65536)
                    except ConnectionResetError:break
                    if not part:break
                    chunks.append(part)
                status,_=parse_response(b"".join(chunks))
                self.assertEqual(status,408)

    def test_client_rejects_malformed_response_framing(self):
        payload=b'{"format":"AXIOM-LOCAL-CAPABILITIES/0.1"}\n'
        base=(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+
              str(len(payload)).encode()+b"\r\nConnection: close\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n")
        controls=[
            base+b"content-length: 1\r\n\r\n"+payload,
            base+b"malformed\r\nTransfer-Encoding: chunked\r\n\r\n"+payload,
            base+b"Transfer-Encoding : chunked\r\n\r\n"+payload,
            base+b"\r\n"+payload+b"surplus",
            base+b"\r\n"+payload[:-1],
            base.replace(b"Content-Length: ",b"Content-Length: 0")+b"\r\n"+payload,
            base.replace(b"HTTP/1.1 200 OK",b"HTTP/1.0 200 OK")+b"\r\n"+payload,
        ]
        for data in controls:
            class Handler(socketserver.BaseRequestHandler):
                def handle(self):
                    self.request.recv(4096)
                    self.request.sendall(data)
            with socketserver.TCPServer(("127.0.0.1",0),Handler) as server:
                thread=threading.Thread(target=server.handle_request,daemon=True);thread.start()
                with self.assertRaises((ValueError,OSError)):
                    client_exchange(server.server_address[1],TOKEN,"GET","/v1/capabilities")
                thread.join(timeout=3)

    def test_absolute_header_deadline_and_get_auth(self):
        with patch("axiom.local_api.HEADER_SECONDS",0.15),serve() as port,patch("axiom.local_api.verify_request",side_effect=AssertionError("slow header reached verifier")):
            with socket.create_connection(("127.0.0.1",port),timeout=3) as sock:
                for byte in b"POST /v1/verify":
                    try:sock.sendall(bytes([byte]))
                    except (BrokenPipeError,ConnectionResetError):break
                    time.sleep(0.06)
                    if byte==b" "[0]:break
                chunks=[]
                while True:
                    try:part=sock.recv(65536)
                    except ConnectionResetError:break
                    if not part:break
                    chunks.append(part)
                status,_=parse_response(b"".join(chunks))
                self.assertEqual(status,408)
        with serve() as port:
            raw=(f"GET /v1/capabilities HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n").encode()
            status,data=parse_response(raw_response(port,raw))
            self.assertEqual(status,401);self.assertNotIn("methods",data)
            raw=(f"GET /v1/capabilities HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {TOKEN}\r\nContent-Length: 1\r\n\r\nX").encode()
            status,data=parse_response(raw_response(port,raw))
            self.assertEqual(status,400);self.assertNotIn("methods",data)

    def test_actual_header_size_and_count(self):
        body=encoded(request(CASES[0]))
        with serve() as port,patch("axiom.local_api.verify_request",side_effect=AssertionError("oversized header reached verifier")):
            for extra in (b"User-Agent: "+b"a"*9000+b"\r\n",
                          b"User-Agent: "+b"a"*17000+b"\r\n",
                          b"".join(f"X-{i}: x\r\n".encode() for i in range(40))):
                status,data=parse_response(raw_response(port,post(port,body,extra)))
                self.assertGreaterEqual(status,400)
                self.assertNotIn("report",data)

    def test_response_well_framed_forgery_rejected_by_native_parity(self):
        req=request(CASES[0]);actual=verify_request(req)
        actual["report"]["verified_proof"]["steps_checked"]=0
        actual["report_sha256"]=digest(encoded(actual["report"])+b"\n")
        payload=encoded(actual)+b"\n"
        head=(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+
              str(len(payload)).encode()+b"\r\nConnection: close\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n\r\n")
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                # Consume actual sent request; response is well framed and
                # self-rehashed but differs from actual direct native report.
                received=bytearray()
                while b"\r\n\r\n" not in received:received.extend(self.request.recv(4096))
                headers,body=bytes(received).split(b"\r\n\r\n",1)
                length=int(next(l.split(b": ",1)[1] for l in headers.split(b"\r\n") if l.startswith(b"Content-Length: ")))
                while len(body)<length:body+=self.request.recv(4096)
                self.request.sendall(head+payload)
        with socketserver.TCPServer(("127.0.0.1",0),Handler) as server:
            thread=threading.Thread(target=server.handle_request,daemon=True);thread.start()
            with self.assertRaisesRegex(ValueError,"LOCAL_NATIVE_REPORT_PARITY_MISMATCH"):
                client_verify(server.server_address[1],TOKEN,req)
            thread.join(timeout=3)

    def test_client_absolute_response_body_trickle_deadline(self):
        payload=b'{"format":"AXIOM-LOCAL-CAPABILITIES/0.1"}\n'
        head=(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+
              str(len(payload)).encode()+b"\r\nConnection: close\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n\r\n")
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.recv(4096)
                self.request.sendall(head)
                for byte in payload:
                    try:self.request.sendall(bytes([byte]))
                    except OSError:break
                    time.sleep(0.06)
        with patch("axiom.local_api.BODY_SECONDS",0.15),socketserver.TCPServer(("127.0.0.1",0),Handler) as server:
            thread=threading.Thread(target=server.handle_request,daemon=True);thread.start()
            with self.assertRaisesRegex(ValueError,"REQUEST_TIMEOUT"):
                client_exchange(server.server_address[1],TOKEN,"GET","/v1/capabilities")
            thread.join(timeout=3)

    def test_invalid_token_configuration_no_binding(self):
        for token in (None,"","short","a b"*20,"\u03b1"*40,"x"*129):
            with self.assertRaises(ValueError):
                create_server(0,token)
        with self.assertRaises(ValueError):
            create_server(-1,TOKEN)

    def test_literal_secret_never_reflected_even_in_artifact(self):
        req=request(CASES[0])
        source=load_json(base64.b64decode(req["assertion_b64"]))
        source["claim_id"]=TOKEN
        raw=encoded(source)+b"\n";req["assertion_b64"]=base64.b64encode(raw).decode("ascii");req["assertion_sha256"]=digest(raw)
        evidence=load_json(base64.b64decode(req["evidence_b64"]))
        evidence["assertion_sha256"]=digest(raw)
        ev=encoded(evidence)+b"\n";req["evidence_b64"]=base64.b64encode(ev).decode("ascii");req["evidence_sha256"]=digest(ev)
        # Native check is valid; only the transport's secret-reflection guard
        # suppresses publication of the otherwise valid report.
        self.assertEqual(verify_request(req)["report"]["claim_id"],TOKEN)
        buffer=io.StringIO()
        with redirect_stdout(buffer),redirect_stderr(buffer),serve() as port:
            raw=raw_response(port,post(port,encoded(req)))
            status,data=parse_response(raw)
            self.assertEqual(status,400)
            self.assertEqual(data["code"],"TOKEN_IN_RESPONSE")
            self.assertNotIn(TOKEN,raw.decode("ascii"))
        self.assertNotIn(TOKEN,buffer.getvalue())

    def test_allowlisted_methods_no_subprocess(self):
        with patch("subprocess.run",side_effect=AssertionError("native verifier must not launch subprocess")), \
             patch("subprocess.Popen",side_effect=AssertionError("native verifier must not launch process")):
            for case in CASES:
                self.assertEqual(verify_request(request(case))["report_sha256"],case[3])

    def test_native_cli_entrypoint_on_live_loopback_no_process_launch(self):
        import os
        from axiom.local_api import main
        with serve() as port, patch.dict(os.environ, {"AXIOM_LOCAL_TOKEN":TOKEN}):
            def invoke(args):
                sink=io.BytesIO();out=io.TextIOWrapper(sink,encoding="utf-8")
                with redirect_stdout(out):
                    code=main(args)
                    out.flush()
                    data=sink.getvalue()
                out.detach()
                return code,data
            code,raw=invoke(["capabilities","--port",str(port)])
            self.assertEqual(code,0)
            self.assertEqual(set(load_json(raw)["methods"]),{"resolution","linear-implication"})
            case=CASES[0];req=request(case)
            source=ROOT/(case[1]+".json");evidence=ROOT/(case[1]+".evidence.json")
            args=["verify","--port",str(port),"--method","resolution",str(source),
                  "--input-sha256",req["assertion_sha256"],"--schema-sha256",req["schema_sha256"],
                  "--evidence",str(evidence),"--evidence-sha256",req["evidence_sha256"],
                  "--evidence-schema-sha256",req["evidence_schema_sha256"],"--expect-status",case[2]]
            code,raw=invoke(args)
            self.assertEqual(code,0)
            self.assertEqual(digest(raw),case[3])
            err=io.StringIO()
            with patch.dict(os.environ,{"AXIOM_LOCAL_TOKEN":"different-fixture-token-1234567890-ABCDE"}),redirect_stderr(err):
                with self.assertRaises(SystemExit) as exc:invoke(args)
            self.assertEqual(exc.exception.code,2)
            self.assertNotIn(TOKEN,err.getvalue())
