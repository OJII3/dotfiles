#!/usr/bin/env python3
"""Offline tests for slack-watch.py (no Slack or Discord traffic).

Run with: python3 modules/home/ai/slack-watch/slack-watch_test.py
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import time
import unittest

SCRIPT = pathlib.Path(__file__).with_name("slack-watch.py")


def load_slack_watch():
    spec = importlib.util.spec_from_file_location("slack_watch", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeSlack:
    """Stand-in for the Slack web API: one list page per entry, opaque cursors."""

    def __init__(self, pages, users=None, history=None, bots=()):
        self.pages = pages
        self.users = users or {}
        self.history = history or {}
        self.bots = set(bots)
        self.calls = []

    def __call__(self, path: str, **params):
        self.calls.append((path, params))
        if path == "conversations.list":
            cursor = params.get("cursor") or ""
            index = int(cursor.split("-")[1]) if cursor else 0
            page = self.pages[index] if index < len(self.pages) else []
            next_cursor = f"page-{index + 1}" if index + 1 < len(self.pages) else ""
            return {"ok": True, "channels": list(page), "response_metadata": {"next_cursor": next_cursor}}
        if path == "users.info":
            user = str(params.get("user"))
            return {
                "ok": True,
                "user": {"is_bot": user in self.bots, "profile": {"display_name": self.users.get(user, user)}},
            }
        if path == "conversations.history":
            channel = str(params.get("channel"))
            return {"ok": True, "messages": list(self.history.get(channel, []))}
        raise AssertionError(f"unexpected slack api call: {path}")

    def paths(self) -> list[str]:
        return [path for path, _ in self.calls]


class SlackWatchTest(unittest.TestCase):
    def setUp(self):
        self.module = load_slack_watch()
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.module.STATE_DIR = root
        self.module.STATE = root / "state.json"
        self.module.CHANNELS = root / "channels.json"
        self.module.USERS = root / "users.json"
        self.module.LOG = root / "watch.log"

    def tearDown(self):
        self.tmp.cleanup()

    # -------------------------------------------------- finding conversations

    def test_follows_cursor_to_reach_direct_messages(self):
        fake = FakeSlack(
            [
                [{"id": "C1", "name": "general23"}],
                [{"id": "G1", "name": "mpdm-a--b-1", "is_mpim": True}],
                [{"id": "D1", "user": "U1", "is_im": True}],
            ],
            users={"U1": "Kirari Goto"},
        )
        self.module.api = fake

        conversations = self.module.conversation_list()

        self.assertEqual([item["id"] for item in conversations], ["C1", "G1", "D1"])
        self.assertEqual(conversations[0], {"id": "C1", "label": "general23", "kind": "channel"})
        self.assertEqual(conversations[1], {"id": "G1", "label": "グループDM:mpdm-a--b-1", "kind": "dm"})
        self.assertEqual(conversations[2], {"id": "D1", "label": "DM:Kirari Goto", "kind": "dm"})
        self.assertEqual(fake.paths().count("conversations.list"), 3)

    def test_app_dms_are_not_treated_as_people_to_watch(self):
        # Slackbot never reports is_bot, Drive does, so both paths are covered.
        fake = FakeSlack(
            [
                [],
                [],
                [
                    {"id": "DSLACKBOT", "user": "USLACKBOT", "is_im": True},
                    {"id": "DDRIVE", "user": "UDRIVE", "is_im": True},
                ],
            ],
            users={"USLACKBOT": "Slackbot", "UDRIVE": "Google Drive"},
            bots={"UDRIVE"},
        )
        self.module.api = fake

        self.assertEqual(self.module.conversation_list(), [])

    def test_broken_conversations_list_surfaces_the_error(self):
        def failing(path, **params):
            return {"ok": False, "error": "invalid_auth"}

        self.module.api = failing
        with self.assertRaises(self.module.SlackError):
            self.module.conversation_list()

    def test_cache_without_direct_messages_is_rebuilt(self):
        # Cache written by the previous version: a bare list of channels.
        self.module.CHANNELS.write_text(
            json.dumps([{"id": "C1", "label": "general23", "kind": "channel"}])
        )
        fake = FakeSlack(
            [[{"id": "C1", "name": "general23"}], [], [{"id": "D1", "user": "U1", "is_im": True}]],
            users={"U1": "Kirari Goto"},
        )
        self.module.api = fake

        conversations = self.module.conversation_list()

        self.assertEqual({item["id"] for item in conversations}, {"C1", "D1"})
        self.assertEqual(json.loads(self.module.CHANNELS.read_text())["version"], self.module.CACHE_VERSION)
        fake.calls.clear()
        self.assertEqual(len(self.module.conversation_list()), 2)
        self.assertEqual(fake.paths(), [], "a fresh cache must not hit the API")

    # ------------------------------------------------------------- collecting

    def conversation(self, channel_id="D1", label="DM:Kirari Goto", kind="dm"):
        return {"id": channel_id, "label": label, "kind": kind}

    def test_first_sight_of_a_direct_message_backfills_the_last_day(self):
        fresh = f"{time.time() - 600:.6f}"
        stale = f"{time.time() - 3 * 86400:.6f}"
        fake = FakeSlack(
            [],
            history={
                "D1": [
                    {"ts": fresh, "user": "U1", "text": "輪講は15時からです"},
                    {"ts": stale, "user": "U1", "text": "古い連絡"},
                ]
            },
        )
        self.module.api = fake

        found, cursors = self.module.collect([self.conversation()], {})

        self.assertEqual([message["text"] for message in found], ["輪講は15時からです"])
        self.assertEqual(found[0]["channel"], "DM:Kirari Goto")
        self.assertEqual(found[0]["kind"], "dm")
        self.assertEqual(cursors["D1"], fresh)

    def test_known_conversation_keeps_its_cursor(self):
        old = f"{time.time() - 3600:.6f}"
        fake = FakeSlack([], history={"D1": [{"ts": f"{time.time() - 60:.6f}", "text": "新着"}]})
        self.module.api = fake

        _, cursors = self.module.collect([self.conversation()], {"D1": old})

        self.assertEqual(fake.calls[-1][1], {"channel": "D1", "oldest": old, "limit": "50", "inclusive": "false"})
        self.assertNotEqual(cursors["D1"], old)

    def test_preview_window_is_shared_by_every_conversation(self):
        fake = FakeSlack([], history={"D1": []})
        self.module.api = fake

        _, cursors = self.module.collect([self.conversation()], {}, oldest="1700000000.000000")

        self.assertEqual(cursors, {})
        self.assertEqual(fake.calls[-1][1]["oldest"], "1700000000.000000")

    # ---------------------------------------------------------------- reports

    def test_digest_labels_a_direct_message_without_a_channel_hash(self):
        messages = [
            {
                "channel_id": "D1",
                "channel": "DM:Kirari Goto",
                "kind": "dm",
                "ts": "1700000000.000100",
                "user": "Kirari Goto",
                "text": "資料を送りました。確認してください。",
                "thread": False,
            }
        ]
        self.module.ask_llm = lambda system, user: json.dumps(
            {"items": [{"channel": "DM:Kirari Goto", "gist": "資料が届いた", "why": "", "action": "確認する"}], "other": 0}
        )

        digest = self.module.build_digest(messages)
        report = self.module.format_report(digest, len(messages))

        self.assertEqual(digest["items"][0]["channel"], "DM:Kirari Goto")
        self.assertIn("DM:Kirari Goto", report)
        self.assertNotIn("#DM:", report)

    def test_prompt_marks_direct_messages_and_keeps_them_in_scope(self):
        captured = {}

        def ask_llm(system, user):
            captured["system"] = system
            captured["user"] = user
            return json.dumps({"items": [], "other": 0})

        self.module.ask_llm = ask_llm
        self.module.build_digest(
            [
                {
                    "channel_id": "D1",
                    "channel": "DM:Kirari Goto",
                    "kind": "dm",
                    "ts": "1700000000.000100",
                    "user": "Kirari Goto",
                    "text": "明日の集合は9時です",
                    "thread": False,
                }
            ]
        )

        self.assertIn("[DM:Kirari Goto]", captured["user"])
        self.assertIn("DM:名前", captured["system"])


if __name__ == "__main__":
    unittest.main()
