from urllib.parse import urlparse

import pytest

from fb_publisher.browser import BrowserAgent, BrowserAgentError


def test_only_meta_https_origins_are_allowed():
    assert BrowserAgent._allowed_url("https://www.facebook.com/") == "https://www.facebook.com/"
    with pytest.raises(BrowserAgentError):
        BrowserAgent._allowed_url("http://www.facebook.com/")
    with pytest.raises(BrowserAgentError):
        BrowserAgent._allowed_url("https://example.com/")
