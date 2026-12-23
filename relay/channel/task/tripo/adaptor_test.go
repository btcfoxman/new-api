package tripo

import (
	"io"
	"net/http/httptest"
	"reflect"
	"strings"
	"testing"

	"github.com/QuantumNous/new-api/common"
	relaycommon "github.com/QuantumNous/new-api/relay/common"
	"github.com/gin-gonic/gin"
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

func TestTripoOptionValidation(t *testing.T) {
	const u = "https://example.org/one"
	for k, v := range map[string]any{"texture": 0, "texture_quality": "none", "smoothness": nil, "geometry_quality": []any{"low"}, "pbr": true} {
		body := map[string]any{"model": "tripo-p2", "prompt": "dog", k: v}
		if validate("text-to-model", body) == nil {
			t.Fatal(k)
		}
	}
	for _, input := range [][]any{
		{u, nil, u, ""},
		{map[string]any{"bottom": u}, map[string]any{"front": u}},
	} {
		body := map[string]any{"model": "sd3d-3.0", "inputs": input, "texture": false, "smoothness": "micro", "texture_quality": "detailed", "geometry_quality": "detailed"}
		if err := validate("multiview-to-model", body); err != nil || body["texture"] != false || body["smoothness"] != "micro" || body["texture_quality"] != "detailed" || body["geometry_quality"] != "detailed" {
			t.Fatal(body, err)
		}
		body["model"] = "tripo-p2"
		if validate("multiview-to-model", body) == nil {
			t.Fatal("accepted other model")
		}
	}
	for _, input := range [][]any{
		{u, u}, {u, nil, "", nil}, {nil, u, u, nil}, {u, nil, map[string]any{"back": u}, nil},
		{map[string]any{"front": u}, map[string]any{"front": u}},
		{map[string]any{"front": u}, map[string]any{"top": "file:///x"}},
		{map[string]any{"front": u}, map[string]any{"other": u}},
	} {
		if validate("multiview-to-model", map[string]any{"model": "sd3d-3.0", "inputs": input}) == nil {
			t.Fatal(input)
		}
	}
}

func TestTripoBodyPassthrough(t *testing.T) {
	adapter := TaskAdaptor{}
	for action, raw := range map[string]string{
		"text-to-model":      `{"model":"tripo-p2","prompt":"cat","geometry_quality":"detailed","texture":false,"texture_quality":"detailed","smoothness":"micro"}`,
		"image-to-model":     `{"model":"hyper-rodin-2.5","input":"https://example.org/a","texture_quality":"detailed","smoothness":"smooth"}`,
		"multiview-to-model": `{"model":"sd3d-3.0","inputs":["https://example.org/a",null,"https://example.org/b",""],"texture":false,"smoothness":"micro"}`,
	} {
		c, _ := gin.CreateTestContext(httptest.NewRecorder())
		c.Request = httptest.NewRequest("POST", "/v3/generation/"+action, strings.NewReader(raw))
		c.Request.Header.Set("Content-Type", "application/json")
		info := &relaycommon.RelayInfo{TaskRelayInfo: &relaycommon.TaskRelayInfo{}}
		if err := adapter.ValidateRequestAndSetAction(c, info); err != nil || info.Action != action {
			t.Fatal(action, err)
		}
		reader, err := adapter.BuildRequestBody(c, info)
		if err != nil {
			t.Fatal(err)
		}
		data, err := io.ReadAll(reader)
		var got, want map[string]any
		if err != nil || common.Unmarshal(data, &got) != nil || common.Unmarshal([]byte(raw), &want) != nil || !reflect.DeepEqual(got, want) {
			t.Fatalf("%s: body changed: %s", action, data)
		}
	}
}
