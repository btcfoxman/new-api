package service

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"sort"
	"strings"
	"sync"
	"time"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/constant"
	"github.com/QuantumNous/new-api/dto"
	"github.com/QuantumNous/new-api/logger"
	"github.com/QuantumNous/new-api/model"
	"github.com/QuantumNous/new-api/relay/channel/task/taskcommon"
	relaycommon "github.com/QuantumNous/new-api/relay/common"

	"github.com/samber/lo"
)

// TaskPollingAdaptor 定义轮询所需的最小适配器接口，避免 service -> relay 的循环依赖
type TaskPollingAdaptor interface {
	Init(info *relaycommon.RelayInfo)
	FetchTask(baseURL string, key string, body map[string]any, proxy string) (*http.Response, error)
	ParseTaskResult(body []byte) (*relaycommon.TaskInfo, error)
	// AdjustBillingOnComplete 在任务到达终态（成功/失败）时由轮询循环调用。
	// 返回正数触发差额结算（补扣/退还），返回 0 保持预扣费金额不变。
	AdjustBillingOnComplete(task *model.Task, taskResult *relaycommon.TaskInfo) int
}

// GetTaskAdaptorFunc 由 main 包注入，用于获取指定平台的任务适配器。
// 打破 service -> relay -> relay/channel -> service 的循环依赖。
var GetTaskAdaptorFunc func(platform constant.TaskPlatform) TaskPollingAdaptor

// sweepTimedOutTasks 在主轮询之前独立清理超时任务。
// 每次最多处理 100 条，剩余的下个周期继续处理。
// 使用 per-task CAS (UpdateWithStatus) 防止覆盖被正常轮询已推进的任务。
func sweepTimedOutTasks(ctx context.Context) {
	if constant.TaskTimeoutMinutes <= 0 {
		return
	}
	cutoff := time.Now().Unix() - int64(constant.TaskTimeoutMinutes)*60
	tasks := model.GetTimedOutUnfinishedTasks(cutoff, 100)
	if len(tasks) == 0 {
		return
	}

	const legacyTaskCutoff int64 = 1740182400 // 2026-02-22 00:00:00 UTC
	reason := fmt.Sprintf("任务超时（%d分钟）", constant.TaskTimeoutMinutes)
	legacyReason := "任务超时（旧系统遗留任务，不进行退款，请联系管理员）"
	now := time.Now().Unix()
	timedOutCount := 0

	for _, task := range tasks {
		isLegacy := task.SubmitTime > 0 && task.SubmitTime < legacyTaskCutoff

		oldStatus := task.Status
		task.Status = model.TaskStatusFailure
		task.Progress = "100%"
		task.FinishTime = now
		if isLegacy {
			task.FailReason = legacyReason
		} else {
			task.FailReason = reason
		}

		won, err := task.UpdateWithStatus(oldStatus)
		if err != nil {
			logger.LogError(ctx, fmt.Sprintf("sweepTimedOutTasks CAS update error for task %s: %v", task.TaskID, err))
			continue
		}
		if !won {
			logger.LogInfo(ctx, fmt.Sprintf("sweepTimedOutTasks: task %s already transitioned, skip", task.TaskID))
			continue
		}
		timedOutCount++
		if !isLegacy && task.Quota != 0 {
			RefundTaskQuota(ctx, task, reason)
		}
	}

	if timedOutCount > 0 {
		logger.LogInfo(ctx, fmt.Sprintf("sweepTimedOutTasks: timed out %d tasks", timedOutCount))
	}
}

