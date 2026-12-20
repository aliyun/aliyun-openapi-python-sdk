# encoding:utf-8

from aliyunsdkcore.acs_exception.exceptions import ClientException, ServerException
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import CommonRequest
from aliyunsdkcore.vendored.requests.exceptions import ConnectionError, ReadTimeout
from aliyunsdkecs.request.v20140526.DeleteInstanceRequest import DeleteInstanceRequest

from base import SDKTestBase, request_params


class ErrorHandleTest(SDKTestBase):

    def test_server_timeout(self):
        client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id,
                           connect_timeout=10, timeout=0.001, auto_retry=False)
        request = CommonRequest(domain='timeout.example.test', version='2014-05-26',
                                action_name='DescribeRegions')
        self.transport_errors['timeout.example.test'] = ReadTimeout('fixture read timeout')
        with self.assertRaises(ClientException) as error:
            client.do_action_with_exception(request)

        self.assertEqual('SDK.HttpError', error.exception.get_error_code())
        self.assertEqual('fixture read timeout', error.exception.get_error_msg())
        self.assertEqual((10, 0.001), self.transport_options[-1]['timeout'])

    def test_server_unreachable(self):
        request = CommonRequest(domain='unreachable.example.test', version='2014-05-26',
                                action_name='DescribeRegions')
        self.transport_errors['unreachable.example.test'] = ConnectionError('fixture connection error')
        with self.assertRaises(ClientException) as error:
            self.client.do_action_with_exception(request)

        self.assertEqual('SDK.HttpError', error.exception.get_error_code())
        self.assertEqual('fixture connection error', error.exception.get_error_msg())

    def test_server_error_normal(self):
        request = DeleteInstanceRequest()
        request.set_InstanceId('fixture-missing-instance')
        self.reply('DeleteInstance', {'Code': 'InvalidInstanceId.NotFound',
                                      'Message': 'The specified InstanceId does not exist.'}, 404)
        with self.assertRaises(ServerException) as error:
            self.client.do_action_with_exception(request)

        self.assertEqual('InvalidInstanceId.NotFound', error.exception.get_error_code())
        self.assertEqual('The specified InstanceId does not exist.', error.exception.get_error_msg())
        sent = self.requests[-1]
        self.assertEqual('fixture-missing-instance', request_params(sent)['InstanceId'])
        self.assert_rpc_signature(sent)

    def test_server_error_with_a_bad_json(self):
        cases = [
            (b'bad-json', 'SDK.UnknownServerError', 'ServerResponseBody: bad-json'),
            (b'{"key": "value"}', 'SDK.UnknownServerError', 'ServerResponseBody: {"key": "value"}'),
            (b'{"Message": "Some message"}', 'SDK.UnknownServerError', 'Some message'),
            (b'{"Code": "YouMessedSomethingUp"}', 'YouMessedSomethingUp',
             'ServerResponseBody: {"Code": "YouMessedSomethingUp"}'),
        ]
        for payload, code, message in cases:
            with self.subTest(payload=payload):
                self.reply('DeleteInstance', payload, 400)
                request = DeleteInstanceRequest()
                request.set_InstanceId('fixture-missing-instance')
                with self.assertRaises(ServerException) as error:
                    self.client.do_action_with_exception(request)

                self.assertEqual(code, error.exception.get_error_code())
                self.assertEqual(message, error.exception.get_error_msg())
