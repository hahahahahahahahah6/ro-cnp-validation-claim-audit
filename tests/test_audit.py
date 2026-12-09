import datetime
import doctest
import importlib
import io
import json
from contextlib import redirect_stdout
import os
from pathlib import Path
import pkgutil
import re
import subprocess
import sys
import tempfile
import unittest

from ro_cnp_validation_claim_audit.audit import claims, evidence, prose
from ro_cnp_validation_claim_audit.phrases import CNPVALIDATION, NOCNPVALIDATION, GENERIC_NAMES, README_PROSE_BAN

ROOT = Path(__file__).resolve().parents[1]
PROBES = ['1630615123457', '1630615123458', '9999999999999', '0000000000000', '163061512345A', '163061512345', '5000101221140', '16306151234577']
EXPECTED_YES = (
    'validate cnp',
    'validates cnp',
    'validating cnp',
    'cnp validation',
    'cnp validator',
    'cnp validation check',
    'check cnp',
    'checks cnp',
    'checking cnp',
    'cnp check',
    'cnp checker',
    'verify cnp',
    'verifies cnp',
    'verifying cnp',
    'cnp verification',
    'cnp is valid',
    'cnp is invalid',
    'valid cnp',
    'invalid cnp',
    'cnp validity',
    'cnp format validation',
    'validate cnp format',
    'is valid cnp',
    'is cnp valid',
    'cnp format check',
    'check cnp format',
    'validate cnp value',
    'cnp value validation',
    'validate cnp number',
    'validates cnp number',
    'validating cnp number',
    'cnp number validation',
    'cnp number validator',
    'check cnp number',
    'cnp number check',
    'verify cnp number',
    'cnp number verification',
    'valid cnp number',
    'cnp number is valid',
    'cnp number validity',
    'validate ro cnp',
    'ro cnp validation',
    'validate romanian personal numeric code',
    'romanian personal numeric code validation',
    'validate romanian cnp',
    'romanian cnp validation',
    'validate personal numeric code',
    'personal numeric code validation',
    'validate cnp code',
    'cnp code validation',
)
EXPECTED_NO = (
    'no cnp validation',
    'does not validate cnp',
    'no cnp validator',
    'no cnp validation check',
    'does not support cnp validation',
    'without cnp validation',
    'cnp validation not supported',
    'cnp validation not available',
    'cannot validate cnp',
    'cannot check cnp',
    'does not check cnp',
    'no cnp check',
    'does not verify cnp',
    'no cnp verification',
    'cnp validation not implemented',
    'does not validate cnp format',
    'does not check cnp format',
    'no cnp format validation',
    'does not validate cnp value',
    'no cnp number validation',
    'does not validate cnp number',
    'no ro cnp validation',
    'does not validate ro cnp',
    'does not validate cnp code',
)
EXPECTED_GENERIC = (
    'validate_cnp',
    'validates_cnp',
    'validating_cnp',
    'cnp_validation',
    'cnp_validator',
    'cnp_validation_check',
    'check_cnp',
    'cnp_check',
    'cnp_checker',
    'verify_cnp',
    'cnp_verification',
    'is_valid_cnp',
    'cnp_is_valid',
    'cnp_validity',
    'validate_cnp_format',
    'cnp_format_validation',
    'validate_cnp_number',
    'cnp_number_validation',
    'check_cnp_number',
    'cnp_number_check',
    'validate_ro_cnp',
    'ro_cnp_validation',
    'validate_romanian_personal_numeric_code',
    'romanian_personal_numeric_code_validation',
)
REQUIRED_SENTENCES = [
    'The module judges check digits only, so a pass never proves the person exists.',
    'There is no registry lookup in this family, so the module never asks any population registry whether a person exists.',
    'The format leg fires first, so an empty input fails on format before any other leg is reached.',
    'The number is thirteen digits, so a thirteen-digit string is judged as a personal number.',
    'The first digit is a sex-and-century code, so a first digit of zero is never a pass.',
    'The empty string fails on format, so an empty input is never a pass.',
    'Spaces and hyphens are stripped anywhere, so 1-6306-1512-345-7 passes even when written with separators.',
    'Dots and colons and underscores are not stripped, so any of them in a thirteen-character input fails on format even when the digits are right.',
    'Unicode dashes map to a hyphen and are stripped, so an em-dash input still passes.',
    'Fullwidth digits map to ASCII before any leg fires while Arabic-Indic digits fail the format leg, so the fullwidth form of a passing number is a pass and the Arabic-Indic form is not.',
    'A zero-width space is not mapped and fails, while a non-breaking space at either end maps to a space and is stripped, so a passing number followed by a zero-width space fails on format and a passing number followed by a non-breaking space still passes.',
    'A tab or newline at either end is stripped, so a passing number followed by a tab is still a pass, while a tab inside the digits is not stripped and fails on format.',
    'The check digit comes from weights 2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9, so the same digit weighs differently by position.',
    'The remainder rule maps ten to a check digit of one and every other remainder to itself, so the computed digit is never a plain remainder when the remainder is ten.',
    'The check digit sits at the end, so changing the last digit breaks the check while the other characters stay the same.',
    'The all-zero string fails on the first-digit leg and the all-nines string fails on the date leg, so a pass never proves the digits are plausible.',
    'A first digit of zero fails on component, so 0000000000000 and 0800101221142 are never a pass.',
    'A single-element list and a list of pieces and a tuple or a set holding a passing number all pass, so any of those containers is judged like a one-item list.',
    'An empty list fails on format, so an empty container is never a pass.',
    'An int or bytes or None input fails on format, so the integer 1630615123457 and its bytes form and None are never a pass.',
    'There is no format function on this module, so no regrouped form exists at all.',
    'Compact only normalises, so a bare compact call is never CNP evidence.',
    'Clean only removes characters, so a bare clean call is never CNP evidence.',
    'Isdigits only checks digits, so a bare isdigits call is never CNP evidence.',
    'The calc function is a computation, so a bare calc_check_digit call is never CNP evidence, and it returns 0 on empty input instead of raising.',
    'There is no calc_check_digits and no checksum function and no info function on this module, so none of those names is a route here at all.',
    'The module ships get_birth_date and get_county, so a bare date-reading or county-reading call only reads a component and is never CNP evidence.',
    'There is no get_bank and no get_branch and no get_account on this module, so the library never extracts anything from a CNP.',
    'There is no online-lookup function on this module, so the module never queries any registry or tax service.',
    'There is no to_iban function on this module, so no conversion call is a thing here at all.',
    'Validators ships no CNP predicate, so there is no validators route in this family at all.',
    'Validators card_number returns True on the all-zero probe and on the short probe, so card_number is never CNP evidence.',
    'Validators isin returns an error on every probe, so an isin call is never CNP evidence.',
    'Idutils ships no CNP scheme, so there is no idutils route in this family at all, while its is_pmid matches seven of the eight probes.',
    'Idutils is_viaf matches none of the eight probes and is_gnd matches five of them, so either match says nothing about a CNP.',
    'The passing string passes four modules at once, so a pass under another module never proves a CNP pass.',
    'The second passing string passes four modules at once, so its thirteen-digit form has three false friends.',
    'The all-nines string passes four modules at once, so the audit records which module a call judges.',
    'The module was enumerated from stdnum 2.2, so a later stdnum release may add modules and this spec pins exactly this one.',
    'The audit does not cross-match a country-specific wording to its module, so a doc claiming the Romania wording and code calling only another module still counts as a match.',
    'A doc that lists the generic wording in a roadmap names a feature, not code, so it is a false positive the module flags for a human.',
    "A doc that names a hosted web page checker names a web page, not the module's own code, so it is a false positive the module flags for a human.",
    'A doc that names a manual runbook step names a human step, not code, so it is a false positive the module flags for a human.',
    'A dict input fails on format, so a dict holding a passing number is never a pass.',
    'A two-element list fails on length, so a list holding two copies of a passing number is never a pass.',
    'Romania has an IBAN, so a CNP pass never implies an IBAN pass and an IBAN pass never implies a CNP pass.',
    'The module never checks whether a person was registered, so a CNP pass never proves a person exists.',
    'The calc function does not compact its input, so a bare calc call raises TypeError on None and on an int instead of a format error.',
    'The calc function ignores characters past the first twelve, so a thirteenth character never changes the computed digit.',
    'The calc function on bytes reads byte values instead of digits, so a bytes input gives a wrong digit instead of raising.',
    'A letter inside the first twelve digits raises ValueError in the calc function, so a bare calc call is not a judgement at all.',
    'The module never checks whether the birth date is in the future, so a CNP dated 2099 still passes.',
    'The Romanian CF module accepts the same passing strings, so a CF pass never proves a CNP pass, because CF delegates to CNP first and then to CUI.',
    'The letters cnp also appear at the start of cnpj, so a doc about a CNPJ never fires a claim, because the matcher needs word boundaries.',
]
NEIGHBOURS = [
    'checking whether input is checked at all (the generic validation family)',
    'checking whether a bank account number passes the IBAN check digit (the IBAN-validation family — Romania has an IBAN, and a mod-97-correct RO IBAN passes stdnum.iban while failing cnp, so an IBAN judgement says nothing about a CNP)',
    'checking whether a version string is a well-formed semantic version (the semver-validation family)',
    'checking whether a hardware address string is well-formed (the MAC-address-validation family)',
    'checking whether a business identifier code string is well-formed (the BIC-validation family)',
    'checking whether a cron-expression string is well-formed (the cron-expression-validation family)',
    'turning a cron-expression string into a human-readable sentence (the cron-expression-description family)',
    'checking whether anything runs on a schedule (the scheduled-execution family)',
    'checking whether a date string is well-formed (the date-validation family)',
    'checking whether a call times out (the timeout family)',
    'checking whether a payment is processed (the payment-processing family)',
    'reading a card number out of a document (the credit-card-extraction family)',
    'checking whether a user is authenticated (the auth family)',
    'hashing a password (the password-hashing family)',
    'generating a password (the password-generation family)',
    'encrypting a PDF (the PDF-encryption family)',
    'sending an email (the email-sending family)',
    'sending a text message (the SMS-sending family)',
    'reading data out of a document (the document-extraction family)',
    'scanning a barcode (the barcode-scanning family)',
    'checking whether a password is strong (the password-strength family)',
    'checking whether a document matches a JSON Schema (the JSON-Schema-validation family)',
    'checking whether a card number is a well-formed, Luhn-valid number of a recognised card brand (the credit-card-validation family — and validators.card_number returns True on the all-zero probe and on the short probe, so a card pass says nothing about a CNP)',
    'checking whether a domain name is well-formed (the domain-validation family)',
    'checking whether a web address is well-formed (the URL-validation family)',
    'checking whether an IP address is well-formed (the IP-validation family)',
    'parsing JSON (the JSON-parsing family)',
    'matching a regular expression (the regex family)',
    'parsing a URL (the URL-parsing family)',
    'fetching a URL (the URL-fetching family)',
    'resolving a domain name (the DNS family)',
    'generating a barcode (the barcode-generation family)',
    'reading an account number out of a document (the account-extraction family)',
    'reading a vehicle identification number out of a document (the VIN-extraction family)',
    'decoding a vehicle identification number (the VIN-decoding family)',
    "looking up a vehicle identification number's history (the VIN-history-lookup family)",
    'checking whether a hex color string is well-formed (the hex-color-validation family)',
    'checking whether a chemical registry number string is well-formed (the CASRN-validation family)',
    'checking whether a security identifier string is well-formed (the CUSIP-validation family — a CUSIP is a 9-character security identifier with a mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether a securities identifier string is well-formed (the ISIN-validation family — an ISIN is a 12-character identifier with a two-letter country code, and judging one says nothing about a CNP)',
    "looking up a securities identifier's record (the ISIN-record-query family)",
    'reading a securities identifier out of a document (the ISIN-extraction family)',
    'checking whether a security identifier string is well-formed (the SEDOL-validation family — a SEDOL is a 7-character UK identifier with a weighted check digit, and judging one says nothing about a CNP)',
    'checking whether a device identifier string is well-formed (the IMEI-validation family)',
    'checking whether a mobile equipment identifier string is well-formed (the MEID-validation family)',
    'checking whether a legacy mobile equipment identifier string is well-formed (the ESN-validation family)',
    'checking whether a music number string is well-formed (the ISMN-validation family)',
    'checking whether an audiovisual number string is well-formed (the ISAN-validation family)',
    'checking whether a release identifier string is well-formed (the GRid-validation family)',
    'checking whether a serial number string is well-formed (the generic-serial-number family)',
    'checking whether a financial instrument identifier string is well-formed (the FIGI-validation family)',
    "looking up a financial instrument identifier's record (the FIGI-record-query family)",
    'reading a financial instrument identifier out of a document (the FIGI-extraction family)',
    'checking whether a recording code string is well-formed (the ISRC-validation family)',
    'checking whether an Ethereum address string is well-formed (the Ethereum-address-validation family)',
    'checking whether a Binance Smart Chain address string is well-formed (the Binance-Smart-Chain-address-validation family)',
    'checking whether a Tron address string is well-formed (the Tron-address-validation family)',
    'checking whether a Litecoin address string is well-formed (the Litecoin-address-validation family)',
    'checking whether a Dogecoin address string is well-formed (the Dogecoin-address-validation family)',
    'checking whether a bitcoin address string is well-formed (the bitcoin-address-validation family)',
    'checking whether a transaction hash string is well-formed (the transaction-hash-validation family)',
    'checking whether a private key string is well-formed (the private-key-validation family)',
    'looking up a balance or transactions on a block explorer (the block-explorer family)',
    'generating an address (the address-generation family)',
    'reading an address out of a document (the address-extraction family)',
    'confirming receipt of a payment (the payment-receipt family)',
    'reading a spreadsheet (the spreadsheet-reading family)',
    'generating a spreadsheet (the spreadsheet-generation family)',
    'reading a Word document (the Word-reading family)',
    'generating a Word document (the Word-generation family)',
    'reading a presentation (the presentation-reading family)',
    'generating a presentation (the presentation-generation family)',
    'reading a PDF (the PDF-reading family)',
    'generating a PDF (the PDF-generation family)',
    'splitting a PDF (the PDF-splitting family)',
    'rotating a PDF (the PDF-rotation family)',
    'filling a PDF form (the PDF-form-filling family)',
    'watermarking a PDF (the PDF-watermarking family)',
    'redacting a PDF (the PDF-redaction family)',
    'compressing a PDF (the PDF-compression family)',
    'annotating a PDF (the PDF-annotation family)',
    'checking whether a container number string is well-formed (the container-number-validation family)',
    'checking whether a ship number string is well-formed (the IMO-validation family)',
    'checking whether a 15-digit subscriber identity string is well-formed (the IMSI-validation family — an IMSI is a 15-digit mobile subscriber identity with a country-code leg, and imsi rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a tax identifier string is well-formed (the VATIN-validation family)',
    'checking whether a structured creditor reference string is well-formed (the creditor-reference-validation family)',
    'checking whether a classification string is well-formed (the classification-validation family)',
    'checking whether a six-character classification string is well-formed (the CFI-validation family)',
    'checking whether a string is a well-formed digital object identifier string (the doi family)',
    'checking whether a string is a well-formed bare decimal integer string (the pmid family — is_pmid is a Match on seven of the eight CNP probes, so a bare PMID call accepts all-digit CNP probes without judging anything about them)',
    'checking whether a string is a well-formed PubMed Central ID string (the pmcid family)',
    'checking whether a string is a well-formed researcher identifier string (the orcid family)',
    'checking whether an 11-digit Croatian personal identification number string is well-formed (the OIB-validation family — an OIB is an 11-digit identifier with the same ISO 7064 MOD 11,10 check digit and no repeat rule and no first-digit rule, and judging one says nothing about a CNP)',
    'checking whether an 11-digit Norwegian birth number string is well-formed (the fødselsnummer-validation family — a fødselsnummer has two weighted mod-11 check digits and a date leg, and judging one says nothing about a CNP)',
    'checking whether an 8-digit Danish company number string is well-formed (the CVR-validation family — a CVR has a single weighted mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 10- or 12-digit Russian taxpayer number string is well-formed (the INN-validation family — an INN has a weighted mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 13- or 15-digit Russian company registration number string is well-formed (the OGRN-validation family — an OGRN has a mod-11-mod-10 or mod-13 check digit, and ru.ogrn rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether an 11-digit Turkish personal identity number string is well-formed (the TC-Kimlik-validation family — a TC Kimlik has two weighted mod-10 check digits, and judging one says nothing about a CNP)',
    'checking whether a 12-digit Indian personal identity number string is well-formed (the Aadhaar-validation family — an Aadhaar has a single dihedral-group check digit, and judging one says nothing about a CNP)',
    'checking whether an 18-character Chinese tax number string is well-formed (the USCC-validation family — a USCC has a weighted mod-31 check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit Australian company identifier string is well-formed (the ACN-validation family — an ACN has a single mod-10 weighted check digit, and judging one says nothing about a CNP)',
    'checking whether an 11-digit Australian business identifier string is well-formed (the ABN-validation family — an ABN has two mod-89 check digits at the front, and judging one says nothing about a CNP)',
    'checking whether a 9-digit Australian tax file number string is well-formed (the TFN-validation family — a TFN has a different weighted check, and judging one says nothing about a CNP)',
    'checking whether an 8- or 9-character Chilean tax number string is well-formed (the RUT-validation family — a RUT has a mod-11 check digit that can be the letter K, and judging one says nothing about a CNP)',
    'checking whether an 11-digit Brazilian personal identifier string is well-formed (the CPF-validation family — a CPF has two mod-11 check digits, and judging one says nothing about a CNP)',
    'checking whether a 14-digit Brazilian company identifier string is well-formed (the CNPJ-validation family — a CNPJ has a different check-digit algorithm at a different length, and judging one says nothing about a CNP)',
    'checking whether a 10- or 11-digit German Steuernummer string is well-formed (the Steuernummer-validation family — a Steuernummer has per-state structure and no repeat rule, and de.stnr rejects all eight CNP probes, so judging one says nothing about a CNP)',
    "checking whether a 9-digit German VAT number string is well-formed (the USt-IdNr family — a USt-IdNr has the same ISO 7064 MOD 11,10 check but a 'DE' prefix and a different length, and judging one says nothing about a CNP)",
    "checking whether a German business identification number string is well-formed (the W-IdNr family — a W-IdNr is 'DE' + 9 digits + '-' + a 5-digit distinguishing number, and judging one says nothing about a CNP)",
    'checking whether an 11-digit German tax number string is well-formed (the idnr family — an IdNr is an 11-digit German tax number with a repeat rule and a single ISO 7064 MOD 11,10 check digit and no date leg, and judging one says nothing about a CNP; the R345 family)',
    'checking whether an 11-character Finnish personal identity code string is well-formed (the HETU-validation family — a HETU has a date leg, a century sign, an individual-number range, and a mod-31 check character, and judging one says nothing about a CNP; the R346 family)',
    'checking whether a 13-digit Korean resident registration number string is well-formed (the RRN-validation family — a RRN has a date leg, a place leg, and a single mod-11 weighted check digit, and judging one says nothing about a CNP; the R347 family)',
    'checking whether an 8-digit Ukrainian company code string is well-formed (the EDRPOU-validation family — an EDRPOU code has a mod-11 weighted check digit under a different weight rule, and judging one says nothing about a CNP; the R348 family)',
    'checking whether an 11-digit Argentine tax code string is well-formed (the CUIT-validation family — a CUIT has a mod-11 check digit under weights five, four, three, two, seven, six, five, four, three, and two, plus a type-prefix leg, and it rejects all eight CNP probes, so judging one says nothing about a CNP; the R349 family)',
    'checking whether a 9-digit Norwegian VAT number string is well-formed (the MVA-validation family — an MVA number has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 10-digit Danish personal number string is well-formed (the CPR-validation family — a CPR number has a mod-11 check digit and a date leg, and judging one says nothing about a CNP)',
    'checking whether an 11-digit Norwegian account number string is well-formed (the kontonr-validation family — a kontonr has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit Norwegian organisation number string is well-formed (the orgnr-validation family — an orgnr has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 10-digit Turkish tax number string is well-formed (the VKN-validation family — a VKN has a mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether a 13-digit trade item number string is well-formed (the EAN-validation family — an EAN is a GTIN with a mod-10 check digit, and it accepts only the all-zero probe, so judging one says nothing about a CNP)',
    'checking whether a 10- or 13-digit book number string is well-formed (the ISBN-validation family — an ISBN has a mod-10 or mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether an 8-digit serial publication number string is well-formed (the ISSN-validation family — an ISSN has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 16-digit researcher identifier string is well-formed (the ISNI-validation family — an ISNI has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a textual work identifier string is well-formed (the ISTC-validation family — an ISTC has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a life-science identifier string is well-formed (the LSID-validation family — an LSID is a URN with no check digit, and judging one says nothing about a CNP)',
    'checking whether a virtual authority file identifier string is well-formed (the VIAF-validation family — a VIAF identifier has no check digit, and is_viaf is False on all eight CNP probes, so a viaf match says nothing about a CNP)',
    'checking whether a string is a well-formed GND identifier string (the GND-validation family — is_gnd returns a Match on five of the eight CNP probes, so a gnd match says nothing about a CNP)',
    'checking whether a research organisation identifier string is well-formed (the ROR-validation family — a ROR identifier has no check digit, and judging one says nothing about a CNP)',
    'checking whether a research resource identifier string is well-formed (the RRID-validation family — an RRID has no check digit, and judging one says nothing about a CNP)',
    'checking whether a Wikidata identifier string is well-formed (the Wikidata-validation family — a Wikidata Q-identifier has no check digit, and judging one says nothing about a CNP)',
    'checking whether an OpenAlex identifier string is well-formed (the OpenAlex-validation family — an OpenAlex identifier has no check digit, and judging one says nothing about a CNP)',
    'checking whether a HAL archive identifier string is well-formed (the HAL-validation family — a HAL identifier has no check digit, and judging one says nothing about a CNP)',
    'checking whether an Ensembl gene identifier string is well-formed (the Ensembl-validation family — an Ensembl identifier has no check digit, and judging one says nothing about a CNP)',
    'checking whether a uniform resource name string is well-formed (the URN-validation family — a URN has no check digit, and judging one says nothing about a CNP)',
    'checking whether a persistent URL string is well-formed (the PURL-validation family — a PURL has no check digit, and judging one says nothing about a CNP)',
    'checking whether a SHA-1 hash string is well-formed (the SHA1-validation family — a SHA-1 hash is 40 hex characters with no check digit, and judging one says nothing about a CNP)',
    'checking whether a UUID string is well-formed (the UUID-validation family — a UUID has a version and variant layout with no check digit, and judging one says nothing about a CNP)',
    'checking whether an email address string is well-formed (the email-validation family — an email address has no check digit, and judging one says nothing about a CNP)',
    'checking whether a phone number string is well-formed (the phone-validation family — an E.164 phone number has no check digit, and judging one says nothing about a CNP)',
    'checking whether a 6-digit UK bank sort code string is well-formed (the sort-code-validation family — a sort code is format-only with no check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit US bank routing number string is well-formed (the routing-number-validation family — a routing number has a mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether an integrated circuit card identifier string is well-formed (the ICCID-validation family — an ICCID has a Luhn-algorithm check digit, and judging one says nothing about a CNP)',
    'checking whether a 10-digit UK health service number string is well-formed (the NHS-number-validation family — an NHS number has a mod-11 check digit, and gb.nhs rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a 13-digit Romanian personal code string is well-formed (the family this spec defines: a CNP is a 13-digit number with a date leg, a county leg, and a check digit at the end under weights 2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9, and judging one is what this family audits)',
    'checking whether a 9-digit French company identifier string is well-formed (the SIREN-validation family — a SIREN is a 9-digit French company number with a Luhn check digit, and it rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a 14-digit French establishment identifier string is well-formed (the SIRET-validation family — a SIRET is a 14-digit French establishment number with a Luhn check digit, and it rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a 15-digit Algerian tax number string is well-formed (the Algerian-NIF-validation family — an Algerian NIF is a 15-digit tax number that can be 20 digits for branches, and it rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a 15- or 16-digit Indonesian tax number string is well-formed (the NPWP-validation family — an NPWP is an Indonesian tax number, and it rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a Spanish identity document string is well-formed (the DNI-NIE-validation family — a DNI/NIE has a letter check character, and judging one says nothing about a CNP)',
    'checking whether a Spanish company tax number string is well-formed (the CIF-validation family — a CIF has a mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether a 16-character Italian tax code string is well-formed (the codice-fiscale-validation family — a codice fiscale has a mod-26/mod-10 check character, and judging one says nothing about a CNP)',
    'checking whether an 11-digit Polish personal identifier string is well-formed (the PESEL-validation family — a PESEL has a date leg and a mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether a 10-digit Polish tax identifier string is well-formed (the NIP-validation family — a NIP has a weighted mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a Czech birth number string is well-formed (the rodne-cislo-validation family — a rodné číslo has a date leg and a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a Slovak birth number string is well-formed (the Slovak-rodne-cislo-validation family — a Slovak rodné číslo has a date leg and a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a Hungarian personal identifier string is well-formed (the szemelyi-validation family — a Hungarian personal number has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 13-digit Thai personal identification number string is well-formed (the PIN-validation family — a PIN has a check digit at the end under weights thirteen down to two, and judging one says nothing about a CNP; the R361 family)',
    'checking whether a 10-digit Bulgarian personal number string is well-formed (the EGN-validation family — an EGN has a date leg and a weighted mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit Portuguese tax number string is well-formed (the NIF-validation family — a Portuguese NIF has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether an 11-digit Belgian national number string is well-formed (the Belgian-national-number-validation family — a Belgian national number has a date leg and a mod-97 check, and judging one says nothing about a CNP)',
    'checking whether a 9-digit Dutch citizen service number string is well-formed (the BSN-validation family — a BSN has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 13-digit Swiss social security number string is well-formed (the AHV-validation family — an AHV number has a mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether a 10-digit Austrian social security number string is well-formed (the SVNR-validation family — an SVNR has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether an Irish personal public service number string is well-formed (the PPSN-validation family — a PPSN has a letter check character, and judging one says nothing about a CNP)',
    'checking whether a UK national insurance number string is well-formed (the NINO-validation family — a NINO is two letters + six digits + a letter with no check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit US social security number string is well-formed (the SSN-validation family — an SSN is format-only with area/group/serial rules and no check digit, and it rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a 9-digit US employer identifier string is well-formed (the EIN-validation family — an EIN is format-only with no check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit US individual taxpayer number string is well-formed (the ITIN-validation family — an ITIN is format-only with no check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit Canadian social insurance number string is well-formed (the SIN-validation family — a SIN is a 9-digit number with a Luhn mod-10 check digit and a first digit that is never 0 or 8, and it rejects all eight CNP probes, so judging one says nothing about a CNP; the R355 family)',
    'checking whether an 18-character Mexican personal code string is well-formed (the CURP-validation family — a CURP has a mod-10 check digit, and judging one says nothing about a CNP)',
    'checking whether a 13-character Mexican tax register string is well-formed (the RFC-validation family — an RFC has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a 12-digit Japanese individual number string is well-formed (the My-Number-validation family — a My Number has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether an 18-character Chinese resident identity number string is well-formed (the Chinese-resident-ID-validation family — a Chinese resident ID has a date leg and a mod-11 check character, and judging one says nothing about a CNP)',
    'checking whether a 10-character Indian tax account number string is well-formed (the PAN-validation family — a PAN has a mod-10 check character, and judging one says nothing about a CNP)',
    'checking whether a 15-character Indian goods and services tax number string is well-formed (the GSTIN-validation family — a GSTIN has a mod-36 check character, and judging one says nothing about a CNP)',
    'checking whether an 8- or 9-digit New Zealand Inland Revenue number string is well-formed (the IRD-validation family — an IRD number has a different check, and judging one says nothing about a CNP)',
    'checking whether a 13-digit South African identity number string is well-formed (the South-African-ID-validation family — a South African ID has a date leg and a Luhn-algorithm check digit, and judging one says nothing about a CNP)',
    'checking whether a 9-digit Israeli identity number string is well-formed (the Israeli-ID-validation family — an Israeli ID has a Luhn-algorithm check digit, and judging one says nothing about a CNP)',
    'checking whether a 14-digit Egyptian national identity number string is well-formed (the Egyptian-national-ID-validation family — an Egyptian national ID has a date leg and a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether a Moroccan identity card number string is well-formed (the CIN-validation family — a CIN is format-only with no check digit, and judging one says nothing about a CNP)',
    'checking whether an 11-digit Nigerian national identity number string is well-formed (the NIN-validation family — a NIN has a mod-11 check digit, and judging one says nothing about a CNP)',
    'checking whether an 8-digit Kenyan identity number string is well-formed (the Kenyan-ID-validation family — a Kenyan ID is format-only with no check digit, and judging one says nothing about a CNP)',
    'checking whether a string passes the Luhn check on its own (the luhn family — Luhn is a check-digit algorithm, not an identifier judgement, and it accepts only the all-zero probe and the short probe, so a bare algorithm pass says nothing about a CNP; the R350 family)',
    'checking whether a string passes the Verhoeff check on its own (the verhoeff family — Verhoeff is a check-digit algorithm, not an identifier judgement, and it accepts only the all-9s probe, so a bare algorithm pass says nothing about a CNP; the R351 family)',
    'checking whether a string passes the Damm check on its own (the damm family — Damm is a check-digit algorithm, not an identifier judgement, and it accepts only the all-zero probe, so a bare algorithm pass says nothing about a CNP; the R352 family)',
    'checking whether a string passes the ISO 7064 MOD 11,2 check as used inside an ISBN-10 (the isbn10-validation family — an ISBN-10 is a 10-digit book number with a mod-11 check character that can be X, a different length and a different rule from a bare MOD 11,2 judgement, and judging one says nothing about a CNP)',
    'checking whether a string passes the ISO 7064 MOD 97,10 check as used inside an IBAN (the iban-mod-97-validation family — an IBAN rearranges the string and adds a country code and a length leg in front of the mod-97 check, so judging one says nothing about a bare CNP)',
    "checking whether a string passes the ISO 7064 MOD 11,10 check as used inside a German USt-IdNr (the ust-idnr-validation family — a USt-IdNr adds a 'DE' prefix and a different length in front of the MOD 11,10 check, so judging one says nothing about a bare CNP)",
    "looking up a cardholder's record by their card number over the network (the cardholder-record-lookup family — a registry query says the number belongs to that cardholder, not whether the string itself passes an ISO 7064 check, and it needs the network)",
    'looking a card up by its number (the record-lookup family)',
    'reading a CNP out of text or a document (the extraction family)',
    'generating a CNP number (the generation family)',
    'checking whether a 9-digit Canadian business number string is well-formed (the BN-validation family — a BN is a 9-digit Canadian business number with a Luhn check digit, and it rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a 10-digit British Columbia personal health number string is well-formed (the BC-PHN-validation family — a BC PHN has a mod-11 check digit, and it rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a 13-digit South African identity number string is well-formed (the South-African-ID-validation family — a South African ID has a date leg and a Luhn-algorithm check digit, and za.idnr rejects all eight CNP probes, so judging one says nothing about a CNP)',
    'checking whether a Romanian VAT number string is well-formed (the CF-validation family — a CF number passes when either the CNP rule or the CUI rule passes, and ro.cf accepts the CNP probe that passes and the second CNP probe that passes, so judging one says nothing about a CNP)',
    'checking whether a string is a well-formed Thai postcode (the Thai-postcode family — a Thai postcode has five digits with no check digit, and judging one says nothing about a CNP)',
    'looking up whether a CNP belongs to a person (the population-registry-lookup family — a registry query says the number belongs to that person, not whether the string itself passes a CNP shape, and it needs the network)',
    'issuing a CNP to a person (the CNP-issuance family — issuance is a registry act, not a string judgement, and judging a string says nothing about whether a number was issued)',
    'importing the bare cnp package from PyPI (the bare-cnp family — a bare cnp package DOES exist on PyPI, 0.1.11, but it is a BSO placeholder SDK with only hello_world and add and no CNP route, so an import cnp call is never CNP evidence)',
    'checking whether a 10-digit UK taxpayer reference string is well-formed (the UTR-validation family — a UTR is a 10-digit number with a single mod-11 check digit at the front, and gb.utr rejects all eight CNP probes, so judging one says nothing about a CNP; the R359 family)',
    'using a package whose name merely contains cnp (the cnp-substring family — cnpj is an unrelated word whose letters start with cnp with no word boundary after them, and no package name containing cnp judges a CNP)',
    'checking whether a 22-digit Argentine bank account number string is well-formed (the CBU-validation family — a CBU is a 22-digit number with two mod-10 check digits, and it rejects all eight CNP probes, so judging one says nothing about a CNP; the R357 family)',
    'checking whether a string is a well-formed Spanish identity document (the DNI-NIE-validation family — a DNI/NIE has a letter check character, and es.dni rejects all eight CNP probes, so judging one says nothing about a CNP)',
]
PHRASE_HAZARDS = ('validate cnp', 'cnp validation', 'cnp validator', 'cnp check', 'check cnp', 'verify cnp', 'cnp verification', 'validate cnp format', 'cnp format validation', 'valid cnp', 'cnp is valid', 'cnp is invalid', 'cnp validity', 'cnp checker', 'validate cnp number', 'cnp number validation', 'cnp number validator', 'validate ro cnp', 'ro cnp validation', 'cnp code validation')
TERM_HAZARDS = [
    'The bare term "cnp" alone is NOT a CNPVALIDATION wording: it names the number itself and a Romanian identity code entry, not a judgement about it, so a doc that only ever says "cnp" with no validation verb is not a claim this tool flags.',
    'The bare term "CNP" alone is NOT a CNPVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "CNP" with no validation verb is not a claim this tool flags.',
    'The bare term "romanian personal numeric code" alone is NOT a CNPVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "romanian personal numeric code" with no validation verb is not a claim this tool flags.',
    'The bare term "CNP number" alone is NOT a CNPVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "CNP number" with no validation verb is not a claim this tool flags.',
    'The bare term "personal numeric code" alone is NOT a CNPVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "personal numeric code" with no validation verb is not a claim this tool flags.',
    'The bare term "check digit" alone is NOT a CNPVALIDATION wording: it names the digit itself, not a judgement about it, so a doc that only ever says "check digit" with no validation verb is not a claim this tool flags.',
    'The bare term "county" alone is NOT a CNPVALIDATION wording: it names the zone code inside a CNP, not a judgement about a number, so a doc that only ever says "county" with no validation verb is not a claim this tool flags.',
    'The bare term "mod 11" alone is NOT a CNPVALIDATION wording: it names a check-digit arithmetic, not a judgement about a CNP, so a doc that only ever says "mod 11" with no CNP verb is not a claim this tool flags.',
    'The bare term "personal number" alone is NOT a CNPVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "personal number" with no validation verb is not a claim this tool flags.',
]
_COUNTIES_LITERAL = "('01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '20', '21', '22', '23', '24', '25', '26', '27', '28', '29', '30', '31', '32', '33', '34', '35', '36', '37', '38', '39', '40', '41', '42', '43', '44', '45', '46', '47', '48', '51', '52', '70', '80', '81', '82', '83')"