// TaskPollingLoop 主轮询循环，每 15 秒检查一次未完成的任务
func TaskPollingLoop() {
	responsesPollSlot := make(chan struct{}, 1)
	for {
		time.Sleep(time.Duration(15) * time.Second)
		common.SysLog("任务进度轮询开始")
		ctx := context.TODO()
		sweepTimedOutTasks(ctx)
		allTasks := model.GetAllUnFinishSyncTasks(constant.TaskQueryLimit)
		platformTask := make(map[constant.TaskPlatform][]*model.Task)
		for _, t := range allTasks {
			platformTask[t.Platform] = append(platformTask[t.Platform], t)
		}
		platforms := make([]constant.TaskPlatform, 0, len(platformTask))
		for platform := range platformTask {
			platforms = append(platforms, platform)
		}
		// A large image Responses backlog must not delay video or music updates.
		sort.Slice(platforms, func(i, j int) bool {
			if platforms[i] == constant.TaskPlatformResponses {
				return false
			}
			if platforms[j] == constant.TaskPlatformResponses {
				return true
			}
			return platforms[i] < platforms[j]
		})
		for _, platform := range platforms {
			tasks := platformTask[platform]
			if len(tasks) == 0 {
				continue
			}
			taskChannelM := make(map[int][]string)
			taskM := make(map[string]*model.Task)
			nullTaskIds := make([]int64, 0)
			for _, task := range tasks {
				upstreamID := task.GetUpstreamTaskID()
				if task.Platform == constant.TaskPlatformResponses {
					upstreamID = strings.TrimSpace(task.PrivateData.ResponseID)
					if upstreamID == "" {
						upstreamID = task.GetUpstreamTaskID()
					}
				}
				if upstreamID == "" {
					// 统计失败的未完成任务
					nullTaskIds = append(nullTaskIds, task.ID)
					continue
				}
				taskM[upstreamID] = task
				taskChannelM[task.ChannelId] = append(taskChannelM[task.ChannelId], upstreamID)
			}
			if len(nullTaskIds) > 0 {
				err := model.TaskBulkUpdateByID(nullTaskIds, map[string]any{
					"status":   "FAILURE",
					"progress": "100%",
				})
				if err != nil {
					logger.LogError(ctx, fmt.Sprintf("Fix null task_id task error: %v", err))
				} else {
					logger.LogInfo(ctx, fmt.Sprintf("Fix null task_id task success: %v", nullTaskIds))
				}
			}
			if len(taskChannelM) == 0 {
				continue
			}

			if platform == constant.TaskPlatformResponses {
				// Image polling can be much larger than every other task family.
				// Keep one Responses sweep in flight without blocking the next
				// video/music polling cycle.
				select {
				case responsesPollSlot <- struct{}{}:
					go func(channels map[int][]string, tasks map[string]*model.Task) {
						defer func() { <-responsesPollSlot }()
						DispatchPlatformUpdate(constant.TaskPlatformResponses, channels, tasks)
					}(taskChannelM, taskM)
				default:
					logger.LogInfo(ctx, "Responses task poll still running; skipping overlapping sweep")
				}
				continue
			}
			DispatchPlatformUpdate(platform, taskChannelM, taskM)
		}
		common.SysLog("任务进度轮询完成")
	}
}

// DispatchPlatformUpdate 按平台分发轮询更新
func DispatchPlatformUpdate(platform constant.TaskPlatform, taskChannelM map[int][]string, taskM map[string]*model.Task) {
	switch platform {
	case constant.TaskPlatformMidjourney:
		// MJ 轮询由其自身处理，这里预留入口
	case constant.TaskPlatformSuno:
		_ = UpdateSunoTasks(context.Background(), taskChannelM, taskM)
	case constant.TaskPlatformResponses:
		_ = UpdateResponsesTasks(context.Background(), taskChannelM, taskM)
	default:
		if err := UpdateVideoTasks(context.Background(), platform, taskChannelM, taskM); err != nil {
			common.SysLog(fmt.Sprintf("UpdateVideoTasks fail: %s", err))
		}
	}
}

// UpdateResponsesTasks polls OpenAI-compatible /v1/responses/{response_id} tasks.
func UpdateResponsesTasks(ctx context.Context, taskChannelM map[int][]string, taskM map[string]*model.Task) error {
	for channelID, responseIDs := range taskChannelM {
		if err := updateResponsesTasks(ctx, channelID, responseIDs, taskM); err != nil {
			logger.LogError(ctx, fmt.Sprintf("Channel #%d failed to update responses async tasks: %s", channelID, err.Error()))
		}
	}
	return nil
}

func responsesPollSettings() (int, time.Duration) {
	workers := common.GetEnvOrDefault("RESPONSES_POLL_WORKERS", 32)
	if workers < 1 {
		workers = 1
	} else if workers > 64 {
		workers = 64
	}
	intervalMs := common.GetEnvOrDefault("RESPONSES_POLL_INTERVAL_MS", 25)
	if intervalMs < 10 {
		intervalMs = 10
	} else if intervalMs > 1000 {
		intervalMs = 1000
	}
	return workers, time.Duration(intervalMs) * time.Millisecond
}

func updateResponsesTasks(ctx context.Context, channelID int, responseIDs []string, taskM map[string]*model.Task) error {
	logger.LogInfo(ctx, fmt.Sprintf("Channel #%d pending responses tasks: %d", channelID, len(responseIDs)))
	if len(responseIDs) == 0 {
		return nil
	}
	ch, err := model.CacheGetChannel(channelID)
	if err != nil {
		var failedIDs []int64
		for _, responseID := range responseIDs {
			if t, ok := taskM[responseID]; ok {
				failedIDs = append(failedIDs, t.ID)
			}
		}
		errUpdate := model.TaskBulkUpdateByID(failedIDs, map[string]any{
			"fail_reason": fmt.Sprintf("Failed to get channel info, channel ID: %d", channelID),
			"status":      "FAILURE",
			"progress":    "100%",
		})
		if errUpdate != nil {
			common.SysLog(fmt.Sprintf("UpdateResponsesTask error: %v", errUpdate))
		}
		return fmt.Errorf("CacheGetChannel failed: %w", err)
	}
	workers, interval := responsesPollSettings()
	ids := make(chan string)
	rate := time.NewTicker(interval)
	defer rate.Stop()
	var wg sync.WaitGroup
	for i := 0; i < workers && i < len(responseIDs); i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for responseID := range ids {
				task := taskM[responseID]
				if task == nil {
					logger.LogError(ctx, fmt.Sprintf("Responses task %s not found in taskM", responseID))
					continue
				}
				if err := updateResponsesSingleTask(ctx, ch, responseID, task); err != nil {
					logger.LogError(ctx, fmt.Sprintf("Failed to update responses task %s: %s", responseID, err.Error()))
				}
			}
		}()
	}
	for _, responseID := range responseIDs {
		select {
		case <-rate.C:
		case <-ctx.Done():
			close(ids)
			wg.Wait()
			return ctx.Err()
		}
		select {
		case ids <- responseID:
		case <-ctx.Done():
			close(ids)
			wg.Wait()
			return ctx.Err()
		}
	}
	close(ids)
	wg.Wait()
	return nil
}

