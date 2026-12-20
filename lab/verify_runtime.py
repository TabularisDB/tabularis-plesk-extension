#!/usr/bin/env python3
"""Check real HTTP/WebSocket isolation after verify.py --with-panel."""

import argparse
import asyncio
import json
import re
import time
from urllib.parse import urlsplit

import aiohttp

from provision import STATE, assert_lab, plesk
from verify import require


def cookies(label):
    values = json.loads((STATE / f"{label}-cookies.json").read_text())
    return "; ".join(f"{name}={value}" for name, value in values.items())


async def check_editor(client, base, allowed):
    headers = allowed.copy()
    async with client.get(base + 'session', headers=headers) as response:
        require(response.status == 200, 'Unable to negotiate the Web session.')
        session = await response.json()
        headers['x-tabularis-csrf'] = session['csrfToken']
        if 'tabularis_session' in response.cookies:
            headers['Cookie'] += '; tabularis_session=' + response.cookies['tabularis_session'].value
    for database in (1, 2):
        data = {'connectionId': f'provisioned-plesk-db-{database}'}
        for command in ('open_saved_connection', 'execute_query'):
            if command == 'execute_query':
                data.update(query='SELECT COUNT(*) FROM customers', limit=10, page=1)
            async with client.post(base + 'rpc/' + command, headers=headers, json=data) as response:
                result = await response.json()
                require(response.status == 200 and result.get('ok'),
                        f'Editor command {command} failed for fixture {database} with HTTP {response.status}.')
                if command == 'execute_query':
                    require(int(result['data']['rows'][0][0]) > 0, 'Expected sample customers.')
    print('PASS editor: both provisioned connections query the sample customers')
    headers.update({'x-tabularis-file-name': 'example.csv', 'x-tabularis-purpose': 'data-file'})
    content = b'id,name\n' + b'1,example\n' * 150000
    async with client.post(base + 'uploads', headers=headers, data=content) as response:
        require(response.status == 201 and (await response.json())['size'] == len(content),
                f'File transfer failed with HTTP {response.status}.')
    print('PASS gateway: uploaded a CSV larger than 1 MiB through the real panel route')


async def verify_runtime(origin, *, tls=True):
    connector = aiohttp.TCPConnector(ssl=tls)
    async with aiohttp.ClientSession(connector=connector, cookie_jar=aiohttp.DummyCookieJar()) as client:
        launch = origin + "/tabularis/open/1"
        allowed = {"Cookie": cookies("subuser"), "Origin": origin}
        async with client.get(launch, headers=allowed, allow_redirects=False) as response:
            require(response.status == 200 and "End-user license" in await response.text(),
                    "The first launch did not present the license.")
        async with client.post(launch, headers=allowed, data={"accept": "yes"}, allow_redirects=False) as response:
            require(response.status == 303 and "tabularis_terms" in response.cookies,
                    "The gateway did not acknowledge the license.")
            allowed["Cookie"] += "; tabularis_terms=" + response.cookies["tabularis_terms"].value
        print("PASS first launch: license and privacy notice before workspace creation")

        async def request(path, label=None):
            headers = allowed if label == "subuser" else ({"Cookie": cookies(label)} if label else {})
            async with client.get(origin + path, headers=headers, allow_redirects=False) as response:
                await response.read()
                return response.status, response.headers.get("Location")

        status, target = await request("/tabularis/open/1", "subuser")
        require(status in (302, 303), "The permitted subuser could not open its runtime.")
        match = re.match(r"(/tabularis/w/[^/]+/)", target or "")
        require(match is not None, "The gateway did not return a workspace route.")
        prefix = match.group(1)
        require((await request(prefix + "healthz", "subuser"))[0] == 200, "The permitted runtime is not healthy.")
        for other in ("customer", "denied", None):
            require((await request(prefix + "healthz", other))[0] in (401, 403), "A different principal reused a workspace URL.")
        require((await request("/tabularis/open/1", "denied"))[0] == 403, "The denied subuser opened a runtime.")
        print("PASS gateway: allowed subuser opens runtime; customer/denied/anonymous cannot reuse its URL")

        await check_editor(client, origin + prefix + 'api/v1/', allowed)
        websocket = await client.ws_connect(origin + prefix + "api/v1/events", headers=allowed)
        try:
            started = time.monotonic()
            plesk(["role", "--update", "LabDatabaseUser", "-owner", "tabularis-lab", "-databasesManagement", "false"])
            # No HTTP request triggers reconciliation: the established socket must
            # discover revocation through its own periodic permission check.
            while True:
                message = await asyncio.wait_for(websocket.receive(), timeout=8)
                if message.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                    break
            elapsed = time.monotonic() - started
            require(elapsed < 8, "An established WebSocket survived role revocation.")
            require((await request(prefix + "healthz", "subuser"))[0] == 403, "HTTP access survived role revocation.")
            print(f"PASS gateway: established WebSocket independently revoked in {elapsed:.2f}s; HTTP access denied")
        finally:
            plesk(["role", "--update", "LabDatabaseUser", "-owner", "tabularis-lab", "-databasesManagement", "true"])
            await websocket.close()
        require((await request("/tabularis/open/1", "subuser"))[0] in (302, 303), "The restored role could not open a fresh runtime.")
        print("PASS gateway: restored database role opens a fresh authorized runtime")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, help="Public HTTPS panel origin with a valid certificate")
    parser.add_argument("--cert-sha256", help="Pin the SHA-256 fingerprint of the self-signed lab certificate")
    arguments = parser.parse_args()
    url = urlsplit(arguments.origin)
    require(url.scheme == "https" and url.hostname and not url.username and not url.password
            and not url.query and not url.fragment and url.path in ("", "/"), "Use an HTTPS origin without a path or credentials.")
    assert_lab()
    tls = True
    if arguments.cert_sha256 is not None:
        digest = arguments.cert_sha256.replace(":", "")
        require(re.fullmatch(r"[a-fA-F0-9]{64}", digest), "Invalid certificate fingerprint.")
        tls = aiohttp.Fingerprint(bytes.fromhex(digest))
    asyncio.run(verify_runtime(arguments.origin.rstrip("/"), tls=tls))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, asyncio.TimeoutError, aiohttp.ClientError):
        # Library exceptions can contain a session-specific workspace URL.
        raise SystemExit("Runtime verification failed; inspect the lab privately. No session values were printed.") from None
