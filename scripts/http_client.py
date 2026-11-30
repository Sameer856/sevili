"""Authenticated smoke clients; never prints passwords, cookies or setup codes."""

import http.cookiejar
import json
import os
import sys
import urllib.request


class CareClient:
    def __init__(self, url):
        self.url = url
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.password = os.environ.get("SEVILI_SMOKE_PASSWORD", "")
        if not self.password:
            raise SystemExit(
                "Set SEVILI_SMOKE_PASSWORD for the dedicated smoke accounts (never use a real household password)."
            )

    def request(self, path, body=None, method=None, role="caregiver"):
        req = urllib.request.Request(
            self.url + path,
            data=json.dumps(body).encode() if body is not None else None,
            method=method,
            headers={
                "Content-Type": "application/json",
                "X-Sevili-Request": "1",
                "X-Sevili-Role": role,
                "Origin": self.url,
            },
        )
        with self.opener.open(req, timeout=180) as response:
            return json.load(response)

    def username(self, role):
        return os.environ.get("SEVILI_SMOKE_" + role.upper() + "_USER", "smoke-" + role)

    def login(self):
        for role in ("caregiver", "elderly", "family"):
            self.request(
                "/api/auth/login",
                {
                    "username": self.username(role),
                    "password": self.password,
                    "role": role,
                },
            )

    def bootstrap(self):
        # Explicitly opt-in and use only a disposable CI/test database.
        code = sys.stdin.readline().strip()
        self.request(
            "/api/auth/setup",
            {
                "username": self.username("caregiver"),
                "password": self.password,
                "role": "caregiver",
                "code": code,
            },
        )
        self.request(
            "/api/auth/login",
            {
                "username": self.username("caregiver"),
                "password": self.password,
                "role": "caregiver",
            },
        )
        for role in ("elderly", "family"):
            invite = self.request("/api/auth/invites", {"role": role})["code"]
            self.request(
                "/api/auth/join",
                {
                    "username": self.username(role),
                    "password": self.password,
                    "role": role,
                    "code": invite,
                },
            )
        self.login()
