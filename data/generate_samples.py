"""Generate the synthetic contract corpus and its ground-truth labels.

The corpus is deliberately synthetic (no real third-party paper) and spans a
spread of green/amber/red positions so the eval is meaningful. Labels are
declared by hand here - the *expected* assessment a lawyer would give - and are
NOT produced by running the engine, so the eval genuinely tests the engine.

Run:  python data/generate_samples.py
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
CONTRACTS = ROOT / "contracts"
LABELS = ROOT / "eval" / "labels.yaml"

NDA_TEMPLATE = """{title}

This {title_cap} ("Agreement") is entered into between {party_a} ("Party A") and {party_b} ("Party B").

1. Purpose. The parties wish to explore a potential business relationship and may disclose Confidential Information to one another for that purpose.

2. Confidential Information. "Confidential Information" means non-public information disclosed by one party to the other, whether orally or in writing, that is designated as confidential or would reasonably be understood to be confidential.

3. Obligations. {mutual_clause}

4. Term. This Agreement shall have a term of {term} from the Effective Date.

5. Survival. The confidentiality obligations shall survive {confidentiality}.

6. Liability. {liability}

7. Governing Law. This Agreement shall be governed by the laws of {law}.
{assignment}
8. Entire Agreement. This Agreement constitutes the entire agreement between the parties regarding its subject matter.
"""

ORDER_FORM_TEMPLATE = """ORDER FORM

This Order Form is entered into between PortSwigger Ltd ("Supplier") and {customer} ("Customer") for the provision of the Services described below.

1. Services and Fees. The Supplier shall provide the subscription Services set out in Schedule 1 in consideration for the Fees stated therein.

2. Payment Terms. Payment shall be made within {payment} days of the date of a valid invoice.

3. Term and Renewal. This Order Form shall commence on the Effective Date and shall automatically renew for successive twelve-month terms unless either party gives notice of non-renewal at least {renewal} days before the end of the then-current term.

4. Termination. Either party may terminate this Order Form for convenience on {termination} days' written notice.

5. Liability. {liability}

6. Governing Law. This Order Form shall be governed by the laws of {law}.

