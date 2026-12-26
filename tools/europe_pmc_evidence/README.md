# Europe PMC evidence collection

This local research tool finds openly licensed case reports, caches source material
and verifies evidence references against it. It does not publish cases, change
PatientSpec, or supply values to the physiology engine.

The workflow is adapted from
[GTAgentClinic's Europe PMC tooling](https://github.com/eth-medical-ai-lab/GTAgentClinic/blob/6f38822d7bd03d6467b404740923f4a56aa7cbe6/scripts/library/fetch-europepmc.mjs).
See [NOTICE](NOTICE) and [LICENSE-APACHE-2.0.txt](LICENSE-APACHE-2.0.txt).

## Run

From the repository root with Python 3.11 or later:

~~~powershell
python -m tools.europe_pmc_evidence search "chronic kidney disease AND anaemia" --limit 10
python -m tools.europe_pmc_evidence fetch PMC6682249
python -m tools.europe_pmc_evidence inspect PMC6682249
python -m tools.europe_pmc_evidence verify path/to/evidence-record.json
~~~

The default cache is `.local/europe-pmc`, which is ignored by Git. To use
another location, put `--cache PATH` before the command. Do not commit the
cached full text or XML. Search results are candidates. Fetch checks the
article's explicit Creative Commons license URL and Europe PMC metadata before
publishing a cache entry. Only CC BY and CC0 are accepted. Restricted or
unconfirmed licenses are rejected.

Each cache entry contains `metadata.json`, `article.xml`, `article.txt` and
`manifest.json`. The manifest records the citation, license, source URLs,
retrieval time and SHA-256 hashes. Existing entries are verified and reused.
An invalid entry is never silently overwritten. Preserve it for inspection
before removing it manually and fetching again.

## Evidence references

Create a separate JSON record after reviewing the article. Its
`source_xml_sha256` must match the value under `sha256.article.xml` in the
manifest. For example, this is the structure of a record for a fictional
fixture, with placeholder hash and quotation:

~~~json
{
  "pmcid": "PMC1234567",
  "source_xml_sha256": "<64-character XML SHA-256>",
  "evidence": [
    {"field": "labs.haemoglobin", "quote": "Haemoglobin was 102 g/L."}
  ]
}
~~~

Verification checks source identity, hashes and whether each quotation occurs
in the extracted text. An ellipsis can separate fragments that appear in order.
The project limits each quotation to 29 words. This check does not establish
that a quotation supports the field, that a unit is correct, or that a
measurement belongs to the intended time or specimen. Review those details
against the article before using the record.

Preserve the publication's attribution and license when sharing adaptations.
Check individual figures, tables and other third-party material separately.
Published cases can be incomplete or affected by treatment and selection bias.
Record missing information as unknown and keep any simulated additions separate
from reported findings. A case report alone cannot establish causal equations
or clinical thresholds.

## Validation

~~~powershell
python -m unittest discover -s platform_tests -p "test_europe_pmc_evidence.py" -v
~~~

Tests use invented local XML and mocked HTTP responses. The search and fetch
commands require internet access. No external service is contacted by tests.
