import time,webbrowser
from urllib.request import build_opener, ProxyHandler
opener=build_opener(ProxyHandler({}))
for _ in range(60):
    try:
        with opener.open('http://127.0.0.1:8765/health',timeout=1) as response:
            if response.status==200:
                webbrowser.open('http://127.0.0.1:8765/')
                break
    except OSError:
        pass
    time.sleep(.5)
