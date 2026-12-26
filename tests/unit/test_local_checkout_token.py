import subprocess
import unittest
from unittest.mock import MagicMock, patch

from gh_pulls_summary.local_checkout import LocalCheckout, LocalCheckoutError

TOKEN = "ghp_secret123"


class TestTokenNotInArgv(unittest.TestCase):
    @patch("gh_pulls_summary.local_checkout.subprocess.run")
    def test_clone_uses_env_header_not_url(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        LocalCheckout("o", "r", github_token=TOKEN, base_dir="/tmp/t").ensure_clone()
        cmd = mock_run.call_args[0][0]
        self.assertFalse(any(TOKEN in part for part in cmd))
        self.assertIn("https://github.com/o/r.git", cmd)
        env = mock_run.call_args[1]["env"]
        self.assertEqual(env["GIT_CONFIG_KEY_0"], "http.extraheader")
        self.assertTrue(env["GIT_CONFIG_VALUE_0"].startswith("Authorization: Basic "))

    @patch("gh_pulls_summary.local_checkout.subprocess.run")
    def test_no_token_no_header(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        LocalCheckout("o", "r", base_dir="/tmp/t").fetch_pr(1)
        self.assertNotIn("GIT_CONFIG_KEY_0", mock_run.call_args[1]["env"])


class TestTimeouts(unittest.TestCase):
    @patch(
        "gh_pulls_summary.local_checkout.subprocess.run",
        new=MagicMock(side_effect=subprocess.TimeoutExpired("git", 1)),
    )
    def test_timeout_becomes_checkout_error(self):
        lc = LocalCheckout("o", "r", base_dir="/tmp/t")
        with self.assertRaises(LocalCheckoutError):
            lc.ensure_clone()
        with self.assertRaises(LocalCheckoutError):
            lc.fetch_pr(1)


if __name__ == "__main__":
    unittest.main()
