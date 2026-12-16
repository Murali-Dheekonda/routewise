import asyncio, random
import httpx
import config


class ProviderError(Exception):
    pass


class Provider:
    name = 'base'
    price_in = 0.0
    price_out = 0.0
    chaos = False  # demo switch: simulate an outage

    def available(self):
        return True

    def cost(self, tin, tout):
        return (tin * self.price_in + tout * self.price_out) / 1_000_000


class OpenAI(Provider):
    name = 'openai'
    price_in, price_out = 0.15, 0.60

    def available(self):
        return bool(config.OPENAI_KEY)

    async def complete(self, messages, max_tokens):
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post('https://api.openai.com/v1/chat/completions',
                headers={'Authorization': 'Bearer ' + config.OPENAI_KEY},
                json={'model': 'gpt-4o-mini', 'messages': messages, 'max_tokens': max_tokens})
        if r.status_code != 200:
            raise ProviderError('openai HTTP %s' % r.status_code)
        d = r.json()
        return {'text': d['choices'][0]['message']['content'],
                'tokens_in': d['usage']['prompt_tokens'],
                'tokens_out': d['usage']['completion_tokens']}


class Anthropic(Provider):
    name = 'anthropic'
    price_in, price_out = 1.0, 5.0  # placeholder: verify on the pricing page

    def available(self):
        return bool(config.ANTHROPIC_KEY)

    async def complete(self, messages, max_tokens):
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post('https://api.anthropic.com/v1/messages',
                headers={'x-api-key': config.ANTHROPIC_KEY, 'anthropic-version': '2023-06-01'},
                json={'model': 'claude-haiku-5-5', 'max_tokens': max_tokens, 'messages': messages})
        if r.status_code != 200:
            raise ProviderError('anthropic HTTP %s' % r.status_code)
        d = r.json()
        return {'text': d['content'][0]['text'],
                'tokens_in': d['usage']['input_tokens'],
                'tokens_out': d['usage']['output_tokens']}


class Ollama(Provider):
    name = 'ollama'

    async def complete(self, messages, max_tokens):
        try:
            async with httpx.AsyncClient(timeout=120) as c:
                r = await c.post(config.OLLAMA_URL + '/api/chat',
                    json={'model': 'llama3.2:1b', 'messages': messages, 'stream': False})
        except httpx.HTTPError as e:
            raise ProviderError('ollama unreachable: %s' % type(e).__name__)
        if r.status_code != 200:
            raise ProviderError('ollama HTTP %s' % r.status_code)
        d = r.json()
        return {'text': d['message']['content'],
                'tokens_in': d.get('prompt_eval_count', 0),
                'tokens_out': d.get('eval_count', 0)}


class Mock(Provider):
    name = 'mock'
    price_in, price_out = 1.0, 1.0  # pretend pricing so budgets can be demoed

    async def complete(self, messages, max_tokens):
        await asyncio.sleep(random.uniform(0.1, 0.4))
        last = messages[-1]['content']
        return {'text': '[mock reply] You said: ' + last,
                'tokens_in': len(last) // 4 + 1, 'tokens_out': 12}


# Order here = the default priority order
PROVIDERS = {p.name: p for p in [OpenAI(), Anthropic(), Ollama(), Mock()]}
