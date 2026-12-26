# coding: utf-8
import unittest

from aliyunsdkcore import _user_agent as ua
from aliyunsdkcore.auth.signers.signer_factory import SignerFactory
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import CommonRequest


class Product(object):
    __module__ = 'aliyunsdkalb.request.v20200616.ListRulesRequest'


class Custom(Product):
    pass


class InsightsTest(unittest.TestCase):
    def test_agents(self):
        self.assertEqual('b,c', ua._agents({'CLAUDECODE': 'x', 'CLAUDE_CODE': 'x', 'CURSOR_AGENT': '1'}))
        self.assertEqual('g', ua._agents({'AGENT': 'a', 'CLINE_ACTIVE': u'\u3000'}))
        self.assertEqual('u', ua._agents({'ALIBABA_CLOUD_INNER_MCP_CALL': 'x'}))

    def test_source_and_version(self):
        self.assertEqual('u', ua._version(Custom()))
        self.assertEqual('n', ua._version(CommonRequest()))
        self.assertIsNone(ua._version(object()))
        for bad in ('n', '', 'a' * 129, 'bad\n', u'\ud800', 4):
            self.assertEqual('u', ua._version(type('Bad', (Product,), {'_sdk_product_version': bad})()))
        self.assertEqual('v%3D%C3%A9', ua._version(type('Good', (Product,), {'_sdk_product_version': u'v=é'})()))

    def test_wire_header(self):
        request = CommonRequest()
        request._endpoint_source = 's'
        client = AcsClient('id', 'secret', 'cn-hangzhou')
        header = ua.format_header('legacy', request, client._signer, {'team': 'ok', 'x': 'client'},
                                  {'team': 'bad\t', 'x': u'汉(%)\\', 'Core': 'no'}, client.default_user_agent())
        self.assertIn('legacy acua/1.0.0 (l=Python/', header)
        self.assertIn(';d=openapi-core@', header)
        self.assertIn(';sg=1;a=', header)
        self.assertTrue(header.endswith(';ac=n;cp=p,a;ep=s;pv=n) acuc/0.1 (team/ok x/%E6%B1%89%28%25%29%5C)'))
        self.assertTrue(ua.format_header('', object(), None, {}, {}, {}).endswith(';cp=u;ep=u)'))

    def test_environment(self):
        from unittest.mock import patch
        with patch.dict('os.environ', {'ALIYUN_ACCESS_KEY_ID': 'ak', 'ALIYUN_ACCESS_KEY_SECRET': 'sk'}):
            signer = SignerFactory.get_signer({}, None, None)
        self.assertEqual('e,a', signer._credential_path)
