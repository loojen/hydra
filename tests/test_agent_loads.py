"""The site must use the real agent in Live mode.

If any file the agent needs has an error (for example wrong spaces in data/weather.py),
agent_bridge quietly falls back to DEMO. This test makes that failure loud instead.
"""
import agent_bridge


def test_real_agent_loads():
    assert agent_bridge.AGENT_CONNECTED, f"the real agent did not load: {agent_bridge.AGENT_ERROR}"
