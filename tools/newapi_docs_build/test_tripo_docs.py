from copy import deepcopy

from jsonschema import Draft7Validator
from tripo_docs import extend, TITLES, PATHS, MODELS


def test_tripo_models_and_statuses():
    for language in TITLES:
        spec = {"paths": {"/v1/videos": {"post": {}}}}
        extend(spec, language)
        clone = deepcopy(spec)
        extend(clone, language)
        assert clone == spec and spec["paths"]["/v1/videos"] == {"post": {}}
        for index, path in enumerate(PATHS[:2]):
            media = spec["paths"][path]["post"]["requestBody"]["content"]["application/json"]
            validator = Draft7Validator(media["schema"])
            for model in MODELS:
                body = dict(media["example"], model=model)
                assert validator.is_valid(body) == (model != "sd3d-3.0" or index == 1)
                assert not validator.is_valid(dict(body, inputs=[]))
        media = spec["paths"][PATHS[2]]["get"]["responses"]["200"]["content"]["application/json"]
        Draft7Validator(media["schema"]).validate(media["example"])
        assert media["example"]["data"]["output"]["model_url"].endswith(".glb")
