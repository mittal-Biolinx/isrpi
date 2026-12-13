import json
from types import SimpleNamespace

from app.services.extraction.heuristic import extract_people
from app.services.extraction.llm import extract_with_llm
from app.services.extraction.pdf import pdf_to_pseudo_html, pdf_to_text

from .conftest import SITE


def test_directory_extraction():
    html = (SITE / "people" / "faculty.html").read_text()
    people = {p.name: p for p in extract_people(html, "http://t/people/faculty.html", "directory")}
    assert set(people) == {"Anita Rao", "Vikram Sethi", "Meera K. Iyer", "Rahul Deshpande", "Sana Qureshi"}
    a = people["Anita Rao"]
    assert a.designation == "Principal Scientist"
    assert a.email == "anita.rao@testinst.res.in"
    assert a.department == "Department of Bioprocess Technology"
    assert "monoclonal antibodies" in a.research_interests
    assert a.profile_url == "http://t/people/anita-rao.html"
    assert people["Vikram Sethi"].email == "vsethi@testinst.res.in"
    assert people["Sana Qureshi"].department is None  # not on page -> null, never guessed
    assert people["Rahul Deshpande"].email is None


def test_profile_extraction():
    html = (SITE / "people" / "anita-rao.html").read_text()
    [p] = extract_people(html, "http://t/people/anita-rao.html", "profile")
    assert p.name == "Anita Rao" and p.orcid == "0000-0002-1825-0097" and "phd" in p.qualifications
    assert "CHO cell culture" in p.research_interests and "Publications" not in p.research_interests


def test_scholar_list_extraction():
    html = (SITE / "people" / "scholars.html").read_text()
    people = {p.name: p for p in extract_people(html, "http://t/people/scholars.html", "phd_list")}
    assert set(people) == {"Priya Nair", "Arjun Menon", "Kavya Reddy"}
    p = people["Priya Nair"]
    assert p.is_scholar and p.supervisor_name == "Anita Rao" and p.registration_year == 2022
    assert p.topic.startswith("Glycosylation control in CHO cell culture")


def test_pdf_extraction():
    text = pdf_to_text((SITE / "docs" / "staff-list.pdf").read_bytes())
    assert "Leela Fernandes" in text
    people = {p.name: p for p in extract_people(pdf_to_pseudo_html(text), "http://t/docs/staff-list.pdf", "directory")}
    assert {"Leela Fernandes", "Omar Siddiqui", "Tara Bose", "Nikhil Joshi"} <= set(people)
    assert people["Leela Fernandes"].designation == "Scientist C"


class FakeClient:
    def __init__(self, payload):
        self.payload = payload
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))
        self.calls = []

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(self.payload))])


def test_llm_guard_drops_hallucinated_people_and_emails():
    html = (SITE / "people" / "faculty.html").read_text()
    payload = {"page_type": "directory", "people": [
        {"name": "Anita Rao", "designation": "Principal Scientist", "department": None, "email": "anita.rao@testinst.res.in",
         "profile_url": None, "research_interests": "monoclonal antibodies", "qualifications": [], "orcid": None,
         "supervisor_name": None, "topic": None, "registration_year": None, "is_scholar": False, "evidence_quote": "Dr. Anita Rao Principal Scientist"},
        {"name": "Invented Person", "designation": "Director", "department": None, "email": None, "profile_url": None,
         "research_interests": None, "qualifications": [], "orcid": None, "supervisor_name": None, "topic": None,
         "registration_year": None, "is_scholar": False, "evidence_quote": ""},
        {"name": "Rahul Deshpande", "designation": "Senior Scientist", "department": None, "email": "rahul@testinst.res.in",
         "profile_url": None, "research_interests": None, "qualifications": [], "orcid": None, "supervisor_name": None,
         "topic": None, "registration_year": None, "is_scholar": False, "evidence_quote": "Dr. Rahul Deshpande"}]}
    client = FakeClient(payload)
    ptype, people = extract_with_llm(html, "http://t/people/faculty.html", client=client)
    names = [p.name for p in people]
    assert names == ["Anita Rao", "Rahul Deshpande"]  # invented person removed
    assert people[1].email is None  # email not on page -> dropped
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5" and call["output_config"]["format"]["type"] == "json_schema"


def test_table_rows_supervisor_column_is_not_a_person():
    from app.services.extraction.heuristic import extract_people
    html = """<html><body><h1>Research Fellows</h1><table>
    <tr><th>RF No.</th><th>Name</th><th>Designation</th><th>Research Group Affiliation</th></tr>
    <tr><td>RF-1</td><td>Ms. Kavya Test</td><td>SRF</td><td>Dr. A. Sharma</td></tr>
    <tr><td>RF-2</td><td>Mr. Rohan Sample</td><td>JRF</td><td>Dr. A. Sharma</td></tr>
    <tr><td>AC-4</td><td>Dr. Neha Fixture</td><td>Research Scientist</td><td>Dr. B. Rao</td></tr>
    </table></body></html>"""  # fictional people
    people = {c.name: c for c in extract_people(html, "https://x.example/fellows", "phd_list")}
    assert set(people) == {"Kavya Test", "Rohan Sample", "Neha Fixture"}
    assert people["Kavya Test"].supervisor_name == "A. Sharma" and people["Kavya Test"].is_scholar
    assert people["Neha Fixture"].is_scholar is False


