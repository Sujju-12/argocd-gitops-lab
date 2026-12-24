"""Contract tests for the static Nginx application image."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTML_FILE = ROOT / "app" / "index.html"
DOCKERFILE = ROOT / "app" / "Dockerfile"


class PageContract(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = set()
        self.text = []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)

    def handle_data(self, data):
        if data.strip():
            self.text.append(data.strip())


class StaticSiteTests(unittest.TestCase):
    def test_html_file_exists_and_is_not_empty(self):
        self.assertTrue(HTML_FILE.is_file())
        self.assertGreater(HTML_FILE.stat().st_size, 0)

    def test_page_has_expected_document_structure(self):
        parser = PageContract()
        parser.feed(HTML_FILE.read_text(encoding="utf-8"))
        self.assertTrue({"html", "head", "title", "body", "h1"}.issubset(parser.tags))
        self.assertIn("Hello from Jenkins CI/CD!", parser.text)
        self.assertIn("Deployed to Kubernetes using Argo CD.", parser.text)

    def test_dockerfile_copies_the_tested_page_into_nginx_document_root(self):
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")
        self.assertIn("FROM nginx:", dockerfile)
        self.assertIn(
            "COPY index.html /usr/share/nginx/html/index.html",
            dockerfile,
        )
        self.assertIn("EXPOSE 80", dockerfile)


if __name__ == "__main__":
    unittest.main()
