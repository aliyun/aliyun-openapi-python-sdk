# coding: utf-8
"""Opt-in ACS3/ACS4 HMAC-SHA256 signing of the exact HTTP payload."""
import hashlib
import hmac
import os
from datetime import datetime, timezone
from uuid import uuid4
from urllib.parse import quote, urlsplit
from aliyunsdkcore.http.format_type import map_format_to_accept
from aliyunsdkcore.vendored.requests.utils import requote_uri


def encode(value):
    return quote('' if value is None else str(value), safe='~')


def signing_region(endpoint, region_id, suffix=None):
    if region_id:
        return region_id
    host = urlsplit(endpoint if '://' in endpoint else '//' + endpoint).hostname or ''
    suffix = (suffix or '').strip()
    suffix = (suffix or os.environ.get('ALIBABA_CLOUD_ENDPOINT_SUFFIX', '').strip() or 'aliyuncs.com').lower()
    for domain in (suffix, 'aliyuncs.com', 'aliyuncs.alibaba'):
        if host.endswith('.' + domain):
            host = host[:-len(domain) - 1]
            break
    nodes = host.split('.')
    return nodes[1] if len(nodes) == 2 else 'center'


def sign(region_id, request, access_key_id, access_key_secret, token=None):
    version = request.get_sys_signature_version()
    if version not in ('v3', 'v4'):
        raise ValueError('Expected signature version v3 or v4')
    endpoint = getattr(request, '_signing_endpoint', None) or request.endpoint
    if not endpoint:
        raise ValueError('Header signing requires the resolved endpoint')
    target = urlsplit(endpoint if '://' in endpoint else '//' + endpoint)
    endpoint = target.netloc.rsplit('@', 1)[-1]
    if version == 'v4' and not request.get_product():
        raise ValueError('Signature V4 requires the request product code')
    headers = {}
    previous = getattr(request, '_modern_credential_headers', {})
    for key, value in request.get_headers().items():
        lower = key.lower()
        if value is None or previous.get(lower) == value:
            continue
        value = str(value).strip()
        headers[lower] = headers[lower] + ',' + value if lower in headers else value
    if 'accept' not in headers and request.get_accept_format() is not None:
        headers['accept'] = map_format_to_accept(request.get_accept_format())
    for name in ('authorization', 'x-acs-content-sm3'):
        headers.pop(name, None)
    content = request.get_content()
    if content is None:
        content = b''
    if isinstance(content, str):
        content = content.encode('utf-8')
    payload_hash = hashlib.sha256(content).hexdigest()
    headers.update({'host': endpoint, 'x-acs-date': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'x-acs-signature-nonce': str(uuid4()), 'x-acs-content-sha256': payload_hash})
    if request.get_version() is not None:
        headers['x-acs-version'] = request.get_version()
    if request.get_action_name() is not None:
        headers['x-acs-action'] = request.get_action_name()
    owned = {}
    if token:
        owned = {'x-acs-accesskey-id': access_key_id, 'x-acs-security-token': token}
        headers.update(owned)
    request._modern_credential_headers = owned
    query = dict(request.get_query_params() or {})
    if (request.get_style() == 'RPC' and region_id and 'RegionId' not in query
            and 'RegionId' not in request.get_body_params()):
        query['RegionId'] = region_id
    items = [(encode(key), encode(value)) for key, value in sorted(query.items())]
    if version == 'v4':
        items.sort()
    canonical_query = '&'.join(key + '=' + value for key, value in items)
    path = request.get_uri_pattern() or '/'
    for name, value in (getattr(request, 'get_path_params', lambda: {})() or {}).items():
        path = path.replace('[' + name + ']', encode(value))
    path = target.path.rstrip('/') + ('/' if not path.startswith('/') else '') + path
    # Use the same normalization as HTTP URL preparation. This decodes
    # unreserved escapes such as %7E while preserving a segment's %2F.
    path = requote_uri(quote(path, safe='/%-_.~'))
    canonical_headers = {key: value for key, value in headers.items()
                         if key.startswith('x-acs-') or key in ('host', 'content-type')}
    names = sorted(canonical_headers)
    signed = ';'.join(names)
    canonical = (request.get_method() + '\n' + path + '\n' + canonical_query + '\n' +
                 ''.join(key + ':' + canonical_headers[key] + '\n' for key in names) +
                 '\n' + signed + '\n' + payload_hash)
    algorithm = 'ACS' + version[1:] + '-HMAC-SHA256'
    to_sign = algorithm + '\n' + hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    key = access_key_secret.encode('utf-8')
    scope = ''
    if version == 'v4':
        date = headers['x-acs-date'][:10].replace('-', '')
        suffix = request.get_sys_endpoint_suffix()
        if suffix is None:
            suffix = getattr(request, '_client_sys_endpoint_suffix', None)
        region = signing_region(endpoint, region_id, suffix)
        product = request.get_product()
        key = ('aliyun_v4' + access_key_secret).encode('utf-8')
        for part in (date, region, product, 'aliyun_v4_request'):
            key = hmac.new(key, part.encode('utf-8'), hashlib.sha256).digest()
        scope = '/' + '/'.join((date, region, product, 'aliyun_v4_request'))
    signature = hmac.new(key, to_sign.encode('utf-8'), hashlib.sha256).hexdigest()
    if version == 'v3':
        headers['authorization'] = (algorithm + ' Credential=' + access_key_id
                                    + ',Signature=' + signature + ',SignedHeaders=' + signed)
    else:
        headers['authorization'] = (algorithm + ' Credential=' + access_key_id + scope
                                    + ',SignedHeaders=' + signed + ',Signature=' + signature)
    request.string_to_sign = canonical
    return headers, path + ('?' + canonical_query if canonical_query else '')
