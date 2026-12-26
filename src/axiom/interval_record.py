"""Portable common verification records for independently checked interval certificates."""
from axiom.bernstein_certificate import CERT_SCHEMA, certificate_verification_report
from axiom.bernstein_interval import INTERVAL_SCHEMA
from axiom.identity_record import FormalProfile, main as formal_main, recheck as formal_recheck

INTERVAL_PROFILE=FormalProfile(
    INTERVAL_SCHEMA,CERT_SCHEMA,certificate_verification_report,
    "AXIOM independent integer Bernstein nonnegativity certificate verifier","cvr:nonnegativity:",
    "nonnegativity_established",
    ("The reviewed input is a formal univariate polynomial nonnegativity assertion over its exact declared closed rational interval, not an informal scientific claim.",
     "The independent integer polynomial expansion, direct affine Bernstein coefficient transform, exact arithmetic implementation and pinned schemas are trusted.",
     "Declared source commit, producer identity and historical execution time are not authenticated."),
    ("ACCEPTED establishes nonnegativity over the whole declared closed interval by a complete exact dyadic Bernstein certificate; REJECTED provides an independently evaluated negative rational counterexample inside that interval.",
     "Only bounded univariate polynomial expressions and intervals supported by the exact certificate verifier are covered; inconclusive non-proof records cannot be exported.",
     "No general positivity theorem, scientific truth or canonical registry admission is established."),
    __doc__,
)


def recheck(args):
    return formal_recheck(args,INTERVAL_PROFILE)


def main(argv=None):
    return formal_main(argv,INTERVAL_PROFILE)


if __name__=="__main__":
    raise SystemExit(main())
