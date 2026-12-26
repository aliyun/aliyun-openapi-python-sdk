# coding: utf-8
import base64
import hashlib
import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import RpcRequest, RoaRequest, CommonRequest
from aliyunsdkcore.auth.composer.modern_signature_composer import sign, signing_region
from aliyunsdkcore.auth.credentials import StsTokenCredential
from aliyunsdkcore.auth.signers.sts_token_signer import StsTokenSigner


class ModernSignaturesTest(unittest.TestCase):
    def test_java_verified_vectors(self):
        filename = os.path.join(os.path.dirname(__file__), '..', 'fixtures', 'modern-signatures.json')
        with open(filename, encoding='utf-8') as stream:
            vectors = json.load(stream)
        for v in vectors:
            for version in ('v3', 'v4'):
                with self.subTest(vector=v['name'], version=version):
                    kind = RpcRequest if v['name'].startswith('rpc') else RoaRequest
                    request = kind(v['product'], '2023-01-01', 'FixtureAction')
                    request.set_sys_signature_version(version)
                    request.endpoint = v['headers']['host']
                    request.set_method(v['method'])
                    request.set_uri_pattern(v['path'])
                    request.set_query_params(v['query'])
                    request.set_content(base64.b64decode(v['payload_base64']))
                    request.set_headers(dict(v['headers']))
                    with patch('aliyunsdkcore.auth.composer.modern_signature_composer.datetime') as clock, \
                            patch('aliyunsdkcore.auth.composer.modern_signature_composer.uuid4',
                                  return_value='fixture-nonce'):
                        clock.now.return_value.strftime.return_value = v['headers']['x-acs-date']
                        headers, url = sign(v['region'], request, v['key_id'], v['secret'])
                    self.assertEqual(v['expected'][version]['canonical'], request.string_to_sign)
                    self.assertEqual(v['expected'][version]['authorization'], headers['authorization'])
                    self.assertEqual(v['expected'][version]['query'], urlsplit(url).query)

    def test_legacy_default_and_explicit_override(self):
        client = AcsClient('fixture-key', 'fixture-secret')
        self.assertEqual('v1', client.get_sys_signature_version())
        for version in (None, 'v1'):
            request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
            if version:
                client.set_sys_signature_version('v4')
                request.set_sys_signature_version(version)
            response = client._make_http_response('fixture.example.test', request, 1, 1)
            self.assertIn('Signature=', response.get_url())
            self.assertNotIn('authorization', response.get_headers())

    def test_common_client_and_request_configuration_with_exact_utf8_body(self):
        for version in ('v3', 'v4'):
            with self.subTest(version=version):
                client = AcsClient('fixture-key', 'fixture-secret', signature_version=version)
                client.set_sys_endpoint_suffix('example.test')
                request = CommonRequest(product='FixtureProduct', version='2023-01-01', action_name='FixtureAction')
                request.set_method('POST')
                request.add_header('Content-Type', 'application/json')
                request.add_body_params('text', '测试')
                response = client._make_http_response('fixture.test-region-1.example.test', request, 1, 1)
                self.assertIsInstance(response.get_body(), bytes)
                headers = response.get_headers()
                self.assertEqual('application/json', headers['content-type'])
                self.assertEqual(hashlib.sha256(response.get_body()).hexdigest(), headers['x-acs-content-sha256'])
                self.assertEqual({'text': '测试'}, json.loads(response.get_body()))
                self.assertNotIn('Signature=', response.get_url())
                self.assertIsNone(request.get_sys_signature_version())
                self.assertEqual('example.test', client.get_sys_endpoint_suffix())
                self.assertIsNone(request.get_sys_endpoint_suffix())
                request.set_sys_signature_version('v3' if version == 'v4' else 'v4')
                other = client._make_http_response('fixture.test-region-1.example.test', request, 1, 1)
                algorithm = 'ACS' + request.get_sys_signature_version()[1:]
                self.assertTrue(other.get_headers()['authorization'].startswith(algorithm))

    def test_sts_rotation_and_duplicate_headers(self):
        request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_sys_signature_version('v4')
        request.endpoint = 'fixture.example.test'
        request.add_header('X-Acs-Fixture', ' first ')
        request.add_header('x-acs-fixture', 'second')
        signer = StsTokenSigner(StsTokenCredential('fixture-key', 'fixture-secret', 'fixture-token'))
        headers, url = signer.sign('test-region-1', request)
        self.assertEqual('first,second', headers['x-acs-fixture'])
        self.assertEqual('fixture-token', headers['x-acs-security-token'])
        self.assertNotIn('SecurityToken', parse_qs(urlsplit(url).query))
        request.set_headers(headers)
        next_headers, _ = sign('test-region-1', request, 'next-key', 'next-secret')
        self.assertNotIn('x-acs-security-token', next_headers)
        self.assertNotIn('x-acs-accesskey-id', next_headers)
        self.assertIn('Credential=next-key/', next_headers['authorization'])
        request.add_header('x-acs-security-token', 'caller-token')
        next_headers, _ = sign('test-region-1', request, 'next-key', 'next-secret')
        self.assertEqual('caller-token', next_headers['x-acs-security-token'])

    def test_scope_and_business_region_are_independent(self):
        with patch.dict(os.environ, {'ALIBABA_CLOUD_ENDPOINT_SUFFIX': 'env.example.test'}):
            self.assertEqual('test-region-1', signing_region('fixture.test-region-1.env.example.test', None))
            self.assertEqual('test-region-1',
                             signing_region('fixture.test-region-1.example.test', None, ' EXAMPLE.TEST '))
            self.assertEqual('configured', signing_region('fixture.test-region-1.example.test', 'configured'))
            self.assertEqual('center', signing_region('unknown.example.invalid', None))
        request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_sys_signature_version('v4')
        request.endpoint = 'fixture.example.test'
        request.add_query_param('RegionId', 'business-region')
        headers, _ = sign('test-region-1', request, 'fixture-key', 'fixture-secret')
        self.assertIn('/test-region-1/FixtureProduct/aliyun_v4_request', headers['authorization'])
        self.assertIn('RegionId=business-region', request.string_to_sign)

    def test_missing_product_endpoint_and_invalid_version(self):
        request = RpcRequest('', '2023-01-01', 'FixtureAction')
        request.set_sys_signature_version('v4')
        with self.assertRaises(ValueError):
            sign(None, request, 'fixture-key', 'fixture-secret')
        request.endpoint = 'fixture.example.test'
        with self.assertRaises(ValueError):
            sign(None, request, 'fixture-key', 'fixture-secret')
        for bad in ('v2', '', 'V4', None):
            with self.assertRaises(ValueError):
                request.set_sys_signature_version(bad)
            with self.assertRaises(ValueError):
                AcsClient('fixture-key', 'fixture-secret', signature_version=bad)

    def test_response_format_and_lowercase_json_content_type_are_preserved(self):
        for version in ('v3', 'v4'):
            client = AcsClient('fixture-key', 'fixture-secret', signature_version=version)
            request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
            request.set_method('POST')
            request.set_accept_format('XML')
            request.add_header('content-type', 'application/json')
            request.add_body_params('text', '测试')
            response = client._make_http_response('fixture.example.test', request, 1, 1)
            self.assertEqual('application/xml', response.get_headers()['accept'])
            self.assertEqual('application/json', response.get_headers()['content-type'])
            self.assertEqual({'text': '测试'}, json.loads(response.get_body()))

    def test_roa_path_parameters_and_form_body(self):
        client = AcsClient('fixture-key', 'fixture-secret', signature_version='v4')
        request = RoaRequest('FixtureProduct', '2023-01-01', 'FixtureAction',
                             method='POST', uri_pattern='/fixtures/[name]')
        request.add_path_param('name', 'name/测试')
        request.add_body_params('text', '+ 空格')
        response = client._make_http_response('fixture.example.test', request, 1, 1)
        self.assertEqual('/fixtures/name%2F%E6%B5%8B%E8%AF%95', urlsplit(response.get_url()).path)
        self.assertEqual({'text': ['+ 空格']}, parse_qs(response.get_body().decode()))
        self.assertEqual(hashlib.sha256(response.get_body()).hexdigest(),
                         response.get_headers()['x-acs-content-sha256'])
