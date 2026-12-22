import io
import json
from unittest.mock import patch

from aliyunsdkcore.auth.credentials import EcsRamRoleCredential, RamRoleArnCredential, StsTokenCredential
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import CommonRequest
from aliyunsdkecs.request.v20140526.DescribeRegionsRequest import DescribeRegionsRequest
from aliyunsdksts.request.v20150401.AssumeRoleRequest import AssumeRoleRequest
from base import SDKTestBase, STS_CREDENTIALS, request_params


class CredentialsTest(SDKTestBase):
    role = 'acs:ram::1234567890123456:role/fixture-role'

    def test_call_rpc_request_with_sts_token(self):
        request = AssumeRoleRequest()
        request.set_RoleArn(self.role)
        request.set_RoleSessionName('fixture-session')
        credentials = self.get_dict_response(self.client.do_action_with_exception(request))['Credentials']
        assume_role = self.requests[-1]
        self.assertEqual(self.role, request_params(assume_role)['RoleArn'])
        self.assert_rpc_signature(assume_role)

        credential = StsTokenCredential(credentials['AccessKeyId'], credentials['AccessKeySecret'],
                                        credentials['SecurityToken'])
        client = AcsClient(region_id=self.region_id, credential=credential)
        result = self.get_dict_response(client.do_action_with_exception(DescribeRegionsRequest()))

        self.assertIn('Regions', result)
        sent = self.requests[-1]
        self.assertEqual(STS_CREDENTIALS['SecurityToken'], request_params(sent)['SecurityToken'])
        self.assert_rpc_signature(sent, STS_CREDENTIALS['AccessKeySecret'], STS_CREDENTIALS['AccessKeyId'])

    def test_call_roa_request_with_sts_token(self):
        credential = RamRoleArnCredential(self.access_key_id, self.access_key_secret, self.role, 'fixture-session')
        client = AcsClient(region_id='cn-hangzhou', credential=credential)
        for _ in range(2):
            request = CommonRequest(domain='ros.aliyuncs.com', version='2015-09-01',
                                    action_name='DescribeResourceTypes', uri_pattern='/resource_types')
            result = self.get_dict_response(client.do_action_with_exception(request))
            self.assertIn('ResourceTypes', result)

        assume_role, first, second = self.requests
        params = request_params(assume_role)
        self.assertEqual('AssumeRole', params['Action'])
        self.assertEqual(self.role, params['RoleArn'])
        self.assertEqual('fixture-session', params['RoleSessionName'])
        self.assert_rpc_signature(assume_role)
        for sent in (first, second):
            self.assertEqual(STS_CREDENTIALS['SecurityToken'], sent.headers['x-acs-security-token'])
            self.assert_roa_signature(sent, STS_CREDENTIALS['AccessKeySecret'], STS_CREDENTIALS['AccessKeyId'])
            self.assertNotIn('SecurityToken', request_params(sent))

    def test_ecs_ram_role(self):
        client = AcsClient(region_id=self.region_id, credential=EcsRamRoleCredential('fixture-role'))
        response = json.dumps(dict(STS_CREDENTIALS, Code='Success')).encode('utf-8')
        with patch('aliyunsdkcore.auth.signers.ecs_ram_role_signer.urlopen',
                   return_value=io.BytesIO(response)) as metadata:
            client.do_action_with_exception(DescribeRegionsRequest())
            metadata.assert_called_once_with(
                'http://100.100.100.200/latest/meta-data/ram/security-credentials/fixture-role')
        sent = self.requests[-1]
        self.assertEqual(STS_CREDENTIALS['SecurityToken'], request_params(sent)['SecurityToken'])
        self.assert_rpc_signature(sent, STS_CREDENTIALS['AccessKeySecret'], STS_CREDENTIALS['AccessKeyId'])
