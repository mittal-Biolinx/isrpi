import httpx

from app.services.crawler.discovery import classify_page, registrable, score_link
from app.services.crawler.fetcher import Fetcher
from app.services.identity import names_compatible
from app.services.search import parse_nl
from app.services.text import (classify_designation, clean_name, email_on_domain, find_emails, name_key,
                               orcid_checksum_ok)


def test_clean_name_strips_honorifics_and_degrees():
    assert clean_name("Dr. Anita Rao, PhD") == ("Anita Rao", "Dr.")
    assert clean_name("Prof. Dr. S. K. Gupta") [0] == "S. K. Gupta"
    assert name_key("Dr. Anita  Rao") == "anita rao"


def test_designation_categories():
    cases = {"Principal Scientist": "principal_scientist", "Senior Principal Scientist": "principal_scientist",
             "Assistant Professor": "assistant_professor", "Associate Professor": "associate_professor",
             "Professor & Head": "professor", "Senior Research Fellow (SRF)": "srf", "JRF": "jrf",
             "PhD Scholar": "phd_scholar", "Scientist-E": "permanent_scientist", "Project Scientist": "project_scientist",
             "Technical Officer": "technical_officer", "Director": "research_director", "Post-doctoral Fellow": "postdoc",
             "Group Leader": "lab_head", None: "other"}
    for d, c in cases.items():
        assert classify_designation(d) == c, d


def test_emails_and_domain():
    assert find_emails("mail vsethi [at] testinst [dot] res [dot] in now") == ["vsethi@testinst.res.in"]
    assert email_on_domain("a@ccmb.res.in", "ccmb.res.in")
    assert email_on_domain("a@mail.ccmb.res.in", "ccmb.res.in")
    assert not email_on_domain("a@gmail.com", "ccmb.res.in")


def test_orcid_checksum():
    assert orcid_checksum_ok("0000-0002-1825-0097")
    assert not orcid_checksum_ok("0000-0002-1825-0098")


def test_names_compatible_initials_but_not_different_people():
    assert names_compatible("A. K. Sharma", "Anil Kumar Sharma")
    assert names_compatible("Anita Rao", "Anita Rao")
    assert not names_compatible("Anita Rao", "Sunita Rao")
    assert not names_compatible("Anita Rao", "Anita Sharma")


def test_registrable_indian_domains():
    assert registrable("www.ccmb.res.in") == "ccmb.res.in"
    assert registrable("home.iitd.ac.in") == "iitd.ac.in"
    assert registrable("niv.icmr.org.in") == "icmr.org.in"
    assert registrable("www.ncl-india.org") == "ncl-india.org"


def test_link_scoring_prefers_people_pages():
    assert score_link("Faculty & Scientists", "https://x.res.in/people/faculty") > 5
    assert score_link("Tenders", "https://x.res.in/tenders") < 0
    assert score_link("Login", "https://x.res.in/login") < 0


def test_page_classifier():
    directory = "<h1>Scientists</h1>" + "".join(f"<p>Dr. Person{i} Name, Senior Scientist, p{i}@x.in</p>" for i in range(6))
    assert classify_page(directory, "https://x/people").page_type == "directory"
    profile = "<h1>Dr. Anita Rao</h1><p>Principal Scientist</p><h2>Research Interests</h2><p>cell culture</p>"
    assert classify_page(profile, "https://x/anita").page_type == "profile"
    assert classify_page("<title>Former Faculty</title><p>Dr. A B, Retired</p>", "https://x/former").page_type == "historical"


def test_nl_parsing():
    q = parse_nl("Find PhD scholars working on mammalian cell culture in Maharashtra")
    assert q.states == ["Maharashtra"] and "phd_scholar" in q.roles and q.topic == "mammalian cell culture"
    q = parse_nl("List CSIR scientists working on protein purification")
    assert q.agency == "CSIR" and "permanent_scientist" in q.roles and q.topic == "protein purification"
    q = parse_nl("Show all laboratories conducting chromatography research")
    assert q.entity == "laboratories" and q.topic == "chromatography"
    q = parse_nl("Find principal investigators working on bioreactor technology")
    assert q.pi_only and q.topic == "bioreactor technology"
    q = parse_nl("List professors researching microbiology in government universities in Gujarat")
    assert q.states == ["Gujarat"] and "professor" in q.roles and q.topic == "microbiology"


def _mock(handler):
    return Fetcher(min_delay=0, sleeper=lambda s: None, transport=httpx.MockTransport(handler))


def test_robots_unreadable_means_blocked():
    def h(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(503)
        return httpx.Response(200, text="<p>hello</p>")
    f = _mock(h)
    r = f.fetch("https://example.res.in/people")
    assert not r.robots_allowed and not r.ok


def test_robots_404_allows_and_botwall_detected():
    def h(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, headers={"content-type": "text/html"},
                              text="<html><title>Access Denied</title><p>Anubis: checking your browser</p></html>")
    r = _mock(h).fetch("https://example.res.in/people")
    assert r.robots_allowed and "bot protection" in r.blocked_reason and not r.ok


def test_conditional_get_304():
    def h(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.headers.get("if-none-match") == '"v1"':
            return httpx.Response(304)
        return httpx.Response(200, headers={"etag": '"v1"', "content-type": "text/html"}, text="<p>x</p>")
    f = _mock(h)
    first = f.fetch("https://e.res.in/a")
    assert first.ok and first.etag == '"v1"'
    second = f.fetch("https://e.res.in/a", etag=first.etag)
    assert second.not_modified


def test_fetcher_retries_once_and_explains_robots_failure():
    import httpx
    from app.services.crawler.fetcher import Fetcher
    calls = {"page": 0}

    def handler(req):
        if req.url.host == "flaky.example" and req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.host == "flaky.example":
            calls["page"] += 1
            if calls["page"] == 1:
                raise httpx.ConnectError("connection reset")
            return httpx.Response(200, html="<html><body>ok</body></html>")
        raise httpx.ReadTimeout("timed out")  # down.example: robots never answers

    f = Fetcher(min_delay=0, sleeper=lambda s: None, transport=httpx.MockTransport(handler))
    r = f.fetch("https://flaky.example/people")
    assert r.ok and calls["page"] == 2
    r2 = f.fetch("https://down.example/")
    assert not r2.robots_allowed and "could not be read" in r2.blocked_reason


def test_http_start_url_falls_back_to_https():
    import httpx
    from app.services.crawler.fetcher import Fetcher

    def handler(req):
        if req.url.scheme == "http" and req.url.path != "/robots.txt":
            raise httpx.ConnectError("refused")
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, html="<html><body>home</body></html>")

    f = Fetcher(min_delay=0, sleeper=lambda s: None, transport=httpx.MockTransport(handler))
    r = f.fetch("http://inst.example/")
    assert r.ok and r.url.startswith("https://")
