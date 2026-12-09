package dto

import (
	"github.com/QuantumNous/new-api/common"
	"testing"
)

func TestImageOptionsSurviveRelayRoundTrip(t *testing.T) {
	for _, source := range []string{
		`{"model":"nano-banana-3","prompt":"test","thinking_level":"high","size":"21:9(2k)","ratio":"21:9","resolution":"2k","unknown_secret":"must-drop"}`,
		`{"model":"nano-banana-3","prompt":"test","thinkingLevel":"low","size":"1:1(1k)"}`,
	} {
		var req ImageRequest
		if err := common.Unmarshal([]byte(source), &req); err != nil {
			t.Fatal(err)
		}
		encoded, err := common.Marshal(req)
		if err != nil {
			t.Fatal(err)
		}
		var before, after map[string]interface{}
		_ = common.Unmarshal([]byte(source), &before)
		_ = common.Unmarshal(encoded, &after)
		for _, key := range []string{"thinking_level", "thinkingLevel", "size", "ratio", "resolution"} {
			if before[key] != after[key] {
				t.Fatalf("%s dropped: %s", key, encoded)
			}
		}
		if _, ok := after["unknown_secret"]; ok {
			t.Fatal("unknown fields must remain filtered")
		}
	}
}

func TestResponsesImageOptionsSurviveRelayRoundTrip(t *testing.T) {
	source := `{"model":"nano-banana-3","input":"test","size":"1:1(2k)","ratio":"1:1","resolution":"2k","thinking_level":"medium"}`
	var req OpenAIResponsesRequest
	if err := common.Unmarshal([]byte(source), &req); err != nil {
		t.Fatal(err)
	}
	encoded, err := common.Marshal(req)
	if err != nil {
		t.Fatal(err)
	}
	var before, after map[string]interface{}
	_ = common.Unmarshal([]byte(source), &before)
	_ = common.Unmarshal(encoded, &after)
	for _, key := range []string{"thinking_level", "size", "ratio", "resolution"} {
		if before[key] != after[key] {
			t.Fatalf("%s dropped: %s", key, encoded)
		}
	}
	var empty OpenAIResponsesRequest
	_ = common.Unmarshal([]byte(`{"model":"muse-spark","input":"hello"}`), &empty)
	encoded, _ = common.Marshal(empty)
	_ = common.Unmarshal(encoded, &after)
	if empty.ImageThinkingLevel != nil {
		t.Fatal("omitted image option changed")
	}
}
