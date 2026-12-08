package relay

import (
	"github.com/stretchr/testify/require"
	"testing"
)

func TestReferencePresenceIgnoresCallerBillingAndEmptyInputs(t *testing.T) {
	for _, body := range []map[string]any{
		{"input_video_seconds": 8},
		{"video_urls": "[]"},
		{"video_urls": []any{nil, ""}},
		{"content": []any{map[string]any{"type": "video_url", "video_url": ""}}},
		{"usage": map[string]any{"video_urls": []any{"https://example.test/a.mp4"}}},
	} {
		require.False(t, taskHasVideoReferences(body))
	}
	for _, body := range []map[string]any{
		{"video_urls": "[\"https://example.test/a.mp4\"]"},
		{"content": []any{map[string]any{"type": "video_url", "video_url": map[string]any{"url": "https://example.test/a.mp4"}}}},
		{"input": map[string]any{"videos": []any{"https://example.test/a.mp4"}}},
	} {
		require.True(t, taskHasVideoReferences(body))
	}
}
