"""Discord notifications are optional: no webhook means no request and no error."""
import os
import unittest
from unittest import mock

from sekirogym.utils import discord


class OptionalWebhookTests(unittest.TestCase):
    def test_no_webhook_is_a_silent_no_op(self):
        with mock.patch.dict(os.environ, {}, clear=False), \
             mock.patch.object(discord, "_webhook_url", return_value=None), \
             mock.patch.object(discord, "_post") as post:
            os.environ.pop("DISCORD_WEBHOOK_URL", None)
            self.assertFalse(discord.notify("hello"))
            post.assert_not_called()

    def test_configured_webhook_posts(self):
        with mock.patch.object(discord, "_webhook_url", return_value="https://example.invalid/hook"), \
             mock.patch.object(discord, "_post") as post:
            self.assertTrue(discord.notify("hello"))
            post.assert_called_once()


if __name__ == "__main__":
    unittest.main()
