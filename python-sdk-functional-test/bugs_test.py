# encoding:utf-8
import hashlib
import json

from aliyunsdkcore.acs_exception.exceptions import ServerException
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import CommonRequest
from base import SDKTestBase, form_params, request_params, rpc_string_to_sign


class BugsTest(SDKTestBase):

    def test_bug_with_18034796(self):
        from aliyunsdkgreen.request.v20180509 import ImageAsyncScanRequest
        request = ImageAsyncScanRequest.ImageAsyncScanRequest()
        request.set_endpoint('green.example.test')
        content = {'tasks': [{'dataId': 'fixture-image', 'url': 'https://image.example.test/photo.jpg'}],
                   'scenes': ['porn']}
        request.set_content(json.dumps(content).encode('utf-8'))
        self.reply('ImageAsyncScan', {'code': 200})

        result = self.get_dict_response(self.client.do_action_with_exception(request))
        self.assertEqual(200, result['code'])
        sent = self.requests[-1]
        self.assertEqual('POST', sent.method)
        self.assertEqual(content, json.loads(sent.body))
        self.assertTrue(sent.headers['Authorization'].startswith('acs fixture-access-key:'))

    def test_bug_with_17661113(self):
        request = CommonRequest(domain='nlp.example.test', version='2018-04-08',
                                uri_pattern='/nlp/api/reviewanalysis/ecommerce')
        request.set_method('POST')
        request.set_content_type('application/json; charset=utf-8')
        content = {'text': '签名测试', 'cate': 'clothing'}
        request.set_content(json.dumps(content, ensure_ascii=False).encode('utf-8'))
        self.reply('/nlp/api/reviewanalysis/ecommerce',
                   {'Code': 'InvalidAction.NotFound', 'Message': 'Fixture API not found'}, 404)
        with self.assertRaises(ServerException) as error:
            self.client.do_action_with_exception(request)

        self.assertEqual('InvalidAction.NotFound', error.exception.get_error_code())
        sent = self.requests[-1]
        self.assertEqual(content, json.loads(sent.body))
        self.assertEqual('application/json; charset=utf-8', sent.headers['Content-Type'])

    def test_bug_with_17602976(self):
        from aliyunsdkecs.request.v20140526.DescribeRegionsRequest import DescribeRegionsRequest
        self.reply('DescribeRegions', b'["ecs", "rds", "roa"]')
        result = self.get_dict_response(self.client.do_action_with_exception(DescribeRegionsRequest()))
        self.assertEqual(['ecs', 'rds', 'roa'], result)

    def test_bug_with_body_params(self):
        request = CommonRequest(domain='filetrans.example.test', version='2018-08-17',
                                product='nls-filetrans', action_name='SubmitTask')
        request.set_method('POST')
        task = {'app_key': 'fixture-app', 'file_link': 'https://audio.example.test/sample.wav'}
        request.add_body_params('Task', json.dumps(task))
        self.reply('SubmitTask', {'TaskId': 'fixture-task'})

        result = self.get_dict_response(self.client.do_action_with_exception(request))
        self.assertEqual('fixture-task', result['TaskId'])
        sent = self.requests[-1]
        self.assertEqual('POST', sent.method)
        self.assertNotIn('Task', request_params(sent))
        self.assertEqual(task, json.loads(form_params(sent)['Task']))
        self.assert_rpc_signature(sent)

    def test_bug_with_not_match_sign(self):
        from aliyunsdkcdn.request.v20180510.PushObjectCacheRequest import PushObjectCacheRequest
        client = AcsClient(self.access_key_id, 'fixture-wrong-secret', 'cn-hangzhou')
        request = PushObjectCacheRequest()
        request.add_query_param('ObjectPath', 'https://cdn.example.test/签名测试.txt')

        def rejected_signature(prepared):
            return {'Code': 'SignatureDoesNotMatch',
                    'Message': 'Fixture string to sign:' + rpc_string_to_sign(prepared) + ':end'}

        self.reply('PushObjectCache', rejected_signature, 400)
        with self.assertRaises(ServerException) as error:
            client.do_action_with_exception(request)
        self.assertEqual('InvalidAccessKeySecret', error.exception.get_error_code())
        self.assert_rpc_signature(self.requests[-1], 'fixture-wrong-secret')

    def test_modern_signatures_cover_the_sent_body(self):
        for version in ('v3', 'v4'):
            with self.subTest(version=version):
                request = CommonRequest(domain='fixture.example.test', version='2018-04-08',
                                        product='FixtureProduct', action_name='FixtureAction',
                                        uri_pattern='/v1/fixtures')
                request.set_method('POST')
                request.set_sys_signature_version(version)
                request.set_content_type('application/json')
                request.set_content(b'{"fixture":true}')
                self.reply('FixtureAction', {'Accepted': True})
                self.client.do_action_with_exception(request)

                sent = self.requests[-1]
                self.assertEqual(b'{"fixture":true}', sent.body)
                self.assertEqual(hashlib.sha256(sent.body).hexdigest(), sent.headers['x-acs-content-sha256'])
                authorization = sent.headers['Authorization']
                self.assertTrue(authorization.startswith('ACS{}-HMAC-SHA256 '.format(version[1:])))
                self.assertIn('content-type', authorization.split('SignedHeaders=')[1].split(',')[0])
                if version == 'v4':
                    self.assertIn('/eu-central-1/FixtureProduct/aliyun_v4_request', authorization)
