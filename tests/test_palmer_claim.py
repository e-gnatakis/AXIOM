"""Actual rational backend plus independent integer cross-product oracle."""
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from axiom.palmer_claim import MAPPING_SCHEMA, FIELDS, SPECIES, compile_claim, RATIONAL_SCHEMA, parse_samples

ROOT=Path(__file__).resolve().parents[1]
def sha(raw):return hashlib.sha256(raw).hexdigest()


def source(rows):
    stream=io.StringIO(newline="")
    writer=csv.writer(stream,lineterminator="\n")
    writer.writerow(FIELDS)
    for species,study,identity,mass,sex in rows:
        writer.writerow([study,identity,species,"region","island","Adult, 1 Egg Stage",
                         "id","Yes","2007-11-11","NA","NA","NA",mass,sex,"NA","NA","quoted, comment"])
    return stream.getvalue().encode()


class PalmerMappingTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work=Path(work.name)
        self.claim=json.loads((ROOT/"examples/library-plans/palmer-claim-adelie-accepted.json").read_bytes())
        self.claim["expected_difference_g"]={"num":100,"den":1}
        self.rows=[(SPECIES[0],"PAL0708",i,mass,sex) for i,(mass,sex) in enumerate(
                   [(4100,"MALE"),(4000,"FEMALE"),(4200,"NA"),("NA","MALE"),("NA","NA")],1)]
        self.rows.append((SPECIES[1],"PAL0809",1,5000,"MALE"))

    def run_cli(self,claim=None,rows=None,assertion=None,status="ACCEPTED",**pins):
        raw=source(self.rows if rows is None else rows)
        claim=copy.deepcopy(self.claim if claim is None else claim)
        claim["source_sha256"]=sha(raw)
        if assertion is None:assertion=compile_claim(claim,raw)[0]
        paths={"claim":json.dumps(claim).encode(),"source":raw,"assertion":assertion}
        args={}
        for name,value in paths.items():
            path=self.work/name;path.write_bytes(value)
            args[name]=str(path);args[name+"-sha256"]=sha(value)
        args.update({"mapping-schema-sha256":sha(MAPPING_SCHEMA.read_bytes()),
                     "assertion-schema-sha256":sha(RATIONAL_SCHEMA.read_bytes()),"expect-status":status})
        args.update(pins)
        return subprocess.run([sys.executable,"-m","axiom.palmer_claim",
                               *(x for k,v in args.items() for x in ("--"+k,v))],capture_output=True,timeout=30)

    def rejected(self,result):
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertEqual(result.stdout,b"")
        self.assertNotIn(b"Traceback",result.stderr)

    def test_real_complete_case_and_negative(self):
        result=self.run_cli()
        self.assertEqual(result.returncode,0,result.stderr)
        report=json.loads(result.stdout)
        stats=report["sample"]
        self.assertEqual([stats[k] for k in ("source_rows","species_rows","included_rows","excluded_rows","missing_sex","missing_mass","missing_both")],[6,5,2,3,2,2,1])
        self.assertEqual(stats["actual_difference_g"],{"num":100,"den":1})
        self.assertFalse(report["population_inference_performed"])
        c={**self.claim,"expected_difference_g":{"num":101,"den":1}}
        result=self.run_cli(claim=c,status="REJECTED")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["rational_result"]["counterexample"]["conclusion_lhs"],{"num":100,"den":1})
        self.rejected(self.run_cli(claim=c))

    def test_cross_product_oracle(self):
        rng=random.Random(137)
        for _ in range(50):
            males=[rng.randrange(1000,7000) for _ in range(rng.randrange(1,11))]
            females=[rng.randrange(1000,7000) for _ in range(rng.randrange(1,11))]
            rows=[(SPECIES[0],"PAL0708",i,v,s) for i,(v,s) in enumerate(
                [(v,"MALE") for v in males]+[(v,"FEMALE") for v in females],1)]
            raw,stats=compile_claim(self.claim,source(rows))
            q=stats["actual_difference_g"];n,d=q["num"],q["den"]
            self.assertEqual(n*len(males)*len(females),d*(sum(males)*len(females)-sum(females)*len(males)))
            terms=json.loads(raw)["conclusion"]["terms"]
            self.assertEqual(terms["male_sum"],{"num":1,"den":len(males)})
            self.assertEqual(terms["female_sum"],{"num":-1,"den":len(females)})

    def test_bad_rows_all_species_and_missing_groups(self):
        for bad in ((SPECIES[1],"PAL0809",1,5000,"MALE"),(SPECIES[1],"unknown",2,5000,"MALE"),
                    (SPECIES[1],"PAL0809",2,0,"MALE"),(SPECIES[1],"PAL0809",2,"500.0","MALE"),
                    (SPECIES[1],"PAL0809",2,1,""),(SPECIES[1],"PAL0809",2,"","MALE"),
                    ("unknown","PAL0809",2,5000,"MALE"),(SPECIES[1],"PAL0809","01",5000,"MALE")):
            with self.assertRaises(ValueError):
                compile_claim(self.claim,source(self.rows+[bad]))
        with self.assertRaises(ValueError):
            compile_claim(self.claim,source(self.rows[:1]))
        for raw in (source(self.rows).replace(b"Body Mass (g)",b"Body Mass (kg)"),
                    source(self.rows).replace(b'"quoted, comment"',b'"unterminated'),
                    source(self.rows)+b"extra\n"):
            with self.assertRaises((ValueError,csv.Error)):compile_claim(self.claim,raw)
        with self.assertRaises(ValueError):
            compile_claim({**self.claim,"expected_difference_g":{"num":200,"den":2}},source(self.rows))

    def test_strict_quote_syntax_entire_source(self):
        raw = source(self.rows)
        original = parse_samples(raw)
        self.assertEqual(parse_samples(raw.replace(b"\n", b"\r\n")), original)
        self.assertEqual(parse_samples(raw.replace(b'"quoted, comment"', b'"quoted, ""comment"""')), original)
        self.assertEqual(parse_samples(raw.replace(b'"quoted, comment"', b'"quoted,\ncomment"')), original)
        # Last row is outside the selected species. Validate every field,
        # including comments that do not affect the numerical calculation.
        prefix, _, suffix = raw.rpartition(b'"quoted, comment"')
        for bad in (b'Not enough "blood" for isotopes.', b'"closed"x', b'"unterminated',
                    b'"closed" ', b'abc"', b'"x""'):
            with self.assertRaises((ValueError,csv.Error)):
                compile_claim(self.claim, prefix+bad+suffix)
        with self.assertRaises(ValueError):
            parse_samples(raw.replace(b"\n", b"\r"))

    def test_repin_assertion_source_and_unsupported_claim(self):
        archive=compile_claim(self.claim,source(self.rows))[0]
        rows=copy.deepcopy(self.rows);rows[0]=(SPECIES[0],"PAL0708",1,4101,"MALE")
        self.rejected(self.run_cli(rows=rows,assertion=archive))
        forged=json.loads(archive);forged["conclusion"]["terms"]["male_sum"]={"num":2,"den":1}
        self.rejected(self.run_cli(assertion=(json.dumps(forged,sort_keys=True,indent=2)+"\n").encode()))
        for pin in ("claim-sha256","source-sha256","assertion-sha256","mapping-schema-sha256","assertion-schema-sha256"):
            self.rejected(self.run_cli(**{pin:"0"*64}))
        for update in ({"unit":"kg"},{"statistic":"female_minus_male"},{"missing_policy":"impute"},
                       {"species":"unknown"},{"expected_difference_g":{"num":200,"den":2}},{"command":"true"}):
            self.rejected(self.run_cli(claim={**self.claim,**update},assertion=archive))
