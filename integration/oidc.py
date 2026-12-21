"""Verify a GitHub OIDC session with the classic SDK, without product permissions."""
import json
import os

from aliyunsdkcore.auth.credentials import StsTokenCredential
from aliyunsdkcore.client import AcsClient
from aliyunsdkcore.request import CommonRequest


def verify_identity():
    env = os.environ
    token = env['ALIBABA_CLOUD_SECURITY_TOKEN']
    if not token:
        raise ValueError('Missing session token')
    credential = StsTokenCredential(env['ALIBABA_CLOUD_ACCESS_KEY_ID'],
                                    env['ALIBABA_CLOUD_ACCESS_KEY_SECRET'], token)
    client = AcsClient(region_id='cn-hangzhou', credential=credential)
    request = CommonRequest(product='Sts', domain='sts.aliyuncs.com',
                            version='2015-04-01', action_name='GetCallerIdentity')
    request.set_protocol_type('https')
    request.set_method('POST')
    request.set_accept_format('json')
    identity = json.loads(client.do_action_with_exception(request))
    role = env['ALIBABA_CLOUD_ROLE_ARN'].replace(':role/', ':assumed-role/')
    expected = role + '/' + env['ALIBABA_CLOUD_ROLE_SESSION_NAME']
    actual = identity['Arn'].replace('acs:sts::', 'acs:ram::', 1)
    if identity['IdentityType'] != 'AssumedRoleUser' or actual.lower() != expected.lower():
        raise ValueError('Unexpected role session')


if __name__ == '__main__':
    try:
        verify_identity()
    except Exception:
        # Service errors can include signed request parameters.
        raise SystemExit('OIDC session verification failed') from None
