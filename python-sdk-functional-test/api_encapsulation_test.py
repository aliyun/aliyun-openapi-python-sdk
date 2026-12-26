# encoding:utf-8

from aliyunsdkecs.request.v20140526.DescribeInstancesRequest import DescribeInstancesRequest
from base import SDKTestBase, request_params


class APIEncapsulateTest(SDKTestBase):

    def test_request_with_ecs(self):
        request = DescribeInstancesRequest()
        response = self.client.do_action_with_exception(request)
        response = self.get_dict_response(response)
        self.assertIn('Instances', response)
        sent = self.requests[-1]
        self.assertEqual('DescribeInstances', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)

    def test_request_with_rds(self):
        from aliyunsdkrds.request.v20140815.DescribeRegionsRequest import DescribeRegionsRequest
        request = DescribeRegionsRequest()
        response = self.client.do_action_with_exception(request)
        ret = self.get_dict_response(response)
        self.assertIn('Regions', ret)
        sent = self.requests[-1]
        self.assertEqual('DescribeRegions', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)

    def test_request_with_cdn(self):
        from aliyunsdkcdn.request.v20180510.DescribeCdnCertificateDetailRequest import \
            DescribeCdnCertificateDetailRequest
        request = DescribeCdnCertificateDetailRequest()
        request.set_CertName("sdk-test")
        response = self.client.do_action_with_exception(request)
        response = self.get_dict_response(response)
        self.assertIn('RequestId', response)
        sent = self.requests[-1]
        self.assertEqual('DescribeCdnCertificateDetail', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)

    def test_request_with_slb(self):
        from aliyunsdkslb.request.v20140515.DescribeAccessControlListsRequest \
            import DescribeAccessControlListsRequest
        request = DescribeAccessControlListsRequest()
        response = self.client.do_action_with_exception(request)
        response = self.get_dict_response(response)
        self.assertIn('Acls', response)
        sent = self.requests[-1]
        self.assertEqual('DescribeAccessControlLists', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)

    def test_request_with_ram(self):
        from aliyunsdkram.request.v20150501.ListAccessKeysRequest import ListAccessKeysRequest
        request = ListAccessKeysRequest()
        response = self.client.do_action_with_exception(request)
        response = self.get_dict_response(response)
        self.assertIn('AccessKeys', response)
        sent = self.requests[-1]
        self.assertEqual('ListAccessKeys', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)

    def test_request_with_vpc(self):
        from aliyunsdkvpc.request.v20160428.DescribeAccessPointsRequest \
            import DescribeAccessPointsRequest
        request = DescribeAccessPointsRequest()
        response = self.client.do_action_with_exception(request)
        response = self.get_dict_response(response)
        self.assertIn('AccessPointSet', response)
        sent = self.requests[-1]
        self.assertEqual('DescribeAccessPoints', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)

    def test_request_with_listkeys(self):
        from aliyunsdkkms.request.v20160120.ListKeysRequest import ListKeysRequest
        request = ListKeysRequest()
        response = self.client.do_action_with_exception(request)
        response = self.get_dict_response(response)
        self.assertIn('PageNumber', response)
        sent = self.requests[-1]
        self.assertEqual('ListKeys', request_params(sent)['Action'])
        self.assert_rpc_signature(sent)