func updateResponsesSingleTask(ctx context.Context, ch *model.Channel, responseID string, task *model.Task) error {
	if ch == nil {
		return errors.New("channel is nil")
	}
	responseID = strings.TrimSpace(responseID)
	if responseID == "" && task != nil {
		responseID = strings.TrimSpace(task.PrivateData.ResponseID)
	}
	if responseID == "" {
		return errors.New("response id is empty")
	}
	baseURL := ch.GetBaseURL()
	if baseURL == "" {
		baseURL = constant.ChannelBaseURLs[ch.Type]
	}
	if strings.TrimSpace(baseURL) == "" {
		return errors.New("channel base url is empty")
	}
	key := ch.Key
	if task != nil && task.PrivateData.Key != "" {
		key = task.PrivateData.Key
	}

	client, err := GetHttpClientWithProxy(ch.GetSetting().Proxy)
	if err != nil {
		return fmt.Errorf("new proxy http client failed: %w", err)
	}
	requestCtx, cancel := context.WithTimeout(ctx, 15*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(requestCtx, http.MethodGet, responsesTaskFetchURL(baseURL, responseID), nil)
	if err != nil {
		return err
	}
	req.Header.Set("Accept", "application/json")
	if strings.TrimSpace(key) != "" {
		req.Header.Set("Authorization", "Bearer "+key)
	}

	resp, err := client.Do(req)
	if err != nil {
		return fmt.Errorf("fetch responses task failed for %s: %w", responseID, err)
	}
	defer resp.Body.Close()
	imageTask := IsLikelyImageResponsesTask(task.Properties.OriginModelName, task.Data)
	if routeInfo, found, routeErr := GetResponsesRouteInfo(responseID); routeErr == nil && found {
		imageTask = imageTask || routeInfo.Image
	}
	maxResponseBytes := int64(16 << 20)
	if imageTask {
		maxResponseBytes = 2 << 20
	}
	responseBody, err := io.ReadAll(io.LimitReader(resp.Body, maxResponseBytes+1))
	if err != nil {
		return fmt.Errorf("readAll failed for responses task %s: %w", responseID, err)
	}
	if int64(len(responseBody)) > maxResponseBytes {
		if imageTask {
			failResponsesTaskFromPolling(ctx, task, "upstream image response exceeds the 2 MiB URL-only limit")
		}
		return fmt.Errorf("Responses task %s result exceeds the response size limit", responseID)
	}
	if resp.StatusCode != http.StatusOK {
		if resp.StatusCode >= http.StatusBadRequest && resp.StatusCode < http.StatusInternalServerError && resp.StatusCode != http.StatusTooManyRequests {
			failResponsesTaskFromPolling(ctx, task, fmt.Sprintf("upstream query failed with status %d", resp.StatusCode))
		}
		return fmt.Errorf("Get Responses Task status code: %d, body: %s", resp.StatusCode, string(responseBody))
	}

	responseBody = NormalizeImageResponsesURLBody(responseBody)
	var response dto.OpenAIResponsesResponse
	if err := common.Unmarshal(responseBody, &response); err != nil {
		return fmt.Errorf("parse responses task failed for %s: %w, body: %s", responseID, err, string(responseBody))
	}
	if response.ID == "" {
		response.ID = responseID
	}
	updateResponsesTaskFromPolling(ctx, task, &response, responseBody)
	return nil
}

func responsesTaskFetchURL(baseURL string, responseID string) string {
	root := strings.TrimRight(strings.TrimSpace(baseURL), "/")
	escapedID := url.PathEscape(responseID)
	if strings.HasSuffix(root, "/v1/responses") {
		return root + "/" + escapedID
	}
	if strings.HasSuffix(root, "/v1") {
		return root + "/responses/" + escapedID
	}
	return root + "/v1/responses/" + escapedID
}

func updateResponsesTaskFromPolling(ctx context.Context, task *model.Task, response *dto.OpenAIResponsesResponse, responseBody []byte) {
	if task == nil || response == nil {
		return
	}
	snap := task.Snapshot()
	status := applyResponsesTaskState(task, response, responseBody)
	if status == "" {
		return
	}
	isTerminal := status == model.TaskStatusSuccess || status == model.TaskStatusFailure
	shouldRefund := isTerminal && status == model.TaskStatusFailure && task.Quota != 0 && snap.Status != status && !task.PrivateData.Refunded
	shouldSettle := isTerminal && status == model.TaskStatusSuccess && snap.Status != status
	if isTerminal && snap.Status != status {
		won, err := task.UpdateWithStatus(snap.Status)
		if err != nil {
			logger.LogError(ctx, fmt.Sprintf("update responses task %s failed: %s", task.TaskID, err.Error()))
			return
		}
		if !won {
			logger.LogWarn(ctx, fmt.Sprintf("responses task %s already transitioned, skip billing", task.TaskID))
			return
		}
	} else if !snap.Equal(task.Snapshot()) {
		if _, err := task.UpdateWithStatus(snap.Status); err != nil {
			logger.LogError(ctx, fmt.Sprintf("update responses task %s failed: %s", task.TaskID, err.Error()))
		}
	}
	if shouldRefund {
		RefundTaskQuota(ctx, task, task.FailReason)
	}
	if shouldSettle {
		settleResponsesTaskOnSuccessFromContext(ctx, task, response)
	}
}

func failResponsesTaskFromPolling(ctx context.Context, task *model.Task, reason string) {
	if task == nil {
		return
	}
	if task.Status == model.TaskStatusSuccess || task.Status == model.TaskStatusFailure {
		return
	}
	snap := task.Snapshot()
	now := time.Now().Unix()
	task.Status = model.TaskStatusFailure
	task.Progress = "100%"
	if task.StartTime == 0 {
		task.StartTime = task.SubmitTime
	}
	if task.FinishTime == 0 {
		task.FinishTime = now
	}
	task.FailReason = strings.TrimSpace(reason)
	if task.FailReason == "" {
		task.FailReason = "response task query failed"
	}
	won, err := task.UpdateWithStatus(snap.Status)
	if err != nil {
		logger.LogError(ctx, fmt.Sprintf("update responses task %s failed: %s", task.TaskID, err.Error()))
		return
	}
	if !won {
		logger.LogWarn(ctx, fmt.Sprintf("responses task %s already transitioned, skip billing", task.TaskID))
		return
	}
	if task.Quota != 0 && !task.PrivateData.Refunded {
		RefundTaskQuota(ctx, task, task.FailReason)
	}
}

// UpdateSunoTasks 按渠道更新所有 Suno 任务
func UpdateSunoTasks(ctx context.Context, taskChannelM map[int][]string, taskM map[string]*model.Task) error {
	for channelId, taskIds := range taskChannelM {
		err := updateSunoTasks(ctx, channelId, taskIds, taskM)
		if err != nil {
			logger.LogError(ctx, fmt.Sprintf("渠道 #%d 更新异步任务失败: %s", channelId, err.Error()))
		}
	}
	return nil
}

func updateSunoTasks(ctx context.Context, channelId int, taskIds []string, taskM map[string]*model.Task) error {
	logger.LogInfo(ctx, fmt.Sprintf("渠道 #%d 未完成的任务有: %d", channelId, len(taskIds)))
	if len(taskIds) == 0 {
		return nil
	}
	ch, err := model.CacheGetChannel(channelId)
	if err != nil {
		common.SysLog(fmt.Sprintf("CacheGetChannel: %v", err))
		// Collect DB primary key IDs for bulk update (taskIds are upstream IDs, not task_id column values)
		var failedIDs []int64
		for _, upstreamID := range taskIds {
			if t, ok := taskM[upstreamID]; ok {
				failedIDs = append(failedIDs, t.ID)
			}
		}
		err = model.TaskBulkUpdateByID(failedIDs, map[string]any{
			"fail_reason": fmt.Sprintf("获取渠道信息失败，请联系管理员，渠道ID：%d", channelId),
			"status":      "FAILURE",
			"progress":    "100%",
		})
		if err != nil {
			common.SysLog(fmt.Sprintf("UpdateSunoTask error: %v", err))
		}
		return err
	}
	if GetTaskAdaptorFunc == nil {
		return errors.New("task adaptor func not found")
	}
	adaptor := GetTaskAdaptorFunc(constant.TaskPlatformSuno)
	if adaptor == nil {
		return errors.New("adaptor not found")
	}
	for _, upstreamID := range taskIds {
		task := taskM[upstreamID]
		if task == nil {
			logger.LogError(ctx, fmt.Sprintf("Suno task %s not found in taskM", upstreamID))
			continue
		}
		if err := fetchAndUpdateSunoTask(ctx, adaptor, ch, task); err != nil {
			logger.LogError(ctx, fmt.Sprintf("UpdateSunoTask task %s error: %v", task.TaskID, err))
		}
		time.Sleep(1 * time.Second)
	}
	return nil
}

// FetchAndUpdateSunoTask fetches one Suno upstream task and persists the latest state.
func FetchAndUpdateSunoTask(ctx context.Context, task *model.Task) error {
	if task == nil {
		return errors.New("task is nil")
	}
	ch, err := model.CacheGetChannel(task.ChannelId)
	if err != nil {
		return err
	}
	if GetTaskAdaptorFunc == nil {
		return errors.New("task adaptor func not found")
	}
	adaptor := GetTaskAdaptorFunc(constant.TaskPlatformSuno)
	if adaptor == nil {
		return errors.New("adaptor not found")
	}
	return fetchAndUpdateSunoTask(ctx, adaptor, ch, task)
}

func fetchAndUpdateSunoTask(ctx context.Context, adaptor TaskPollingAdaptor, ch *model.Channel, task *model.Task) error {
	if ch == nil {
		return errors.New("channel is nil")
	}
	upstreamID := task.GetUpstreamTaskID()
	if strings.TrimSpace(upstreamID) == "" {
		return errors.New("upstream task id is empty")
	}
	baseURL := sunoChannelBaseURL(ch)
	if strings.TrimSpace(baseURL) == "" {
		return errors.New("channel base url is empty")
	}
	key := ch.Key
	if task.PrivateData.Key != "" {
		key = task.PrivateData.Key
	}
	resp, err := adaptor.FetchTask(baseURL, key, map[string]any{
		"task_id": upstreamID,
		"id":      upstreamID,
	}, ch.GetSetting().Proxy)
	if err != nil {
		return fmt.Errorf("fetchTask failed for task %s: %w", task.TaskID, err)
	}
	defer resp.Body.Close()
	responseBody, err := io.ReadAll(resp.Body)
	if err != nil {
		return fmt.Errorf("readAll failed for task %s: %w", task.TaskID, err)
	}
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("Get Task status code: %d, body: %s", resp.StatusCode, string(responseBody))
	}

	responseItems, err := decodeSunoTaskItems(responseBody)
	if err != nil {
		return err
	}
	for _, responseItem := range responseItems {
		if responseItem.TaskID == "" {
			responseItem.TaskID = upstreamID
		}
		if responseItem.TaskID != upstreamID && len(responseItems) > 1 {
			continue
		}
		return applySunoTaskResponse(ctx, task, responseItem)
	}
	return nil
}