7. Entire Agreement. This Order Form, together with its Schedules, constitutes the entire agreement between the parties.
"""

MUTUAL = "The confidentiality obligations apply mutually to both parties, each acting as discloser and recipient of Confidential Information."
ONE_SIDED = "This is a one-way (unilateral) arrangement under which only the Recipient is bound to protect the Discloser's Confidential Information."
ASSIGN_CONSENT = "\n8a. Assignment. Neither party may assign this Agreement without the other party's prior written consent.\n"


def nda(title_mutual: bool, **kw) -> str:
    title = "MUTUAL NON-DISCLOSURE AGREEMENT" if title_mutual else "ONE-WAY NON-DISCLOSURE AGREEMENT"
    return NDA_TEMPLATE.format(
        title=title,
        title_cap=title.title().replace("Nda", "NDA"),
        party_a="Acme Holdings Ltd",
        party_b="PortSwigger Ltd",
        mutual_clause=MUTUAL if title_mutual else ONE_SIDED,
        term=kw["term"],
        confidentiality=kw["confidentiality"],
        liability=kw["liability"],
        law=kw["law"],
        assignment=kw.get("assignment", "\n"),
    )


def order_form(**kw) -> str:
    return ORDER_FORM_TEMPLATE.format(
        customer=kw.get("customer", "Globex Corporation"),
        payment=kw["payment"],
        renewal=kw["renewal"],
        termination=kw["termination"],
        liability=kw["liability"],
        law=kw["law"],
    )


LIAB_CAPPED_NDA = "Each party's aggregate liability under this Agreement shall be capped at an amount equal to 12 months' fees."
LIAB_UNCAPPED_NDA = "Each party shall have unlimited liability under this Agreement."
LIAB_CAPPED_OF = "The Supplier's aggregate liability under this Order Form shall be capped at an amount equal to 12 months' fees."
LIAB_UNCAPPED_OF = "The Supplier shall have unlimited liability under this Order Form."

EW = "England and Wales"
US = "the State of New York, USA"
IE = "the Republic of Ireland"

# (filename, builder, expected-flags). Expected = the human assessment.
CORPUS = [
    ("nda_clean", nda(True, term="2 (two) years", confidentiality="for a period of 3 years following termination",
                       liability=LIAB_CAPPED_NDA, law=EW, assignment=ASSIGN_CONSENT),
     "mutual_nda", dict(governing_law="green", mutual="green", term_years="green",
                        confidentiality_duration_years="green", liability_cap_months="green",
                        assignment_requires_consent="green")),

    ("nda_us_law", nda(True, term="2 (two) years", confidentiality="for a period of 3 years following termination",
                       liability=LIAB_CAPPED_NDA, law=US, assignment=ASSIGN_CONSENT),
     "mutual_nda", dict(governing_law="red", mutual="green", term_years="green",
                        confidentiality_duration_years="green", liability_cap_months="green",
                        assignment_requires_consent="green")),

    ("nda_perpetual_confidentiality", nda(True, term="2 (two) years", confidentiality="in perpetuity",
                       liability=LIAB_CAPPED_NDA, law=EW, assignment=ASSIGN_CONSENT),
     "mutual_nda", dict(governing_law="green", mutual="green", term_years="green",
                        confidentiality_duration_years="red", liability_cap_months="green",
                        assignment_requires_consent="green")),

    ("nda_long_term", nda(True, term="6 (six) years", confidentiality="for a period of 5 years following termination",
                       liability=LIAB_CAPPED_NDA, law=EW, assignment=ASSIGN_CONSENT),
     "mutual_nda", dict(governing_law="green", mutual="green", term_years="red",
                        confidentiality_duration_years="green", liability_cap_months="green",
                        assignment_requires_consent="green")),

    ("nda_one_sided", nda(False, term="2 (two) years", confidentiality="for a period of 3 years following termination",
                       liability=LIAB_UNCAPPED_NDA, law=EW, assignment=ASSIGN_CONSENT),
     "mutual_nda", dict(governing_law="green", mutual="red", term_years="green",
                        confidentiality_duration_years="green", liability_cap_months="red",
                        assignment_requires_consent="green")),

    ("nda_eu_silent_assignment", nda(True, term="4 (four) years", confidentiality="for a period of 5 years following termination",
                       liability=LIAB_CAPPED_NDA, law=IE, assignment="\n"),
     "mutual_nda", dict(governing_law="amber", mutual="green", term_years="amber",
                        confidentiality_duration_years="green", liability_cap_months="green",
                        assignment_requires_consent="amber")),

    ("of_clean", order_form(payment=30, renewal=30, termination=30, liability=LIAB_CAPPED_OF, law=EW),
     "order_form", dict(governing_law="green", payment_terms_days="green", liability_cap_months="green",
                        auto_renewal_notice_days="green", termination_notice_days="green")),

    ("of_uncapped_liability", order_form(payment=30, renewal=30, termination=30, liability=LIAB_UNCAPPED_OF, law=EW),
     "order_form", dict(governing_law="green", payment_terms_days="green", liability_cap_months="red",
                        auto_renewal_notice_days="green", termination_notice_days="green")),

    ("of_long_payment", order_form(payment=75, renewal=30, termination=30, liability=LIAB_CAPPED_OF, law=EW),
     "order_form", dict(governing_law="green", payment_terms_days="red", liability_cap_months="green",
                        auto_renewal_notice_days="green", termination_notice_days="green")),

    ("of_auto_renewal_trap", order_form(payment=30, renewal=90, termination=30, liability=LIAB_CAPPED_OF, law=EW),
     "order_form", dict(governing_law="green", payment_terms_days="green", liability_cap_months="green",
                        auto_renewal_notice_days="red", termination_notice_days="green")),

    ("of_us_law_45day", order_form(payment=45, renewal=30, termination=30, liability=LIAB_CAPPED_OF, law=US),
     "order_form", dict(governing_law="red", payment_terms_days="amber", liability_cap_months="green",
                        auto_renewal_notice_days="green", termination_notice_days="green")),

    ("of_short_payment", order_form(payment=10, renewal=30, termination=60, liability=LIAB_CAPPED_OF, law=EW),
     "order_form", dict(governing_law="green", payment_terms_days="red", liability_cap_months="green",
                        auto_renewal_notice_days="green", termination_notice_days="amber")),
]


def main() -> None:
    CONTRACTS.mkdir(parents=True, exist_ok=True)
    LABELS.parent.mkdir(parents=True, exist_ok=True)
    labels = {}
    for name, text, ctype, flags in CORPUS:
        (CONTRACTS / f"{name}.txt").write_text(text, encoding="utf-8")
        labels[f"{name}.txt"] = {"contract_type": ctype, "flags": flags}
    LABELS.write_text(yaml.safe_dump(labels, sort_keys=True), encoding="utf-8")
    print(f"Wrote {len(CORPUS)} contracts to {CONTRACTS} and labels to {LABELS}")


if __name__ == "__main__":
    main()
