# encoding:utf-8
import hashlib
import json
import pickle
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.auth.credentials import StsTokenCredential
from aliyunsdkcore.request import CommonRequest, RoaRequest, RpcRequest
from aliyunsdkcore.vendored.requests.exceptions import ConnectionError

from aliyunsdksts.request.v20150401.AssumeRoleRequest import AssumeRoleRequest

from base import SDKTestBase, MyServer, STS_CREDENTIALS, request_params, form_params


class ProductRequestWithEndpointSuffix(RpcRequest):
    def set_EndpointSuffix(self, suffix):
        self.add_query_param('EndpointSuffix', suffix)


class CoreLevelTest(SDKTestBase):

    def test_rpc_with_common_request(self):
        request = CommonRequest(
            domain="ecs.aliyuncs.com",
            version="2014-05-26",
            action_name="DescribeRegions")
        response = self.client.do_action_with_exception(request)
        ret = self.get_dict_response(response)
        self.assertTrue(ret.get("Regions"))
        self.assertTrue(ret.get("RequestId"))
        sent = self.requests[-1]
        self.assertEqual('DescribeRegions', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)

    def test_roa_with_common_request(self):
        request = CommonRequest(
            domain="ros.aliyuncs.com",
            version="2015-09-01",
            action_name="DescribeResourceTypes",
            uri_pattern="/resource_types")
        response = self.client.do_action_with_exception(request)
        ret = self.get_dict_response(response)
        self.assertTrue(ret.get("ResourceTypes"))
        sent = self.requests[-1]
        self.assertEqual('/resource_types', urlsplit(sent.url).path)
        self.assert_roa_signature(sent)

    def test_rpc_common_request_with_sts_token(self):
        assume_role = AssumeRoleRequest()
        assume_role.set_RoleArn('acs:ram::1234567890123456:role/fixture-role')
        assume_role.set_RoleSessionName('fixture-session')
        credentials = self.get_dict_response(self.client.do_action_with_exception(assume_role))['Credentials']
        credential = StsTokenCredential(credentials['AccessKeyId'], credentials['AccessKeySecret'],
                                        credentials['SecurityToken'])
        client = AcsClient(region_id=self.region_id, credential=credential)
        request = CommonRequest(domain='ecs.aliyuncs.com', version='2014-05-26',
                                action_name='DescribeRegions')
        result = self.get_dict_response(client.do_action_with_exception(request))
        self.assertIn('Regions', result)
        self.assertEqual('fixture-request-id', result['RequestId'])
        sent = self.requests[-1]
        self.assertEqual(STS_CREDENTIALS['SecurityToken'], request_params(sent)['SecurityToken'])
        self.assert_rpc_signature(sent, STS_CREDENTIALS['AccessKeySecret'], STS_CREDENTIALS['AccessKeyId'])

    def test_call_rpc_common_request_with_https(self):
        request = CommonRequest(
            domain="ecs.aliyuncs.com",
            version="2014-05-26",
            action_name="DescribeRegions")
        request.set_protocol_type("https")
        response = self.client.do_action_with_exception(request)
        ret = self.get_dict_response(response)
        self.assertTrue(ret.get("Regions"))
        self.assertEqual("https", urlsplit(self.requests[-1].url).scheme)

    def test_call_roa_common_request_with_https(self):
        request = CommonRequest(
            domain="ros.aliyuncs.com",
            version="2015-09-01",
            action_name="DescribeResourceTypes",
            uri_pattern="/resource_types")
        request.set_protocol_type("https")
        response = self.client.do_action_with_exception(request)
        ret = self.get_dict_response(response)
        self.assertTrue(ret.get("ResourceTypes"))

        self.assertEqual('https', urlsplit(self.requests[-1].url).scheme)

    def test_signer_with_unicode_specific_params(self):
        from aliyunsdkcdn.request.v20180510.DescribeCdnCertificateDetailRequest import \
            DescribeCdnCertificateDetailRequest
        request = DescribeCdnCertificateDetailRequest()
        request.set_CertName("sdk&-杭&&&州-test")
        response = self.client.do_action_with_exception(request)
        response = self.get_dict_response(response)
        self.assertTrue(response.get("RequestId"))
        self.assertEqual('sdk&-杭&&&州-test', request_params(self.requests[-1])['CertName'])
        self.assert_rpc_signature(self.requests[-1])

    def test_signer_with_unicode_specific_params_2(self):
        from aliyunsdkcdn.request.v20180510.DescribeCdnCertificateDetailRequest import \
            DescribeCdnCertificateDetailRequest
        request = DescribeCdnCertificateDetailRequest()
        request.set_CertName("sdk&-杭&&&州-test")
        request.set_endpoint("127.0.0.1")
        request.set_protocol_type("http")
        request.set_method("GET")
        with MyServer() as server:
            self.local_server = '127.0.0.1:{}'.format(server.port)
            client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id,
                               timeout=2, auto_retry=False, port=server.port)
            client.do_action_with_exception(request)
            self.assertEqual(['sdk&-杭&&&州-test'], parse_qs(urlsplit(server.url).query)['CertName'])
            self.assert_rpc_signature(self.requests[-1])

    def test_legacy_business_signature_methods_are_not_sdk_configuration(self):
        class BusinessClient(AcsClient):
            def set_signature_version(self, version, product):
                raise AssertionError('business setter invoked')

        class BusinessRequest(RpcRequest):
            def get_signature_version(self):
                return self.get_query_params()['BusinessVersion']

        self.reply('FixtureAction', {'Accepted': True})
        client = BusinessClient(self.access_key_id, self.access_key_secret, self.region_id)
        for value in ('v3', '1.0'):
            request = BusinessRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
            request.add_query_param('BusinessVersion', value)
            request.set_endpoint('fixture.example.test')
            client.do_action_with_exception(request)
            self.assert_sent_protocol('v1')
            self.assertEqual(value, request_params(self.requests[-1])['BusinessVersion'])
            request.set_sys_signature_version('v4')
            client.do_action_with_exception(request)
            self.assert_sent_protocol('v4')
            self.assertEqual(value, request.get_signature_version())

    def test_legacy_request_does_not_require_copy_support(self):
        class UniqueRequest(RpcRequest):
            def __copy__(self):
                raise TypeError('copy disabled')

        self.reply('FixtureAction', {'Accepted': True})
        request = UniqueRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_endpoint('fixture.example.test')
        request.set_method('POST')
        for value in ('one', 'two'):
            request.add_body_params('Name', value)
            self.client.do_action_with_exception(request)
            self.assert_sent_protocol('v1')
            self.assertEqual(value, form_params(self.requests[-1])['Name'])
            self.assertNotIn('Signature', request.get_query_params())
            self.assertIsNone(request.get_content())

    def test_explicit_content_type_wins_over_differently_cased_headers(self):
        self.reply('FixtureAction', {'Accepted': True})
        modern = self.init_client()
        for style in (RpcRequest, RoaRequest):
            for first in (True, False):
                request = style('FixtureProduct', '2023-01-01', 'FixtureAction')
                request.set_method('POST')
                request.set_endpoint('fixture.example.test')
                if style is RoaRequest:
                    request.set_uri_pattern('/items')
                if first:
                    request.add_header('content-type', 'application/x-www-form-urlencoded')
                request.set_content_type('application/json')
                if not first:
                    request.add_header('CONTENT-TYPE', 'application/x-www-form-urlencoded')
                request.add_body_params('Name', 'hello')
                for version in ('v1', 'v3', 'v4', 'v1'):
                    if version == 'v1':
                        self.client.do_action_with_exception(request)
                    else:
                        modern.set_sys_signature_version(version)
                        modern.do_action_with_exception(request)
                    sent = self.requests[-1]
                    self.assertEqual('application/json', sent.headers['Content-Type'])
                    self.assertEqual({'Name': 'hello'}, json.loads(sent.body))
                    if version != 'v1':
                        self.assert_sent_protocol(version)
                        self.assertEqual(hashlib.sha256(sent.body).hexdigest(), sent.headers['x-acs-content-sha256'])
                    elif style is RpcRequest:
                        self.assert_rpc_signature(sent)
                    else:
                        self.assert_roa_signature(sent)

    def test_legacy_pickled_roa_requests_keep_their_signing_settings(self):
        self.reply('FixtureAction', {'Accepted': True})
        modern = self.init_client()
        modern.set_sys_signature_version('v4')
        for old_version in ('before-v3', 'business', None, 'v1', 'v3', 'v4'):
            request = RoaRequest('FixtureProduct', '2023-01-01', 'FixtureAction', method='GET', uri_pattern='/items')
            request.set_endpoint('fixture.example.test')
            # Recreate the instance dictionaries persisted by the two older Core versions.
            del request._sys_signature_version
            if old_version in ('before-v3', 'business'):
                del request._sys_endpoint_suffix
                if old_version == 'business':
                    # A business field from before V3 support must not select a signer.
                    request._signature_version = 'v3'
            else:
                request._signature_version = old_version
            restored = pickle.loads(pickle.dumps(request))
            self.client.do_action_with_exception(restored)
            if old_version in ('v3', 'v4'):
                self.assert_sent_protocol(old_version)
            else:
                self.assert_roa_signature(self.requests[-1])
            modern.do_action_with_exception(restored)
            if old_version == 'v1':
                self.assert_roa_signature(self.requests[-1])
            else:
                self.assert_sent_protocol('v3' if old_version == 'v3' else 'v4')
            restored.set_sys_signature_version('v1')
            self.client.do_action_with_exception(restored)
            self.assert_roa_signature(self.requests[-1])

    def test_dynamic_https_protocol_keeps_legacy_requests_on_https(self):
        self.reply('FixtureAction', {'Accepted': True})
        request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_endpoint('fixture.example.test')
        for scheme in ('https', 'http'):
            request.set_protocol_type(''.join([scheme[:2], scheme[2:]]))
            for version in ('v1', 'v3', 'v4'):
                self.client.set_sys_signature_version(version)
                self.client.do_action_with_exception(request)
                self.assertEqual(scheme, urlsplit(self.requests[-1].url).scheme)
                self.assert_sent_protocol(version)

    def test_legacy_get_does_not_replay_custom_setters(self):
        class BytesOnlyRequest(RpcRequest):
            def set_content(self, content):
                if not isinstance(content, bytes):
                    raise TypeError('expected bytes')
                super().set_content(content)

        self.reply('FixtureAction', {'Accepted': True})
        request = BytesOnlyRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_endpoint('fixture.example.test')
        headers, query = request.get_headers(), request.get_query_params()
        with patch.object(request, 'set_headers', wraps=request.set_headers) as set_headers, \
                patch.object(request, 'set_query_params', wraps=request.set_query_params) as set_query:
            self.client.do_action_with_exception(request)
            self.assert_sent_protocol('v1')
            with patch.object(self.client._signer, 'sign', side_effect=ValueError('sign failed')):
                with self.assertRaisesRegex(ValueError, 'sign failed'):
                    self.client._make_http_response(request.endpoint, request, None, None)
            set_headers.assert_not_called()
            set_query.assert_not_called()
        self.assertIs(headers, request.get_headers())
        self.assertIs(query, request.get_query_params())
        self.assertIsNone(request.get_content())

    def test_legacy_roa_does_not_serialize_custom_content_twice(self):
        class JsonRequest(RoaRequest):
            def set_content_type(self, value):
                raise TypeError('content type is fixed by the product')

            def set_content(self, value):
                super().set_content(json.dumps(value).encode('utf-8'))

        self.reply('FixtureAction', {'Accepted': True})
        request = JsonRequest('FixtureProduct', '2023-01-01', 'FixtureAction', method='POST', uri_pattern='/items')
        request.set_endpoint('fixture.example.test')
        request.add_header('Content-Type', 'application/json')
        request.set_content({'name': 'fixture'})
        content = request.get_content()
        for version in (None, 'v3', 'v4', None):
            client = self.client if version is None else AcsClient(
                self.access_key_id, self.access_key_secret, self.region_id, signature_version=version)
            client.do_action_with_exception(request)
            self.assertIs(content, request.get_content())
            self.assertEqual(content, self.requests[-1].body)
            self.assertEqual('application/json', self.requests[-1].headers['Content-Type'])
            if version is None:
                self.assert_roa_signature(self.requests[-1])
            else:
                self.assert_sent_protocol(version)

    def test_legacy_signing_failure_restores_original_body(self):
        self.reply('FixtureAction', {'Accepted': True})
        request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_endpoint('fixture.example.test')
        request.set_method('POST')
        request.add_body_params('Name', 'before')
        headers = dict(request.get_headers())
        with patch.object(self.client._signer, 'sign', side_effect=ValueError('sign failed')):
            with self.assertRaisesRegex(ValueError, 'sign failed'):
                self.client._make_http_response(request.endpoint, request, None, None)
        self.assertIsNone(request.get_content())
        self.assertEqual(headers, request.get_headers())
        request.add_body_params('Name', 'after')
        self.client.do_action_with_exception(request)
        self.assert_sent_protocol('v1')
        self.assertEqual('after', form_params(self.requests[-1])['Name'])

    def test_modern_endpoint_does_not_silently_drop_query_or_fragment(self):
        for suffix in ('?key=value', '#fragment'):
            request = CommonRequest(product='FixtureProduct', version='2023-01-01', action_name='FixtureAction',
                                    domain='https://fixture.example.test/api' + suffix)
            request.set_sys_signature_version('v4')
            with self.assertRaisesRegex(ValueError, 'query or fragment'):
                self.client._make_http_response(request.endpoint, request, None, None)
        self.assertFalse(self.requests)

    def test_modern_endpoint_prefix_and_port_match_raw_target(self):
        with MyServer() as server:
            self.local_server = '127.0.0.1:{}'.format(server.port)
            origin = 'http://' + self.local_server
            for version in ('v3', 'v4'):
                for endpoint, port, expected in (
                        (origin + '/', 80, '/items'),
                        (origin + '/api', 80, '/api/items'),
                        (origin + '/api/', server.port, '/api/items'),
                        (origin, server.port, '/items'),
                        ('127.0.0.1/base%2Fid/', server.port, '/base%2Fid/items')):
                    with self.subTest(version=version, endpoint=endpoint):
                        client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id,
                                           signature_version=version, port=port, timeout=2, auto_retry=False)
                        request = CommonRequest(product='FixtureProduct', version='2023-01-01',
                                                action_name='FixtureAction', domain=endpoint, uri_pattern='/items')
                        request.set_protocol_type('http')
                        server.raw_path = None
                        client.do_action_with_exception(request)
                        self.assertEqual(expected, server.raw_path)
                        self.assertEqual(server.raw_path, request.string_to_sign.split('\n')[1])
                        self.assertEqual(self.local_server, server.host)
                        self.assertIn('\nhost:' + server.host + '\n', request.string_to_sign)

    def test_modern_host_matches_loopback_with_scheme_and_port(self):
        with MyServer() as server:
            self.local_server = '127.0.0.1:{}'.format(server.port)
            for version in ('v3', 'v4'):
                for endpoint, port in (('http://' + self.local_server, 80), ('127.0.0.1', server.port)):
                    client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id,
                                       signature_version=version, port=port, timeout=2, auto_retry=False)
                    request = CommonRequest(product='FixtureProduct', version='2023-01-01',
                                            action_name='FixtureAction', domain=endpoint)
                    request.set_protocol_type('http')
                    client.do_action_with_exception(request)
                    self.assertEqual(self.local_server, server.host)
                    self.assertIn('\nhost:' + server.host + '\n', request.string_to_sign)

    def test_modern_signature_path_matches_the_loopback_request_target(self):
        with MyServer() as server:
            self.local_server = '127.0.0.1:{}'.format(server.port)
            for version in ('v3', 'v4'):
                client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id,
                                   signature_version=version, port=server.port, timeout=2, auto_retry=False)
                for pattern, parameter, expected in (
                        ('/fixtures/%7Eid', None, '/fixtures/~id'),
                        ('/fixtures/%7E[name]', 'part/child', '/fixtures/~part%2Fchild'),
                        ('/fixtures/[name]', 'part%2Fchild', '/fixtures/part%252Fchild')):
                    with self.subTest(version=version, path=expected):
                        request = RoaRequest('FixtureProduct', '2023-01-01', 'FixtureAction',
                                             method='GET', uri_pattern=pattern)
                        request.set_endpoint('127.0.0.1')
                        request.set_protocol_type('http')
                        if parameter is not None:
                            request.add_path_param('name', parameter)
                        client.do_action_with_exception(request)
                        sent_path = urlsplit(server.url).path
                        self.assertEqual(expected, sent_path)
                        self.assertEqual(sent_path, request.string_to_sign.split('\n')[1])

    def test_v4_sys_endpoint_suffix_and_business_parameter(self):
        self.reply('FixtureAction', {'Accepted': True})
        product = 'FixtureProduct'
        version = '2023-01-01'
        action = 'FixtureAction'
        generated = ProductRequestWithEndpointSuffix(product, version, action)
        generated.set_EndpointSuffix('business.example.test')
        common = CommonRequest(product=product, version=version, action_name=action)
        common.add_query_param('EndpointSuffix', 'business.example.test')

        for request in (generated, common):
            with self.subTest(request=type(request).__name__):
                client = AcsClient(self.access_key_id, self.access_key_secret, region_id=None,
                                   signature_version='v4', endpoint_suffix='client.example.test')
                for region, suffix, override in (
                        ('test-region-1', 'client.example.test', None),
                        ('test-region-2', 'request.example.test', 'request.example.test'),
                        ('test-region-3', 'replacement.example.test', None)):
                    if region == 'test-region-3':
                        client.set_sys_endpoint_suffix(suffix)
                    endpoint = 'fixture.{}.{}'.format(region, suffix)
                    request.set_endpoint('https://' + endpoint if region == 'test-region-2' else endpoint)
                    request.set_sys_endpoint_suffix(override)
                    client.do_action_with_exception(request)

                    sent = self.requests[-1]
                    self.assertEqual(endpoint, urlsplit(sent.url).hostname)
                    self.assertEqual(endpoint, sent.headers['Host'])
                    self.assertIn('/{}/{}/aliyun_v4_request'.format(region, product),
                                  sent.headers['Authorization'])
                    self.assertEqual('business.example.test', request_params(sent)['EndpointSuffix'])
                    self.assertEqual(override, request.get_sys_endpoint_suffix())

    def test_raw_json_content_type_survives_resend_and_retry(self):
        body = b'{"ok":true}'
        for version in ('v3', 'v4'):
            with self.subTest(version=version):
                self.requests.clear()
                client = self.init_client()
                client.set_sys_signature_version(version)
                request = RoaRequest('Ecs', '2014-05-26', 'DescribeInstances',
                                     method='POST', uri_pattern='/fixtures')
                request.set_endpoint('fixture.example.test')
                request.add_header('content-type', 'application/json')
                request.set_content(body)

                self.reply('DescribeInstances', {'Accepted': True})
                client.do_action_with_exception(request)
                client.do_action_with_exception(request)

                def reply_after_retry(_prepared):
                    if len(self.requests) == 3:
                        raise ConnectionError('fixture first attempt failed')
                    return {'Accepted': True}

                self.reply('DescribeInstances', reply_after_retry)
                with patch('time.sleep'):
                    client.do_action_with_exception(request)
                self.assertEqual(4, len(self.requests))
                for sent in self.requests:
                    self.assertEqual('application/json', sent.headers['Content-Type'])
                    self.assertEqual(body, sent.body)
                    self.assertEqual(hashlib.sha256(body).hexdigest(), sent.headers['x-acs-content-sha256'])
                    self.assertTrue(sent.headers['Authorization'].startswith('ACS' + version[1:]))

    def test_request_inherits_the_current_clients_signature_version(self):
        legacy = self.init_client()
        modern = self.init_client()
        modern.set_sys_signature_version('v4')
        self.reply('FixtureAction', {'Accepted': True})
        request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_endpoint('fixture.example.test')

        for client, expected in ((legacy, 'v1'), (modern, 'v4'), (legacy, 'v1')):
            client.do_action_with_exception(request)
            self.assert_sent_protocol(expected)
            self.assertIsNone(request.get_sys_signature_version())

        for client, override in ((modern, 'v1'), (legacy, 'v4'), (modern, 'v3')):
            request.set_sys_signature_version(override)
            client.do_action_with_exception(request)
            self.assert_sent_protocol(override)
            self.assertEqual(override, request.get_sys_signature_version())

    def assert_sent_protocol(self, version):
        sent = self.requests[-1]
        params = request_params(sent)
        if version == 'v1':
            self.assertNotIn('Authorization', sent.headers)
            self.assertNotIn('x-acs-content-sha256', sent.headers)
            self.assert_rpc_signature(sent)
        else:
            self.assertNotIn('Signature', params)
            self.assertNotIn('Format', params)
            self.assertTrue(sent.headers['Authorization'].startswith('ACS{}-HMAC-SHA256 '.format(version[1:])))
