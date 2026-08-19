import httpx
files = {'photo': ('test_report.png', open('test_report.png','rb'), 'image/png')}
data = {'building_id':'2','zone_id':'2','severity':'4','description':'Live report from container'}
resp = httpx.post('http://127.0.0.1:8000/leaks/report', files=files, data=data)
print(resp.status_code)
print(resp.text)
