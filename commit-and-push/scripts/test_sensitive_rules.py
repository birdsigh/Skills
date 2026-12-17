#!/usr/bin/env python3
"""Checks for the sensitive-value rules. Run: python3 scripts/test_sensitive_rules.py"""

from __future__ import annotations

import sys
import unittest

sys.dont_write_bytecode = True

from sensitive_rules import redact, text_findings


def joined(*parts: str) -> str:
    """Assemble blocking fixtures at runtime so this file passes its own scanner."""
    return "".join(parts)


ALLOWED = (
    "localhost",
    "127.0.0.1",
    "127.0.0.53",
    "0.0.0.0",
    "::1",
    "::",
    "10.0.0.5",
    "172.16.4.9",
    "192.168.1.10",
    "169.254.10.2",
    "fe80::1",
    "fd00::5",
    "192.0.2.15",
    "198.51.100.7",
    "203.0.113.9",
    "2001:db8::8a2e",
    "v1.2.3.4",
    "version 1.2.3.4",
    "Chrome/124.0.0.0",
    "version: 1.2.3.4",
    "release 8.8.8.8",
    "package@1.2.3.4",
    "requests==1.2.3.4",
    "node>=8.8.8.8",
    "1.2.3.4-rc1",
    "1.2.3.4+build",
    joined("*", ":", ":before, *", ":", ":after"),
    joined("const apiKey = anth", "ropicKeyOrNull();"),
    joined("const secret = en", "v.MY_SECRET;"),
    joined("const token = proce", "ss.env.SECRET;"),
    joined("const token = awa", "it vault.get('token');"),
    joined("const headers = { 'x-api-key': api", "Key };"),
    joined("const headers = { 'x-api-key': this.deps.api", "Key };"),
    joined("const headers = { 'x-api-key': process.env.API", "_KEY };"),
    joined("const headers = { Authorization: options.to", "ken };"),
    joined("headers.set('Authorization', `Bearer ${to", "ken}`);"),
    joined("const apiKey = 'sk-ant-", "test';"),
    "function createClient(apiKey, token, secret) {}",
    'echo "::error::$url answered"',
    'echo "::error::$url answered $status"',
    "::error file=a.js,line=1::x",
    "::error file=a.js,line=1,endLine=2,title=Note: failed::see link",
    "::error line=1::bad token in std::string",
    "::error line=1,endLine=2,col=3,endColumn=4::bad token",
    '::error file="a.js"::dead link',
    "fe80::1.",
    "::ffff:10.0.0.1",
    "li::before.x",
    "::debug::x",
    "::endgroup::",
    "::warning::x",
    "::add-mask::x",
    r'printf "done\n::error::failed"',
    "Foo::class",
    "foo::bar()",
    "std::cout",
)
PUBLIC_V4 = joined("8.8", ".8.8")
PUBLIC_V6 = joined("2606:4700:4700:", ":1111")
SHORT_V6 = joined("2606:", ":1")
FULL_V6 = joined("2606:4700:4700:0:", "0:0:0:1111")
BLOCKED = (
    PUBLIC_V4,
    f"https://{PUBLIC_V4}/",
    joined("1.1", ".1.1"),
    f"connect to {joined('51.15', '.200.7')} now",
    f"host={joined('203.0', '.114.9')}",
    PUBLIC_V6,
    f"[{PUBLIC_V6}]:443",
    f"The server is {PUBLIC_V6}.",
    joined(":", ":2"),
    joined("host :", ":abcd end"),
    f"range {PUBLIC_V4}-{joined('8.8', '.8.9')}",
)
# Each value is (text, expected redaction): the address goes, the command around it stays.
BLOCKED_IN_WORKFLOW_COMMANDS = (
    (f"::error::{PUBLIC_V4}", "::error::[REDACTED]"),
    (f"::error::{PUBLIC_V6}", "::error::[REDACTED]"),
    (f"::warning::{PUBLIC_V6}", "::warning::[REDACTED]"),
    (f"version ::error::{PUBLIC_V6}", "version ::error::[REDACTED]"),
    (f"::error line=1::{PUBLIC_V6}", "::error line=1::[REDACTED]"),
    (f"::error::{joined(':', ':2')}", "::error::[REDACTED]"),
    (f"::warning ip={PUBLIC_V6}::down", "::warning ip=[REDACTED]::down"),
    (f"::warning ip={PUBLIC_V6}::error", "::warning ip=[REDACTED]::error"),
    (f"::warning ip={FULL_V6}::down", "::warning ip=[REDACTED]::down"),
    (f"::error ip={SHORT_V6},title=x::down", "::error ip=[REDACTED],title=x::down"),
    (f"::error ip={joined(':', ':2')},title=x::down", "::error ip=[REDACTED],title=x::down"),
    (f"::warning ip={joined(':', ':2')}", "::warning ip=[REDACTED]"),
    (f"::warning title=host {joined(':', ':abcd')} end", "::warning title=host [REDACTED] end"),
    (f"::notice protocol={SHORT_V6} used", "::notice protocol=[REDACTED] used"),
    (f"::notice line={joined('abcd:', ':1')} used", "::notice line=[REDACTED] used"),
    (f"::warning ip={joined('2606:', ':')}/32::x", "::warning ip=[REDACTED]/32::x"),
    (f"::error::down {PUBLIC_V6}.", "::error::down [REDACTED]."),
    (f"::warning title=down {PUBLIC_V6}.::x", "::warning title=down [REDACTED].::x"),
    (f"::warning title=a,{joined(':', ':2')}", "::warning title=a,[REDACTED]"),
    (f"::error ip=\"{joined(':', ':2')}\"::x", "::error ip=\"[REDACTED]\"::x"),
)
SECRETS = (
    joined("pass", "word: 'Abcdefghijklmnop0123456789+/='"),
    joined("-----BEGIN RSA ", "PRIVATE KEY-----"),
    joined("const apiKey = 'sk-ant-", "abcdefghijklmnopqrstuvwxyz0123456789';"),
    joined("headers.set('Authorization', 'Bearer gh", "p_real-looking-secret');"),
    joined("Authorization: 'Bearer Abcdefghijklmnop", "0123456789+/='"),
    joined("const config = { token: 'Abcdefghijkl", "mnop0123456789+/=' };"),
    joined("const url = 'https", "://user:password@example.com';"),
    joined("const jwt = 'eyJ", "hbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.signaturevalue';"),
    joined("const github = 'gh", "p_abcdefghijklmnopqrstuvwxyz0123456789';"),
    joined("const google = 'AI", "zaabcdefghijklmnopqrstuvwxyz012345678';"),
    joined("const token = '0123456789abcdef", "0123456789abcdef01234567';"),
)


