# encoding:utf-8
import hashlib
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.auth.credentials import StsTokenCredential
from aliyunsdkcore.request import CommonRequest, RoaRequest, RpcRequest
from aliyunsdkcore.vendored.requests.exceptions import ConnectionError

from aliyunsdksts.request.v20150401.AssumeRoleRequest import AssumeRoleRequest

from base import SDKTestBase, MyServer, STS_CREDENTIALS, request_params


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
                    request.set_endpoint(endpoint)
                    request.set_sys_endpoint_suffix(override)
                    client.do_action_with_exception(request)

                    sent = self.requests[-1]
                    self.assertEqual(endpoint, urlsplit(sent.url).hostname)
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
                client.set_signature_version(version)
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
        modern.set_signature_version('v4')
        self.reply('FixtureAction', {'Accepted': True})
        request = RpcRequest('FixtureProduct', '2023-01-01', 'FixtureAction')
        request.set_endpoint('fixture.example.test')

        for client, expected in ((legacy, 'v1'), (modern, 'v4'), (legacy, 'v1')):
            client.do_action_with_exception(request)
            self.assert_sent_protocol(expected)
            self.assertIsNone(request.get_signature_version())

        for client, override in ((modern, 'v1'), (legacy, 'v4'), (modern, 'v3')):
            request.set_signature_version(override)
            client.do_action_with_exception(request)
            self.assert_sent_protocol(override)
            self.assertEqual(override, request.get_signature_version())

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
