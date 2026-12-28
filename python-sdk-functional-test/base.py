# Copyright 2018 Alibaba Cloud Inc. All rights reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import base64
import hashlib
import hmac
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qsl, quote, urlsplit

from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.vendored.requests import Response, Session


STS_CREDENTIALS = {
    'AccessKeyId': 'STS.fixture-key',
    'AccessKeySecret': 'fixture-sts-secret',
    'SecurityToken': 'fixture-sts-token',
}

_PRODUCT_RESPONSES = {
    ('DescribeInstances', '2014-05-26'): {'Instances': {'Instance': []}, 'PageNumber': 1},
    ('DescribeRegions', '2014-05-26'): {'Regions': {'Region': []}},
    ('DescribeRegions', '2014-08-15'): {'Regions': {'Region': []}},
    ('DescribeCdnCertificateDetail', '2018-05-10'): {'CertName': 'fixture'},
    ('DescribeAccessControlLists', '2014-05-15'): {'Acls': {'Acl': []}},
    ('ListAccessKeys', '2015-05-01'): {'AccessKeys': {'AccessKey': []}},
    ('DescribeAccessPoints', '2016-04-28'): {'AccessPointSet': {'AccessPointType': []}},
    ('ListKeys', '2016-01-20'): {'PageNumber': 1},
    ('DescribeApis', '2016-07-14'): {'ApiSummarys': {'ApiSummary': []}},
    ('AssumeRole', '2015-04-01'): {'Credentials': STS_CREDENTIALS},
}


def request_params(prepared):
    return dict(parse_qsl(urlsplit(prepared.url).query, keep_blank_values=True))


def form_params(prepared):
    body = prepared.body or b''
    if isinstance(body, bytes):
        body = body.decode('utf-8')
    return dict(parse_qsl(body, keep_blank_values=True))


def rpc_string_to_sign(prepared):
    params = request_params(prepared)
    del params['Signature']
    if prepared.headers.get('Content-Type', '').startswith('application/x-www-form-urlencoded'):
        params.update(form_params(prepared))
    elif prepared.headers.get('Content-Type', '').startswith('application/json') and prepared.body:
        params.update(json.loads(prepared.body))
    canonical = '&'.join(quote(key, safe='') + '=' + quote(value, safe='')
                         for key, value in sorted(params.items()))
    return prepared.method + '&%2F&' + quote(canonical, safe='')


class SDKTestBase(TestCase):
    access_key_id = 'fixture-access-key'
    access_key_secret = 'fixture-secret'
    region_id = 'eu-central-1'

    def setUp(self):
        self.requests = []
        self.transport_options = []
        self.replies = {}
        self.transport_errors = {}
        self.location_replies = {}
        self.local_server = None
        original_send = Session.send

        def send(session, prepared, **options):
            self.requests.append(prepared)
            self.transport_options.append(options)
            target = urlsplit(prepared.url)
            if self.local_server is not None and target.netloc == self.local_server:
                options['proxies'] = {}
                return original_send(session, prepared, **options)
            if target.hostname in self.transport_errors:
                raise self.transport_errors[target.hostname]
            params = request_params(prepared)
            action = params.get('Action') or prepared.headers.get('x-acs-action')
            key = action or target.path

            if key in self.replies:
                status, payload = self.replies[key]
                if callable(payload):
                    payload = payload(prepared)
            elif action == 'DescribeEndpoints' and target.hostname == 'location-readonly.aliyuncs.com':
                region, service, kind = params['Id'], params['ServiceCode'], params['Type']
                status, payload = self.location_replies[(region, service, kind)]
            elif target.path == '/resource_types' and target.hostname == 'ros.aliyuncs.com':
                status, payload = 200, {'ResourceTypes': ['ALIYUN::Fixture::Resource']}
            else:
                product_key = (action, params.get('Version') or prepared.headers.get('x-acs-version'))
                if product_key not in _PRODUCT_RESPONSES:
                    self.fail('No transport fixture for {} {}'.format(target.hostname, product_key))
                status, payload = 200, _PRODUCT_RESPONSES[product_key]

            response = Response()
            response.status_code = status
            response.request = prepared
            response.url = prepared.url
            response.headers['Content-Type'] = 'application/json'
            if isinstance(payload, dict):
                body = {'RequestId': 'fixture-request-id'}
                body.update(payload)
                payload = json.dumps(body).encode('utf-8')
            response._content = payload
            return response

        transport = patch.object(Session, 'send', send)
        transport.start()
        self.addCleanup(transport.stop)
        self.client = self.init_client()

    def init_client(self, region_id=None):
        return AcsClient(self.access_key_id, self.access_key_secret,
                         region_id or self.region_id, timeout=120)

    @staticmethod
    def get_dict_response(content):
        return json.loads(content.decode('utf-8'))

    def reply(self, action, payload, status=200):
        self.replies[action] = (status, payload)

    def assert_rpc_signature(self, prepared, secret=None, access_key=None):
        params = request_params(prepared)
        self.assertEqual(access_key or self.access_key_id, params['AccessKeyId'])
        self.assertEqual('HMAC-SHA1', params['SignatureMethod'])
        message = rpc_string_to_sign(prepared).encode('utf-8')
        key = ((secret or self.access_key_secret) + '&').encode('utf-8')
        expected = base64.b64encode(hmac.new(key, message, hashlib.sha1).digest()).decode('ascii')
        self.assertEqual(expected, params['Signature'])

    def assert_roa_signature(self, prepared, secret=None, access_key=None):
        target = urlsplit(prepared.url)
        query = '&'.join('{}={}'.format(key, value) for key, value
                         in sorted(parse_qsl(target.query, keep_blank_values=True)))
        resource = target.path + ('?' + query if query else '')
        headers = prepared.headers
        self.assertEqual('HMAC-SHA1', headers['x-acs-signature-method'])
        standard = [headers.get(name, '') for name in ('Accept', 'Content-MD5', 'Content-Type', 'Date')]
        signed = sorted((name.lower(), value) for name, value in headers.items()
                        if name.lower().startswith('x-acs-'))
        message = '\n'.join([prepared.method] + standard +
                            ['{}:{}'.format(name, value) for name, value in signed] + [resource])
        key = (secret or self.access_key_secret).encode('utf-8')
        signature = base64.b64encode(hmac.new(key, message.encode('utf-8'), hashlib.sha1).digest()).decode('ascii')
        self.assertEqual('acs {}:{}'.format(access_key or self.access_key_id, signature), headers['Authorization'])

    def location_reply(self, region, service, kind, endpoint=None, status=200, payload=None):
        if payload is None:
            entries = [] if endpoint is None else [
                {'Endpoint': endpoint, 'ServiceCode': service, 'Type': kind}
            ]
            payload = {'Endpoints': {'Endpoint': entries}}
        self.location_replies[(region, service, kind)] = (status, payload)


class MyServer:
    def __enter__(self):
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                # BaseHTTPRequestHandler normalizes leading // in self.path.
                fixture.raw_path = self.raw_requestline.split()[1].split(b'?', 1)[0].decode('ascii')
                fixture.url = self.path
                fixture.host = self.headers.get('Host')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', '2')
                self.end_headers()
                self.wfile.write(b'{}')

        self.server = HTTPServer(('127.0.0.1', 0), Handler)
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.05})
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