func sunoChannelBaseURL(ch *model.Channel) string {
	if ch == nil {
		return ""
	}
	if baseURL := ch.GetBaseURL(); baseURL != "" {
		return baseURL
	}
	if ch.BaseURL != nil {
		return *ch.BaseURL
	}
	return constant.ChannelBaseURLs[ch.Type]
}

func decodeSunoTaskItems(responseBody []byte) ([]dto.SunoDataResponse, error) {
	var single dto.TaskResponse[dto.SunoDataResponse]
	if err := common.Unmarshal(responseBody, &single); err == nil {
		if single.IsSuccess() {
			return []dto.SunoDataResponse{single.Data}, nil
		}
		if single.Code != "" {
			return nil, fmt.Errorf("Get Suno Task failed: %s", single.Message)
		}
	}

	var list dto.TaskResponse[[]dto.SunoDataResponse]
	if err := common.Unmarshal(responseBody, &list); err != nil {
		return nil, fmt.Errorf("Get Suno Task parse body error: %w, body: %s", err, string(responseBody))
	}
	if !list.IsSuccess() {
		return nil, fmt.Errorf("Get Suno Task failed: %s", list.Message)
	}
	return list.Data, nil
}

func applySunoTaskResponse(ctx context.Context, task *model.Task, responseItem dto.SunoDataResponse) error {
	if task == nil {
		return errors.New("task is nil")
	}
	if !taskNeedsUpdate(task, responseItem) {
		return nil
	}

	newStatus := normalizeSunoTaskStatus(responseItem.Status)
	if newStatus != "" {
		task.Status = newStatus
	}
	task.FailReason = lo.If(responseItem.FailReason != "", responseItem.FailReason).Else(task.FailReason)
	task.SubmitTime = lo.If(responseItem.SubmitTime != 0, responseItem.SubmitTime).Else(task.SubmitTime)
	task.StartTime = lo.If(responseItem.StartTime != 0, responseItem.StartTime).Else(task.StartTime)
	task.FinishTime = lo.If(responseItem.FinishTime != 0, responseItem.FinishTime).Else(task.FinishTime)
	if responseItem.Progress != "" {
		task.Progress = responseItem.Progress
	}
	if responseItem.FailReason != "" || task.Status == model.TaskStatusFailure {
		logger.LogInfo(ctx, task.TaskID+" build failed, "+task.FailReason)
		task.Progress = "100%"
		RefundTaskQuota(ctx, task, task.FailReason)
	}
	if task.Status == model.TaskStatusSuccess {
		task.Progress = "100%"
	}
	task.Data = responseItem.Data

	if err := task.Update(); err != nil {
		common.SysLog("UpdateSunoTask task error: " + err.Error())
		return err
	}
	return nil
}

