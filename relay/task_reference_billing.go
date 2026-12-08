package relay

import (
	"github.com/QuantumNous/new-api/common"
	"strings"
)

func hasReferenceURL(value any) bool {
	switch v := value.(type) {
	case string:
		text := strings.TrimSpace(v)
		if strings.HasPrefix(text, "[") || strings.HasPrefix(text, "{") {
			var decoded any
			if common.Unmarshal([]byte(text), &decoded) == nil {
				return hasReferenceURL(decoded)
			}
			return false
		}
		return strings.HasPrefix(text, "https://") || strings.HasPrefix(text, "http://")
	case []any:
		for _, item := range v {
			if hasReferenceURL(item) {
				return true
			}
		}
	case []string:
		for _, item := range v {
			if hasReferenceURL(item) {
				return true
			}
		}
	case map[string]any:
		return hasReferenceURL(v["url"]) || hasReferenceURL(v["video_url"])
	}
	return false
}

// Inspect reference-media fields only; declarations and empty lists are not media.
func taskHasVideoReferences(body map[string]any) bool {
	for _, key := range []string{"video", "video_url", "video_urls", "videos", "reference_video", "reference_videos", "reference_video_urls"} {
		if hasReferenceURL(body[key]) {
			return true
		}
	}
	for _, key := range []string{"content", "contents", "media"} {
		value := body[key]
		if text, ok := value.(string); ok {
			var decoded any
			if common.Unmarshal([]byte(text), &decoded) == nil {
				value = decoded
			}
		}
		if items, ok := value.([]any); ok {
			for _, item := range items {
				if media, ok := item.(map[string]any); ok {
					kind, _ := media["type"].(string)
					if (kind == "video" || kind == "video_url" || kind == "reference_video") && hasReferenceURL(media) {
						return true
					}
				}
			}
		}
	}
	if input, ok := body["input"].(map[string]any); ok {
		return taskHasVideoReferences(input)
	}
	return false
}
