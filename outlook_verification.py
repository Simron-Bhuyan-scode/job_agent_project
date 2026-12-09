"""Read account-verification mail with delegated Microsoft Graph access.

Only messages received after the application flow starts, addressed to the configured
account, from an explicitly trusted sender domain, and containing a single verification
URL on an explicitly trusted host can be returned for browser navigation.
"""
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse
import os
import re
import time
import requests
import msal

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = ["Mail.Read", "User.Read"]

class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

def _host(url):
    try:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname:
            return None
        return parsed.hostname.lower().rstrip(".")
    except Exception:
        return None

def _trusted(host, domains):
    return bool(host) and any(host == d or host.endswith("." + d) for d in domains)

def _candidate_links(body):
    parser = LinkParser()
    parser.feed(body or "")
    links = parser.links + re.findall(r"https://[^\s<>\"']+", body or "", flags=re.I)
    result = []
    for link in links:
        link = link.strip().rstrip(".,);]")
        host = _host(link)
        if host and re.search(r"verify|confirm|activate|registration|account", link, re.I):
            result.append((link, host))
    return list(dict.fromkeys(result))

def device_code_login(client_id, tenant="organizations"):
    if not client_id:
        raise ValueError("Set MSAL_CLIENT_ID to your Microsoft Entra public-client application ID.")
    app = msal.PublicClientApplication(client_id, authority=f"https://login.microsoftonline.com/{tenant}")
    flow = app.initiate_device_flow(scopes=SCOPES)
    if "user_code" not in flow:
        raise RuntimeError("Microsoft device-code flow could not be started: " + str(flow.get("error_description", flow)))
    print(flow.get("message", "Complete Microsoft sign-in using the displayed device code."))
    token = app.acquire_token_by_device_flow(flow)
    if "access_token" not in token:
        raise RuntimeError("Microsoft sign-in failed: " + str(token.get("error_description", token.get("error"))))
    return token["access_token"]

def find_verification_link(token, recipient, started_at, trusted_sender_domains, trusted_link_domains):
    """Return one trusted verification link or None; never follow arbitrary email URLs."""
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    params = {
        "$top": "50",
        "$orderby": "receivedDateTime desc",
        "$select": "id,subject,from,toRecipients,receivedDateTime,body",
    }
    response = requests.get(GRAPH + "/me/messages", headers=headers, params=params, timeout=25)
    response.raise_for_status()
    mails = response.json().get("value", [])
    start = started_at if started_at.tzinfo else started_at.replace(tzinfo=timezone.utc)
    hits = []
    for mail in mails:
        received = datetime.fromisoformat(mail["receivedDateTime"].replace("Z", "+00:00"))
        if received < start:
            continue
        tos = [x.get("emailAddress", {}).get("address", "").lower()
               for x in mail.get("toRecipients", [])]
        if recipient.lower() not in tos:
            continue
        sender = mail.get("from", {}).get("emailAddress", {}).get("address", "").lower()
        sender_domain = sender.rsplit("@", 1)[-1] if "@" in sender else ""
        if not _trusted(sender_domain, trusted_sender_domains):
            continue
        subject = mail.get("subject", "")
        body = mail.get("body", {}).get("content", "")
        if not re.search(r"verify|confirm|activate|registration|account", subject + " " + body, re.I):
            continue
        candidates = [(u, h) for u, h in _candidate_links(body) if _trusted(h, trusted_link_domains)]
        if len(candidates) == 1:
            hits.append((received, subject, candidates[0][0], sender))
    hits.sort(key=lambda x: x[0], reverse=True)
    if len(hits) != 1:
        return None
    return {"subject": hits[0][1], "url": hits[0][2], "sender": hits[0][3],
            "received": hits[0][0].isoformat()}

def wait_for_verification(client_id, recipient, started_at, sender_domains, link_domains, timeout=240, poll_seconds=12):
    token = device_code_login(client_id)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        match = find_verification_link(token, recipient, started_at, sender_domains, link_domains)
        if match:
            return match
        print("No unique trusted verification email yet; checking again...")
        time.sleep(poll_seconds)
    return None
