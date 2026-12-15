"""Compare two versions of the ontology file statement by statement.

    python evaluation/compare_ontology_versions.py OLD.owl NEW.owl

Blank nodes (anonymous classes, restrictions and lists) are matched with
rdflib's canonical graph comparison, so the result does not depend on how
either file happens to number them.  The script prints the statements that
were removed, and the added statements about entities that already existed
in OLD; statements about entities that are new in NEW are only counted.
It was used to check which Protégé captures of 25 November 2026 still show
the final file after the free-body diagrams were added (docs/measurements.md).
"""
from __future__ import annotations

import sys
from collections import Counter

from rdflib import BNode, Graph, URIRef
from rdflib.compare import graph_diff, to_isomorphic

PREFIXES = {"http://www.semanticweb.org/jouletutor/ontologies/2026/wep-tutor#": ":",
            "http://www.w3.org/2002/07/owl#": "owl:", "http://www.w3.org/1999/02/22-rdf-syntax-ns#": "rdf:",
            "http://www.w3.org/2000/01/rdf-schema#": "rdfs:"}


def short(term) -> str:
    if isinstance(term, BNode):
        return f"_:{str(term)[:8]}"
    if isinstance(term, URIRef):
        text = str(term)
        for iri, prefix in PREFIXES.items():
            text = text.replace(iri, prefix)
        return text
    return repr(str(term))  # a literal


def main(old_path: str, new_path: str) -> None:
    old, new = Graph(), Graph()
    old.parse(old_path, format="xml")
    new.parse(new_path, format="xml")
    _, removed, added = graph_diff(to_isomorphic(old), to_isomorphic(new))
    named_before = {s for s in old.subjects() if isinstance(s, URIRef)}
    print(f"{len(old)} statements before, {len(new)} after: {len(removed)} removed, {len(added)} added")
    print("removed:")
    for s, p, o in sorted(removed, key=str):
        print("  ", short(s), short(p), short(o))
    about_old = Counter((short(p),) for s, p, o in added if s in named_before)
    print("added about entities that existed before (property: count):")
    for (p,), count in sorted(about_old.items()):
        print(f"   {p}: {count}")
    print(f"added about new entities or new anonymous nodes: {len(added) - sum(about_old.values())}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