// taskNeedsUpdate
func taskNeedsUpdate(oldTask *model.Task, newTask dto.SunoDataResponse) bool {
	if oldTask == nil {
		return false
	}
	if oldTask.SubmitTime != newTask.SubmitTime {
		return true
	}
	if oldTask.StartTime != newTask.StartTime {
		return true
	}
	if oldTask.FinishTime != newTask.FinishTime {
		return true
	}
	newStatus := normalizeSunoTaskStatus(newTask.Status)
	if newStatus != "" && oldTask.Status != newStatus {
		return true
	}
	if newStatus == "" && newTask.Status != "" && string(oldTask.Status) != newTask.Status {
		return true
	}
	if oldTask.FailReason != newTask.FailReason {
		return true
	}
	if newTask.Progress != "" && oldTask.Progress != newTask.Progress {
		return true
	}

	if (oldTask.Status == model.TaskStatusFailure || oldTask.Status == model.TaskStatusSuccess) && oldTask.Progress != "100%" {
		return true
	}

	oldData, _ := common.Marshal(oldTask.Data)
	newData, _ := common.Marshal(newTask.Data)

	sort.Slice(oldData, func(i, j int) bool {
		return oldData[i] < oldData[j]
	})
	sort.Slice(newData, func(i, j int) bool {
		return newData[i] < newData[j]
	})

	if string(oldData) != string(newData) {
		return true
	}
	return false
}

