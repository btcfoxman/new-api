# December 2026 model routing

The production LiteLLM model list and importer `include_models` contain:

| Public models | LiteLLM provider | Gateway |
| --- | --- | --- |
| `pixverse-v7-480p`, `pixverse-v7`, `pixverse-v7-1080p`, `pixverse-v7-2k` | `sdlapi` | leo2api |
| `kling-pre-4.5-480p`, `kling-pre-4.5-1080p` | `sdlapi` | leo2api |
| `mj-v8.2` | `imgapi` | imgs2api |

Production traffic follows new-api → LiteLLM → the selected gateway. Gateway
credentials belong in LiteLLM's `SDLAPI_*` and `IMGAPI_*` environment settings.
new-api uses the existing LiteLLM endpoint and credential.

Keep the MJ-only channel's `pass_through_body_enabled=true`. This preserves
omitted `n` as well as explicit values through new-api; the image gateway and
CLI enforce the four-image contract. Other image channels retain their existing
settings. Use scoped imports to preserve unrelated model lists and prices:

```powershell
python tools/reimport.py --env prod --channel-id 10 --gateway-model pixverse-v7-480p --gateway-model pixverse-v7 --gateway-model pixverse-v7-1080p --gateway-model pixverse-v7-2k --gateway-model kling-pre-4.5-480p --gateway-model kling-pre-4.5-1080p --dry-run
python tools/reimport.py --env prod --channel-id 11 --gateway-model mj-v8.2 --dry-run
```

Channel IDs above identify the existing dedicated production channels. Verify
their LiteLLM endpoint before applying; remove `--dry-run` to apply a reviewed
plan. The canonical workspace wrapper is `tools/reimport.py`; this directory
contains its sanitized CI mirror.

Approved public prices and endpoint metadata remain in `december_models.py`.
Prices are final public tariffs; do not apply another markup. PixVerse requires
each reference audio/video to last 3–30 seconds and each media type's aggregate
duration to stay within 30 seconds. Verified reference-video time is charged at
the output rate. MJ remains one fixed-price request for the complete four-image
result through both synchronous Images and asynchronous Responses endpoints.
