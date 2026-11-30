"""The "Matches My Preferences" rules are JavaScript (they run in the browser); this runs them under Node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def run_rules(cases):
    script = (
        "global.window = {}; require(process.argv[1]);"
        "const cases = JSON.parse(process.argv[2]);"
        "console.log(JSON.stringify(cases.map(c => window.JWPrefs.matches(c.row, c.detail).ok)));"
    )
    out = subprocess.run(["node", "-e", script, str(ROOT / "assets" / "preferences.js"), json.dumps(cases)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def case(title, location, **detail):
    return {"row": {"title": title, "location": location}, "detail": detail}


def test_matches_and_rejections():
    cases = [
        case("Capital Markets Specialist I (2027 Early Career Program)", "New York, New York, United States"),  # match
        case("Corporate Finance Intern (Summer 2027)", "New York, NY"),                                            # match
        case("Business Development Representative - Banking & Wealth", "New York City Office", experience="1–3 years in pipeline development"),  # wealth overrides 'sales-like'
        case("Business Controller Intern", "Hybrid - New York, NY"),                                               # hybrid is fine
        case("Compliance Associate", "London, UK"),                                                                 # not finance by title
        case("Finance Associate", "San Francisco, California"),                                                    # wrong place
        case("Credit Risk Intern", "Remote - UK"),                                                                  # remote only
        case("Senior Financial Analyst", "Chicago, IL"),                                                            # senior
        case("Finance Associate", "New York, NY", experience="5+ years in FP&A"),                                   # too many years
        case("Accounting Analyst", "Stockholm", salary="$60,000 - $65,000"),                                        # under the floor
        case("Treasury Analyst", "Dublin", language="Japanese, English"),                                           # other language required
        case("Software Engineer, Payments", "New York, NY"),                                                        # wrong field
        case("Accounting Analyst", "Chicago, IL", salary="$75,000 - $90,000", experience="2–3 years"),             # match
        case("AML Investigator", "New York, NY"),                                                                   # 'investigator' is not investing
        case("Retirement Client Relationship Manager", "New York, NY - Hybrid"),                                    # relationship managers are not senior
        case("Finance Manager", "New York, NY"),                                                                    # people managers are skipped
    ]
    assert run_rules(cases) == [True, True, True, True, False, False, False, False, False, False, False, False, True,
                                False, True, False]
