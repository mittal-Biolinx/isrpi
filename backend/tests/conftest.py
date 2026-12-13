import os
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("ISRIP_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("ISRIP_SNAPSHOT_DIR", f"{_tmp}/snapshots")
os.environ["ISRIP_LLM_ENABLED"] = "0"
os.environ["ISRIP_CRAWL_DELAY"] = "0"

from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.db import Base, make_engine  # noqa: E402

SITE = Path(__file__).parent / "fixtures" / "site"


class Handler(SimpleHTTPRequestHandler):
    base = ""
    overrides: dict = {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in self.overrides:
            body = self.overrides[path].encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/sitemap.xml":
            body = (SITE / "sitemap.xml").read_text().replace("__BASE__", self.base).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()


@pytest.fixture()
def site():
    handler = partial(Handler, directory=str(SITE))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    Handler.base = f"http://127.0.0.1:{srv.server_address[1]}"
    Handler.overrides = {}
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield Handler
    srv.shutdown()


@pytest.fixture()
def db(tmp_path):
    from app import models  # noqa: F401
    # Set ISRIP_TEST_DATABASE_URL to run the suite against PostgreSQL (as used in Docker).
    url = os.getenv("ISRIP_TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/t.db"
    eng = make_engine(url)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    S = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    s = S()
    from app.seed.loader import load_commercial, load_sources, load_taxonomy
    load_taxonomy(s)
    load_sources(s)
    load_commercial(s)
    s.commit()
    yield s
    s.close()


@pytest.fixture()
def fetcher():
    from app.services.crawler.fetcher import Fetcher
    f = Fetcher(min_delay=0, sleeper=lambda s: None)
    yield f
    f.close()


def make_inst(db, base, name="Test Institute of Bioscience (fictional)", domain="testinst.res.in", state="Maharashtra",
              agency="CSIR", short="TIB"):
    from app.models import CrawlTarget, Institution
    inst = Institution(name=name, short_name=short, website=base + "/", domain=domain, city="Pune", state=state,
                       agency=agency, category="National laboratory", is_demo=True)
    db.add(inst)
    db.flush()
    t = CrawlTarget(institution_id=inst.id, start_url=base + "/", max_pages=50, max_depth=4)
    db.add(t)
    db.commit()
    return inst, t
