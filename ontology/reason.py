"""Command-line check of the ontology: reasoning, consistency and (optionally) the OWL API.

    python ontology/reason.py                # HermiT via Owlready2; refreshes the inference cache
    python ontology/reason.py --owlapi       # additionally parse and profile-check with the OWL API

The OWL API is the Java library on which Protege is built, so the second check
answers the question "will Protege open this file and classify it?" without
needing a desktop.  It needs a JDK (javac); HermiT.jar ships with Owlready2.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jouletutor import config  # noqa: E402
from jouletutor.ontology_service import OntologyService  # noqa: E402


def owl_api_report(ontology: Path, roundtrip: Path | None = None) -> dict[str, str]:
    """Compile and run ontology/tools/OwlCheck.java; returns its key=value output as a dictionary."""
    import owlready2

    hermit = Path(owlready2.__file__).parent / "hermit" / "HermiT.jar"
    with tempfile.TemporaryDirectory() as build:
        subprocess.run(
            [
                "javac",
                "-nowarn",
                "-cp",
                str(hermit),
                "-d",
                build,
                str(ROOT / "ontology" / "tools" / "OwlCheck.java"),
            ],
            check=True,
            capture_output=True,
        )
        args = ["java", "-Xmx2g", "-cp", f"{hermit}:{build}", "OwlCheck", str(ontology)] + (
            [str(roundtrip)] if roundtrip else []
        )
        out = subprocess.run(args, check=True, capture_output=True, text=True).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--owlapi", action="store_true", help="also validate with the OWL API (needs a JDK)"
    )
    args = parser.parse_args()

    kb = OntologyService(use_cache=False)  # forces a fresh HermiT run and rewrites the cache
    stats, m = kb.statistics(), kb.metrics
    if not m.get("inferred"):
        print(f"REASONING FAILED: {m.get('source')}  {m.get('reasoner_error', '')}")
        return 1
    print(f"ontology              {config.ONTOLOGY_PATH.name}")
    print(f"consistent            True (HermiT raised no inconsistency)")
    print(f"unsatisfiable classes {m.get('inconsistent_classes') or 'none'}")
    print(f"reasoning time        {m['reasoning_s']:.2f} s")
    print(f"classes               {stats['classes']}")
    print(f"object properties     {stats['object_properties']}")
    print(f"data properties       {stats['data_properties']}")
    print(f"individuals           {stats['individuals']}")
    print(f"SWRL rules            {stats['swrl_rules']}")
    print(f"triples asserted      {m['triples_asserted']}")
    print(f"triples inferred      {m['triples_inferred']}")
    print(f"inference cache       {config.INFERRED_PATH.name} refreshed")
    if args.owlapi:
        if shutil.which("javac") is None:
            print("OWL API check skipped: no JDK (javac) found")
            return 1
        report = owl_api_report(config.ONTOLOGY_PATH)
        for key in (
            "axioms_total",
            "axioms_logical",
            "owl2dl_in_profile",
            "owl2dl_violations",
            "hermit_consistent",
        ):
            print(f"OWL API {key:<19} {report.get(key, '?')}")
        return (
            0
            if report.get("owl2dl_in_profile") == "true"
            and report.get("hermit_consistent") == "true"
            else 1
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
