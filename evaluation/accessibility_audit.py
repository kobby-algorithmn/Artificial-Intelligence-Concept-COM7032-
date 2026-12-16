"""Automated accessibility audit of every page with axe-core (WCAG 2.x level A and AA rules).

    npm install axe-core            # once, anywhere
    streamlit run app.py --server.port 8765 --server.headless true &
    JOULETUTOR_DATA=/some/empty/folder python evaluation/seed_learner.py   # the learner 'alex'
    python evaluation/accessibility_audit.py http://localhost:8765 path/to/node_modules/axe-core/axe.min.js
    python evaluation/accessibility_audit.py http://localhost:8765 path/to/axe.min.js --night   # night appearance

With --night the same views are audited after choosing Night in the sidebar's Appearance switch, and the
results go to results/accessibility_night.json.

An automated checker finds only the subset of accessibility problems that can be
detected by rule (for example missing labels and low contrast); it does not
replace testing with assistive technology or with disabled users.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL, AXE = sys.argv[1], Path(sys.argv[2])
NIGHT = "--night" in sys.argv[3:]
OUT = Path(__file__).resolve().parent / "results" / ("accessibility_night.json" if NIGHT else "accessibility.json")
PAGES = [
    "My pathway",
    "Learn",
    "Practise",
    "Progress",
    "Ask the tutor",
    "Ontology explorer",
    "About and privacy",
]
RUN = """async () => {
  const r = await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']}});
  return {violations: r.violations.map(v => ({id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length,
                                              example: v.nodes[0].target.join(' ').slice(0, 160)})),
          passes: r.passes.length, incomplete: r.incomplete.length};
}"""


def audit(page, name: str) -> dict:
    page.add_script_tag(path=str(AXE))
    result = page.evaluate(RUN)
    print(
        f"{name:<20} rules passed {result['passes']:>3}   violated {len(result['violations'])}   "
        f"elements affected {sum(v['nodes'] for v in result['violations'])}"
    )
    return dict(page=name, **result)


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(2500)
        results = [] if NIGHT else [audit(page, "Sign-in")]
        page.get_by_role("button", name="Explore with a demonstration learner").click()
        page.wait_for_timeout(6000)
        if NIGHT:  # the choice is kept after signing out, so the sign-in page is audited in night too
            sidebar = page.locator("section[data-testid='stSidebar']")
            sidebar.get_by_role("radio", name="Night", exact=True).click()
            page.wait_for_timeout(2200)
        for name in PAGES:
            page.locator("section[data-testid='stSidebar'] label").filter(has_text=name).click()
            page.wait_for_timeout(2200)
            results.append(audit(page, name))
        # a problem with its free-body diagram open (learner 'alex' starts on a work problem)
        page.get_by_role("button", name="Sign out").click()
        page.wait_for_timeout(1500)
        if NIGHT:
            results.insert(0, audit(page, "Sign-in"))
        page.get_by_role("textbox", name="Choose a nickname").fill("alex")
        page.get_by_role("button", name="Start learning").click()
        page.wait_for_timeout(2500)
        page.get_by_role("button", name="Start").click()
        page.wait_for_timeout(2200)
        page.get_by_text("W = F s cos θ", exact=True).click()
        page.get_by_role("button", name="Confirm principle").click()
        page.wait_for_timeout(2200)
        page.get_by_role("button", name="Show free-body diagram").click()
        page.wait_for_timeout(2200)
        results.append(audit(page, "Practise, diagram open"))
        version = page.evaluate("() => axe.version")
        browser.close()
    by_rule: dict[str, dict] = {}
    for r in results:
        for v in r["violations"]:
            row = by_rule.setdefault(
                v["id"],
                dict(impact=v["impact"], help=v["help"], pages=0, elements=0, example=v["example"]),
            )
            row["pages"] += 1
            row["elements"] += v["nodes"]
    OUT.write_text(
        json.dumps(
            dict(
                axe_version=version,
                rule_set="WCAG 2.0/2.1/2.2 level A and AA",
                **({"appearance": "night"} if NIGHT else {}),
                pages=results,
                by_rule=by_rule,
            ),
            indent=1,
        )
    )
    print(
        "rules violated:", {k: (v["impact"], v["pages"], v["elements"]) for k, v in by_rule.items()}
    )


if __name__ == "__main__":
    main()
