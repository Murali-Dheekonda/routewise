import time, json, hashlib, datetime
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
import redis.asyncio as aioredis
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

import config, db
from providers import PROVIDERS, ProviderError
from resilience import Breaker, allow_request

app = FastAPI(title='RouteWise')
r = aioredis.from_url(config.REDIS_URL, decode_responses=True)
breakers = {n: Breaker() for n in PROVIDERS}
ewma = {n: None for n in PROVIDERS}  # moving average latency (ms)
REQS = Counter('routewise_requests_total', 'Requests', ['provider', 'status'])
LAT = Histogram('routewise_latency_seconds', 'Latency', ['provider'])
db.init()


class ChatIn(BaseModel):
    messages: list[dict]
    strategy: str = 'priority'  # priority | cheapest | fastest
    max_tokens: int = 300
    use_cache: bool = True


def route_order(strategy):
    names = [n for n, p in PROVIDERS.items() if p.available()]
    if strategy == 'cheapest':
        names.sort(key=lambda n: PROVIDERS[n].price_in + PROVIDERS[n].price_out)
    elif strategy == 'fastest':
        names.sort(key=lambda n: ewma[n] if ewma[n] is not None else 0)
    return names


@app.post('/v1/chat')
async def chat(body: ChatIn, x_api_key: str = Header(None)):
    team = config.TEAMS.get(x_api_key)
    if not team:
        raise HTTPException(401, 'Unknown API key')
    tname = team['name']
    if not await allow_request(r, tname, team['rpm']):
        raise HTTPException(429, 'Rate limit exceeded')

    spend_key = 'spend:%s:%s' % (tname, datetime.date.today().isoformat())
    if float(await r.get(spend_key) or 0) >= team['daily_budget_usd']:
        raise HTTPException(402, 'Daily budget exhausted')

    ckey = 'cache:' + hashlib.sha256(json.dumps(body.messages, sort_keys=True).encode()).hexdigest()
    if body.use_cache:
        hit = await r.get(ckey)
        if hit:
            db.log(tname, 'cache', True, 0, 0, 0, 0.0, True, '')
            REQS.labels('cache', 'ok').inc()
            return {**json.loads(hit), 'cached': True, 'provider': 'cache', 'cost_usd': 0}

    attempts = []
    for pn in route_order(body.strategy):
        br, p = breakers[pn], PROVIDERS[pn]
        if not br.allow():
            attempts.append({'provider': pn, 'result': 'circuit_open'})
            continue
        t0 = time.perf_counter()
        try:
            if p.chaos:
                raise ProviderError('chaos mode: simulated outage')
            out = await p.complete(body.messages, body.max_tokens)
        except Exception as e:
            br.failure()
            ms = (time.perf_counter() - t0) * 1000
            attempts.append({'provider': pn, 'result': 'error', 'detail': str(e)[:80]})
            REQS.labels(pn, 'error').inc()
            db.log(tname, pn, False, ms, 0, 0, 0.0, False, str(e)[:200])
            continue

        br.success()
        sec = time.perf_counter() - t0
        ms = sec * 1000
        ewma[pn] = ms if ewma[pn] is None else 0.7 * ewma[pn] + 0.3 * ms
        cost = p.cost(out['tokens_in'], out['tokens_out'])
        await r.incrbyfloat(spend_key, cost)
        await r.expire(spend_key, 172800)
        LAT.labels(pn).observe(sec)
        REQS.labels(pn, 'ok').inc()
        db.log(tname, pn, True, ms, out['tokens_in'], out['tokens_out'], cost, False, '')
        result = {'text': out['text'], 'provider': pn, 'latency_ms': round(ms),
                  'cost_usd': cost, 'attempts': attempts, 'cached': False}
        await r.setex(ckey, 300, json.dumps(result))
        return result

    raise HTTPException(503, {'error': 'all providers failed', 'attempts': attempts})


@app.get('/api/providers')
async def providers():
    return [{'name': n, 'available': p.available(), 'state': breakers[n].state, 'chaos': p.chaos,
             'avg_ms': round(ewma[n]) if ewma[n] else None} for n, p in PROVIDERS.items()]


@app.post('/api/chaos/{name}')
async def chaos(name: str):
    p = PROVIDERS.get(name)
    if not p:
        raise HTTPException(404, 'No such provider')
    p.chaos = not p.chaos
    return {'provider': name, 'chaos': p.chaos}


@app.get('/api/stats')
async def stats():
    day = datetime.date.today().isoformat()
    teams = []
    for t in config.TEAMS.values():
        spent = float(await r.get('spend:%s:%s' % (t['name'], day)) or 0)
        teams.append({'name': t['name'], 'spent': spent, 'budget': t['daily_budget_usd']})
    return {**db.summary(), 'teams': teams}


@app.get('/metrics')
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get('/')
async def home():
    return FileResponse('static/index.html')
