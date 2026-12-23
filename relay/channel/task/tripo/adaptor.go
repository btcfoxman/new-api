package tripo

import (
	"bytes"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"unicode/utf8"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/dto"
	"github.com/QuantumNous/new-api/relay/channel"
	"github.com/QuantumNous/new-api/relay/channel/task/taskcommon"
	relaycommon "github.com/QuantumNous/new-api/relay/common"
	"github.com/QuantumNous/new-api/service"
	"github.com/gin-gonic/gin"
)

type TaskAdaptor struct{ taskcommon.BaseBilling }

func (*TaskAdaptor) Init(*relaycommon.RelayInfo) {}
func (*TaskAdaptor) GetChannelName() string      { return "tripo" }
func (*TaskAdaptor) GetModelList() []string {
	return []string{"sd3d-3.0", "tripo-p2", "tripo-v3.1", "hyper-rodin-2.5"}
}

var validID = regexp.MustCompile("^[a-zA-Z0-9_-]{1,128}$")

func validURL(raw string) bool {
	u, e := url.Parse(raw)
	return e == nil && len(raw) <= 8192 && !strings.ContainsAny(raw, " \t\r\n") && u.User == nil && u.Hostname() != "" && (u.Scheme == "http" || u.Scheme == "https")
}

// Options are typed once at the API boundary. Model-specific capabilities
// are resolved only by the Canvas adapters.
func valid3DFields(body map[string]any, input string) bool {
	if input == "" {
		return false
	}
	if _, ok := body[input]; !ok {
		return false
	}
	for key, v := range body {
		switch key {
		case "model", input:
		case "geometry_quality":
			if v != "low" && v != "standard" && v != "detailed" {
				return false
			}
		case "texture_quality":
			if v != "standard" && v != "detailed" {
				return false
			}
		case "texture":
			if _, ok := v.(bool); !ok {
				return false
			}
		case "smoothness":
			if v != "smooth" && v != "micro" {
				return false
			}
		default:
			return false
		}
	}
	return true
}

// Tripo accepts either named entries or four positional slots.
func seed3DInputs(raw any) map[string]any {
	items, ok := raw.([]any)
	if !ok || len(items) < 2 || len(items) > 6 {
		return nil
	}
	slots := [...]string{"front", "left", "back", "right"}
	views := map[string]any{}
	_, named := items[0].(map[string]any)
	for i, entry := range items {
		if !named {
			if len(items) != len(slots) {
				return nil
			}
			if entry != nil && entry != "" {
				views[slots[i]] = entry
			}
			continue
		}
		pair, ok := entry.(map[string]any)
		if !ok || len(pair) != 1 {
			return nil
		}
		for key, value := range pair {
			if _, duplicate := views[key]; duplicate {
				return nil
			}
			views[key] = value
		}
	}
	if len(views) < 2 || views["front"] == nil {
		return nil
	}
	return views
}

