import html

from jobwatcher.details import degree_of, experience_of, extract, language_of, salary_of
from jobwatcher.build import build_details
from conftest import AS, GH, LV, gh_raw


def gh_job(text):  # Greenhouse returns escaped HTML
    return {"id": 1, "content": html.escape(f"<p>{text}</p>")}


def test_greenhouse_pulls_all_four_items_from_html_description():
    job = gh_job("Requirements: Bachelor's degree in Finance or Accounting. 5+ years of experience in financial planning. "
                 "Fluent in English and Spanish. The base salary range is $120,000 - $150,000 per year.")
    assert extract("greenhouse", job) == {
        "salary": "$120,000 - $150,000", "degree": "Bachelor's degree in Finance or Accounting",
        "language": "English, Spanish", "experience": "5+ years in financial planning"}


def test_items_not_stated_are_left_out():
    assert extract("greenhouse", gh_job("Join our team and help us grow. Great benefits.")) == {}
    assert extract("greenhouse", {"id": 2}) == {}  # an older raw file with no description


def test_lever_structured_salary_and_plain_description():
    job = {"id": "a", "descriptionPlain": "You have 3-5 years of experience in credit risk.",
           "salaryRange": {"min": 90000, "max": 120000, "currency": "USD", "interval": "per-year-salary"}}
    got = extract("lever", job)
    assert got["salary"].startswith("$90,000 – $120,000")
    assert got["experience"] == "3–5 years in credit risk"


def test_ashby_structured_compensation():
    job = {"id": "u", "descriptionPlain": "Master's degree preferred.",
           "compensation": {"summaryComponents": [
               {"compensationType": "Salary", "interval": "1 YEAR", "currencyCode": "USD", "minValue": 211400, "maxValue": 290600},
               {"compensationType": "EquityPercentage", "interval": "NONE", "minValue": None, "maxValue": None}]}}
    got = extract("ashby", job)
    assert got["salary"] == "$211,400 – $290,600 per year"
    assert got["degree"] == "Master's degree (preferred)"


def test_salary_ignores_bonuses_and_company_revenue():
    assert salary_of("greenhouse", {}, "We offer a $10,000 relocation bonus. We raised $500 million in funding.") == ""
    assert salary_of("greenhouse", {}, "Pay range: $23.00 - $27.00 per hour.") == "$23.00 - $27.00"


def test_salary_ignores_benefit_caps_but_keeps_single_pay_figures():
    assert salary_of("greenhouse", {}, "Fertility HRA (up to $10,000 per year). Group retirement plan.") == ""
    assert salary_of("greenhouse", {}, "Starting Salary: $94,000 annually.") == "$94,000"
    assert salary_of("greenhouse", {}, "Starting On Target Earnings: $137,500 annually.") == "$137,500"


def test_salary_range_on_its_own_line_uses_the_line_above():
    text = "Below we list the base salary range for this position.\nNew York City: $120,000 - $135,000\nThis job may also earn a bonus."
    assert salary_of("greenhouse", {}, text) == "$120,000 - $135,000"
    assert salary_of("greenhouse", {}, "We raised $500 million.\nOur offices: $30 - $40 coffee budget.") == ""


def test_degree_levels_and_not_required():
    assert degree_of("A Bachelor's or Master's degree is required.") == "Master's or Bachelor's degree"
    assert degree_of("PhD in statistics.") == "PhD"
    assert degree_of("No degree required for this role.") == "Not required"
    assert degree_of("We value curiosity.") == ""


def test_language_needs_a_fluency_cue():
    assert language_of("Fluency in Japanese and English is required.") == "Japanese, English"
    assert language_of("Our customers include the Spanish government.") == ""


def test_experience_forms():
    assert experience_of("Minimum of 3 years of relevant experience.") == "3+ years"
    assert experience_of("7+ years of work experience in FP&A, including forecasting.") == "7+ years in FP&A"
    assert experience_of("Join us for a great career.") == ""


def test_build_details_uses_each_postings_last_raw_appearance(raw_dir, write_raw):
    write_raw("2026-01-01", GH, {"jobs": [{"id": 1, "title": "A", "content": html.escape("<p>2 years of experience in audit.</p>")}]})
    write_raw("2026-01-02", GH, {"jobs": [{"id": 1, "title": "A", "content": html.escape("<p>4 years of experience in tax.</p>")}]})
    write_raw("2026-01-03", GH, gh_raw(9))  # posting 1 removed: it keeps what its last listing said
    d = build_details(raw_dir, {GH.name: GH})
    assert d == {"greenhouse-acme:1": {"experience": "4 years in tax"}}
