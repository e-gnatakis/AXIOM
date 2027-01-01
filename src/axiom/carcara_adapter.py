"""Private Linux-only candidate: fixed Carcara 1.2.0 release, no solver."""
import hashlib, os, sys, platform, selectors, subprocess, time
try:
    import fcntl
except ImportError:
    fcntl = None
EXPECTED_EXECUTABLE_SHA256 = "37fa4204911ea77c9a450fd4585cf9c434fc479b4b7cb572fae496102e6c9773"
EXECUTABLE_SIZE = 4396064
MAX_INPUT = 65536
MAX_OUTPUT = 16384
TIMEOUT = 10
# Linux UAPI F_LINUX_SPECIFIC_BASE=1024, F_ADD_SEALS=+9, F_GET_SEALS=+10.
ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
GET_SEALS = getattr(fcntl, "F_GET_SEALS", 1034)
SEALS = 0x0001 | 0x0002 | 0x0004 | 0x0008

class OutputLimitError(ValueError):
    """Bounded capture exceeded the aggregate limit."""

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def validate(raw, expected, limit):
    if type(raw) is not bytes or not 1 <= len(raw) <= limit:
        raise ValueError("invalid input size/type")
    if type(expected) is not str or len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("invalid SHA-256 pin")
    if sha(raw) != expected:
        raise ValueError("SHA-256 pin mismatch")

def supported_platform():
    return (sys.platform == "linux" and platform.machine().lower() in ("x86_64", "amd64")
            and fcntl is not None and hasattr(os, "memfd_create")
            and hasattr(os, "MFD_ALLOW_SEALING") and hasattr(os, "MFD_CLOEXEC"))

def sealed(name, raw, executable=False):
    fd = os.memfd_create(name, os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        view = memoryview(raw)
        while view:
            written = os.write(fd, view)
            if not written:
                raise OSError("short write")
            view = view[written:]
        os.lseek(fd, 0, os.SEEK_SET)
        if executable:
            os.fchmod(fd, 0o500)
        fcntl.fcntl(fd, ADD_SEALS, SEALS)
        if fcntl.fcntl(fd, GET_SEALS) & SEALS != SEALS:
            raise OSError("sealing failed")
        return fd
    except BaseException:
        os.close(fd)
        raise

def classify(code, stdout, stderr):
    if code == 0 and stdout == b"valid\n" and stderr == b"":
        return "VALID"
    if code == 0 and stdout == b"holey\n" and stderr == b"":
        return "HOLEY"
    if code == 1 and stdout == b"invalid\n":
        return "INVALID"
    return "INCONCLUSIVE"

def run_bounded(argv, fds):
    with subprocess.Popen(argv, pass_fds=fds, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env={"PATH":"/usr/bin:/bin","LANG":"C"},
                          start_new_session=True) as proc:
        buffers = {"stdout":bytearray(), "stderr":bytearray()}
        deadline = time.monotonic() + TIMEOUT
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout, selectors.EVENT_READ, "stdout")
                sel.register(proc.stderr, selectors.EVENT_READ, "stderr")
                while sel.get_map():
                    remain = deadline - time.monotonic()
                    if remain <= 0:
                        raise TimeoutError("checker timeout")
                    for key, _ in sel.select(remain):
                        data = os.read(key.fileobj.fileno(), 4096)
                        if not data:
                            sel.unregister(key.fileobj)
                            continue
                        buffers[key.data].extend(data)
                        if sum(map(len,buffers.values())) > MAX_OUTPUT:
                            raise OutputLimitError("checker output limit")
            remain = deadline - time.monotonic()
            if remain <= 0:
                raise TimeoutError("checker timeout")
            code=proc.wait(timeout=remain)
            return code, bytes(buffers["stdout"]), bytes(buffers["stderr"])
        except BaseException:
            try:
                os.killpg(proc.pid, 9)
            except ProcessLookupError:
                pass
            proc.wait()
            raise

def check(executable, problem, proof, problem_sha256, proof_sha256):
    validate(executable, EXPECTED_EXECUTABLE_SHA256, EXECUTABLE_SIZE)
    if len(executable) != EXECUTABLE_SIZE:
        raise ValueError("executable size mismatch")
    validate(problem, problem_sha256, MAX_INPUT)
    validate(proof, proof_sha256, MAX_INPUT)
    result = {"executable_sha256": EXPECTED_EXECUTABLE_SHA256,
              "problem_sha256": problem_sha256, "proof_sha256": proof_sha256,
              "accepted": False, "source_authenticated": False,
              "scientific_truth_established": False,
              "canonical_promotion_authorized": False}
    fds=[]
    reason="EXECUTION_ERROR"
    try:
        if not supported_platform():
            reason="UNSUPPORTED_PLATFORM"
            raise OSError("sealed memfd unavailable")
        fds.append(sealed("carcara", executable, True))
        fds.append(sealed("problem.smt2", problem))
        fds.append(sealed("proof.alethe", proof))
        argv=[f"/proc/self/fd/{fds[0]}", "--no-color", "check",
              f"/proc/self/fd/{fds[2]}", f"/proc/self/fd/{fds[1]}"]
        code, stdout, stderr = run_bounded(argv, tuple(fds))
        verdict = classify(code, stdout, stderr)
        result.update(verdict=verdict, accepted=verdict=="VALID",
                      returncode=code, stdout_sha256=sha(stdout),
                      stderr_sha256=sha(stderr), stderr_empty=not stderr,
                      inconclusive_reason="UNEXPECTED_PROCESS_RESULT" if verdict=="INCONCLUSIVE" else None)
    except (OSError, TimeoutError, subprocess.TimeoutExpired, ValueError) as exc:
        if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
            reason="TIMEOUT"
        elif isinstance(exc, OutputLimitError):
            reason="OUTPUT_LIMIT"
        result.update(verdict="INCONCLUSIVE", returncode=None,
                      stdout_sha256=None,stderr_sha256=None,stderr_empty=None,
                      inconclusive_reason=reason)
    finally:
        for fd in fds:
            os.close(fd)
    return result