func normalizeSunoTaskStatus(status string) model.TaskStatus {
	switch strings.ToUpper(strings.TrimSpace(status)) {
	case "":
		return ""
	case "SUCCESS", "SUCCEEDED", "COMPLETED", "COMPLETE":
		return model.TaskStatusSuccess
	case "FAILURE", "FAILED", "FAIL":
		return model.TaskStatusFailure
	case "SUBMITTED":
		return model.TaskStatusSubmitted
	case "QUEUED", "QUEUEING", "PENDING":
		return model.TaskStatusQueued
	case "PROCESSING", "POLLING", "RUNNING", "IN_PROGRESS":
		return model.TaskStatusInProgress
	case "NOT_START":
		return model.TaskStatusNotStart
	default:
		return model.TaskStatus(strings.ToUpper(strings.TrimSpace(status)))
	}
}

// UpdateVideoTasks 按渠道更新所有视频任务
func UpdateVideoTasks(ctx context.Context, platform constant.TaskPlatform, taskChannelM map[int][]string, taskM map[string]*model.Task) error {
	for channelId, taskIds := range taskChannelM {
		if err := updateVideoTasks(ctx, platform, channelId, taskIds, taskM); err != nil {
			logger.LogError(ctx, fmt.Sprintf("Channel #%d failed to update video async tasks: %s", channelId, err.Error()))
		}
	}
	return nil
}

func updateVideoTasks(ctx context.Context, platform constant.TaskPlatform, channelId int, taskIds []string, taskM map[string]*model.Task) error {
	logger.LogInfo(ctx, fmt.Sprintf("Channel #%d pending video tasks: %d", channelId, len(taskIds)))
	if len(taskIds) == 0 {
		return nil
	}
	cacheGetChannel, err := model.CacheGetChannel(channelId)
	if err != nil {
		// Collect DB primary key IDs for bulk update (taskIds are upstream IDs, not task_id column values)
		var failedIDs []int64
		for _, upstreamID := range taskIds {
			if t, ok := taskM[upstreamID]; ok {
				failedIDs = append(failedIDs, t.ID)
			}
		}
		errUpdate := model.TaskBulkUpdateByID(failedIDs, map[string]any{
			"fail_reason": fmt.Sprintf("Failed to get channel info, channel ID: %d", channelId),
			"status":      "FAILURE",
			"progress":    "100%",
		})
		if errUpdate != nil {
			common.SysLog(fmt.Sprintf("UpdateVideoTask error: %v", errUpdate))
		}
		return fmt.Errorf("CacheGetChannel failed: %w", err)
	}
	adaptor := GetTaskAdaptorFunc(platform)
	if adaptor == nil {
		return fmt.Errorf("video adaptor not found")
	}
	info := &relaycommon.RelayInfo{}
	info.ChannelMeta = &relaycommon.ChannelMeta{
		ChannelBaseUrl: cacheGetChannel.GetBaseURL(),
	}
	info.ApiKey = cacheGetChannel.Key
	adaptor.Init(info)
	for _, taskId := range taskIds {
		if err := updateVideoSingleTask(ctx, adaptor, cacheGetChannel, taskId, taskM); err != nil {
			logger.LogError(ctx, fmt.Sprintf("Failed to update video task %s: %s", taskId, err.Error()))
		}
		// sleep 1 second between each task to avoid hitting rate limits of upstream platforms
		time.Sleep(1 * time.Second)
	}
	return nil
}

