## Authentication

Vestaboard’s Read/Write API uses a single API key that you enable in the Vestaboard web
app and send via the `X-Vestaboard-Read-Write-Key` header
([docs](https://docs.vestaboard.com/docs/read-write-api/authentication)).

This library supports:

- Passing the key directly:

```python
from vestaboard import VestaboardClient

client = VestaboardClient(api_key="YOUR_READ_WRITE_API_KEY")
```

- Or setting an environment variable:
  - `VESTABOARD_READ_WRITE_API_KEY`

