import urllib.request, urllib.parse, time
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
T=[
("yahoo q1 ixic","https://query1.finance.yahoo.com/v8/finance/chart/%5EIXIC?range=5d&interval=1d"),
("yahoo q2 ixic","https://query2.finance.yahoo.com/v8/finance/chart/%5EIXIC?range=5d&interval=1d"),
("stooq ixic d","https://stooq.com/q/d/l/?s=%5Endq&i=d"),
("stooq ixic h","https://stooq.com/q/d/l/?s=%5Endq&i=h"),
("stooq shc d","https://stooq.com/q/d/l/?s=%5Eshc&i=d"),
("stooq nifty d","https://stooq.com/q/d/l/?s=%5Enif&i=d"),
("stooq xauusd d","https://stooq.com/q/d/l/?s=xauusd&i=d"),
("stooq xauusd h","https://stooq.com/q/d/l/?s=xauusd&i=h"),
("coinbase btc 1h","https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600"),
("coinbase paxg 1h","https://api.exchange.coinbase.com/products/PAXG-USD/candles?granularity=3600"),
("coinbase spot","https://api.coinbase.com/v2/prices/BTC-USD/spot"),
("stooq https alt","https://stooq.pl/q/d/l/?s=%5Endq&i=d"),
]
for n,u in T:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=20)
        b=r.read(400).decode("utf8","replace").replace("\n"," | ")
        print("OK  ",n,r.status,b[:220])
    except Exception as e:
        print("FAIL",n,e)
    time.sleep(1)
