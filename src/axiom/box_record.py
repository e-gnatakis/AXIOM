"""Portable common verification records for independently checked bivariate box certificates."""
from axiom.box_certificate import CERT_SCHEMA, certificate_verification_report
from axiom.bernstein_box import BOX_SCHEMA
from axiom.identity_record import FormalProfile, main as formal_main, recheck as formal_recheck

BOX_PROFILE=FormalProfile(
    BOX_SCHEMA,CERT_SCHEMA,certificate_verification_report,
    "AXIOM independent integer tensor Bernstein box certificate verifier","cvr:box-nonnegativity:",
    "nonnegativity_established",
    ("The reviewed input is a formal bivariate polynomial nonnegativity assertion over its exact declared closed rational rectangle, not an informal scientific claim.",
     "The independent integer polynomial expansion, direct monomial tensor Bernstein coefficient transform, exact arithmetic implementation and pinned schemas are trusted.",
     "Declared source commit, producer identity and historical execution time are not authenticated."),
    ("ACCEPTED establishes nonnegativity over the whole declared closed rectangle by a complete exact prefix-partition tensor Bernstein certificate; REJECTED provides an independently evaluated negative rational counterexample inside that rectangle.",
     "Only bounded bivariate polynomial expressions and boxes supported by the exact certificate verifier are covered; inconclusive non-proof records cannot be exported.",
     "No general positivity theorem, scientific truth or canonical registry admission is established."),
    __doc__,
)


def recheck(args):
    return formal_recheck(args,BOX_PROFILE)


def main(argv=None):
    return formal_main(argv,BOX_PROFILE)


if __name__=="__main__":
    raise SystemExit(main())
