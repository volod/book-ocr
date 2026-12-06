"""Small local taxonomies for the planted ontology book."""

import hashlib
import json
from pathlib import Path

from book_ocr.knowledge.core.contracts.vocabulary import KN_SEMANTIC_NAMESPACE

ROOT = "urn:book-ocr:test:taxonomy:"

# Includes qualified IDs, metadata, both hierarchy directions, and a foreign scheme member
# in the same file, as in KN Event Horizon's SKOS exports.
TURTLE = f"""\
@prefix ex: <urn:book-ocr:test:taxonomy:> .
@prefix kn: <{KN_SEMANTIC_NAMESPACE}> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

ex:main a skos:ConceptScheme ; kn:verificationState "verified" ;
    skos:hasTopConcept ex:sensor .
ex:foreign a skos:ConceptScheme ; kn:verificationState "unverified" .
ex:sensor a skos:Concept ; skos:prefLabel "Sensor"@en ;
    skos:prefLabel "Capteur"@fr ; skos:narrower ex:thruster .
ex:thruster a skos:Concept ; skos:inScheme ex:main ; skos:prefLabel "Thrusters"@en .
ex:geo a skos:Concept ; skos:inScheme ex:main ; skos:prefLabel "Geostationary orbit"@en .
ex:perigee a skos:Concept ; skos:inScheme ex:main ; skos:prefLabel "Perigee"@en ;
    skos:broader ex:geo .
ex:change a skos:Concept ; skos:inScheme ex:main ;
    skos:prefLabel "Change in velocity"@en ; skos:altLabel "Velocity change"@en .
ex:near a skos:Concept ; skos:inScheme ex:main ; skos:prefLabel "Feedline"@en .
ex:foreignOnly a skos:Concept ; skos:inScheme ex:foreign ; skos:prefLabel "Dry mass"@en .
ex:retired a skos:Concept ; skos:inScheme ex:main ; owl:deprecated true ;
    skos:prefLabel "Spacecraft"@en .
ex:collision a skos:Concept ; skos:inScheme ex:main ; skos:prefLabel "ACS"@en .
"""

TABLE = """\
id,pref_label,alt_labels,broader
sensor,Sensor,Detector,
sun,Sensor: Sun sensor,,sensor
dry,Sensor: Dry mass,,sensor
direct,Sun sensor,Sun direction detector,sensor
"""


def manifest(path: Path, scheme_id: str, *, verification: str | None = None) -> Path:
    data = {
        "file": path.name,
        "scheme_id": scheme_id,
        "publisher": "Planted reference press",
        "edition": "Test edition",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    if verification is not None:
        data["verification"] = verification
    destination = path.with_suffix(".yaml")
    destination.write_text(json.dumps(data), encoding="ascii")
    return destination


def planted_schemes(folder: Path) -> tuple[Path, Path]:
    turtle = folder / "main.ttl"
    turtle.write_text(TURTLE, encoding="ascii")
    table = folder / "sensors.csv"
    table.write_text(TABLE, encoding="ascii")
    return manifest(turtle, ROOT + "main"), manifest(table, "sensors")
