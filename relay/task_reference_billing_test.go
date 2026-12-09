package relay

import (
	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/dto"
	"github.com/QuantumNous/new-api/model"
	"github.com/stretchr/testify/require"
	"testing"
)

func TestReferencePresenceIgnoresCallerBillingAndEmptyInputs(t *testing.T) {
	for _, body := range []map[string]any{
		{"input_video_seconds": 8},
		{"video_urls": "[]"},
		{"video_urls": []any{nil, ""}},
		{"video_url": "data:video/mp4;base64,"},
		{"video_url": "data:image/png;base64,aW1hZ2U="},
		{"video_url": "data:video/mp4;base64"},
		{"content": []any{map[string]any{"type": "video_url", "video_url": ""}}},
		{"usage": map[string]any{"video_urls": []any{"https://example.test/a.mp4"}}},
	} {
		require.False(t, taskHasVideoReferences(body))
	}
	for _, body := range []map[string]any{
		{"video_urls": "[\"https://example.test/a.mp4\"]"},
		{"video_url": "data:video/mp4;base64,dmlkZW8="},
		{"video_urls": []any{"data:application/octet-stream;base64,dmlkZW8="}},
		{"content": []any{map[string]any{"type": "input_video", "video_url": "data:video/mp4;base64,dmlkZW8="}}},
		{"content": []any{map[string]any{"type": "video_url", "video_url": map[string]any{"url": "https://example.test/a.mp4"}}}},
		{"input": map[string]any{"videos": []any{"https://example.test/a.mp4"}}},
	} {
		require.True(t, taskHasVideoReferences(body))
	}
}

func TestReferenceArkPendingSettlementCannotExposeUpstreamSuccess(t *testing.T) {
	task := &model.Task{TaskID: "task_public", Status: model.TaskStatusInProgress, Progress: "99%"}
	task.PrivateData.BillingContext = &model.TaskBillingContext{ReferenceVideo: &dto.TaskReferenceBilling{HasReference: true}}
	task.Data = []byte("{\"id\":\"remote\",\"status\":\"succeeded\",\"content\":{\"video_url\":\"https://example.test/result.mp4\"}}")
	for _, pure := range []bool{true, false} {
		response := buildDoubaoOfficialTaskResponseWithMode(task, pure)
		var body map[string]any
		require.NoError(t, common.Unmarshal(response, &body))
		require.NotEqual(t, "succeeded", body["status"])
		require.NotContains(t, string(response), "result.mp4")
		require.NotContains(t, string(response), "billing_usage")
	}
	seconds := 2.125
	task.Status = model.TaskStatusSuccess
	task.PrivateData.VerifiedVideoUsage = &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &seconds, InputVideoSecondsSource: "verified"}
	response := buildDoubaoOfficialTaskResponseWithMode(task, true)
	require.Contains(t, string(response), "\"input_video_seconds\":2.125")
	require.Contains(t, string(response), "result.mp4")
}
