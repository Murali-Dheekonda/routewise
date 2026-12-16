import time


class Breaker:
    def __init__(self, threshold=3, cooldown=20):
        self.threshold = threshold
        self.cooldown = cooldown
        self.fails = 0
        self.opened_at = None

    @property
    def state(self):
        if self.opened_at is None:
            return 'closed'
        if time.time() - self.opened_at >= self.cooldown:
            return 'half-open'
        return 'open'

    def allow(self):
        return self.state != 'open'

    def success(self):
        self.fails = 0
        self.opened_at = None

    def failure(self):
        was_half_open = self.state == 'half-open'
        self.fails += 1
        if was_half_open or self.fails >= self.threshold:
            self.opened_at = time.time()


LUA = '''
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local cap = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local d = redis.call('HMGET', key, 'tokens', 'ts')
local tokens = tonumber(d[1]) or cap
local ts = tonumber(d[2]) or now
tokens = math.min(cap, tokens + (now - ts) * rate)
local ok = 0
if tokens >= 1 then
  tokens = tokens - 1
  ok = 1
end
redis.call('HSET', key, 'tokens', tokens, 'ts', now)
redis.call('EXPIRE', key, 120)
return ok
'''


async def allow_request(r, team, rpm):
    res = await r.eval(LUA, 1, 'bucket:' + team, rpm / 60, rpm, time.time())
    return res == 1
