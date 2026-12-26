# Optional signature V3 and V4

No configuration change is required for existing applications. The default remains `v1`, meaning the existing RPC/ROA signing protocol.

```python
# On an existing AcsClient, including one using an STS/role credential provider:
client.set_sys_signature_version('v4')  # or 'v3'

# A generated product request carries its product code as before.
# A Common request must provide the case-sensitive product code for V4:
from aliyunsdkcore.request import CommonRequest
request = CommonRequest(product='Ecs', version='2014-05-26',
                        action_name='DescribeRegions',
                        domain='ecs.cn-hangzhou.aliyuncs.com')
request.set_protocol_type('https')
request.set_sys_signature_version('v3')  # optional per-request override

# Set the system endpoint suffix for a custom environment:
client.set_sys_endpoint_suffix('example.test')
# request.set_sys_endpoint_suffix('example.test') overrides the client setting.
```

The constructor also accepts `signature_version='v4'` and `endpoint_suffix='example.test'`. Version values are `v1`, `v3` and `v4`; an invalid value is rejected. Existing custom signer objects and explicit legacy algorithm selection continue to work on the legacy branch.

Both versions use HMAC-SHA256. V4 derives a signing key for the UTC date, signing region and **case-sensitive product code**. Explicitly selecting a version does not enable automatic fallback. The existing default RPC/ROA protocol and existing legacy signer configuration remain unchanged.

Clients and requests expose the system endpoint suffix through `set_sys_endpoint_suffix()` and `get_sys_endpoint_suffix()`. A request override takes precedence over the client setting and can be cleared with `None`. An API business parameter named `EndpointSuffix` keeps its own value.

V4 uses the client's configured region when set. To infer the region from an explicitly configured endpoint, create the client with `region_id=None` and set the system endpoint suffix. The inference uses `center` when the endpoint has no regional component. An unset or blank suffix falls back to `ALIBABA_CLOUD_ENDPOINT_SUFFIX`, then `aliyuncs.com` (the public `aliyuncs.alibaba` suffix is also recognized).

RPC and ROA requests sign the exact serialized payload. Query parameters stay in the query and body parameters stay in the body. For raw JSON or binary content, set the content type and body before sending. STS credentials continue to use the existing credential provider; temporary credentials are carried in signed headers for V3/V4.

The tests include independent canonical-request and Authorization vectors verified against the Java V1 implementation, special-character query ordering, UTF-8 and binary payloads, legacy defaults and credential handling. Test domains and credentials are fictional.
