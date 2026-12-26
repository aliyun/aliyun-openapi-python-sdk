# coding: utf-8
import os
import platform

import aliyunsdkcore
from aliyunsdkcore.request import CommonRequest
from aliyunsdkcore.vendored.requests.structures import CaseInsensitiveDict
from aliyunsdkcore.vendored.six import string_types, text_type
from aliyunsdkcore.vendored.six.moves.urllib.parse import quote

_RULES = {
    'CURSOR_AGENT': 'c',
    'CLAUDECODE': 'b',
    'CLAUDE_CODE': 'b',
    'GEMINI_CLI': 'j',
    'AUGMENT_AGENT': 'a',
    'OPENCODE': 'o',
    'OPENCODE_CLIENT': 'o',
    'CLINE_ACTIVE': 'l',
    'CODEX_SHELL': 'd',
    'CODEX_SANDBOX': 'd',
    'PI_CODING_AGENT': 'p',
    'KIRO_SESSION_ID': 'v',
    'ANTIGRAVITY_AGENT': 'e',
    'AMP_CURRENT_THREAD_ID': 'f',
    'COPILOT_CLI': 'x',
    'QWENWORK_BASE_URL': 'y',
    'QODERWORK_EXECUTION_ENV': 'y',
    'QODERCN_CLI': 'r',
    'QODER_AGENT': 'q',
    'QODER_CLI': 'r',
    'QWENPAW_LOG_LEVEL': 's',
    'WORKBUDDY_APP_NAME': 'w',
    'TRAE_BRAND_NAME': 't',
    'HERMES_AGENT': 'k',
    'DSH_SHELL': 'h',
    'MAVIS_SESSION_TRANSFER_CLIENT': 'i',
    'KIMI_AGENT_CLIENT_ID': 'm',
    'ZCODE_APP_VERSION': 'z',
    'ALIBABA_CLOUD_OPEN_AGENT': 'n',
}


def _agents(env):
    codes = {code for key, code in _RULES.items() if env.get(key, '').strip()}
    return ','.join(sorted(codes)) or ('g' if env.get('AGENT', '').strip() else 'u')


_PREFIX = ' acua/1.0.0 (l=Python/%s;d=openapi-core@%s;sg=1;a=%s;ac=n' % (
    platform.python_version(), aliyunsdkcore.__version__, _agents(os.environ))


def _valid(value):
    return isinstance(value, string_types) and not any(
        ord(c) < 32 or 127 <= ord(c) < 160 or 0xd800 <= ord(c) <= 0xdfff for c in value)


def _version(request):
    if type(request) is CommonRequest:
        return 'n'
    version = getattr(type(request), '_sdk_product_version', None)
    if version is None:
        for parent in type(request).__mro__:
            module = parent.__module__ or ''
            if module.startswith('aliyunsdk') and '.request.v' in module:
                return 'u'
        return None
    if not _valid(version) or not version or version == 'n' or len(version) > 128:
        return 'u'
    return quote(version.encode('utf-8'), safe='._~:/+@-')


def format_header(base, request, signer, client, extra, defaults):
    path = getattr(signer, '_credential_path', 'u')
    endpoint = getattr(request, '_endpoint_source', 'u')
    if path not in ('p,a', 'e,a', 'p,t', 'p,a,r,t', 'i,f,t', 'p,q,y'):
        path = 'u'
    if endpoint not in ('p', 's', 'l'):
        endpoint = 'u'
    header = base + _PREFIX + ';cp=%s;ep=%s' % (path, endpoint)
    version = _version(request)
    if version is not None:
        header += ';pv=' + version
    header += ')'

    entries = CaseInsensitiveDict()
    for config in (client, extra):
        for key, value in (config or {}).items():
            if key not in defaults and _valid(key) and _valid(value):
                entries[key] = value
    if entries:
        custom = text_type(' ').join(text_type('%s/%s') % item for item in entries.items())
        header += ' acuc/0.1 (' + quote(custom.encode('utf-8'), safe=" `!\"#$&'*+,-./:;<=>?@[]^_~{|}") + ')'
    return header
