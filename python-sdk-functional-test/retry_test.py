# Copyright 2019 Alibaba Cloud Inc. All rights reserved.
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

import time
from mock import MagicMock, call, patch
from base import SDKTestBase, request_params
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.vendored.requests.exceptions import ConnectionError
from aliyunsdkecs.request.v20140526.DescribeInstancesRequest import DescribeInstancesRequest
from aliyunsdkecs.request.v20140526.CreateInstanceRequest import CreateInstanceRequest
from aliyunsdkecs.request.v20140526.DescribeInstanceHistoryEventsRequest import \
    DescribeInstanceHistoryEventsRequest
from aliyunsdkecs.request.v20140526.DescribeDisksRequest import DescribeDisksRequest
from aliyunsdkecs.request.v20140526.AttachDiskRequest import AttachDiskRequest
from aliyunsdkecs.request.v20140526.CreateDiskRequest import CreateDiskRequest
from aliyunsdkecs.request.v20140526.RunInstancesRequest import RunInstancesRequest
from aliyunsdkcore.acs_exception.exceptions import ClientException
from aliyunsdkcore.acs_exception.exceptions import ServerException
import aliyunsdkcore.acs_exception.error_code as error_code
import aliyunsdkcore.retry.retry_policy as retry_policy
from aliyunsdkcore.retry.retry_condition import RetryCondition
from aliyunsdkcore.retry.retry_policy_context import RetryPolicyContext


