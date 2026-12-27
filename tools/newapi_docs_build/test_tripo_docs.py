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


def test_seed3d_named_views():
    url = "https://example.org/p.png"
    for lang in TITLES:
        spec = {"paths": {}}
        extend(spec, lang)
        op = spec["paths"][PATHS[1]]["post"]
        validator = Draft7Validator(op["requestBody"]["content"]["application/json"]["schema"])
        for model in MODELS:
            def accepts(value):
                return validator.is_valid({"model": model, "input": value})
            assert accepts(url) and accepts({"url": url})
            assert accepts({"front": url, "left": url}) == (model == MODELS[0])
            assert accepts(dict.fromkeys(("front", "back", "left", "right", "top", "bottom"), url)) == (model == MODELS[0])
            assert not any(accepts(x) for x in ({"left": url}, {"front": url, "foo": url}, [], {"front": None}))
        assert all(view in op["description"] for view in ("front", "back", "left", "right", "top", "bottom"))


def test_shared_controls_and_multiview():
    for language in TITLES:
        spec = {"paths": {}}
        extend(spec, language)
        for path in (PATHS[0], PATHS[1], PATHS[3]):
            media = spec["paths"][path]["post"]["requestBody"]["content"]["application/json"]
            validator = Draft7Validator(media["schema"])
            body = dict(media["example"], texture=False, texture_quality="detailed", smoothness="micro")
            validator.validate(body)
            for invalid in ({"geometry_quality": "high"}, {"texture": 0}, {"smoothness": "high"}, {"pbr": True}):
                assert not validator.is_valid({**body, **invalid})
            if path == PATHS[3]:
                assert not validator.is_valid(dict(body, model=MODELS[1]))
                assert not validator.is_valid(dict(body, inputs=[body["inputs"][0]]))
                assert not validator.is_valid(dict(body, inputs=[{"front": "https://example.org/a"}, {"bad": "x"}]))
                validator.validate(dict(body, inputs=["https://example.org/a", "", "", "https://example.org/b"]))
