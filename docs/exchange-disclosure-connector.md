# Exchange disclosure normalization

This first increment is a bounded, offline normalizer for records already retrieved
through the approved official-source gateway. It performs no HTTP requests and
does not bypass gateway authorization.

Supported exact HTTPS hosts:
- CNINFO: `www.cninfo.com.cn`
- Shanghai Stock Exchange: `www.sse.com.cn`
- Shenzhen Stock Exchange: `www.szse.cn`
- Beijing Stock Exchange: `www.bse.cn`

The caller supplies issuer, issuer code, announcement ID, title, publication date,
canonical source URL and original document bytes. The module calculates SHA-256
over the original bytes, detects new/unchanged/revised documents against a
project-scoped fingerprint index supplied by the caller, and returns malformed or
duplicate records for review. Every accepted record remains review-required and
publication is never authorized.

Limits: 1,000 records per batch and 20 MiB per original document. URL validation
uses exact host allowlists, HTTPS, no user-info, and default/443 ports. This is
metadata normalization only: no live exchange endpoint, pagination, durable
fingerprint storage, issuer identity resolution, PDF parsing or API integration
is claimed.

Run offline tests:
```bash
python -m pytest tests/test_exchange_disclosure_connector.py -q
```
