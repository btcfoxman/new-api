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
