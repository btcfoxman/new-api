package service

import (
	"context"
	"fmt"
	"math"

	"github.com/QuantumNous/new-api/dto"
	"github.com/QuantumNous/new-api/model"
	relaycommon "github.com/QuantumNous/new-api/relay/common"
)

// All rates are the submitted, already-group-adjusted quota rate. Log display
// must never apply today's price/group multiplier to a historical settlement.
func addReferenceVideoLogMetadata(other map[string]interface{}, policy *dto.TaskReferenceBilling, phase string, inputSeconds float64) {
	if policy == nil {
		return
	}
	if inputSeconds < 0 {
		inputSeconds = policy.EstimatedInputSeconds
	}
	if policy.InputSecondsRounding != "" {
		other["input_seconds_rounding"] = policy.InputSecondsRounding
	}
	if phase == "settlement" {
		other["verified_input_video_seconds"] = inputSeconds
	}
	inputSeconds = policy.BillableInputSeconds(inputSeconds)
	other["reference_video_billing"] = true
	other["billing_mode"] = "per_second"
	other["billing_phase"] = phase
	other["output_seconds"] = policy.OutputSeconds
	other["estimated_input_seconds"] = policy.EstimatedInputSeconds
	other["input_video_seconds"] = inputSeconds
	other["seconds"] = policy.OutputSeconds + inputSeconds
	other["quota_per_second"] = policy.QuotaPerSecond
}

func verifiedTaskInputSeconds(task *model.Task, result *relaycommon.TaskInfo) (float64, string, bool) {
	bc := task.PrivateData.BillingContext
	if bc == nil || bc.ReferenceVideo == nil {
		return 0, "", false
	}
	if !bc.ReferenceVideo.HasReference {
		return 0, "none", true
	}
	u := result.BillingUsage
	if result.TaskID != task.GetUpstreamTaskID() || u == nil || u.Version != 1 || u.InputVideoSeconds == nil {
		return 0, "", false
	}
	seconds := *u.InputVideoSeconds
	if !dto.FiniteVideoSeconds(seconds, bc.ReferenceVideo.MaxInputSeconds) {
		return 0, "", false
	}
	if u.InputVideoSecondsSource != "verified" && u.InputVideoSecondsSource != "upstream" {
		return 0, "", false
	}
	return seconds, u.InputVideoSecondsSource, true
}

// Missing usage retries the original task lookup for at most five minutes.
// The caller's reservation estimate is never treated as actual consumption.
func awaitReferenceUsage(task *model.Task, result *relaycommon.TaskInfo, now int64) {
	bc := task.PrivateData.BillingContext
	if bc == nil || bc.ReferenceVideo == nil || result.Status != model.TaskStatusSuccess {
		return
	}
	if _, _, valid := verifiedTaskInputSeconds(task, result); valid {
		return
	}
	policy := bc.ReferenceVideo
	if policy.UsageWaitStartedAt == 0 {
		policy.UsageWaitStartedAt = now
	}
	if now-policy.UsageWaitStartedAt >= 300 {
		result.Status, result.Reason, result.Progress = model.TaskStatusFailure, "生成失败，积分已返还，请重试~", "100%"
		return
	}
	result.Status, result.Progress = model.TaskStatusInProgress, "99%"
}

func settleReferenceVideoUsage(ctx context.Context, task *model.Task, result *relaycommon.TaskInfo) error {
	seconds, source, valid := verifiedTaskInputSeconds(task, result)
	if !valid {
		return fmt.Errorf("verified reference video usage unavailable")
	}
	policy := task.PrivateData.BillingContext.ReferenceVideo
	amount := policy.QuotaPerSecond * (policy.OutputSeconds + policy.BillableInputSeconds(seconds))
	if math.IsNaN(amount) || math.IsInf(amount, 0) || amount < 0 || amount > float64(math.MaxInt32) {
		return fmt.Errorf("invalid verified video quota")
	}
	preQuota := task.Quota
	task.PrivateData.VerifiedVideoUsage = &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &seconds, InputVideoSecondsSource: source}
	actual := int(amount)
	won, err := model.SettleTaskVideoUsage(task, actual, seconds, source)
	if err != nil {
		task.Quota = preQuota // A rolled-back transaction must not alter the refund basis.
		task.PrivateData.VerifiedVideoUsage = nil
		return err
	}
	if !won {
		return nil
	}
	delta := actual - preQuota
	if delta != 0 {
		kind, quota := model.LogTypeConsume, delta
		if delta < 0 {
			kind, quota = model.LogTypeRefund, -delta
		}
		other := taskBillingOther(task)
		addReferenceVideoLogMetadata(other, policy, "settlement", seconds)
		other["pre_consumed_quota"] = preQuota
		other["actual_quota"] = actual
		other["input_video_seconds_source"] = source
		model.RecordTaskBillingLog(model.RecordTaskBillingLogParams{
			RequestId: task.PrivateData.RequestID,
			UserId:    task.UserId, LogType: kind, Content: "按可信参考视频时长结算",
			ChannelId: task.ChannelId, ModelName: taskModelName(task), Quota: quota,
			TokenId: task.PrivateData.TokenId, Group: task.Group,
			Other: other,
		})
	}
	return nil
}