def test_administrative_staff_are_not_researchers():
    from app.services.text import is_non_research
    assert is_non_research("Section Officer") and is_non_research("Senior Assistant (Accounts)")
    assert not is_non_research("Technical Assistant") and not is_non_research("Assistant Professor")


CONTACT_PROFILE = """<html><head><title>Dr. R. Testkumar | Fictional Institute</title></head><body>
<h1>Fictional Salt Research Institute</h1><h3>Academic Qualifications</h3><h3>Contact Details</h3>
<h4>Dr. R. Testkumar</h4><p>Sr. Principal Scientist</p><p>rtestkumar@fsri.res.in</p><p>/ 241422</p>
<p>Mobile: 9876543210</p></body></html>"""  # fictional person, layout modelled on a real CSIR profile page


def test_contact_profile_page_gives_email_and_office_phone():
    from app.services.crawler.discovery import classify_page
    assert classify_page(CONTACT_PROFILE, "https://fsri.res.in/node/1").page_type == "profile"
    (c,) = extract_people(CONTACT_PROFILE, "https://fsri.res.in/node/1", "profile")
    assert c.name == "R. Testkumar" and c.email == "rtestkumar@fsri.res.in"
    assert c.phone == "241422"  # as published; the mobile number is never collected


def test_obfuscated_email_and_labelled_phone_in_directory():
    html = """<html><body><h1>Scientists</h1>
    <div class="p"><h3>Dr. Asha Fixture</h3><p>Principal Scientist</p><p>Email: asha[at]fsri[dot]res[dot]in</p><p>Phone: 0278-2567760 Ext. 7010</p></div>
    <div class="p"><h3>Dr. Vikas Example</h3><p>Senior Scientist</p><p>vikas.example@csir.res.in</p><p>Tel: 2567761, Fax: 2566970</p></div>
    <div class="p"><h3>Dr. Mohan Sample</h3><p>Scientist</p><p>mohan.sample@gmail.com</p><p>Mob: 9988776655</p></div>
    </body></html>"""  # fictional
    people = {c.name: c for c in extract_people(html, "https://fsri.res.in/scientists", "directory")}
    assert people["Asha Fixture"].email == "asha@fsri.res.in" and people["Asha Fixture"].phone == "0278-2567760 Ext. 7010"
    assert people["Vikas Example"].phone == "2567761"
    assert people["Mohan Sample"].phone is None


def test_official_email_rule():
    from app.services.text import official_email_ok
    assert official_email_ok("x@csir.res.in", "csmcri.res.in")  # parent-agency domain
    assert official_email_ok("x@csmcri.res.in", "csmcri.res.in")
    assert not official_email_ok("x@gmail.com", "csmcri.res.in")


def test_new_columns_added_to_existing_database(tmp_path):
    from sqlalchemy import inspect, text
    from app.db import init_db, make_engine
    eng = make_engine(f"sqlite:///{tmp_path}/old.db")
    init_db(eng)
    with eng.begin() as c:
        c.execute(text("ALTER TABLE researchers DROP COLUMN official_phone"))
    assert "official_phone" not in {x["name"] for x in inspect(eng).get_columns("researchers")}
    init_db(eng)
    assert "official_phone" in {x["name"] for x in inspect(eng).get_columns("researchers")}


def test_link_priorities_and_non_people_pages():
    from app.services.crawler.discovery import NOT_PEOPLE_RE, score_link
    assert score_link("55", "https://x.res.in/phd-awarded?page=55") < 0  # deep pagination
    assert score_link("Our Clients", "https://x.res.in/business/our-clients") < 0
    assert score_link("Our Team", "https://x.res.in/our-team") > 0
    for u in ("/business/our-clients", "/staffclub/About_Club", "/job-notifications/?category=regular"):
        assert NOT_PEOPLE_RE.search(u)
    assert not NOT_PEOPLE_RE.search("/our-team") and not NOT_PEOPLE_RE.search("/SCIENTIFIC_STAFF")


def test_company_table_is_not_people_and_offsite_profile_links_ignored():
    html = """<html><body><table><tr><th>S.No</th><th>Name of the Client</th><th>Technology</th></tr>
    <tr><td>1</td><td>Hello Fixture Pvt Ltd</td><td>Process A</td></tr>
    <tr><td>2</td><td>Sample Aqua Private Limited</td><td>Process B</td></tr>
    <tr><td>3</td><td>Example Solutions LLP</td><td>Process C</td></tr></table>
    <div><h3>Dr.(Ms.) Asha Fixture</h3><p>Chief Scientist</p><a href="www.linkedin.com/in/asha">LinkedIn</a></div>
    </body></html>"""  # fictional
    people = {c.name: c for c in extract_people(html, "https://fsri.res.in/x", "directory")}
    assert set(people) == {"Asha Fixture"}
    assert people["Asha Fixture"].profile_url is None
