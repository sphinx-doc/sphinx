"""Test requests util."""

from __future__ import annotations

from unittest import mock

import requests

from sphinx.util.requests import _USER_AGENT, _Session


def test_session_request_headers_copy_and_case_insensitive() -> None:
    session = _Session()
    with mock.patch.object(requests.Session, 'request') as mock_request:
        # Lowercase User-Agent is preserved without adding a duplicate key.
        headers = {'user-agent': 'Custom/1.0'}
        session.request('GET', 'https://example.com', headers=headers)
        sent = mock_request.call_args.kwargs['headers']
        assert sent == {'user-agent': 'Custom/1.0'}

        # Caller's headers dict is not mutated in place.
        shared = {'Accept': 'text/html'}
        session.request('GET', 'https://example.com', headers=shared)
        assert shared == {'Accept': 'text/html'}
        assert mock_request.call_args.kwargs['headers'] == {
            'Accept': 'text/html',
            'User-Agent': _USER_AGENT,
        }

        # Explicit headers=None does not raise AttributeError.
        session.request('GET', 'https://example.com', headers=None)
        assert mock_request.call_args.kwargs['headers'] == {'User-Agent': _USER_AGENT}