func updateVideoSingleTask(ctx context.Context, adaptor TaskPollingAdaptor, ch *model.Channel, taskId string, taskM map[string]*model.Task) error {
	baseURL := constant.ChannelBaseURLs[ch.Type]
	if ch.GetBaseURL() != "" {
		baseURL = ch.GetBaseURL()
	}
	proxy := ch.GetSetting().Proxy

	task := taskM[taskId]
	if task == nil {
		logger.LogError(ctx, fmt.Sprintf("Task %s not found in taskM", taskId))
		return fmt.Errorf("task %s not found", taskId)
	}
	key := ch.Key

	privateData := task.PrivateData
	if privateData.Key != "" {
		key = privateData.Key
	}
	resp, err := adaptor.FetchTask(baseURL, key, map[string]any{
		"task_id": task.GetUpstreamTaskID(),
		"action":  task.Action,
	}, proxy)
	if err != nil {
		return fmt.Errorf("fetchTask failed for task %s: %w", taskId, err)
	}
	defer resp.Body.Close()
	// A failed status lookup is not an authoritative generation failure. Keep
	// the existing task/billing snapshot so the next sweep queries the same ID.
	if resp.StatusCode == http.StatusRequestTimeout || resp.StatusCode == http.StatusTooEarly ||
		resp.StatusCode == http.StatusTooManyRequests || (resp.StatusCode >= 500 && resp.StatusCode <= 599) {
		return fmt.Errorf("task query temporarily unavailable for task %s: HTTP %d", taskId, resp.StatusCode)
	}
	responseBody, err := io.ReadAll(resp.Body)
	if err != nil {
		return fmt.Errorf("readAll failed for task %s: %w", taskId, err)
	}

	logger.LogDebug(ctx, fmt.Sprintf("updateVideoSingleTask response: %s", string(responseBody)))

	snap := task.Snapshot()

	taskResult := &relaycommon.TaskInfo{}
	// try parse as New API response format
	var responseItems dto.TaskResponse[model.Task]
	if err = common.Unmarshal(responseBody, &responseItems); err == nil && responseItems.IsSuccess() {
		logger.LogDebug(ctx, fmt.Sprintf("updateVideoSingleTask parsed as new api response format: %+v", responseItems))
		t := responseItems.Data
		taskResult.TaskID = t.TaskID
		taskResult.Status = string(t.Status)
		taskResult.Url = t.GetResultURL()
		taskResult.Progress = t.Progress
		taskResult.Reason = t.FailReason
	} else if taskResult, err = adaptor.ParseTaskResult(responseBody); err != nil {
		return fmt.Errorf("parseTaskResult failed for task %s: %w", taskId, err)
	}

	if task.Platform == constant.TaskPlatformTripo && taskResult.TaskID != task.GetUpstreamTaskID() {
		return fmt.Errorf("Tripo task identity mismatch")
	}
	logger.LogDebug(ctx, fmt.Sprintf("updateVideoSingleTask taskResult: %+v", taskResult))

	now := time.Now().Unix()
	if taskResult.Status == "" {
		//taskResult = relaycommon.FailTaskInfo("upstream returned empty status")
		errorResult := dto.GeneralErrorResponse{}
		if err = common.Unmarshal(responseBody, &errorResult); err == nil {
			if rawError := strings.TrimSpace(string(errorResult.Error)); rawError != "" && rawError != "null" {
				// A proxy may wrap a temporary query outage in HTTP 200 JSON.
				// Without a task status this must not finish or refund the task.
				return fmt.Errorf("upstream task query returned an error without task status for task %s", taskId)
			} else {
				// A valid JSON gateway message without task state is still only
				// a failed lookup, not an authoritative generation failure.
				return fmt.Errorf("upstream task query omitted task status for task %s", taskId)
			}
		}
	}
	task.Data = redactVideoResponseBody(responseBody)
	awaitReferenceUsage(task, taskResult, now)

	shouldRefund := false
	shouldSettle := false
	quota := task.Quota

	task.Status = model.TaskStatus(taskResult.Status)
	switch taskResult.Status {
	case model.TaskStatusSubmitted:
		task.Progress = taskcommon.ProgressSubmitted
	case model.TaskStatusQueued:
		task.Progress = taskcommon.ProgressQueued
	case model.TaskStatusInProgress:
		task.Progress = taskcommon.ProgressInProgress
		if task.StartTime == 0 {
			task.StartTime = now
		}
	case model.TaskStatusSuccess:
		task.Progress = taskcommon.ProgressComplete
		if task.FinishTime == 0 {
			task.FinishTime = now
		}
		if strings.HasPrefix(taskResult.Url, "data:") {
			// data: URI (e.g. Vertex base64 encoded video) — keep in Data, not in ResultURL
			task.PrivateData.ResultURL = taskcommon.BuildProxyURL(task.TaskID)
		} else if taskResult.Url != "" {
			// Direct upstream URL (e.g. Kling, Ali, Doubao, etc.)
			task.PrivateData.ResultURL = taskResult.Url
		} else {
			// No URL from adaptor — construct proxy URL using public task ID
			task.PrivateData.ResultURL = taskcommon.BuildProxyURL(task.TaskID)
		}
		shouldSettle = true
	case model.TaskStatusFailure:
		logger.LogJson(ctx, fmt.Sprintf("Task %s failed", taskId), task)
		task.Status = model.TaskStatusFailure
		task.Progress = taskcommon.ProgressComplete
		if task.FinishTime == 0 {
			task.FinishTime = now
		}
		task.FailReason = taskResult.Reason
		logger.LogInfo(ctx, fmt.Sprintf("Task %s failed: %s", task.TaskID, task.FailReason))
		taskResult.Progress = taskcommon.ProgressComplete
		if quota != 0 {
			shouldRefund = true
		}
	default:
		return fmt.Errorf("unknown task status %s for task %s", taskResult.Status, task.TaskID)
	}
	if taskResult.Progress != "" {
		task.Progress = taskResult.Progress
	}

	referencePending := false
	if shouldSettle && task.PrivateData.BillingContext != nil && task.PrivateData.BillingContext.ReferenceVideo != nil {
		if err := settleReferenceVideoUsage(ctx, task, taskResult); err == nil {
			return nil
		} else {
			logger.LogError(ctx, fmt.Sprintf("Reference settlement retry for task %s: %s", task.TaskID, err.Error()))
		}
		policy := task.PrivateData.BillingContext.ReferenceVideo
		if policy.SettlementWaitStartedAt == 0 {
			policy.SettlementWaitStartedAt = now
		}
		task.PrivateData.ResultURL = ""
		shouldSettle = false
		if now-policy.SettlementWaitStartedAt >= 300 {
			task.Status, task.Progress, task.FinishTime = model.TaskStatusFailure, taskcommon.ProgressComplete, now
			task.FailReason = "生成失败，积分已返还，请重试~"
			shouldRefund = quota != 0
		} else {
			task.Status, task.Progress, task.FinishTime = model.TaskStatusInProgress, "99%", 0
			referencePending = true
		}
	}
	if bc := task.PrivateData.BillingContext; bc != nil && bc.ReferenceVideo != nil && bc.ReferenceVideo.UsageWaitStartedAt > 0 && task.Status == model.TaskStatusInProgress {
		referencePending = true
	}
	isDone := task.Status == model.TaskStatusSuccess || task.Status == model.TaskStatusFailure
	if isDone && snap.Status != task.Status {
		won, err := task.UpdateWithStatus(snap.Status)
		if err != nil {
			logger.LogError(ctx, fmt.Sprintf("UpdateWithStatus failed for task %s: %s", task.TaskID, err.Error()))
			shouldRefund = false
			shouldSettle = false
		} else if !won {
			logger.LogWarn(ctx, fmt.Sprintf("Task %s already transitioned by another process, skip billing", task.TaskID))
			shouldRefund = false
			shouldSettle = false
		}
	} else if referencePending || !snap.Equal(task.Snapshot()) {
		if _, err := task.UpdateWithStatus(snap.Status); err != nil {
			logger.LogError(ctx, fmt.Sprintf("Failed to update task %s: %s", task.TaskID, err.Error()))
		}
	} else {
		// No changes, skip update
		logger.LogDebug(ctx, fmt.Sprintf("No update needed for task %s", task.TaskID))
	}

	if shouldSettle {
		settleTaskBillingOnComplete(ctx, adaptor, task, taskResult)
	}
	if shouldRefund {
		RefundTaskQuota(ctx, task, task.FailReason)
	}

	return nil
}

