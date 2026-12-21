"""Small GMS adapter: bounded responses, safe errors, no automatic retries."""

import json
import math
import os
import time
from urllib.parse import urlsplit

import requests


class AIError(Exception):
    pass


class GMSClient:
    def __init__(self):
        self.key = os.getenv('GMS_KEY', '').strip()
        self.base = os.getenv('GMS_BASE_URL', '').strip().rstrip('/')
        self.model = os.getenv('LLM_MODEL', '').strip()
        self.embedding_model = os.getenv('EMBEDDING_MODEL', '').strip()
        url = urlsplit(self.base)
        if (url.scheme != 'https' or not url.hostname or url.username or url.password
                or url.query or url.fragment):
            raise AIError('AI_INVALID_BASE_URL')
        if not all((self.key, self.model, self.embedding_model)):
            raise AIError('AI_CONFIGURATION_MISSING')
        self.responses = self.base.endswith('/responses')
        if self.responses:
            self.base = self.base.removesuffix('/responses')

    def request(self, endpoint, payload):
        started = time.perf_counter()
        try:
            with requests.post(
                self.base + '/' + endpoint,
                headers={'Authorization': 'Bearer ' + self.key}, json=payload,
                timeout=(10, 90), allow_redirects=False, stream=True,
            ) as response:
                if response.status_code != 200:
                    raise AIError(f'AI_HTTP_{response.status_code}_NO_RETRY')
                body = bytearray()
                for chunk in response.iter_content(65536):
                    body.extend(chunk)
                    if len(body) > 2 * 1024 * 1024:
                        raise AIError('AI_RESPONSE_SIZE_LIMIT')
            result = json.loads(body)
        except requests.Timeout:
            raise AIError('AI_TIMEOUT_NO_RETRY') from None
        except (requests.RequestException, ValueError):
            raise AIError('AI_NETWORK_OR_JSON_ERROR') from None
        if not isinstance(result, dict):
            raise AIError('AI_INVALID_RESPONSE')
        if self.key in json.dumps(result, ensure_ascii=False):
            raise AIError('AI_SECRET_ECHO_REJECTED')
        return result, {
            'seconds': round(time.perf_counter() - started, 3),
            'usage': result.get('usage'), 'reported_model': result.get('model'),
        }

    def extract(self, messages, schema):
        if self.responses:
            payload = {'model': self.model, 'input': messages, 'max_output_tokens': 6000,
                       'text': {'format': {'type': 'json_schema', 'name': 'company_analysis',
                                           'strict': True, 'schema': schema}}}
            endpoint = 'responses'
        else:
            payload = {'model': self.model, 'messages': messages, 'max_completion_tokens': 6000,
                       'response_format': {'type': 'json_schema', 'json_schema': {
                           'name': 'company_analysis', 'strict': True, 'schema': schema}}}
            endpoint = 'chat/completions'
        result, event = self.request(endpoint, payload)
        try:
            if 'choices' in result:
                choice = result['choices'][0]
                if choice.get('finish_reason') != 'stop' or choice['message'].get('refusal'):
                    raise AIError('AI_REFUSAL_OR_INCOMPLETE')
                text = choice['message']['content']
            else:
                if result.get('status') != 'completed':
                    raise AIError('AI_REFUSAL_OR_INCOMPLETE')
                parts = [part for item in result['output'] for part in item.get('content', [])]
                if any(part.get('type') == 'refusal' for part in parts):
                    raise AIError('AI_REFUSAL_OR_INCOMPLETE')
                text = ''.join(part['text'] for part in parts if part.get('type') == 'output_text')
            return json.loads(text), event
        except (KeyError, IndexError, TypeError, ValueError):
            raise AIError('AI_INVALID_STRUCTURED_RESPONSE') from None

    def embed(self, text):
        result, event = self.request('embeddings', {
            'model': self.embedding_model, 'input': [text],
        })
        try:
            rows = result['data']
            if len(rows) != 1 or rows[0]['index'] != 0:
                raise AIError('AI_EMBEDDING_INDEX_MISMATCH')
            vector = rows[0]['embedding']
            if (len(vector) != 1536 or any(type(v) not in (int, float)
                                         or not math.isfinite(v) for v in vector)
                    or not any(vector)):
                raise AIError('AI_EMBEDDING_DIMENSION_OR_VALUE_MISMATCH')
            return vector, event
        except (KeyError, TypeError):
            raise AIError('AI_INVALID_EMBEDDING_RESPONSE') from None
