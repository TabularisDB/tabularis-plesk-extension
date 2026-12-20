"""Show the installed license before creating a workspace, including direct launches."""
import hashlib
import hmac
from html import escape
from pathlib import Path

from aiohttp import web

COOKIE = 'tabularis_terms'


class Terms:
    def __init__(self, secret):
        plib = Path(__file__).resolve().parents[2]
        license_path = plib / 'LICENSE'
        if not license_path.exists():
            # In a source checkout the packager has not copied LICENSE into plib yet.
            license_path = plib.parent / 'LICENSE'
        license_text = license_path.read_text(encoding='utf-8')
        privacy = (plib / 'PRIVACY.txt').read_text(encoding='utf-8')
        self.key = hmac.digest(secret.encode(), ('terms\0' + license_text + '\0' + privacy).encode(), 'sha256')
        self.page = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Before opening Tabularis</title>
<style>
body{{color-scheme:light dark;background:Canvas;color:CanvasText;font:1rem/1.5 system-ui;
max-width:48rem;margin:4vh auto;padding:0 1rem}}
h1{{font-size:1.6rem}} h2{{font-size:1.1rem}}
pre{{white-space:pre-wrap;overflow:auto;max-height:24vh;padding:1rem;border:1px solid GrayText;
border-radius:.5rem;font:inherit}}button{{background:#075ca8;color:white;border:0;border-radius:.4rem;
padding:.7rem 1rem;font:inherit;cursor:pointer}}button:focus-visible{{outline:3px solid Highlight;outline-offset:3px}}
</style>
<main><h1>Before opening Tabularis</h1>
<p>Review the terms for this Plesk session. Close this tab to decline.</p>
<h2 id="license">End-user license agreement · Apache License 2.0</h2>
<pre tabindex="0" aria-labelledby="license">{escape(license_text)}</pre>
<h2 id="privacy">Privacy notice</h2>
<pre tabindex="0" aria-labelledby="privacy">{escape(privacy)}</pre>
<form method="post"><button name="accept" value="yes">Accept license and open database</button></form>
</main></html>"""

    def receipt(self, workspace):
        return hmac.digest(self.key, workspace.encode(), 'sha256').hex()

    async def check(self, request, workspace):
        expected = self.receipt(workspace)
        if hmac.compare_digest(request.cookies.get(COOKIE, '').encode(), expected.encode()):
            return None
        database = request.match_info.get('database')
        if not database:
            raise web.HTTPForbidden(text='Open this database from Plesk to review the license.')
        if request.method == 'POST':
            # Gateway.authorize has already checked the exact browser origin.
            if request.content_type != 'application/x-www-form-urlencoded' or await request.read() != b'accept=yes':
                raise web.HTTPBadRequest(text='License acknowledgement required.')
            response = web.HTTPSeeOther(location='/tabularis/open/' + database)
            response.set_cookie(COOKIE, expected, path='/tabularis/', secure=True, httponly=True, samesite='Strict')
            response.headers['Cache-Control'] = 'no-store'
            raise response
        return web.Response(text=self.page, content_type='text/html', headers={
            'Cache-Control': 'no-store',
            'Referrer-Policy': 'no-referrer',
            'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'",
        })
