package dto

import (
	"encoding/json"
	"reflect"
	"strings"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/types"

	"github.com/gin-gonic/gin"
)

type ImageRequest struct {
	ThinkingLevel      *string         `json:"thinking_level,omitempty"`
	ThinkingLevelCamel *string         `json:"thinkingLevel,omitempty"`
	Model              string          `json:"model"`
	Prompt             string          `json:"prompt" binding:"required"`
	N                  *uint           `json:"n,omitempty"`
	Size               string          `json:"size,omitempty"`
	Ratio              json.RawMessage `json:"ratio,omitempty"`
	AspectRatio        json.RawMessage `json:"aspect_ratio,omitempty"`
	AspectRatioCamel   json.RawMessage `json:"aspectRatio,omitempty"`
	AR                 json.RawMessage `json:"ar,omitempty"`
	Aspect             json.RawMessage `json:"aspect,omitempty"`
	Resolution         json.RawMessage `json:"resolution,omitempty"`
	Quality            string          `json:"quality,omitempty"`
	ResponseFormat     string          `json:"response_format,omitempty"`
	Style              json.RawMessage `json:"style,omitempty"`
	User               json.RawMessage `json:"user,omitempty"`
	Seed               json.RawMessage `json:"seed,omitempty"`
	Count              json.RawMessage `json:"count,omitempty"`
	Names              json.RawMessage `json:"names,omitempty"`
	ImageNames         json.RawMessage `json:"image_names,omitempty"`
	ImageNamesCamel    json.RawMessage `json:"imageNames,omitempty"`
	ExtraFields        json.RawMessage `json:"extra_fields,omitempty"`
	Background         json.RawMessage `json:"background,omitempty"`
	Moderation         json.RawMessage `json:"moderation,omitempty"`
	OutputFormat       json.RawMessage `json:"output_format,omitempty"`
	OutputCompression  json.RawMessage `json:"output_compression,omitempty"`
	PartialImages      json.RawMessage `json:"partial_images,omitempty"`
	// Stream            bool            `json:"stream,omitempty"`
	Watermark *bool `json:"watermark,omitempty"`
	// zhipu 4v
	WatermarkEnabled json.RawMessage `json:"watermark_enabled,omitempty"`
	UserId           json.RawMessage `json:"user_id,omitempty"`
	Image            json.RawMessage `json:"image,omitempty"`
	ImageURL         json.RawMessage `json:"image_url,omitempty"`
	ImageURLs        json.RawMessage `json:"image_urls,omitempty"`
	Images           json.RawMessage `json:"images,omitempty"`
	ReferenceImage   json.RawMessage `json:"reference_image,omitempty"`
	ReferenceImages  json.RawMessage `json:"reference_images,omitempty"`
	InputReference   json.RawMessage `json:"input_reference,omitempty"`
	InputImage       json.RawMessage `json:"input_image,omitempty"`
	InputImages      json.RawMessage `json:"input_images,omitempty"`
	ImageList        json.RawMessage `json:"image_list,omitempty"`
	URLs             json.RawMessage `json:"urls,omitempty"`
	// 用匿名参数接收额外参数
	Extra map[string]json.RawMessage `json:"-"`
}

func (i *ImageRequest) UnmarshalJSON(data []byte) error {
	// 先解析成 map[string]interface{}
	var rawMap map[string]json.RawMessage
	if err := common.Unmarshal(data, &rawMap); err != nil {
		return err
	}

	// 用 struct tag 获取所有已定义字段名
	knownFields := GetJSONFieldNames(reflect.TypeOf(*i))

	// 再正常解析已定义字段
	type Alias ImageRequest
	var known Alias
	if err := common.Unmarshal(data, &known); err != nil {
		return err
	}
	*i = ImageRequest(known)

	// 提取多余字段
	i.Extra = make(map[string]json.RawMessage)
	for k, v := range rawMap {
		if _, ok := knownFields[k]; !ok {
			i.Extra[k] = v
		}
	}
	return nil
}

// 序列化时需要重新把字段平铺
func (r ImageRequest) MarshalJSON() ([]byte, error) {
	// 将已定义字段转为 map
	type Alias ImageRequest
	alias := Alias(r)
	base, err := common.Marshal(alias)
	if err != nil {
		return nil, err
	}

	var baseMap map[string]json.RawMessage
	if err := common.Unmarshal(base, &baseMap); err != nil {
		return nil, err
	}

	// 不能合并ExtraFields！！！！！！！！
	// 合并 ExtraFields
	//for k, v := range r.Extra {
	//	if _, exists := baseMap[k]; !exists {
	//		baseMap[k] = v
	//	}
	//}

	return common.Marshal(baseMap)
}

