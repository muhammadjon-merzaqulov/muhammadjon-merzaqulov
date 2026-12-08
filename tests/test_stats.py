import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse
import xml.etree.ElementTree as ET

spec = importlib.util.spec_from_file_location(
    "stats", Path(__file__).resolve().parents[1] / "scripts" / "update_stats.py")
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)


def repository(name, private=False, fork=False, owner=stats.USER, language="Python"):
    return {"name": name, "private": private, "fork": fork,
            "owner": {"login": owner}, "language": language,
            "stargazers_count": 3, "forks_count": 1}


def snapshot():
    return {"username": stats.USER, "updated_at": "2026-12-08T20:33:25Z",
            "metrics": {"repositories": 1, "stars": 3, "forks": 1,
                        "pull_requests": 7, "issues": 5, "reviewed_prs": 2},
            "languages": {"Python": 1}}


class StatsTests(unittest.TestCase):
    def test_collection_filters_nonpublic_forks_and_other_owners(self):
        queries = []
        def get(path):
            if path.startswith("/users/"):
                return [repository("owned"), repository("secret", private=True),
                        repository("fork", fork=True), repository("other", owner="other")]
            query = parse_qs(urlparse(path).query)["q"][0]
            queries.append(query)
            return {"incomplete_results": False, "total_count": 2}
        result = stats.collect(stats.USER, get)
        self.assertEqual(result["metrics"]["repositories"], 1)
        self.assertEqual(result["metrics"]["stars"], 3)
        self.assertEqual(result["languages"], {"Python": 1})
        self.assertEqual(len(queries), 3)
        self.assertTrue(all("is:public" in query for query in queries))

    def test_repository_pagination_is_complete(self):
        pages = []
        def get(path):
            if path.startswith("/users/"):
                page = int(parse_qs(urlparse(path).query)["page"][0])
                pages.append(page)
                return [repository(str(i)) for i in range(100)] if page == 1 else [repository("last")]
            return {"incomplete_results": False, "total_count": 1}
        result = stats.collect(stats.USER, get)
        self.assertEqual(pages, [1, 2])
        self.assertEqual(result["metrics"]["repositories"], 101)

    def test_incomplete_search_fails_instead_of_publishing_zero(self):
        def get(path):
            return [] if path.startswith("/users/") else {"incomplete_results": True, "total_count": 0}
        with self.assertRaises(ValueError):
            stats.collect(stats.USER, get)

    def test_invalid_snapshot_preserves_previous_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            path = output / "github-stats.svg"
            path.write_text("previous good card")
            data = snapshot()
            data["metrics"]["issues"] = -1
            with self.assertRaises(ValueError):
                stats.write_assets(data, output)
            self.assertEqual(path.read_text(), "previous good card")

    def test_svg_escapes_labels_and_documents_real_values(self):
        data = snapshot()
        data["languages"] = {"Python <script>": 1}
        svg = stats.languages_svg(data)
        root = ET.fromstring(svg)
        self.assertNotIn("<script>", svg)
        self.assertIn("100.0%", "".join(root.itertext()))
        card = stats.stats_svg(data)
        ET.fromstring(card)
        self.assertIn(data["updated_at"].replace("T", " ").replace("Z", " UTC"), card)
        self.assertIn("distinct PRs", card)
        self.assertIn("Public repositories: 1", card)

    def test_unknown_languages_do_not_change_repository_total(self):
        data = snapshot()
        data["metrics"]["repositories"] = 3
        stats.validate(data)
        self.assertIn("1 owned public repos", stats.languages_svg(data))


if __name__ == "__main__":
    unittest.main()