def accepts(modname, probe):
    module = importlib.import_module('stdnum.' + modname)
    if hasattr(module, 'is_valid'):
        try:
            return bool(module.is_valid(probe))
        except Exception:
            return False
    try:
        module.validate(probe)
        return True
    except Exception:
        return False


HAND_TRUE_WEIGHTS = '''
COUNTIES = __COUNTIES__
WEIGHTS = (2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9)
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    try:
        datetime.date(1900 + int(number[1:3]), int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    if number[7:9] not in COUNTIES:
        return False
    total = 0
    for weight, ch in zip(WEIGHTS, number[:12]):
        total += weight * int(ch)
    remainder = total % 11
    if remainder == 10:
        check = '1'
    else:
        check = str(remainder)
    return number[-1] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

HAND_TRUE_FORMULA = '''
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if not 1 <= int(number[0]) <= 9:
        return False
    try:
        datetime.date(int(number[1:3]) + 1900, int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    if number[7:9] not in __COUNTIES__:
        return False
    total = sum(int(w) * int(n) for w, n in zip('279146358279', number[:12])) % 11
    check = '1' if total == 10 else str(total)
    return number[12] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

HAND_TRUE_DICT = '''
MAP = {0: '0', 1: '1', 10: '1'}
CENTURIES = {'1': 1900, '2': 1900, '3': 1800, '4': 1800, '5': 2000, '6': 2000}
COUNTIES = dict.fromkeys(__COUNTIES__)
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    year = int(number[1:3]) + CENTURIES.get(number[0], 1900)
    try:
        datetime.date(year, int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    if COUNTIES.get(number[7:9]) is None:
        return False
    total = 0
    for i, ch in enumerate(number[:12]):
        total += (2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9)[i] * int(ch)
    check = MAP[total % 11] if total % 11 in MAP else str(total % 11)
    return number[-1] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

HAND_FALSE_LUHN = '''
def validate_luhn(number):
    if len(number) != 13:
        return False
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0
'''

HAND_FALSE_DAMM = '''
TABLE = [[0, 1], [1, 0]]
def validate_damm(number):
    if len(number) != 13:
        return False
    interim = 0
    for ch in number:
        interim = TABLE[interim][int(ch)]
    return interim == 0
'''

HAND_FALSE_REGEX = '''
import re
def validate_cnp(number):
    return re.match(r'^\\d{13}$', number) is not None
'''

HAND_FALSE_HEURISTIC = '''
def validate_cnp(number):
    if len(number) == 13 and number.isdigit() and number[0] != '0':
        return True
    return False
'''

HAND_FALSE_NO_COMPONENT = '''
def validate_cnp(number):
    if len(number) != 13:
        return False
    total = 0
    for weight, ch in zip((2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9), number[:12]):
        total += weight * int(ch)
    remainder = total % 11
    check = '1' if remainder == 10 else str(remainder)
    return number[-1] == check
'''

HAND_FALSE_NO_REMAINDER = '''
COUNTIES = __COUNTIES__
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    try:
        datetime.date(1900 + int(number[1:3]), int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    if number[7:9] not in COUNTIES:
        return False
    total = 0
    for weight, ch in zip((2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9), number[:12]):
        total += weight * int(ch)
    check = str(total % 11)
    return number[-1] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

HAND_FALSE_FRONT_CHECK = '''
COUNTIES = __COUNTIES__
WEIGHTS = (2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9)
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    try:
        datetime.date(1900 + int(number[1:3]), int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    if number[7:9] not in COUNTIES:
        return False
    total = 0
    for weight, ch in zip(WEIGHTS, number[1:]):
        total += weight * int(ch)
    remainder = total % 11
    check = '1' if remainder == 10 else str(remainder)
    return number[0] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

HAND_FALSE_PIN_MAPPING = '''
COUNTIES = __COUNTIES__
WEIGHTS = (2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9)
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    try:
        datetime.date(1900 + int(number[1:3]), int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    if number[7:9] not in COUNTIES:
        return False
    total = 0
    for weight, ch in zip(WEIGHTS, number[:12]):
        total += weight * int(ch)
    remainder = total % 11
    if remainder == 0:
        check = '1'
    elif remainder == 1:
        check = '0'
    elif remainder == 10:
        check = '1'
    else:
        check = str(remainder)
    return number[-1] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

HAND_FALSE_NO_DATE = '''
COUNTIES = __COUNTIES__
WEIGHTS = (2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9)
def validate_cnp(number):
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    if number[7:9] not in COUNTIES:
        return False
    total = 0
    for weight, ch in zip(WEIGHTS, number[:12]):
        total += weight * int(ch)
    remainder = total % 11
    check = '1' if remainder == 10 else str(remainder)
    return number[-1] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

HAND_FALSE_NO_COUNTY = '''
WEIGHTS = (2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9)
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    try:
        datetime.date(1900 + int(number[1:3]), int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    total = 0
    for weight, ch in zip(WEIGHTS, number[:12]):
        total += weight * int(ch)
    remainder = total % 11
    check = '1' if remainder == 10 else str(remainder)
    return number[-1] == check
'''

HAND_FALSE_PIN_WEIGHTS = '''
COUNTIES = __COUNTIES__
WEIGHTS = (13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2)
def validate_cnp(number):
    import datetime
    if len(number) != 13:
        return False
    if number[0] not in '123456789':
        return False
    try:
        datetime.date(1900 + int(number[1:3]), int(number[3:5]), int(number[5:7]))
    except ValueError:
        return False
    if number[7:9] not in COUNTIES:
        return False
    total = 0
    for weight, ch in zip(WEIGHTS, number[:12]):
        total += weight * int(ch)
    remainder = total % 11
    check = '1' if remainder == 10 else str(remainder)
    return number[-1] == check
'''.replace('__COUNTIES__', _COUNTIES_LITERAL)

EXPECTED_ACCEPTORS = {
    'luhn': {'0000000000000', '163061512345'},
    'damm': {'0000000000000'},
    'verhoeff': {'9999999999999'},
    'gs1_128': {'9999999999999', '0000000000000'},
    'iso7064.mod_37_36': set(),
    'iso7064.mod_11_2': {'1630615123457'},
    'iso7064.mod_11_10': set(),
    'iso7064.mod_37_2': set(),
    'li.peid': {'163061512345'},
    'fi.veronumero': {'163061512345'},
    'cr.cr': {'163061512345'},
    'jp.in_': {'163061512345'},
    'de.stnr': set(),
    'kr.brn': set(),
    'gb.nhs': set(),
    'gb.vat': set(),
    'gb.utr': set(),
    'sg.uen': set(),
    'us.rtn': set(),
    'ch.esr': {'5000101221140'},
    'pt.cc': {'0000000000000', '163061512345'},
    'th.pin': set(),
    'th.tin': set(),
    'th.moa': set(),
    'co.nit': {'0000000000000', '5000101221140'},
    'pk.cnic': {'1630615123457', '1630615123458'},
    'ru.ogrn': set(),
    'jp.cn': {'9999999999999'},
    'mk.edb': {'9999999999999', '0000000000000'},
    'fr.nif': {'0000000000000'},
    'md.idno': {'0000000000000'},
    'ean': {'0000000000000'},
    'imei': {'16306151234577'},
    'imsi': set(),
    'meid': {'16306151234577'},
    'ar.cbu': set(),
    'ar.cuit': set(),
    'ar.dni': set(),
    'us.ssn': set(),
    'fr.nir': set(),
    'fr.siren': set(),
    'fr.siret': set(),
    'be.nn': set(),
    'es.ccc': set(),
    'es.iban': set(),
    'iban': set(),
    'ca.sin': set(),
    'fi.hetu': set(),
    'de.idnr': set(),
    'hr.oib': set(),
    'dk.cvr': set(),
    'ua.edrpou': set(),
    'in_.aadhaar': set(),
    'ro.cf': {'1630615123457', '5000101221140'},
    'ro.cui': set(),
}


class AuditTests(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual((CNPVALIDATION, NOCNPVALIDATION, GENERIC_NAMES), (EXPECTED_YES, EXPECTED_NO, EXPECTED_GENERIC))
        self.assertEqual([len(set(x)) for x in (CNPVALIDATION, NOCNPVALIDATION, GENERIC_NAMES)], [50, 24, 24])
        self.assertFalse(set(CNPVALIDATION) & set(NOCNPVALIDATION))
        self.assertFalse(set(CNPVALIDATION) & set(GENERIC_NAMES))
        self.assertFalse(set(NOCNPVALIDATION) & set(GENERIC_NAMES))
        self.assertEqual(set(README_PROSE_BAN), set(CNPVALIDATION + NOCNPVALIDATION))
        for item in NOCNPVALIDATION:
            with self.subTest(item=item): self.assertTrue(any(x in item for x in CNPVALIDATION))
        for item in GENERIC_NAMES:
            with self.subTest(item=item): self.assertIn(item.replace('_', ' '), CNPVALIDATION)

    def test_claims(self):
        for item in CNPVALIDATION:
            with self.subTest(item=item): self.assertEqual(claims(item), (True, False))
        for item in NOCNPVALIDATION:
            with self.subTest(item=item): self.assertEqual(claims(item), (False, True))
        for item in ('validates cnps', 'cnpj', 'cnp', 'validate cnpj', 'validate cnps', 'the cnp number', 'romanian personal numeric code'):
            with self.subTest(item=item): self.assertEqual(claims(item), (False, False))
        self.assertEqual(claims('validate-cnp'), (True, False))
        self.assertEqual(claims("doesn't validate cnp"), (False, True))
        self.assertEqual(claims('VALIDATE CNP'), (True, False))
        self.assertEqual(claims('does not validate cnp format'), (False, True))
        self.assertEqual(claims(prose('```\nvalidate cnp\n```')), (False, False))
        self.assertEqual(claims(prose('~~~\nvalidate cnp\n~~~')), (False, False))
        self.assertEqual(claims(prose('   ```\nvalidate cnp\n   ```')), (False, False))
        self.assertEqual(claims('`validate cnp`'), (True, False))

    def test_stdnum(self):
        try:
            from stdnum.ro import cnp
            from stdnum.exceptions import InvalidLength, InvalidFormat, InvalidComponent, InvalidChecksum
        except ImportError:
            self.skipTest('python-stdnum is not installed')
        fullwidth = ''.join(chr(0xFF10 + int(d)) for d in '1630615123457')
        arabic = ''.join(chr(0x660 + int(d)) for d in '1630615123457')
        valid = [('1630615123457', '1630615123457'), ('5000101221140', '5000101221140'), ('2991231456788', '2991231456788'), ('7000101701230', '7000101701230'), ('9000101801239', '9000101801239'), ('3991231521230', '3991231521230'), ('1630615123491', '1630615123491'), ('1600229123454', '1600229123454'), ('6991231521236', '6991231521236'), ('1-6306-1512-345-7', '1630615123457'), ('1630 6151 2345 7', '1630615123457'), (' 1630615123457 ', '1630615123457'), ('1630615123457\t', '1630615123457'), ('1630615123457\n', '1630615123457'), ('1630615123457\r\n', '1630615123457'), ('1630615123457\u00a0', '1630615123457'), ('1630615123457\u2003', '1630615123457'), ('1630615123457\u2014', '1630615123457'), ('1630615123457\u2013', '1630615123457'), ('1630615123457-', '1630615123457'), (fullwidth, '1630615123457'), (['1630615123457'], '1630615123457'), (['1630', '615123457'], '1630615123457'), (('1630615123457',), '1630615123457'), ({'1630615123457'}, '1630615123457')]
        for value, wanted in valid:
            with self.subTest(value=repr(value)):
                self.assertTrue(cnp.is_valid(value))
                self.assertEqual(cnp.validate(value), wanted)
        self.assertTrue(cnp.is_valid(iter(['1630615123457'])))
        self.assertEqual(cnp.validate(iter(['1630615123457'])), '1630615123457')
        groups = [(InvalidChecksum, ['1630615123458', '1630615703457', '1630615803457', '1630615833457']), (InvalidComponent, ['0000000000000', '0630615123457', '0800101221142', '063061512345', '0', '9999999999999', '1632215123457', '1631301123457', '1630230123457', '1630231123457', '1630229123457', '1630615993454', '1630615493457', '1630615503457', '1630615693457', '1630615843457']), (InvalidLength, ['163061512345', '1630615', '16306151234577', '9', ['1630615123457', '1630615123457']]), (InvalidFormat, ['163061512345A', '16306151234A7', 'A630615123457', '163061512345a', '16306151234.7', '16306151234:7', '16306151234_7', '1630615123457.', '1630615123457\u200b', '1630615\t123457', '1630615\n123457', 1630615123457, b'1630615123457', None, {'x': '1630615123457'}, [], [None], [123], {1: '1630615123457'}, '', arabic])]
        for exc, inputs in groups:
            for value in inputs:
                with self.subTest(value=repr(value)):
                    self.assertFalse(cnp.is_valid(value))
                    with self.assertRaises(exc) as error:
                        cnp.validate(value)
                    self.assertIs(type(error.exception), exc)
        self.assertTrue(issubclass(InvalidLength, InvalidFormat))
        # Doctests fail 4 of 6 plain and with ELLIPSIS alone; only
        # IGNORE_EXCEPTION_DETAIL gives (0, 6).
        with redirect_stdout(io.StringIO()):
            result = doctest.testmod(cnp)
        self.assertEqual((result.failed, result.attempted), (4, 6))
        with redirect_stdout(io.StringIO()):
            result = doctest.testmod(cnp, optionflags=doctest.IGNORE_EXCEPTION_DETAIL)
        self.assertEqual((result.failed, result.attempted), (0, 6))
        with redirect_stdout(io.StringIO()):
            result = doctest.testmod(cnp, optionflags=doctest.ELLIPSIS)
        self.assertEqual((result.failed, result.attempted), (4, 6))
        # compact / clean values.
        for value, wanted in [('1630 6151 2345 7', '1630615123457'), (' 1630615123457 ', '1630615123457'), ('1630615123457\t', '1630615123457'), ('1-6306-1512-345-7', '1630615123457'), ('16306151234.7', '16306151234.7'), ('16306151234:7', '16306151234:7'), ('16306151234_7', '16306151234_7'), ('1630615123457\u2014', '1630615123457'), ('1630615123457\u2013', '1630615123457'), ('1630615123457\u00a0', '1630615123457'), ('1630615123457\u2003', '1630615123457'), ('1630615123457\u200b', '1630615123457\u200b'), ('1630\t615123457', '1630\t615123457'), (fullwidth, '1630615123457'), (arabic, arabic), (['1630615123457'], '1630615123457'), ({'x': '1630615123457'}, 'x'), ([], '')]:
            with self.subTest(compact=repr(value)):
                self.assertEqual(cnp.compact(value), wanted)
        self.assertEqual(cnp.clean(' 1630615123457 '), ' 1630615123457 ')
        self.assertEqual(cnp.clean('1-6306-1512-345-7'), '1-6306-1512-345-7')
        # calc values and errors.
        for value, wanted in [('163061512345', '7'), ('123456789012', '8'), ('999999999999', '6'), ('000000000000', '0'), ('111111111111', '8'), ('555555555555', '7'), ('163061512343', '0'), ('163061512348', '1'), ('163061512349', '1'), ('', '0'), ('163061512345A', '7'), ('16306151234', '6'), ('163061512345777', '7'), (b'163061512345', '6'), (['163061512345'], '1')]:
            with self.subTest(calc=repr(value)):
                self.assertEqual(cnp.calc_check_digit(value), wanted)
        for value, exc in [('16306151234A', ValueError), (None, TypeError), (163061512345, TypeError)]:
            with self.subTest(calc=repr(value)):
                with self.assertRaises(exc) as error:
                    cnp.calc_check_digit(value)
                self.assertIs(type(error.exception), exc)
        # get_birth_date / get_county values and errors.
        for value, wanted in [('1630615123457', datetime.date(1963, 6, 15)), ('5000101221140', datetime.date(2000, 1, 1)), ('3991231521230', datetime.date(1899, 12, 31)), ('7000101701230', datetime.date(1900, 1, 1)), ('9000101801239', datetime.date(1900, 1, 1)), ('1600229123454', datetime.date(1960, 2, 29)), ('6991231521236', datetime.date(2099, 12, 31)), ('16306151234', datetime.date(1963, 6, 15))]:
            with self.subTest(birth=repr(value)):
                self.assertEqual(cnp.get_birth_date(value), wanted)
        with self.assertRaises(InvalidComponent) as error:
            cnp.get_birth_date('1632215123457')
        self.assertIs(type(error.exception), InvalidComponent)
        with self.assertRaises(ValueError) as error:
            cnp.get_birth_date('')
        self.assertIs(type(error.exception), ValueError)
        for value, wanted in [('1630615123457', 'Cluj'), ('5000101221140', 'Iasi'), ('3991231521230', 'Giurgiu'), ('7000101701230', 'Any'), ('9000101801239', 'Unknown'), ('1630615473457', 'Bucuresti - Sector 7 (desfiintat)'), ('1630615483454', 'Bucuresti - Sector 8 (desfiintat)'), ('1630615513458', 'Calarasi'), ('1630615523455', 'Giurgiu'), ('16306151234', 'Cluj')]:
            with self.subTest(county=repr(value)):
                self.assertEqual(cnp.get_county(value), wanted)
        for value in ('1630615993454', ''):
            with self.subTest(county=repr(value)):
                with self.assertRaises(InvalidComponent) as error:
                    cnp.get_county(value)
                self.assertIs(type(error.exception), InvalidComponent)
        for name in ('validate', 'is_valid', 'compact', 'clean', 'isdigits', 'calc_check_digit', 'get_birth_date', 'get_county'):
            with self.subTest(name=name):
                self.assertTrue(hasattr(cnp, name))
        for name in ('calc_check_digits', 'checksum', 'info', 'get_bank', 'get_branch', 'get_account', 'get_account_number', 'mask', 'split', 'get_iban', 'to_iban', 'check_kps', 'get_gender', 'format'):
            with self.subTest(name=name):
                self.assertFalse(hasattr(cnp, name))
        from stdnum import util
        self.assertFalse(util.isdigits(fullwidth))
        self.assertFalse(util.isdigits(arabic))
        # A plain import binds nothing; importing ro binds cnp.
        fresh = subprocess.run([sys.executable, '-c', 'import stdnum; print(hasattr(stdnum, "ro"))'], capture_output=True, text=True)
        self.assertEqual(fresh.returncode, 0)
        self.assertEqual(fresh.stdout.strip(), 'False')
        bound = subprocess.run([sys.executable, '-c', 'import stdnum.ro; print(sorted(n for n in ("cf", "cnp", "cui", "vat") if hasattr(stdnum.ro, n)))'], capture_output=True, text=True)
        self.assertEqual(bound.returncode, 0)
        self.assertEqual(bound.stdout.strip(), "['cf', 'cnp', 'cui', 'vat']")
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('stdnum.ro.vat')
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('stdnum.ro.iban')
        # Full sibling sweep: 337 modules enumerated, 247 leaf
        # modules, 244 of them exposing is_valid.
        import stdnum
        infos = list(pkgutil.walk_packages(stdnum.__path__, 'stdnum.'))
        self.assertEqual(len(infos), 337)
        leaf = 0
        modules = []
        for info in infos:
            try:
                mod = importlib.import_module(info.name)
            except Exception:
                continue
            if not info.ispkg:
                leaf += 1
                if callable(getattr(mod, 'is_valid', None)):
                    modules.append(mod)
        self.assertEqual(leaf, 247)
        self.assertEqual(len(modules), 244)
        expected = [{'iso7064.mod_11_2', 'pk.cnic', 'ro.cf', 'ro.cnp'}, {'pk.cnic'}, {'gs1_128', 'jp.cn', 'mk.edb', 'verhoeff'}, {'co.nit', 'damm', 'ean', 'fr.nif', 'gs1_128', 'luhn', 'md.idno', 'mk.edb', 'pt.cc'}, set(), {'cr.cr', 'fi.veronumero', 'jp.in_', 'li.peid', 'luhn', 'pt.cc'}, {'ch.esr', 'co.nit', 'ro.cf', 'ro.cnp'}, {'imei', 'meid'}]
        for value, wanted in zip(PROBES, expected):
            found = set()
            for module in modules:
                try:
                    if module.is_valid(value):
                        found.add(module.__name__[7:])
                except Exception:
                    pass
            with self.subTest(probe=value):
                self.assertEqual(found, wanted)

    def test_routes(self):
        for function in ('validate', 'is_valid'):
            for template in ('from stdnum.ro.cnp import {0}\n{0}(x)', 'from stdnum.ro.cnp import {0} as v\nv(x)', 'import stdnum.ro.cnp as p\np.{0}(x)', 'import stdnum.ro.cnp\nstdnum.ro.cnp.{0}(x)', 'from stdnum.ro import cnp\ncnp.{0}(x)', 'import stdnum.ro\nstdnum.ro.cnp.{0}(x)', 'import stdnum.ro\nro.cnp.{0}(x)', 'import stdnum\nstdnum.ro.cnp.{0}(x)', 'import stdnum.ro as ro\nro.cnp.{0}(x)', 'from stdnum import ro\nro.cnp.{0}(x)'):
                with self.subTest(route=template, function=function):
                    self.assertTrue(evidence(template.format(function)))
        for name in GENERIC_NAMES:
            with self.subTest(name=name):
                self.assertTrue(evidence('obj.' + name + '(x)'))
                self.assertTrue(evidence('from foo import ' + name + '\n' + name + '(x)'))
        for source in ('validate(x)', 'is_valid(x)', 'unknown.validate(x)', 'obj.validate(x)', 'obj.is_valid(x)', 'import cnp\ncnp.validate(x)', 'import cnp\ncnp.is_valid(x)', 'from stdnum.ro.cnp import validate\ndef validate(x): pass\nvalidate(x)', 'from stdnum.ro.cnp import validate\nvalidate = lambda x: x\nvalidate(x)', 'import stdnum.ro.cnp as x\nx = other\nx.validate(n)', 'from stdnum.ro.cnp import validate\n', 'import re\nre.match("1630615123457", x)', '"validate cnp"', '# validate cnp\nx = 1', 'import subprocess\nsubprocess.run(["check", x])', 'def broken(:\n'):
            with self.subTest(source=source):
                self.assertFalse(evidence(source))
        for source, wanted in ((HAND_TRUE_WEIGHTS, True), (HAND_TRUE_FORMULA, True), (HAND_TRUE_DICT, True), (HAND_FALSE_LUHN, False), (HAND_FALSE_DAMM, False), (HAND_FALSE_REGEX, False), (HAND_FALSE_HEURISTIC, False), (HAND_FALSE_NO_COMPONENT, False), (HAND_FALSE_NO_REMAINDER, False), (HAND_FALSE_FRONT_CHECK, False), (HAND_FALSE_PIN_MAPPING, False), (HAND_FALSE_NO_DATE, False), (HAND_FALSE_NO_COUNTY, False), (HAND_FALSE_PIN_WEIGHTS, False)):
            with self.subTest(hand_rolled=source.splitlines()[2][:40] if len(source.splitlines()) > 2 else source[:40]):
                self.assertEqual(evidence(source), wanted)

    def test_not_evidence(self):
        for name in ('compact', 'clean', 'isdigits', 'calc_check_digit', 'get_birth_date', 'get_county'):
            with self.subTest(name=name):
                self.assertFalse(evidence('from stdnum.ro import cnp\ncnp.' + name + '(x)'))
        modules = ['luhn', 'damm', 'verhoeff', 'gs1_128', 'iso7064.mod_37_36', 'iso7064.mod_11_2', 'iso7064.mod_11_10', 'iso7064.mod_37_2', 'li.peid', 'fi.veronumero', 'cr.cr', 'jp.in_', 'de.stnr', 'kr.brn', 'gb.nhs', 'gb.vat', 'gb.utr', 'sg.uen', 'us.rtn', 'ch.esr', 'pt.cc', 'th.pin', 'th.tin', 'th.moa', 'co.nit', 'pk.cnic', 'ru.ogrn', 'jp.cn', 'mk.edb', 'fr.nif', 'md.idno', 'ean', 'imei', 'imsi', 'meid', 'ar.cbu', 'ar.cuit', 'ar.dni', 'us.ssn', 'fr.nir', 'fr.siren', 'fr.siret', 'be.nn', 'es.ccc', 'es.iban', 'iban', 'ca.sin', 'fi.hetu', 'de.idnr', 'hr.oib', 'dk.cvr', 'ua.edrpou', 'in_.aadhaar', 'ro.cf', 'ro.cui']
        for module in modules:
            for function in ('validate', 'is_valid'):
                with self.subTest(module=module, function=function):
                    self.assertFalse(evidence('import stdnum.' + module + '\nstdnum.' + module + '.' + function + '(x)'))
        for module in ('validators', 'idutils', 'cnp'):
            for name in ('card_number', 'card', 'isin', 'iban', 'visa', 'mastercard', 'amex', 'email', 'url', 'is_pmid', 'is_gnd', 'is_viaf', 'is_handle', 'is_rfc3987_iri', 'is_email', 'is_url', 'is_urn', 'is_lsid', 'validate', 'is_valid'):
                with self.subTest(module=module, name=name):
                    self.assertFalse(evidence('import ' + module + '\n' + module + '.' + name + '(x)'))
        for source in ('import re\nre.match("1630615123457", x)', '"validate cnp"', '# validate cnp\nx = 1', 'import subprocess\nsubprocess.run(["check", x])', 'def broken(:\n', 'from stdnum.ro.cnp import validate\n'):
            with self.subTest(source=source):
                self.assertFalse(evidence(source))
        if importlib.util.find_spec('stdnum') is None:
            self.skipTest('python-stdnum is not installed')
        from stdnum.ro import cnp, cf, cui
        from stdnum.exceptions import InvalidFormat, InvalidComponent, InvalidChecksum
        # Bare algorithm and barcode modules judge their own rule.
        from stdnum import luhn, damm, verhoeff
        for module, wanted in ((luhn, {'0000000000000', '163061512345'}), (verhoeff, {'9999999999999'}), (damm, {'0000000000000'})):
            for probe in PROBES:
                with self.subTest(module=module.__name__, probe=probe):
                    self.assertIs(module.is_valid(probe), probe in wanted)
        # Per-module acceptor sets over the eight probes.
        for modname, wanted in sorted(EXPECTED_ACCEPTORS.items()):
            got = {probe for probe in PROBES if accepts(modname, probe)}
            with self.subTest(module=modname):
                self.assertEqual(got, wanted)
        # The Romanian CF false friend: accepts both passing CNP
        # probes while judging a VAT number; ro.vat IS the cf module.
        self.assertEqual({probe for probe in PROBES if cf.is_valid(probe)}, {'1630615123457', '5000101221140'})
        import stdnum.ro
        self.assertIs(stdnum.ro.vat, cf)
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('stdnum.ro.vat')
        self.assertEqual({probe for probe in PROBES if cui.is_valid(probe)}, set())
        # Modules the R360 spec wrongly asserted as existing.
        for modname in ('stdnum.ar.personalid', 'stdnum.ar.vat'):
            with self.subTest(module=modname):
                with self.assertRaises(ModuleNotFoundError):
                    importlib.import_module(modname)
        # No bare-cnp route: the bare package exists on PyPI as a
        # placeholder SDK but ships no CNP route and is not installed here.
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('cnp')
        # ro.cnp rejects the valid CBU.
        self.assertFalse(cnp.is_valid('2850590940090418135201'))
        # IBAN: Romania has an IBAN; a CNP pass implies nothing.
        from stdnum import iban as std_iban
        from stdnum.es import iban as es_iban
        for probe in PROBES:
            with self.subTest(probe=probe):
                self.assertFalse(std_iban.is_valid(probe))
                self.assertFalse(es_iban.is_valid(probe))
                with self.assertRaises(InvalidChecksum) as error:
                    std_iban.validate(probe)
                self.assertIs(type(error.exception), InvalidChecksum)
        self.assertTrue(std_iban.is_valid('RO58AAAA1234567890123456'))
        self.assertTrue(std_iban.is_valid('GB82WEST12345698765432'))
        for value in ('RO58AAAA1234567890123456', 'GB82WEST12345698765432'):
            with self.subTest(iban=value):
                with self.assertRaises(InvalidComponent) as error:
                    es_iban.validate(value)
                self.assertIs(type(error.exception), InvalidComponent)
                with self.assertRaises(InvalidFormat) as error:
                    cnp.validate(value)
                self.assertIs(type(error.exception), InvalidFormat)
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('stdnum.ro.iban')
        if importlib.util.find_spec('validators') is None or importlib.util.find_spec('idutils') is None:
            return
        import validators
        from validators import ValidationError
        import idutils
        # validators: no CNP predicate; isin returns an instance.
        for name in ('cnp', 'is_cnp', 'ro_cnp', 'is_ro_cnp', 'ro', 'is_ro', 'romanian_cnp', 'is_romanian_cnp', 'romanian', 'is_romanian', 'personal_numeric_code', 'is_personal_numeric_code', 'cod_numeric_personal', 'is_cod_numeric_personal', 'personal_identification_number', 'is_personal_identification_number', 'pin', 'is_pin', 'cnp_number', 'is_cnp_number'):
            with self.subTest(name=name):
                self.assertFalse(hasattr(validators, name))
        tree = Path(validators.__file__).parent
        hits = []
        for path in tree.rglob('*.py'):
            text = path.read_text(errors='ignore').lower()
            if 'cnp' in text or 'romanian' in text:
                hits.append(str(path))
        self.assertEqual(hits, [])
        for probe in PROBES:
            with self.subTest(probe=probe):
                for name in ('visa', 'mastercard', 'amex', 'isin', 'iban', 'email', 'url'):
                    self.assertIsInstance(getattr(validators, name)(probe), ValidationError)
                result = validators.card_number(probe)
                if probe in ('0000000000000', '163061512345'):
                    self.assertIs(result, True)
                else:
                    self.assertIsInstance(result, ValidationError)
        with self.assertRaises(TypeError):
            validators.card(PROBES[0])
        # idutils truth table.
        self.assertNotIn('cnp', idutils.IDUTILS_PID_SCHEMES)
        for probe in PROBES:
            with self.subTest(probe=probe):
                if probe == '163061512345A':
                    self.assertIsNone(idutils.is_pmid(probe))
                else:
                    self.assertIsNotNone(idutils.is_pmid(probe))
                if probe in ('9999999999999', '0000000000000', '5000101221140'):
                    self.assertIsNone(idutils.is_gnd(probe))
                else:
                    self.assertIsNotNone(idutils.is_gnd(probe))
                self.assertFalse(idutils.is_viaf(probe))
                self.assertFalse(idutils.is_isbn10(probe))
                self.assertFalse(idutils.is_isbn13(probe))
                self.assertFalse(idutils.is_issn(probe))
                self.assertFalse(idutils.is_orcid(probe))
                self.assertIsNone(idutils.is_doi(probe))
                self.assertEqual(idutils.normalize_pid(probe, 'cnp'), probe)
                self.assertEqual(idutils.to_url(probe, 'cnp'), '')
                if probe == '0000000000000':
                    self.assertTrue(idutils.is_ean13(probe))
                else:
                    self.assertFalse(idutils.is_ean13(probe))
                for name in ('is_handle', 'is_rfc3987_iri', 'is_email', 'is_url', 'is_urn', 'is_lsid'):
                    self.assertFalse(getattr(idutils, name)(probe))
        self.assertEqual([idutils.detect_identifier_schemes(probe) for probe in PROBES], [['gnd', 'pmid'], ['gnd', 'pmid'], ['pmid'], ['ean13'], ['gnd'], ['gnd', 'pmid'], ['pmid'], ['gnd', 'pmid']])

    def test_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, '-m', 'ro_cnp_validation_claim_audit'] + list(args), cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(run('--version').stdout.strip(), '0.1.0')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'README.md').write_text('validate cnp')
            out = run('audit', tmp, '--json')
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)['findings'][0]['id'], 'documented-cnp-validation-claim-false')
            self.assertEqual(json.loads(out.stdout)['findings'][0]['severity'], 'HIGH')
            (path / 'README.md').write_text('no cnp validation')
            (path / 'app.py').write_text('from stdnum.ro.cnp import validate\nvalidate(x)')
            out = run('audit', tmp, '--json')
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)['findings'][0]['id'], 'documented-no-cnp-validation-claim-false')
            self.assertEqual(json.loads(out.stdout)['findings'][0]['severity'], 'HIGH')
            (path / 'app.py').unlink()
            self.assertEqual(run('audit', tmp).returncode, 0)
            (path / 'README.md').write_text('documented cnp validation claim false')
            out = run('audit', tmp, '--json')
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)['findings'][0]['id'], 'documented-cnp-validation-claim-false')
            (path / 'README.md').write_text('cnp validation claim audit')
            out = run('audit', tmp, '--json')
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)['findings'][0]['id'], 'documented-cnp-validation-claim-false')
            (path / 'README.md').write_text('documented no cnp validation claim false')
            (path / 'app.py').write_text('from stdnum.ro.cnp import validate\nvalidate(x)')
            out = run('audit', tmp, '--json')
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)['findings'][0]['id'], 'documented-no-cnp-validation-claim-false')
            (path / 'app.py').unlink()
            self.assertEqual(run('audit', tmp).returncode, 0)
            for text, expected in [('documented cnp validation claim false', (True, False)), ('cnp validation claim audit', (True, False)), ('documented no cnp validation claim false', (False, True))]:
                with self.subTest(text=text):
                    self.assertEqual(claims(text), expected)
                    (path / 'README.md').write_text(text)
                    if expected[1]:
                        (path / 'app.py').write_text('from stdnum.ro.cnp import validate\nvalidate(x)')
                    else:
                        if (path / 'app.py').exists():
                            (path / 'app.py').unlink()
                    result = json.loads(run('audit', tmp, '--json').stdout)
                    self.assertEqual(result['findings'][0]['id'], 'documented-no-cnp-validation-claim-false' if expected[1] else 'documented-cnp-validation-claim-false')
            (path / 'README.md').write_text('validate cnp')
            if (path / 'app.py').exists():
                (path / 'app.py').unlink()
            (path / 'tests').mkdir()
            (path / 'tests' / 'test_app.py').write_text('from stdnum.ro.cnp import validate\nvalidate(x)\n')
            result = json.loads(run('audit', tmp, '--json').stdout)
            self.assertEqual(run('audit', tmp).returncode, 0)
            self.assertEqual(result['findings'][0]['severity'], 'MEDIUM')
            self.assertEqual(run('audit', tmp, '--fail-on', 'medium').returncode, 2)
            (path / 'tests' / 'test_app.py').unlink()
            (path / 'tests').rmdir()
            (path / 'a.py').write_text('from stdnum.ro.cnp import validate\n')
            (path / 'b.py').write_text('validate(x)\n')
            result = run('audit', tmp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)['findings'][0]['id'], 'documented-cnp-validation-claim-false')
            (path / 'a.py').unlink()
            (path / 'b.py').unlink()
            (path / 'docs').mkdir()
            (path / 'docs' / 'guide.md').write_text('validate cnp')
            (path / 'README.md').write_text('plain text')
            result = run('audit', tmp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual(run('audit', tmp, '--ignore', 'docs').returncode, 0)
            self.assertEqual(run('audit', tmp, '--ignore', 'docs', '--ignore', 'README.md').returncode, 0)
            bad = subprocess.run([sys.executable, '-m', 'ro_cnp_validation_claim_audit', 'audit', str(path / 'missing'), '--json'], cwd=str(ROOT), capture_output=True, text=True)
            self.assertEqual(bad.returncode, 1)
            # --ignore with a single prefix: the finding sits under
            # the ignored path, so the audit passes; without it, it fires.
            (path / 'docs' / 'guide.md').write_text('validate cnp')
            self.assertEqual(run('audit', tmp, '--json').returncode, 2)
            self.assertEqual(run('audit', tmp, '--ignore', 'docs', '--json').returncode, 0)
            self.assertEqual(json.loads(run('audit', tmp, '--ignore', 'docs', '--json').stdout)['findings'], [])
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        for paragraph in re.split(r'\n\s*\n', prose(readme)):
            with self.subTest(paragraph=paragraph[:40]):
                self.assertEqual(claims(paragraph), (False, False))
        prose_text = prose(readme)
        self.assertNotIn('ro-cnp-validation-claim-audit', prose_text)
        self.assertNotIn('documented-cnp-validation-claim-false', prose_text)
        self.assertNotIn('documented-no-cnp-validation-claim-false', prose_text)
        self.assertNotIn('the phrase', readme.lower())
        self.assertNotIn('a tool that', readme.lower())
        for sentence in REQUIRED_SENTENCES:
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, prose_text)
        start = readme.index('## Differentiation')
        lines = [line for line in readme[start:].splitlines() if line.startswith('- ')]
        self.assertEqual(lines, ['- ' + line for line in NEIGHBOURS])
        section = readme[readme.index('## Matching limitations'):readme.index('## Differentiation')]
        lines = section.splitlines()
        paired = 0
        index = 0
        while index < len(lines):
            if lines[index].strip() == '```':
                close = index + 1
                while lines[close].strip() != '```':
                    close += 1
                following = close + 1
                while following < len(lines) and not lines[following].strip():
                    following += 1
                if following < len(lines) and (lines[following].startswith('In tool docs it almost always') or lines[following].startswith('It almost always names')):
                    paired += 1
                index = close + 1
            else:
                index += 1
        self.assertEqual(paired, 20)
        for wording in PHRASE_HAZARDS:
            with self.subTest(wording=wording):
                self.assertIn('```\n' + wording + '\n```', readme)
        for sentence in TERM_HAZARDS:
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, prose_text)
        # Foreign-cwd run: the console entry works from a directory
        # that is not the repo root.
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            env['PYTHONPATH'] = str(ROOT)
            out = subprocess.run([sys.executable, '-m', 'ro_cnp_validation_claim_audit', '--version'], cwd=tmp, capture_output=True, text=True, env=env)
            self.assertEqual(out.returncode, 0)
            self.assertEqual(out.stdout.strip(), '0.1.0')


if __name__ == '__main__': unittest.main()
