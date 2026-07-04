import httpx
import json

client = httpx.Client(timeout=60.0)
s_resp = client.post('http://localhost:8000/apps/app/users/test/sessions')
session_id = s_resp.json()['id']
payload = {
    'app_name': 'app',
    'user_id': 'test',
    'session_id': session_id,
    'new_message': {
        'role': 'user',
        'parts': [{'text': json.dumps({
            "message": "I have a cough, how should I deal with it?",
            "latitude": 43.263,
            "longitude": -2.935
        })}]
    }
}
resp = client.post('http://localhost:8000/run_sse', json=payload)
print(resp.text)