func validate(action string, body map[string]any) error {
	invalid := fmt.Errorf("invalid Tripo generation parameters")
	model, ok := body["model"].(string)
	if !ok || !valid3DFields(body, map[string]string{"text-to-model": "prompt", "image-to-model": "input", "multiview-to-model": "inputs"}[action]) {
		return invalid
	}
	switch model {
	case "sd3d-3.0", "tripo-p2", "tripo-v3.1", "hyper-rodin-2.5":
	default:
		return invalid
	}
	switch action {
	case "text-to-model":
		prompt, _ := body["prompt"].(string)
		prompt = strings.TrimSpace(prompt)
		if model == "sd3d-3.0" || prompt == "" || strings.ContainsRune(prompt, 0) || utf8.RuneCountInString(prompt) > 1024 {
			return invalid
		}
		body["prompt"] = prompt
	case "image-to-model", "multiview-to-model":
		input := body["input"]
		if action == "multiview-to-model" {
			views := seed3DInputs(body["inputs"])
			if model != "sd3d-3.0" || views == nil {
				return invalid
			}
			input = views
		}
		if obj, ok := input.(map[string]any); ok {
			if raw, single := obj["url"]; single && len(obj) == 1 {
				input = raw
			} else {
				if model != "sd3d-3.0" || obj["front"] == nil {
					return invalid
				}
				for key, v := range obj {
					switch key {
					case "front", "back", "left", "right", "top", "bottom":
						raw, _ := v.(string)
						if !validURL(raw) {
							return invalid
						}
					default:
						return invalid
					}
				}
				return nil
			}
		}
		raw, _ := input.(string)
		if !validURL(raw) {
			return invalid
		}
		body["input"] = raw
	default:
		return invalid
	}
	return nil
}
func (*TaskAdaptor) ValidateRequestAndSetAction(c *gin.Context, info *relaycommon.RelayInfo) *dto.TaskError {
	action := strings.TrimPrefix(c.Request.URL.Path, "/v3/generation/")
	var body map[string]any
	if common.UnmarshalBodyReusable(c, &body) != nil || validate(action, body) != nil || body["model"] != c.GetString("original_model") && c.GetString("original_model") != "" {
		return service.TaskErrorWrapperLocal(fmt.Errorf("invalid Tripo model or input"), "invalid_request", 400)
	}
	info.Action = action
	info.OriginModelName = body["model"].(string)
	c.Set("task_request", body)
	return nil
}
func (*TaskAdaptor) BuildRequestURL(info *relaycommon.RelayInfo) (string, error) {
	return strings.TrimRight(info.ChannelBaseUrl, "/") + "/v3/generation/" + info.Action, nil
}
func (*TaskAdaptor) BuildRequestHeader(c *gin.Context, req *http.Request, info *relaycommon.RelayInfo) error {
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+info.ApiKey)
	return nil
}
func (*TaskAdaptor) BuildRequestBody(c *gin.Context, info *relaycommon.RelayInfo) (io.Reader, error) {
	data, err := common.Marshal(c.MustGet("task_request"))
	return bytes.NewReader(data), err
}
func (a *TaskAdaptor) DoRequest(c *gin.Context, info *relaycommon.RelayInfo, r io.Reader) (*http.Response, error) {
	return channel.DoTaskApiRequest(a, c, info, r)
}

type reply struct {
	Code *int `json:"code"`
	Data struct {
		ID       string `json:"task_id"`
		Status   string `json:"status"`
		Progress int    `json:"progress"`
		Error    string `json:"error_message"`
		Output   struct {
			URL string `json:"model_url"`
		} `json:"output"`
	} `json:"data"`
}

func decode(data []byte) (reply, error) {
	var res reply
	if common.Unmarshal(data, &res) != nil || res.Code == nil || *res.Code != 0 || !validID.MatchString(res.Data.ID) {
		return res, fmt.Errorf("invalid Tripo response")
	}
	return res, nil
}
func (*TaskAdaptor) DoResponse(c *gin.Context, resp *http.Response, info *relaycommon.RelayInfo) (string, []byte, *dto.TaskError) {
	data, err := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	res, e := decode(data)
	if err != nil || e != nil {
		return "", nil, service.TaskErrorWrapperLocal(fmt.Errorf("unconfirmed Tripo submission"), "upstream_invalid_response", 502)
	}
	c.JSON(200, gin.H{"code": 0, "data": gin.H{"task_id": info.PublicTaskID}})
	return res.Data.ID, nil, nil
}
func (*TaskAdaptor) FetchTask(base, key string, body map[string]any, proxy string) (*http.Response, error) {
	id, _ := body["task_id"].(string)
	if !validID.MatchString(id) {
		return nil, fmt.Errorf("invalid Tripo task id")
	}
	req, err := http.NewRequest("GET", strings.TrimRight(base, "/")+"/v3/tasks/"+id, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Authorization", "Bearer "+key)
	client, err := service.GetHttpClientWithProxy(proxy)
	if err != nil {
		return nil, err
	}
	return client.Do(req)
}
func (*TaskAdaptor) ParseTaskResult(data []byte) (*relaycommon.TaskInfo, error) {
	r, err := decode(data)
	if err != nil {
		return nil, err
	}
	t := r.Data
	result := &relaycommon.TaskInfo{TaskID: t.ID, Progress: fmt.Sprintf("%d%%", max(0, min(t.Progress, 100)))}
	switch t.Status {
	case "queued":
		result.Status = "QUEUED"
	case "running":
		result.Status = "IN_PROGRESS"
	case "success":
		if !validURL(t.Output.URL) {
			return nil, fmt.Errorf("missing Tripo output")
		}
		result.Status = "SUCCESS"
		result.Url = t.Output.URL
		result.Progress = "100%"
	case "cancelled", "failed", "expired":
		result.Status = "FAILURE"
		result.Reason = t.Error
	default:
		return nil, fmt.Errorf("unconfirmed Tripo status")
	}
	return result, nil
}
