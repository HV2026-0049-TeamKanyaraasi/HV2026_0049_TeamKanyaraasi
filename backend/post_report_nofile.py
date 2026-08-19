import httpx

data = {'building_id':'2','zone_id':'2','severity':'2','description':'Live report no file'}
resp = httpx.post('http://127.0.0.1:8000/leaks/report', data=data)
print(resp.status_code)
print(resp.text)
