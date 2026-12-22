"""Verify both STS sessions and real read-only product calls over HTTPS."""
import json
import os

from aliyunsdkcdn.request.v20180510.DescribeCdnCertificateDetailRequest import DescribeCdnCertificateDetailRequest
from aliyunsdkcloudapi.request.v20160714.DescribeApisRequest import DescribeApisRequest
from aliyunsdkcore.acs_exception.exceptions import ServerException
from aliyunsdkcore.auth.credentials import StsTokenCredential
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import CommonRequest
from aliyunsdkecs.request.v20140526.DescribeInstancesRequest import DescribeInstancesRequest
from aliyunsdkecs.request.v20140526.DescribeRegionsRequest import DescribeRegionsRequest as EcsRegions
from aliyunsdkrds.request.v20140815.DescribeRegionsRequest import DescribeRegionsRequest as RdsRegions
from aliyunsdkvpc.request.v20160428.DescribeAccessPointsRequest import DescribeAccessPointsRequest


def call_sts(client, action, **parameters):
    request = CommonRequest(product='Sts', domain='sts.aliyuncs.com',
                            version='2015-04-01', action_name=action)
    request.set_protocol_type('https')
    request.set_method('POST')
    request.set_accept_format('json')
    for key, value in parameters.items():
        request.add_query_param(key, value)
    return json.loads(client.do_action_with_exception(request))


def check_session(client, role, session):
    identity = call_sts(client, 'GetCallerIdentity')
    expected = role.replace(':role/', ':assumed-role/') + '/' + session
    actual = identity['Arn'].replace('acs:sts::', 'acs:ram::', 1)
    if identity['IdentityType'] != 'AssumedRoleUser' or actual.lower() != expected.lower():
        raise ValueError('Unexpected role session')


def read(client, request):
    request.set_protocol_type('https')
    request.set_accept_format('json')
    print('Check', request.get_product(), request.get_action_name(), flush=True)
    return json.loads(client.do_action_with_exception(request))


def verify_products(source, chained, session):
    instances = DescribeInstancesRequest()
    instances.set_InstanceName(session)
    instances.set_endpoint('ecs-cn-hangzhou.aliyuncs.com')
    result = read(source, instances)
    if not isinstance(result['Instances'], dict) or result['TotalCount'] < 0:
        raise ValueError('Invalid ECS result')

    for request in (EcsRegions(), RdsRegions()):
        if not read(source, request)['Regions']:
            raise ValueError('Empty region list')

    if read(source, DescribeAccessPointsRequest())['TotalCount'] < 0:
        raise ValueError('Invalid access point count')

    apis = DescribeApisRequest()
    apis.set_ApiName(session)
    if not read(source, apis)['RequestId']:
        raise ValueError('Missing API Gateway request ID')

    lookup = CommonRequest(domain='location.aliyuncs.com', version='2015-06-12',
                           product='Location', action_name='DescribeEndpoints')
    for name, value in [('Id', 'cn-hangzhou'), ('ServiceCode', 'ecs'), ('Type', 'openAPI')]:
        lookup.add_query_param(name, value)
    if not read(source, lookup)['Endpoints']['Endpoint']:
        raise ValueError('Missing ECS endpoint')

    regions = CommonRequest(domain='ecs.aliyuncs.com', version='2014-05-26',
                            product='Ecs', action_name='DescribeRegions')
    if not read(chained, regions)['Regions']:
        raise ValueError('Empty region list with chained session')

    for client in (source, chained):
        ros = CommonRequest(domain='ros.aliyuncs.com', version='2015-09-01',
                            product='ROS', action_name='DescribeResourceTypes',
                            uri_pattern='/resource_types')
        if client is chained:
            ros.add_query_param('testParam', 'sdk&-杭&&&州-test')
        if not read(client, ros)['ResourceTypes']:
            raise ValueError('Empty ROS resource type list')

    certificate = DescribeCdnCertificateDetailRequest()
    certificate.set_CertName(session)
    try:
        read(source, certificate)
    except ServerException as error:
        # CDN uses this spelling for the missing test certificate.
        if (error.get_error_code() != 'InvaildParameter' or
                error.get_error_msg() != 'The parameter you provided is invalid.'):
            raise
    else:
        raise ValueError('Expected a missing test certificate')


def verify_identity():
    env = os.environ
    source = StsTokenCredential(env['ALIBABA_CLOUD_ACCESS_KEY_ID'],
                                env['ALIBABA_CLOUD_ACCESS_KEY_SECRET'], env['ALIBABA_CLOUD_SECURITY_TOKEN'])
    client = AcsClient(region_id='cn-hangzhou', credential=source)
    session = env['ALIBABA_CLOUD_ROLE_SESSION_NAME']
    check_session(client, env['ALIBABA_CLOUD_ROLE_ARN'], session)

    target = env['SDK_CI_TARGET_ROLE_ARN']
    chained = session + '-chain'
    result = call_sts(client, 'AssumeRole', RoleArn=target, RoleSessionName=chained,
                      DurationSeconds='900', ExternalId='for-test')['Credentials']
    credential = StsTokenCredential(result['AccessKeyId'], result['AccessKeySecret'], result['SecurityToken'])
    second = AcsClient(region_id='cn-hangzhou', credential=credential)
    check_session(second, target, chained)
    print('Verified OIDC and chained AssumeRole sessions')
    verify_products(client, second, session)
    print('Verified 10 live product calls')


if __name__ == '__main__':
    try:
        verify_identity()
    except ServerException as error:
        code = error.get_error_code()
        safe = code if code in ('Forbidden.RAM', 'NoPermission', 'InvalidAction.NotFound',
                                'InvaildParameter', 'SignatureDoesNotMatch') else error.get_http_status()
        raise SystemExit('Live request failed ({})'.format(safe)) from None
    except Exception:
        # Service errors can include signed request parameters.
        raise SystemExit('Live SDK verification failed') from None
