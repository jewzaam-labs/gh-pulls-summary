import unittest
from unittest.mock import patch

from gh_pulls_summary.common import PullRequestData
from gh_pulls_summary.main import (
    fetch_and_process_pull_requests,
    generate_markdown_output,
)
from gh_pulls_summary.output import create_markdown_table_row, parse_column_titles


def _pr(**kw):
    base = {
        "date": "2025-05-01",
        "title": "T",
        "number": 1,
        "url": "https://github.com/o/r/pull/1",
        "author_name": "A",
        "author_url": "https://github.com/a",
        "reviews": 1,
        "approvals": 1,
        "changes": 0,
    }
    base.update(kw)
    return PullRequestData(**base)


class _Args:
    owner = "o"
    repo = ["r"]
    draft_filter = None
    debug = False
    pr_number = None
    file_include = None
    file_exclude = None
    url_from_pr_content = None
    column_title = None
    sort_column = "date"
    include_rank = False
    jira_issue_pattern = None
    jira_include = None
    jira_metadata_row_pattern = r"feature"
    jira_metadata_row_search_depth = 50
    github_token = None
    jira_url = None
    jira_user = None
    jira_token = None
    jira_rank_field = None
    review_requested_for = None


class TestEscaping(unittest.TestCase):
    def test_pipe_and_newline_in_cells_do_not_break_row(self):
        pr = _pr(title="a | b\nc", author_name="x|y", rank="1|2")
        row = create_markdown_table_row(pr, False, True)
        self.assertNotIn("\n", row)
        # 5 data columns + rank = 7 unescaped pipes
        self.assertEqual(row.replace(r"\|", "").count("|"), 7)
        self.assertIn(r"a \| b c", row)

    def test_column_title_without_equals_warns(self):
        class A:
            column_title = ["nonsense"]

        with self.assertLogs(level="WARNING") as cm:
            parse_column_titles(A())
        self.assertIn("nonsense", cm.output[0])


class TestSortMixedRows(unittest.TestCase):
    def _run(self, column, prs):
        args = _Args()
        args.sort_column = column
        with patch(
            "gh_pulls_summary.main.fetch_and_process_pull_requests",
            return_value=(prs, {}),
        ):
            return generate_markdown_output(args).splitlines()[2:]

    def test_synthetic_row_sorts_with_every_column(self):
        synthetic = _pr(
            date="", title=None, number=None, url=None, jira_key="P-1",
            author_name="", author_url="", reviews=0, approvals=0, changes="",
        )  # fmt: skip
        for col in ("date", "title", "author", "changes", "approvals"):
            rows = self._run(col, [_pr(), synthetic])
            self.assertEqual(len(rows), 2, col)

    def test_sort_by_author(self):
        rows = self._run(
            "author",
            [_pr(number=1, author_name="zed"), _pr(number=2, author_name="amy")],
        )
        self.assertIn("amy", rows[0])


class TestMultiGroupUrlRegex(unittest.TestCase):
    @patch("gh_pulls_summary.main.LocalCheckout")
    @patch("gh_pulls_summary.main.fetch_pr_diff")
    @patch("gh_pulls_summary.main.fetch_pull_requests")
    @patch("gh_pulls_summary.main.fetch_issue_events", return_value=[])
    @patch(
        "gh_pulls_summary.main.fetch_user_details",
        return_value={"name": "N", "html_url": "u"},
    )
    @patch("gh_pulls_summary.main.fetch_reviews", return_value=[])
    def test_capture_groups_do_not_crash(
        self, _fetch_reviews, _fetch_user, _fetch_events, mock_prs, mock_diff, mock_cls
    ):
        from gh_pulls_summary.local_checkout import LocalCheckoutError

        mock_cls.return_value.ensure_clone.side_effect = LocalCheckoutError("x")
        mock_prs.return_value = [
            {
                "number": 1,
                "title": "t",
                "user": {"login": "u"},
                "html_url": "h",
                "draft": False,
                "created_at": "2025-06-06T12:00:00Z",
                "body": "",
            }
        ]
        mock_diff.return_value = "+ see https://example.com/foo/bar1 now\n"
        prs, _ = fetch_and_process_pull_requests(
            owner="o",
            repo="r",
            url_from_pr_content=r"(https://example.com/(\w+)/(\w+))",
        )
        self.assertEqual(
            prs[0].pr_body_urls_dict, {"bar1": "https://example.com/foo/bar1"}
        )


if __name__ == "__main__":
    unittest.main()