func redactVideoResponseBody(body []byte) []byte {
	var m map[string]any
	if err := common.Unmarshal(body, &m); err != nil {
		return body
	}
	resp, _ := m["response"].(map[string]any)
	if resp != nil {
		delete(resp, "bytesBase64Encoded")
		if v, ok := resp["video"].(string); ok {
			resp["video"] = truncateBase64(v)
		}
		if vs, ok := resp["videos"].([]any); ok {
			for i := range vs {
				if vm, ok := vs[i].(map[string]any); ok {
					delete(vm, "bytesBase64Encoded")
				}
			}
		}
	}
	b, err := common.Marshal(m)
	if err != nil {
		return body
	}
	return b
}

func truncateBase64(s string) string {
	const maxKeep = 256
	if len(s) <= maxKeep {
		return s
	}
	return s[:maxKeep] + "..."
}

// settleTaskBillingOnComplete 任务完成时的统一计费调整。
// 优先级：1. adaptor.AdjustBillingOnComplete 返回正数 → 使用 adaptor 计算的额度
//
//  2. taskResult.TotalTokens > 0 → 按 token 重算
//  3. 都不满足 → 保持预扣额度不变
func settleTaskBillingOnComplete(ctx context.Context, adaptor TaskPollingAdaptor, task *model.Task, taskResult *relaycommon.TaskInfo) {
	// 0. 按次计费的任务不做差额结算
	if bc := task.PrivateData.BillingContext; bc != nil && bc.PerCallBilling {
		logger.LogInfo(ctx, fmt.Sprintf("任务 %s 按次计费，跳过差额结算", task.TaskID))
		return
	}
	// 1. 优先让 adaptor 决定最终额度
	if actualQuota := adaptor.AdjustBillingOnComplete(task, taskResult); actualQuota > 0 {
		RecalculateTaskQuota(ctx, task, actualQuota, "adaptor计费调整")
		return
	}
	// 2. 回退到 token 重算
	if taskResult.TotalTokens > 0 {
		RecalculateTaskQuotaByTokens(ctx, task, taskResult.TotalTokens)
		return
	}
	// 3. 无调整，保持预扣额度
}
