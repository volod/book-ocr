"""Read the glossary and index once for accepted ontology and candidate publication."""

from book_ocr.knowledge.apparatus.glossary import glossary_claims
from book_ocr.knowledge.apparatus.index import index_claims
from book_ocr.knowledge.core.ontology.claims import Claims
from book_ocr.knowledge.ontology.source import BookSource


def apparatus_claims(source: BookSource) -> Claims:
    claims = Claims()
    for doc in source.docs:
        if doc.role == "glossary":
            claims.extend(glossary_claims(doc))
    claims.extend(
        index_claims([doc for doc in source.docs if doc.role == "index"], source.pages.printed)
    )
    return claims
