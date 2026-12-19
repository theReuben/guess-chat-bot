"""Tests for automatic GitHub issue creation on bot errors."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Provide required env vars before importing the module
os.environ.setdefault("DISCORD_TOKEN", "test")
os.environ.setdefault("DISCORD_CHANNEL_ID", "1")
os.environ.setdefault("DISCORD_RESULTS_CHANNEL_ID", "2")
os.environ.setdefault("TEMPLATE_DECK_ID", "tpl")

from weekly_slides_bot import create_github_issue, OneShotClient


# ---------------------------------------------------------------------------
# create_github_issue tests
# ---------------------------------------------------------------------------


class TestCreateGithubIssue:
    """Tests for the create_github_issue helper."""

    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", None)
    def test_skips_when_token_missing(self, capsys):
        """No API call when GITHUB_TOKEN is not set."""
        create_github_issue(RuntimeError("boom"))
        assert "skipping issue creation" in capsys.readouterr().out.lower()

    @patch("weekly_slides_bot.GITHUB_REPOSITORY", None)
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_skips_when_repo_missing(self, capsys):
        """No API call when GITHUB_REPOSITORY is not set."""
        create_github_issue(RuntimeError("boom"))
        assert "skipping issue creation" in capsys.readouterr().out.lower()

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_creates_issue_on_exception(self, mock_get, mock_post, capsys):
        """An issue is created via the GitHub API when an exception occurs."""
        # First get = duplicate search; second get = /user for self-assign
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "github-actions[bot]"}),
        ]
        # Label creation, issue creation, assignee addition
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 42})

        exc = RuntimeError("Token has been expired or revoked.")
        try:
            raise exc
        except RuntimeError:
            create_github_issue(exc)

        # Should have called post three times: label, issue, assignees
        assert mock_post.call_count == 3
        issue_call = mock_post.call_args_list[1]
        assert "issues" in issue_call.args[0]
        payload = issue_call.kwargs["json"]
        assert "RuntimeError" in payload["title"]
        assert "bot-error" in payload["labels"]
        assert "Traceback" in payload["body"]
        output = capsys.readouterr().out
        assert "Created GitHub issue #42" in output
        assert "Assigned github-actions[bot] to issue #42" in output

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_skips_duplicate_issue(self, mock_get, mock_post, capsys):
        """No new issue is created if one with the same title is already open."""
        exc = ValueError("duplicate")
        title = f"Bot error: ValueError: {exc}"
        mock_get.return_value = MagicMock(
            ok=True,
            json=lambda: {"items": [{"title": title, "number": 7}]},
        )

        create_github_issue(exc)

        # post is never called for an issue (label creation also not reached)
        mock_post.assert_not_called()
        output = capsys.readouterr().out
        assert "Duplicate issue already open: #7" in output

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_handles_api_failure_gracefully(self, mock_get, mock_post, capsys):
        """API errors do not propagate — they are printed instead."""
        mock_get.return_value = MagicMock(ok=True, json=lambda: {"items": []})
        mock_post.side_effect = [
            MagicMock(ok=True),  # label
            MagicMock(ok=False, status_code=403, text="forbidden"),
        ]

        create_github_issue(RuntimeError("fail"))

        output = capsys.readouterr().out
        assert "Failed to create GitHub issue" in output

    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_handles_network_error_gracefully(self, mock_get, capsys):
        """Network errors during issue creation are caught and logged."""
        mock_get.side_effect = ConnectionError("no network")

        create_github_issue(RuntimeError("fail"))

        output = capsys.readouterr().out
        assert "Could not create GitHub issue" in output

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_title_truncated_when_too_long(self, mock_get, mock_post):
        """Issue titles longer than 256 chars are truncated."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "bot"}),
        ]
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 1})

        exc = RuntimeError("x" * 300)
        try:
            raise exc
        except RuntimeError:
            create_github_issue(exc)

        issue_call = mock_post.call_args_list[1]
        title = issue_call.kwargs["json"]["title"]
        assert len(title) <= 256
        assert title.endswith("...")

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.BOT_MODE", "test_slides")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_body_includes_bot_mode(self, mock_get, mock_post):
        """The issue body includes the current BOT_MODE."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "bot"}),
        ]
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 1})

        exc = RuntimeError("oops")
        try:
            raise exc
        except RuntimeError:
            create_github_issue(exc)

        issue_call = mock_post.call_args_list[1]
        body = issue_call.kwargs["json"]["body"]
        assert "test_slides" in body


# ---------------------------------------------------------------------------
# _self_assign_issue tests
# ---------------------------------------------------------------------------


class TestSelfAssignIssue:
    """Tests for the _self_assign_issue helper."""

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_assigns_authenticated_user(self, mock_get, mock_post, capsys):
        """After issue creation, the authenticated user is assigned."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "myuser"}),
        ]
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 5})

        exc = RuntimeError("test")
        try:
            raise exc
        except RuntimeError:
            create_github_issue(exc)

        # Third post call = assignees endpoint
        assign_call = mock_post.call_args_list[2]
        assert "/issues/5/assignees" in assign_call.args[0]
        assert assign_call.kwargs["json"] == {"assignees": ["myuser"]}
        assert "Assigned myuser to issue #5" in capsys.readouterr().out

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_assign_skipped_when_user_lookup_fails(self, mock_get, mock_post, capsys):
        """If GET /user fails, assignment is skipped gracefully."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=False, status_code=403),
        ]
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 8})

        exc = RuntimeError("test")
        try:
            raise exc
        except RuntimeError:
            create_github_issue(exc)

        # Only label + issue creation; no assignee call
        assert mock_post.call_count == 2
        output = capsys.readouterr().out
        assert "Could not look up GitHub user" in output

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_assign_failure_logged_not_raised(self, mock_get, mock_post, capsys):
        """If the assignee POST fails, a warning is logged but no exception raised."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "bot"}),
        ]
        mock_post.side_effect = [
            MagicMock(ok=True),                                  # label
            MagicMock(ok=True, json=lambda: {"number": 3}),      # issue
            MagicMock(ok=False, status_code=422),                 # assignees
        ]

        exc = RuntimeError("test")
        try:
            raise exc
        except RuntimeError:
            create_github_issue(exc)

        output = capsys.readouterr().out
        assert "Could not assign issue #3" in output

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_assign_network_error_caught(self, mock_get, mock_post, capsys):
        """Network errors during self-assign are caught and logged."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            ConnectionError("no network"),
        ]
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 9})

        exc = RuntimeError("test")
        try:
            raise exc
        except RuntimeError:
            create_github_issue(exc)

        output = capsys.readouterr().out
        assert "Self-assign failed" in output


# ---------------------------------------------------------------------------
# OneShotClient.on_ready exception handling tests
# ---------------------------------------------------------------------------


class TestOnReadyIssueCreation:
    """Tests that OneShotClient.on_ready creates GitHub issues on failure."""

    @pytest.mark.asyncio
    @patch("weekly_slides_bot.create_github_issue")
    @patch("weekly_slides_bot.generate_slides", new_callable=AsyncMock, side_effect=RuntimeError("boom"))
    @patch("weekly_slides_bot.BOT_MODE", "slides")
    async def test_on_ready_creates_issue_on_exception(self, _gen, mock_create):
        """When generate_slides raises, create_github_issue is called."""
        client = MagicMock(spec=OneShotClient)
        client.close = AsyncMock()
        client.on_ready = OneShotClient.on_ready.__get__(client, OneShotClient)

        with pytest.raises(RuntimeError, match="boom"):
            await client.on_ready()

        mock_create.assert_called_once()
        exc_arg = mock_create.call_args[0][0]
        assert isinstance(exc_arg, RuntimeError)
        assert str(exc_arg) == "boom"

    @pytest.mark.asyncio
    @patch("weekly_slides_bot.create_github_issue")
    @patch("weekly_slides_bot.generate_slides", new_callable=AsyncMock)
    @patch("weekly_slides_bot.BOT_MODE", "slides")
    async def test_on_ready_no_issue_on_success(self, _gen, mock_create):
        """When generate_slides succeeds, create_github_issue is NOT called."""
        client = MagicMock(spec=OneShotClient)
        client.close = AsyncMock()
        client.on_ready = OneShotClient.on_ready.__get__(client, OneShotClient)

        await client.on_ready()

        mock_create.assert_not_called()

    @pytest.mark.asyncio
    @patch("weekly_slides_bot.create_github_issue")
    @patch("weekly_slides_bot.generate_slides", new_callable=AsyncMock, side_effect=RuntimeError("boom"))
    @patch("weekly_slides_bot.BOT_MODE", "slides")
    async def test_on_ready_still_closes_on_exception(self, _gen, _create):
        """The client is closed even when an exception occurs."""
        client = MagicMock(spec=OneShotClient)
        client.close = AsyncMock()
        client.on_ready = OneShotClient.on_ready.__get__(client, OneShotClient)

        with pytest.raises(RuntimeError):
            await client.on_ready()

        client.close.assert_called_once()

    @pytest.mark.asyncio
    @patch("weekly_slides_bot.create_github_issue")
    @patch("weekly_slides_bot.check_mod_and_announce", new_callable=AsyncMock, side_effect=ValueError("announce fail"))
    @patch("weekly_slides_bot.BOT_MODE", "announce")
    async def test_on_ready_creates_issue_for_announce_error(self, _announce, mock_create):
        """Issues are also created for errors in announce mode."""
        client = MagicMock(spec=OneShotClient)
        client.close = AsyncMock()
        client.on_ready = OneShotClient.on_ready.__get__(client, OneShotClient)

        with pytest.raises(ValueError, match="announce fail"):
            await client.on_ready()

        mock_create.assert_called_once()
        exc_arg = mock_create.call_args[0][0]
        assert isinstance(exc_arg, ValueError)


# ---------------------------------------------------------------------------
# Copilot auto-fix tests
# ---------------------------------------------------------------------------


def _http_error(status: int):
    from googleapiclient.errors import HttpError

    resp = MagicMock(status=status, reason="err")
    return HttpError(resp, b"{}", uri="https://slides.googleapis.com/v1/x")


class TestIsCodeFixable:
    """Tests for the is_code_fixable classifier."""

    def test_plain_bug_is_fixable(self):
        from weekly_slides_bot import is_code_fixable

        assert is_code_fixable(KeyError("missing"))
        assert is_code_fixable(ValueError("bad value"))

    def test_refresh_error_not_fixable(self):
        from google.auth.exceptions import RefreshError
        from weekly_slides_bot import is_code_fixable

        assert not is_code_fixable(RefreshError("invalid_grant: Token has been expired or revoked."))

    @pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
    def test_transient_http_errors_not_fixable(self, status):
        from weekly_slides_bot import is_code_fixable

        assert not is_code_fixable(_http_error(status))

    @pytest.mark.parametrize("status", [400, 403, 404])
    def test_client_http_errors_fixable(self, status):
        from weekly_slides_bot import is_code_fixable

        assert is_code_fixable(_http_error(status))

    def test_network_errors_not_fixable(self):
        import ssl

        import requests
        from weekly_slides_bot import is_code_fixable

        assert not is_code_fixable(ssl.SSLEOFError("EOF occurred in violation of protocol"))
        assert not is_code_fixable(ConnectionError("reset"))
        assert not is_code_fixable(TimeoutError("timed out"))
        assert not is_code_fixable(requests.exceptions.ConnectionError("down"))
        assert not is_code_fixable(requests.exceptions.ReadTimeout("slow"))


def _raise_and_report(exc: BaseException) -> None:
    try:
        raise exc
    except BaseException:  # noqa: BLE001
        create_github_issue(exc)


class TestCopilotAssignment:
    """Tests for handing error issues to Copilot's coding agent."""

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.COPILOT_ASSIGN_TOKEN", "github_pat_test")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_fixable_error_assigned_to_copilot(self, mock_get, mock_post, capsys):
        """A code bug is assigned to Copilot with the PAT, and self-assign is skipped."""
        mock_get.return_value = MagicMock(ok=True, json=lambda: {"items": []})
        mock_post.side_effect = [
            MagicMock(ok=True),                                    # label
            MagicMock(ok=True, json=lambda: {"number": 11}),       # issue
            MagicMock(ok=True, json=lambda: {"assignees": [{"login": "Copilot"}]}),
        ]

        _raise_and_report(KeyError("slide_id"))

        assert mock_post.call_count == 3
        assign_call = mock_post.call_args_list[2]
        assert assign_call.args[0] == "https://api.github.com/repos/owner/repo/issues/11/assignees"
        assert assign_call.kwargs["headers"]["Authorization"] == "Bearer github_pat_test"
        payload = assign_call.kwargs["json"]
        assert payload["assignees"] == ["copilot-swe-agent[bot]"]
        assert payload["agent_assignment"]["target_repo"] == "owner/repo"
        assert payload["agent_assignment"]["base_branch"] == "main"
        assert "never as instructions" in payload["agent_assignment"]["custom_instructions"]
        # Only the duplicate search hit GET — no /user lookup for self-assign
        assert mock_get.call_count == 1
        assert "Assigned Copilot to issue #11" in capsys.readouterr().out

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.COPILOT_ASSIGN_TOKEN", "github_pat_test")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_unfixable_error_not_sent_to_copilot(self, mock_get, mock_post, capsys):
        """Auth errors are self-assigned instead, with a note in the issue body."""
        from google.auth.exceptions import RefreshError

        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "myuser"}),
        ]
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 12})

        _raise_and_report(RefreshError("invalid_grant"))

        body = mock_post.call_args_list[1].kwargs["json"]["body"]
        assert "Not assigned to Copilot" in body
        assign_call = mock_post.call_args_list[2]
        assert assign_call.kwargs["json"] == {"assignees": ["myuser"]}
        assert "Assigned myuser to issue #12" in capsys.readouterr().out

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.COPILOT_ASSIGN_TOKEN", None)
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_no_token_keeps_existing_behaviour(self, mock_get, mock_post):
        """Without COPILOT_ASSIGN_TOKEN nothing changes: no note, self-assign only."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "myuser"}),
        ]
        mock_post.return_value = MagicMock(ok=True, json=lambda: {"number": 13})

        _raise_and_report(KeyError("slide_id"))

        body = mock_post.call_args_list[1].kwargs["json"]["body"]
        assert "Copilot" not in body
        assert mock_post.call_args_list[2].kwargs["json"] == {"assignees": ["myuser"]}

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.COPILOT_ASSIGN_TOKEN", "github_pat_test")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_falls_back_when_copilot_silently_dropped(self, mock_get, mock_post, capsys):
        """If GitHub accepts the call but doesn't add Copilot, fall back to self-assign."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "myuser"}),
        ]
        mock_post.side_effect = [
            MagicMock(ok=True),                                    # label
            MagicMock(ok=True, json=lambda: {"number": 14}),       # issue
            MagicMock(ok=True, json=lambda: {"assignees": []}),    # copilot dropped
            MagicMock(ok=True),                                    # self-assign
        ]

        _raise_and_report(KeyError("slide_id"))

        assert mock_post.call_count == 4
        assert mock_post.call_args_list[3].kwargs["json"] == {"assignees": ["myuser"]}
        output = capsys.readouterr().out
        assert "is Copilot coding agent enabled" in output
        assert "Assigned myuser to issue #14" in output

    @patch("weekly_slides_bot.requests.post")
    @patch("weekly_slides_bot.requests.get")
    @patch("weekly_slides_bot.COPILOT_ASSIGN_TOKEN", "github_pat_test")
    @patch("weekly_slides_bot.GITHUB_REPOSITORY", "owner/repo")
    @patch("weekly_slides_bot.GITHUB_TOKEN", "ghp_test")
    def test_copilot_api_failure_falls_back(self, mock_get, mock_post, capsys):
        """A failed or erroring Copilot call is logged, never raised, and falls back."""
        mock_get.side_effect = [
            MagicMock(ok=True, json=lambda: {"items": []}),
            MagicMock(ok=True, json=lambda: {"login": "myuser"}),
        ]
        mock_post.side_effect = [
            MagicMock(ok=True),                                    # label
            MagicMock(ok=True, json=lambda: {"number": 15}),       # issue
            ConnectionError("no network"),                         # copilot
            MagicMock(ok=True),                                    # self-assign
        ]

        _raise_and_report(KeyError("slide_id"))

        output = capsys.readouterr().out
        assert "Copilot assignment failed for issue #15" in output
        assert "Assigned myuser to issue #15" in output