func GetJSONFieldNames(t reflect.Type) map[string]struct{} {
	fields := make(map[string]struct{})
	for i := 0; i < t.NumField(); i++ {
		field := t.Field(i)

		// 跳过匿名字段（例如 ExtraFields）
		if field.Anonymous {
			continue
		}

		tag := field.Tag.Get("json")
		if tag == "-" || tag == "" {
			continue
		}

		// 取逗号前字段名（排除 omitempty 等）
		name := tag
		if commaIdx := indexComma(tag); commaIdx != -1 {
			name = tag[:commaIdx]
		}
		fields[name] = struct{}{}
	}
	return fields
}

func indexComma(s string) int {
	for i := 0; i < len(s); i++ {
		if s[i] == ',' {
			return i
		}
	}
	return -1
}

func (i *ImageRequest) GetTokenCountMeta() *types.TokenCountMeta {
	var sizeRatio = 1.0
	var qualityRatio = 1.0

	if strings.HasPrefix(i.Model, "dall-e") {
		// Size
		if i.Size == "256x256" {
			sizeRatio = 0.4
		} else if i.Size == "512x512" {
			sizeRatio = 0.45
		} else if i.Size == "1024x1024" {
			sizeRatio = 1
		} else if i.Size == "1024x1792" || i.Size == "1792x1024" {
			sizeRatio = 2
		}

		if i.Model == "dall-e-3" && i.Quality == "hd" {
			qualityRatio = 2.0
			if i.Size == "1024x1792" || i.Size == "1792x1024" {
				qualityRatio = 1.5
			}
		}
	}

	// n is NOT included here; it is handled via OtherRatio("n") in
	// image_handler.go (default) or channel adaptors (actual count).
	// Including n here caused double-counting for channels that also
	// set OtherRatio("n") (e.g. Ali/Bailian).
	return &types.TokenCountMeta{
		CombineText:     i.Prompt,
		MaxTokens:       1584,
		ImagePriceRatio: sizeRatio * qualityRatio,
	}
}

func (i *ImageRequest) IsStream(c *gin.Context) bool {
	return false
}

func (i *ImageRequest) SetModelName(modelName string) {
	if modelName != "" {
		i.Model = modelName
	}
}

func (i *ImageRequest) NormalizeImageReferenceFields() {
	i.Image = normalizeImageRawMessage(i.Image)
	i.ImageURL = normalizeImageRawMessage(i.ImageURL)
	i.ImageURLs = normalizeImageRawMessage(i.ImageURLs)
	i.Images = normalizeImageRawMessage(i.Images)
	i.ReferenceImage = normalizeImageRawMessage(i.ReferenceImage)
	i.ReferenceImages = normalizeImageRawMessage(i.ReferenceImages)
	i.InputReference = normalizeImageRawMessage(i.InputReference)
	i.InputImage = normalizeImageRawMessage(i.InputImage)
	i.InputImages = normalizeImageRawMessage(i.InputImages)
	i.ImageList = normalizeImageRawMessage(i.ImageList)
	i.URLs = normalizeImageRawMessage(i.URLs)
}

func normalizeImageRawMessage(raw json.RawMessage) json.RawMessage {
	if len(raw) == 0 {
		return raw
	}
	var value any
	if err := common.Unmarshal(raw, &value); err != nil {
		return raw
	}
	normalized, keep := normalizeImageReferenceValue(value)
	if !keep {
		return nil
	}
	encoded, err := common.Marshal(normalized)
	if err != nil {
		return raw
	}
	return encoded
}

func normalizeImageReferenceValue(value any) (any, bool) {
	switch typed := value.(type) {
	case nil:
		return nil, false
	case string:
		trimmed := strings.TrimSpace(typed)
		if trimmed == "" {
			return nil, false
		}
		return trimmed, true
	case []any:
		items := make([]any, 0, len(typed))
		for _, item := range typed {
			normalized, keep := normalizeImageReferenceValue(item)
			if keep {
				items = append(items, normalized)
			}
		}
		if len(items) == 0 {
			return nil, false
		}
		return items, true
	case map[string]any:
		sawImageKey := false
		for _, key := range []string{"url", "image_url", "uri", "b64_json"} {
			if raw, ok := typed[key]; ok {
				sawImageKey = true
				normalized, keep := normalizeImageReferenceValue(raw)
				if keep {
					typed[key] = normalized
					return typed, true
				}
				delete(typed, key)
			}
		}
		if sawImageKey {
			return nil, false
		}
		return typed, len(typed) > 0
	default:
		return value, true
	}
}

type ImageResponse struct {
	Data     []ImageData     `json:"data"`
	Created  int64           `json:"created"`
	Metadata json.RawMessage `json:"metadata,omitempty"`
}
type ImageData struct {
	Url           string `json:"url"`
	B64Json       string `json:"b64_json"`
	RevisedPrompt string `json:"revised_prompt"`
}
