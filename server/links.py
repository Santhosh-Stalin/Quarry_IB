"""Signed download links for the hosted server: the signature stands in for the token, so a link opens in any browser."""
import hmac
import os


def sig(kind, name):
    key = os.environ.get("MCP_API_KEY", "")
    return hmac.new(key.encode(), f"{kind}:{name}".encode(), "sha256").hexdigest()[:32]


def valid(kind, name, given):
    return bool(os.environ.get("MCP_API_KEY")) and hmac.compare_digest(str(given).encode(), sig(kind, name).encode())
