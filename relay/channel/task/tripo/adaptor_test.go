package tripo

import (
	"strings"
	"testing"
)

func TestTripo(t *testing.T) {
	a := TaskAdaptor{}
	for _, m := range a.GetModelList() {
		if err := validate("text-to-model", map[string]any{"model": m, "prompt": "dog"}); (err != nil) != (m == "sd3d-3.0") {
			t.Fatal(m, err)
		}
		if err := validate("image-to-model", map[string]any{"model": m, "input": map[string]any{"url": "https://example.org/cat.jpg"}}); err != nil {
			t.Fatal(err)
		}
		if validate("text-to-model", map[string]any{"model": m, "prompt": strings.Repeat("猫", 1025)}) == nil {
			t.Fatal("too long")
		}
	}
	for _, bad := range []string{"{}", "null", `{"code":0,"data":{"task_id":"id","status":"success"}}`} {
		if _, e := a.ParseTaskResult([]byte(bad)); e == nil {
			t.Fatal(bad)
		}
	}
	r, e := a.ParseTaskResult([]byte(`{"code":0,"data":{"task_id":"g","status":"success","output":{"model_url":"https://example.org/m.glb"}}}`))
	if e != nil || r.Url != "https://example.org/m.glb" || r.Status != "SUCCESS" {
		t.Fatal(e, r)
	}
}


func TestSeed3DViews(t *testing.T) {
	const url = "https://example.org/side.png"
	for _, input := range []map[string]any{
		{"front": url}, {"left": url, "front": url},
		{"front": url, "back": url, "left": url, "right": url, "top": url, "bottom": url},
	} {
		body := map[string]any{"model": "sd3d-3.0", "input": input}
		if err := validate("image-to-model", body); err != nil || len(body["input"].(map[string]any)) != len(input) {
			t.Fatal(err)
		}
		body["model"] = "tripo-v3.1"
		if validate("image-to-model", body) == nil {
			t.Fatal("another model accepted views")
		}
	}
	for _, bad := range []any{
		map[string]any{"left": url}, map[string]any{"front": url, "url": url},
		map[string]any{"front": url, "top": "file:///bad"}, map[string]any{"front": url, "bad": url},
		map[string]any{"front": nil}, []string{url},
	} {
		if validate("image-to-model", map[string]any{"model": "sd3d-3.0", "input": bad}) == nil {
			t.Fatal("invalid views accepted")
		}
	}
}
