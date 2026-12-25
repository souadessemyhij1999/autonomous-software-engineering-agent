"""Model backends: deterministic demo and an optional local Ollama model."""
import json
import urllib.request

MOCK_SOLUTIONS = {
    'temperature': '''def classify_temperature(temp_c):
    if not isinstance(temp_c, (int, float)) or isinstance(temp_c, bool):
        raise TypeError("temperature must be numeric")
    if temp_c < 0:
        return "freezing"
    if temp_c < 40:
        return "normal"
    return "overheat"
''',
    'discount': '''def final_price(price, percentage):
    if not isinstance(price, (int, float)) or isinstance(price, bool):
        raise TypeError("invalid price")
    if price < 0 or not 0 <= percentage <= 100:
        raise ValueError("invalid input")
    return round(price * (100 - percentage) / 100, 2)
''',
}

class MockBackend:
    """Educational baseline simulating first-attempt bugs, then a repaired answer."""
    def generate(self, task_id, prompt, iteration):
        if iteration == 0:
            if task_id == 'temperature':
                return 'def classify_temperature(temp_c):\n    return "normal"\n'
            return 'def final_price(price, percentage):\n    return price\n'
        return MOCK_SOLUTIONS[task_id]

class OllamaBackend:
    """Uses a locally running Ollama server; no external API key needed."""
    def __init__(self, model='qwen2.5-coder:7b', base_url='http://127.0.0.1:11434'):
        self.model, self.url = model, base_url.rstrip('/') + '/api/generate'
    def generate(self, task_id, prompt, iteration):
        payload = {'model': self.model, 'prompt': prompt + '\nReturn only valid Python code. No Markdown fences.', 'stream': False,
                   'options': {'temperature': 0}}
        req = urllib.request.Request(self.url, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req, timeout=180) as response:
            raw=json.load(response)['response'].strip()
        if raw.startswith('```'):
            raw='\n'.join(raw.splitlines()[1:-1]).strip()
        return raw + '\n'
