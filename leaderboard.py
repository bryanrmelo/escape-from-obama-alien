import asyncio
import json
import sys
import urllib.parse
import urllib.request
from leaderboard_config import SUPABASE_URL, SUPABASE_KEY

IS_WEB = sys.platform == 'emscripten'
TOP = 10

# No navegador o Python não tem rede própria: usamos o fetch do JavaScript.
# Esta função JS devolve uma Promise com o texto da resposta (ou 'ERR' + texto se falhar).
JS_HELPER = """
window.lbRequest = async function (method, url, key, body) {
    try {
        const r = await fetch(url, {
            method: method,
            headers: {apikey: key, Authorization: 'Bearer ' + key,
                      'Content-Type': 'application/json', Prefer: 'return=minimal'},
            body: body || undefined,
        });
        const text = await r.text();
        return r.ok ? text : 'ERR' + text;
    } catch (e) {
        return 'ERR' + e;
    }
};
"""


class Leaderboard:
    """Ranking global por fase (menor tempo de vitória primeiro), guardado no Supabase."""

    def __init__(self):
        self.enabled = bool(SUPABASE_URL and SUPABASE_KEY)
        self.entries = {}  # fase -> lista de {'name', 'time_seconds'}
        self.status = {}   # fase -> 'loading' | 'ok' | 'error'
        self.sending = False
        self.sent_ok = None  # resultado do último envio
        self._js_ready = False

    # ---------- HTTP (navegador ou computador) ----------

    async def _request(self, method, path, body=None):
        url = SUPABASE_URL.rstrip('/') + '/rest/v1/' + path
        data = json.dumps(body) if body is not None else ''
        if IS_WEB:
            import platform
            if not self._js_ready:
                platform.window.eval(JS_HELPER)
                self._js_ready = True
            text = str(await platform.window.lbRequest(method, url, SUPABASE_KEY, data))
            if text.startswith('ERR'):
                raise IOError(text[3:])
            return text
        # no computador: urllib numa thread, para não travar o jogo
        return await asyncio.to_thread(self._urllib, method, url, data)

    @staticmethod
    def _urllib(method, url, data):
        req = urllib.request.Request(url, data=data.encode() or None, method=method, headers={
            'apikey': SUPABASE_KEY, 'Authorization': 'Bearer ' + SUPABASE_KEY,
            'Content-Type': 'application/json', 'Prefer': 'return=minimal',
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.read().decode()

    # ---------- operações ----------

    def load(self, level):
        """Busca o top 10 da fase em segundo plano."""
        if self.enabled:
            self.status[level] = 'loading'
            asyncio.ensure_future(self._load(level))

    async def _load(self, level):
        query = urllib.parse.urlencode({
            'select': 'name,time_seconds', 'level': f'eq.{level}',
            'order': 'time_seconds.asc', 'limit': TOP,
        })
        try:
            self.entries[level] = json.loads(await self._request('GET', 'scores?' + query))
            self.status[level] = 'ok'
        except Exception as e:
            print('ranking: erro ao carregar', e)
            self.status[level] = 'error'

    def submit(self, name, level, seconds):
        """Envia o tempo e depois recarrega o ranking da fase."""
        if self.enabled and not self.sending:
            self.sending = True
            self.sent_ok = None
            asyncio.ensure_future(self._submit(name, level, seconds))

    async def _submit(self, name, level, seconds):
        try:
            await self._request('POST', 'scores', {'name': name, 'level': level, 'time_seconds': round(seconds, 2)})
            self.sent_ok = True
        except Exception as e:
            print('ranking: erro ao enviar', e)
            self.sent_ok = False
        self.sending = False
        await self._load(level)
