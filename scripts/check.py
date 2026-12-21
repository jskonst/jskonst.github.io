"""Check the staged tree, no network or publication needed."""
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
from threading import Thread
from urllib.parse import quote, urlsplit
from urllib.request import urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public"
ORIGIN = "https://jskonst.ru"
BASE = "da04b302eef0b72eda4e27da2d36efb607a27491"
FEATURED = {"/b5-arcade/", "/sec-quest/", "/math4-trainer/", "/srw/"}
DEMO_ROOTS = FEATURED | {"/knit/", "/day-route/"}


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []
        self.edges = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "link" and values.get("rel") == "canonical":
            self.canonicals.append(values.get("href"))
        for key in ("href", "src"):
            if key in values and not (tag == "link" and values.get("rel") == "canonical"):
                self.edges.append(values[key])


def parsed(path):
    result = Links()
    result.feed(path.read_text(encoding="utf-8"))
    return result


paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", BASE], cwd=ROOT, text=True).splitlines()
for name in paths:
    target = OUT / name
    assert target.is_file(), f"missing existing path: {name}"
    if name.startswith(("assets/", "images/", "javascripts/", "stylesheets/")) or name in ("CNAME", "favicon.png"):
        assert target.read_bytes() == (ROOT / name).read_bytes(), f"asset changed: {name}"

for page in OUT.rglob("*.html"):
    name = page.relative_to(OUT).as_posix()
    doc = parsed(page)
    canonical = "/platypus/" if name == "platypus.html" else "/" + name.removesuffix("index.html")
    assert doc.canonicals == [ORIGIN + canonical], (name, doc.canonicals)
    for edge in doc.edges:
        link = urlsplit(edge)
        if link.netloc and link.netloc != "jskonst.ru":
            continue
        target = link.path
        if not target or not target.startswith("/") or target in DEMO_ROOTS:
            continue
        local = OUT / target.lstrip("/")
        assert (local / "index.html" if target.endswith("/") else local).is_file(), (name, target)

sitemap = ElementTree.parse(OUT / "sitemap.xml")
urls = {el.text for el in sitemap.findall("./{*}url/{*}loc")}
required = {ORIGIN + "/" + p.removesuffix("index.html") for p in paths
            if (p.startswith(("blog/", "platypus/")) or p == "index.html") and p.endswith(".html")}
assert required <= urls, required - urls
assert all(u.startswith(ORIGIN + "/") for u in urls)
assert ORIGIN + "/sitemap.xml" in (OUT / "robots.txt").read_text()
feed = ElementTree.parse(OUT / "atom.xml")
old_feed = ElementTree.parse(ROOT / "atom.xml")
assert [x.text for x in feed.findall(".//{*}id")] == [x.text for x in old_feed.findall(".//{*}id")]
assert all(x.attrib["href"].startswith(ORIGIN + "/") for x in feed.findall(".//{*}link"))
home = OUT / "index.html"
home_links = set(parsed(home).edges)
assert {ORIGIN + route for route in FEATURED} <= home_links
assert not any(urlsplit(link).path.rstrip("/") == "/knit" for link in home_links), "knit must be unlisted"
assert 'id="demos"' in home.read_text(encoding="utf-8")
assert all(not (OUT / route.strip("/")).exists() for route in DEMO_ROOTS)
class QuietHTTP(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHTTP, directory=OUT)) as server:
    site = f"http://127.0.0.1:{server.server_port}"
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        # Exercise clean directory routes, .html pages, feeds and legacy assets
        # through a static server rather than just checking their file names.
        for path in paths:
            route = "/" + path.removesuffix("index.html")
            with urlopen(site + quote(route), timeout=5) as response:
                assert response.status == 200 and response.read(), route
    finally:
        server.shutdown()
        worker.join()
print(f"Verified {len(paths)} legacy paths, local links, HTTPS canonicals and sitemap, Atom IDs, and independent demo roots.")
