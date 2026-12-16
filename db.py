import sqlite3, time

con = sqlite3.connect('routewise.db', check_same_thread=False)


def init():
    con.execute('''CREATE TABLE IF NOT EXISTS requests(
        ts REAL, team TEXT, provider TEXT, ok INT, latency_ms REAL,
        tokens_in INT, tokens_out INT, cost REAL, cached INT, error TEXT)''')
    con.commit()


def log(team, provider, ok, lat, tin, tout, cost, cached, err):
    con.execute('INSERT INTO requests VALUES(?,?,?,?,?,?,?,?,?,?)',
                (time.time(), team, provider, int(ok), lat, tin, tout, cost, int(cached), err))
    con.commit()


def summary():
    cur = con.cursor()
    by = [dict(provider=a, count=b, errors=c or 0, avg_ms=round(d or 0), cost=round(e or 0, 6))
          for a, b, c, d, e in cur.execute(
              'SELECT provider, COUNT(*), SUM(1-ok), AVG(latency_ms), SUM(cost) FROM requests GROUP BY provider')]
    cols = ['ts', 'team', 'provider', 'ok', 'latency_ms', 'cost', 'cached', 'error']
    recent = [dict(zip(cols, row)) for row in cur.execute(
        'SELECT ts, team, provider, ok, latency_ms, cost, cached, error FROM requests ORDER BY ts DESC LIMIT 15')]
    total = cur.execute('SELECT COUNT(*), COALESCE(SUM(cost),0) FROM requests').fetchone()
    return {'by_provider': by, 'recent': recent, 'total_requests': total[0], 'total_cost': total[1]}
