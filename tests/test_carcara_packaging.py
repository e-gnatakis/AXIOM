import unittest, hashlib
from unittest.mock import patch
from axiom import carcara_adapter as a, carcara_plan as p
from axiom.catalog import catalog

class CarcaraPackaging(unittest.TestCase):
    def test_catalog_profile(self):
        c=catalog()
        profiles={x["command"]:x for x in c["profiles"]}
        self.assertEqual(profiles["axiom-carcara-plan"]["entrypoint"],"axiom.carcara_plan:main")
        for fmt in (p.PLAN,p.REPORT):
            rows=[x for x in c["artifacts"] if x["format"]==fmt]
            self.assertEqual(len(rows),1)
            self.assertIsNone(rows[0]["schema"])
            self.assertEqual(rows[0]["candidate_commands"],["axiom-carcara-plan"])
        self.assertFalse(c["execution_authorized"])
    def test_unsupported_platform_no_execution(self):
        raw=b"x"; pin=hashlib.sha256(raw).hexdigest()
        for attr,value in (("fcntl",None),):
            with patch.object(a,attr,value),patch.object(a,"EXPECTED_EXECUTABLE_SHA256",pin),patch.object(a,"EXECUTABLE_SIZE",1),patch.object(a,"sealed",side_effect=AssertionError("unexpected execution")):
                r=a.check(raw,raw,raw,pin,pin)
                self.assertEqual((r["verdict"],r["accepted"]),("INCONCLUSIVE",False))
        with patch.object(a.platform,"machine",return_value="aarch64"):
            self.assertFalse(a.supported_platform())
        with patch.object(a.sys,"platform","win32"):
            self.assertFalse(a.supported_platform())
