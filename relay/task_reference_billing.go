package relay

import "strings"

// Inspect media fields only. Billing/usage/metadata declarations cannot create
// a billable reference, and an empty list is not an input video.
func taskHasVideoReferences(body map[string]any) bool {
	for _, key := range []string{"video", "video_url", "video_urls", "videos", "reference_video", "reference_videos", "reference_video_urls"} {
		switch v := body[key].(type) {
		case string:
			if strings.TrimSpace(v) != "" {
				return true
			}
		case []any:
			if len(v) > 0 {
				return true
			}
		case []string:
			if len(v) > 0 {
				return true
			}
		case map[string]any:
			if url, _ := v["url"].(string); strings.TrimSpace(url) != "" {
				return true
			}
		}
	}
	for _, key := range []string{"content", "contents", "media"} {
		if items, ok := body[key].([]any); ok {
			for _, item := range items {
				if media, ok := item.(map[string]any); ok {
					kind, _ := media["type"].(string)
					if kind == "video" || kind == "video_url" || kind == "reference_video" {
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