class SensitiveRules(unittest.TestCase):
    def test_browser_user_agent_versions_are_allowed_but_urls_are_not(self):
        self.assertEqual(text_findings("Chrome/124.0.0.0"), set())
        self.assertEqual(text_findings("chrome/124.0.0.0"), set())
        self.assertTrue(text_findings(PUBLIC_V4))
        self.assertTrue(text_findings(f"https://{PUBLIC_V4}/"))
        self.assertTrue(text_findings(joined("Product/8.8.8", ".8")))

    def test_allowed_values_are_not_flagged(self):
        for value in ALLOWED:
            with self.subTest(value=value):
                self.assertEqual(text_findings(value), set())
                self.assertEqual(redact(value), value)

    def test_routable_addresses_are_flagged(self):
        for value in BLOCKED:
            with self.subTest(value=value):
                self.assertTrue(text_findings(value))
                self.assertIn("[REDACTED]", redact(value))

    def test_addresses_in_workflow_commands_are_flagged(self):
        for value, redacted in BLOCKED_IN_WORKFLOW_COMMANDS:
            with self.subTest(value=value):
                self.assertTrue(text_findings(value))
                self.assertEqual(redact(value), redacted)
                self.assertEqual(text_findings(redacted), set())

    def test_address_running_into_command_name_is_flagged(self):
        self.assertTrue(text_findings(joined("2606:4700:", ":error::x")))

    def test_workflow_commands_preserve_line_numbers(self):
        text = f"::error::x\n::error line=1::y\n::error::{PUBLIC_V6}\n::endgroup::\n{PUBLIC_V4}\n"
        self.assertEqual(text_findings(text), {("IPv6 address", 3), ("IPv4 address", 5)})

    def test_version_context_does_not_cross_lines(self):
        contexts = ("hello", "name_", "user@", "a ~", "a ^", "a ==", "a >=", "v", "Release", "version:",
                    "tag =", "Chrome/")
        for context in contexts:
            for newline in ("\n", "\r\n", "\n\n", "\n  "):
                for address, category in ((PUBLIC_V4, "IPv4 address"), (PUBLIC_V6, "IPv6 address")):
                    text = f"{context}{newline}{address}"
                    with self.subTest(text=text):
                        line = text.count("\n") + 1
                        self.assertEqual(text_findings(text), {(category, line)})
                        self.assertEqual(redact(text), f"{context}{newline}[REDACTED]")
        for value in ("version:\t1.2.3.4", "tag = 1.2.3.4", "intro\nv1.2.3.4", joined("intro\n", "Chrome/124.0.0.0")):
            with self.subTest(value=value):
                self.assertEqual(text_findings(value), set())

    def test_secret_patterns_still_flagged(self):
        for value in SECRETS:
            with self.subTest(value=value):
                self.assertTrue(text_findings(value))
                self.assertIn("[REDACTED]", redact(value))

    def test_credential_assignment_is_redacted(self):
        value = joined("const config = { token: 'Abcdefghijkl", "mnop0123456789+/=' };")
        secret = joined("Abcdefghijkl", "mnop0123456789+/=")
        self.assertTrue(text_findings(value))
        self.assertNotIn(secret, redact(value))


if __name__ == "__main__":
    unittest.main()
