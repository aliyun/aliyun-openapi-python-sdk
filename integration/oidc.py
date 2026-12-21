"""Verify both STS sessions without requiring access to product resources."""
import json
import os

from aliyunsdkcore.auth.credentials import StsTokenCredential
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import CommonRequest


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
    check_session(AcsClient(region_id='cn-hangzhou', credential=credential), target, chained)


if __name__ == '__main__':
    try:
        verify_identity()
    except Exception:
        # Service errors can include signed request parameters.
        raise SystemExit('OIDC session verification failed') from None
