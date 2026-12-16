import httpx

for i in range(40):
    r = httpx.post('http://localhost:8000/v1/chat',
                   headers={'x-api-key': 'key-support'},
                   json={'messages': [{'role': 'user', 'content': 'hello %d' % i}]},
                   timeout=60)
    print(i, r.status_code, r.json().get('provider') if r.status_code == 200 else r.text[:60])
    