class RetryTest(SDKTestBase):

    def test_no_retry(self):

        client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id,
                           auto_retry=False)
        request = DescribeInstancesRequest()
        request.set_endpoint("unreachable.example.test")
        self.transport_errors["unreachable.example.test"] = ConnectionError("fixture connection error")
        with patch.object(client, "_handle_single_request",
                          wraps=client._handle_single_request) as monkey:
            try:
                client.do_action_with_exception(request)
                assert False
            except ClientException as e:
                self.assertEqual(error_code.SDK_HTTP_ERROR, e.get_error_code())
        self.assertEqual(1, monkey.call_count)

    def test_default_retry(self):
        client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id)
        request = DescribeInstancesRequest()
        request.set_endpoint("unreachable.example.test")
        self.transport_errors["unreachable.example.test"] = ConnectionError("fixture connection error")

        def no_sleep(delay):
            pass

        with patch.object(time, "sleep", no_sleep):

            with patch.object(client, "_handle_single_request",
                              wraps=client._handle_single_request) as monkey:
                try:
                    client.do_action_with_exception(request)
                    assert False
                except ClientException as e:
                    self.assertEqual(error_code.SDK_HTTP_ERROR, e.get_error_code())
            self.assertEqual(4, monkey.call_count)

    def test_default_retry_times(self):
        for failure_count in (3, 2, 1):
            with self.subTest(failure_count=failure_count):
                failures = iter(range(failure_count))

                def describe_instances(_prepared):
                    if next(failures, None) is not None:
                        raise ConnectionError('fixture connection error')
                    return {'Instances': {'Instance': []}, 'PageNumber': 1}

                self.reply('DescribeInstances', describe_instances)
                start = len(self.requests)
                with patch.object(time, 'sleep'):
                    response = self.client.do_action_with_exception(DescribeInstancesRequest())

                result = self.get_dict_response(response)
                self.assertEqual(1, result['PageNumber'])
                self.assertIn('Instances', result)
                self.assertEqual(failure_count + 1, len(self.requests) - start)
                self.assert_rpc_signature(self.requests[-1])

    def test_no_retry_on_parameter_invalid(self):
        client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id)
        self.reply('CreateInstance', {'Code': 'MissingParameter', 'Message': 'Missing parameter'}, 400)
        request = CreateInstanceRequest()
        with patch.object(client, "_handle_single_request",
                          wraps=client._handle_single_request) as monkey:
            try:
                client.do_action_with_exception(request)
                assert False
            except ServerException as e:
                self.assertEqual("MissingParameter", e.get_error_code())
        self.assertEqual(1, monkey.call_count)

    def test_retry_without_client_token(self):
        self.check_retry_client_token()

    def test_retry_with_client_token_set(self):
        self.check_retry_client_token('fixture-client-token')

    def check_retry_client_token(self, supplied_token=None):
        request = CreateInstanceRequest()
        request.set_endpoint('unreachable.example.test')
        request.set_ImageId('fixture-image')
        request.set_InstanceType('fixture-type')
        if supplied_token:
            request.set_ClientToken(supplied_token)

        self.transport_errors['unreachable.example.test'] = ConnectionError('fixture connection error')
        with patch.object(time, 'sleep'), self.assertRaises(ClientException) as error:
            self.client.do_action_with_exception(request)

        self.assertEqual(error_code.SDK_HTTP_ERROR, error.exception.get_error_code())
        self.assertEqual(4, len(self.requests))
        tokens = [request_params(sent).get('ClientToken') for sent in self.requests]
        self.assertEqual([supplied_token] * 4, tokens)
        self.assert_rpc_signature(self.requests[-1])

    def test_invalid_max_retry_times(self):
        try:
            client = AcsClient(self.access_key_id,
                               self.access_key_secret,
                               self.region_id,
                               max_retry_time=-1)
            assert False
        except ClientException as e:
            self.assertEqual("SDK.InvalidParameter", e.get_error_code())
            self.assertEqual("max_retry_times should be a positive integer.",
                             e.get_error_msg())

    def test_set_max_retry_times(self):
        client = AcsClient(self.access_key_id,
                           self.access_key_secret,
                           self.region_id,
                           max_retry_time=8)
        request = DescribeInstancesRequest()
        request.set_endpoint("unreachable.example.test")
        self.transport_errors["unreachable.example.test"] = ConnectionError("fixture connection error")

        def no_sleep(delay):
            pass

        with patch.object(client, "_handle_single_request",
                          wraps=client._handle_single_request) as monkey:
            with patch.object(time, "sleep", no_sleep):
                try:
                    client.do_action_with_exception(request)
                    assert False
                except ClientException as e:
                    self.assertEqual(error_code.SDK_HTTP_ERROR, e.get_error_code())
        self.assertEqual(9, monkey.call_count)

    def test_retry_conditions(self):

        default_retry_policy = retry_policy.get_default_retry_policy()

        def CE(code):
            return ClientException(code, "some error")

        def SE(code):
            return ServerException(code, "some error")

        def _get_retryable(*conditions):
            context = RetryPolicyContext(*conditions)
            return default_retry_policy.should_retry(context)

        def _assert_not_retryable(*conditions):
            retryable = _get_retryable(*conditions)
            self.assertTrue(retryable & RetryCondition.NO_RETRY)

        def _assert_retryable(*conditions):
            retryable = _get_retryable(*conditions)
            self.assertFalse(retryable & RetryCondition.NO_RETRY)

        def _assert_retryable_with_client_token(request):
            conditions = [request, SE("InternalError"), 0, 500]
            retryable = _get_retryable(*conditions)
            self.assertTrue(retryable &
                            RetryCondition.SHOULD_RETRY_WITH_THROTTLING_BACKOFF)

        def _assert_not_retryable_with_client_token(request):
            conditions = [request, SE("InternalError"), 0, 500]
            retryable = _get_retryable(*conditions)
            self.assertFalse(retryable & RetryCondition.SHOULD_RETRY_WITH_THROTTLING_BACKOFF)

        no_retry_request = AttachDiskRequest()
        retryable_request = DescribeInstancesRequest()

        timeout_exception = CE(error_code.SDK_HTTP_ERROR)
        invalid_param_excpetion = SE("MissingParameter")
        unknown_error = SE(error_code.SDK_UNKNOWN_SERVER_ERROR)
        internal_error = SE("InternalError")

        _assert_retryable(retryable_request, timeout_exception, 0, 500)
        _assert_retryable(retryable_request, timeout_exception, 2, 500)
        _assert_retryable(retryable_request, unknown_error, 0, 500)
        _assert_retryable(retryable_request, unknown_error, 0, 502)
        _assert_retryable(retryable_request, unknown_error, 0, 503)
        _assert_retryable(retryable_request, unknown_error, 0, 504)
        _assert_retryable(retryable_request, internal_error, 0, 500)
        _assert_retryable(retryable_request, SE("Throttling"), 0, 400)
        _assert_retryable(retryable_request, SE("ServiceUnavailable"), 0, 503)
        _assert_retryable(DescribeInstanceHistoryEventsRequest(),
                          SE("ServiceUnavailable"), 0, 503)
        _assert_retryable(DescribeDisksRequest(), SE("ServiceUnavailable"), 0, 503)

        _assert_not_retryable(no_retry_request, timeout_exception, 0, 500)
        _assert_not_retryable(no_retry_request, unknown_error, 0, 504)
        _assert_not_retryable(no_retry_request, invalid_param_excpetion, 0, 400)
        _assert_not_retryable(retryable_request, invalid_param_excpetion, 0, 400)
        _assert_not_retryable(retryable_request, timeout_exception, 3, 500)
        _assert_not_retryable(retryable_request, SE("InvalidAccessKeyId.NotFound"), 0, 404)

        _assert_retryable_with_client_token(CreateInstanceRequest())
        _assert_retryable_with_client_token(CreateDiskRequest())
        _assert_retryable_with_client_token(RunInstancesRequest())
        _assert_not_retryable_with_client_token(AttachDiskRequest())
        _assert_not_retryable_with_client_token(DescribeInstancesRequest())

    def test_normal_backoff(self):
        client = AcsClient(self.access_key_id,
                           self.access_key_secret,
                           self.region_id,
                           max_retry_time=10)
        request = DescribeInstancesRequest()
        request.set_endpoint("unreachable.example.test")
        self.transport_errors["unreachable.example.test"] = ConnectionError("fixture connection error")

        globals()["_test_compute_delay"] = []

        def record_sleep(delay):
            global _test_compute_delay
            _test_compute_delay.append(delay)

        with patch.object(time, "sleep", wraps=record_sleep) as monkey:
            try:
                client.do_action_with_exception(request)
                assert False
            except ClientException as e:
                self.assertEqual(error_code.SDK_HTTP_ERROR, e.get_error_code())
        self.assertEqual(10, monkey.call_count)
        self.assertEqual([0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 6.4, 12.8, 20.0, 20.0],
                         _test_compute_delay)

    def test_throttled_backoff(self):
        client = AcsClient(self.access_key_id, self.access_key_secret, self.region_id, max_retry_time=10)
        # randint includes both endpoints. Check the exact jitter range and
        # sleep sequence for each retry, including the 20 second cap.
        half_delays_ms = [250, 500, 1000, 2000, 4000, 8000, 10000, 10000, 10000, 10000]
        for fraction in (0, 0.5, 1):
            with self.subTest(jitter_fraction=fraction):
                throttled = (400, {}, None, ServerException("Throttling", "some error"))
                with patch.object(client, "_handle_single_request", return_value=throttled) as send, \
                        patch("aliyunsdkcore.retry.backoff_strategy.random") as jitter, \
                        patch.object(time, "sleep") as sleep:
                    jitter.randint.side_effect = [int(ms * fraction) for ms in half_delays_ms]
                    with self.assertRaises(ServerException) as error:
                        client.do_action_with_exception(DescribeInstancesRequest())
                self.assertEqual("Throttling", error.exception.get_error_code())
                self.assertEqual(11, send.call_count)
                self.assertEqual([call(0, ms) for ms in half_delays_ms], jitter.randint.call_args_list)
                self.assertEqual([call(ms * (1 + fraction) / 1000.0) for ms in half_delays_ms],
                                 sleep.call_args_list)
