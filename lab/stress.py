#!/usr/bin/env python3
"""Exercise real panel identities on the disposable, loopback-only Plesk lab."""
import argparse
import asyncio
import math
import os
import secrets
import time
from urllib.parse import urlsplit

import aiohttp

from provision import assert_lab, credentials, inside
from verify import login, require
from verify_runtime import cookies


async def run(count, parallel):
    assert_lab()
    origin = 'https://127.0.0.1:' + str(int(os.environ.get('PLESK_LAB_PANEL_PORT', '18443')))
    fingerprint = inside(['openssl', 'x509', '-in', '/usr/local/psa/admin/conf/httpsd.pem',
                          '-noout', '-fingerprint', '-sha256']).stdout.split('=')[1].strip()
    tls = aiohttp.Fingerprint(bytes.fromhex(fingerprint.replace(':', '')))
    connector = aiohttp.TCPConnector(ssl=tls, limit=parallel)
    async with aiohttp.ClientSession(connector=connector, cookie_jar=aiohttp.DummyCookieJar(),
                                     timeout=aiohttp.ClientTimeout(total=60)) as client:
        async def open_session(label):
            headers = {'Cookie': cookies(label), 'Origin': origin}
            launch = origin + '/tabularis/open/1'
            async with client.post(launch, headers=headers, data={'accept': 'yes'}, allow_redirects=False) as response:
                require(response.status == 303, f'{label} license failed ({response.status})')
                headers['Cookie'] += '; tabularis_terms=' + response.cookies['tabularis_terms'].value
            async with client.get(launch, headers=headers, allow_redirects=False) as response:
                require(response.status == 303, f'{label} launch failed ({response.status})')
                path = urlsplit(response.headers['Location']).path.split('/connections/')[0]
                require(path.startswith('/tabularis/w/'), 'No workspace prefix')
                base = origin + path + '/'
            async with client.get(base + 'api/v1/session', headers=headers) as response:
                require(response.status == 200, 'Session negotiation failed')
                headers['x-tabularis-csrf'] = (await response.json())['csrfToken']
                if 'tabularis_session' in response.cookies:
                    headers['Cookie'] += '; tabularis_session=' + response.cookies['tabularis_session'].value
            return base, headers

        async def rpc(session, command, **values):
            base, headers = session
            data = {'connectionId': 'provisioned-plesk-db-1', **values}
            async with client.post(base + 'api/v1/rpc/' + command, headers=headers, json=data) as response:
                require(response.status == 200, f'{command} failed ({response.status})')
                result = await response.json()
                require(result.get('ok'), f'{command} rejected')
                return result['data']

        sessions = await asyncio.gather(*(open_session(label) for label in ('customer', 'admin', 'subuser')))
        require(len({base for base, _ in sessions}) == 3, 'Shared workspace between principals')
        marker = 'SELECT 1 /* ' + secrets.token_hex(8) + ' */'
        entry = await rpc(sessions[0], 'add_query_history_entry', sql=marker, status='success',
                          executedAt='2026-12-20T07:00:00Z', database='tabularis_shop_pg')
        async def has_marker(session):
            rows = (await rpc(session, 'get_query_history'))['entries']
            return any(row['sql'] == marker for row in rows)
        require(await has_marker(sessions[0]), 'Missing local history')
        for other in sessions[1:]:
            require(not await has_marker(other), 'Cross-principal history')
        samples = []
        denied = 0

        async def worker(offset):
            nonlocal denied
            for index in range(offset, count, parallel):
                owner = index % len(sessions)
                foreign = index % 4 == 0
                base = sessions[owner][0]
                headers = sessions[(owner + int(foreign)) % len(sessions)][1]
                started = time.monotonic()
                async with client.get(base + 'healthz', headers=headers, allow_redirects=False) as response:
                    await response.read()
                    require(response.status == (403 if foreign else 200),
                            f'Unexpected HTTP {response.status} for foreign={foreign}')
                    denied += int(foreign)
                samples.append(time.monotonic() - started)
        start = time.monotonic()
        await asyncio.gather(*(worker(i) for i in range(parallel)))
        duration = time.monotonic() - start
        p95 = sorted(samples)[math.ceil(len(samples)*0.95)-1]
        print(f'PASS {count} requests, {parallel} workers, {denied} expected denials, '
              f'{count/duration:.1f} req/s, p95 {1000*p95:.0f} ms')
        def relogin():
            login(origin, 'tabularis-lab', credentials()['customer'], 'customer-next')
        await asyncio.to_thread(relogin)
        fresh = await open_session('customer-next')
        require(fresh[0] != sessions[0][0], 'Re-login reused a session')
        require(await has_marker(fresh), 'Missing history after re-login')
        await rpc(fresh, 'delete_query_history_entry', id=entry['id'])
        await asyncio.to_thread(relogin)
        latest = await open_session('customer-next')
        require(latest[0] != fresh[0] and not await has_marker(latest), 'History deletion was lost')
        print('PASS cross-session history, isolation and deletion')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--requests', type=int, default=120)
    parser.add_argument('--parallel', type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.parallel <= 32 or not args.parallel <= args.requests <= 5000:
        parser.error('Use 1-32 workers and up to 5000 requests')
    try:
        asyncio.run(run(args.requests, args.parallel))
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
    except Exception as error:
        raise SystemExit('Stress check failed: ' + type(error).__name__) from None
