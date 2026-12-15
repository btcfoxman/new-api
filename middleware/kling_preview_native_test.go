package middleware

import (
	"testing"

	"github.com/QuantumNous/new-api/common"
	"github.com/stretchr/testify/require"
)

func TestKlingPreviewNativeFramesAndText(t *testing.T) {
	for _, tc := range []struct {
		path, body, model string
		duration          int
	}{
		{"/text-to-video/kling-pre-4.5", `{"prompt":"scene"}`, "kling-pre-4.5-1080p", 10},
		{"/text-to-video/kling-pre-4.5", `{"prompt":"scene","settings":{"resolution":"480p","duration":4}}`, "kling-pre-4.5-480p", 4},
		{"/image-to-video/kling-pre-4.5", `{"contents":[{"type":"prompt","text":"scene"},{"type":"first_frame","url":"https://media.test/start.png"},{"type":"last_frame","url":"https://media.test/end.png"}],"settings":{"resolution":"1080p","duration":45}}`, "kling-pre-4.5-1080p", 45},
	} {
		var request map[string]any
		require.NoError(t, common.Unmarshal([]byte(tc.body), &request))
		value, err := normalizeKlingNativeRequest(tc.path, request)
		require.NoError(t, err)
		require.Equal(t, tc.model, value["model"])
		require.Equal(t, tc.duration, value["duration"])
		if tc.path == "/image-to-video/kling-pre-4.5" {
			content := value["content"].([]map[string]any)
			require.Len(t, content, 2)
			require.Equal(t, "first_frame", content[0]["role"])
			require.Equal(t, "last_frame", content[1]["role"])
			require.NotContains(t, value, "aspect_ratio")
		}
	}
}

func TestKlingPreviewNativeRejectsUnsupportedBeforeRouting(t *testing.T) {
	for _, tc := range []struct{ path, body string }{
		{"/omni-video/kling-pre-4.5", `{}`},
		{"/text-to-video/kling-pre-4.5", `{"prompt":"scene","settings":{"resolution":"720p"}}`},
		{"/text-to-video/kling-pre-4.5", `{"prompt":"scene","settings":{"duration":46}}`},
		{"/text-to-video/kling-pre-4.5", `{"prompt":"scene","mode":"omni"}`},
		{"/image-to-video/kling-pre-4.5", `{"contents":[{"type":"prompt","text":"scene"},{"type":"feature_video","url":"https://media.test/a.mp4"}]}`},
		{"/image-to-video/kling-pre-4.5", `{"contents":[{"type":"prompt","text":"scene"},{"type":"audio","url":"https://media.test/a.mp3"}]}`},
		{"/image-to-video/kling-pre-4.5", `{"contents":[{"type":"prompt","text":"scene"},{"type":"first_frame","url":"https://media.test/1.png"},{"type":"last_frame","url":"https://media.test/2.png"},{"type":"last_frame","url":"https://media.test/3.png"}]}`},
	} {
		var request map[string]any
		require.NoError(t, common.Unmarshal([]byte(tc.body), &request))
		_, err := normalizeKlingNativeRequest(tc.path, request)
		require.Error(t, err, tc.body)
	}
}
