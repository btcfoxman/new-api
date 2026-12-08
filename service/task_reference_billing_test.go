package service

import (
	"context"
	"testing"

	"github.com/QuantumNous/new-api/dto"
	"github.com/QuantumNous/new-api/model"
	relaycommon "github.com/QuantumNous/new-api/relay/common"
	"github.com/stretchr/testify/require"
)

func TestReferenceSettlementIsAtomicAndSurvivesDuplicatePoll(t *testing.T) {
	truncate(t)
	require.NoError(t, model.DB.AutoMigrate(&model.TaskVideoSettlement{}))
	t.Cleanup(func() { model.DB.Exec("DELETE FROM task_video_settlements") })
	seedUser(t, 801, 10000)
	seedToken(t, 801, 801, "reference-fixture", 10000)
	seedChannel(t, 801)
	task := makeTask(801, 801, 1900, 801, "wallet", 0)
	task.TaskID = "reference-fixture"
	task.PrivateData.UpstreamTaskID = "remote-fixture"
	task.PrivateData.BillingContext.ReferenceVideo = &dto.TaskReferenceBilling{OutputSeconds: 4, HasReference: true, MaxInputSeconds: 300, EstimatedInputSeconds: 15, QuotaPerSecond: 100}
	require.NoError(t, task.Insert())
	task.Status = model.TaskStatusSuccess
	seconds := 2.5
	result := &relaycommon.TaskInfo{TaskID: "remote-fixture", Status: model.TaskStatusSuccess,
		BillingUsage: &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &seconds, InputVideoSecondsSource: "verified"}}
	require.NoError(t, settleReferenceVideoUsage(context.Background(), task, result))
	require.Equal(t, 650, task.Quota)
	require.Equal(t, 11250, getUserQuota(t, 801))
	require.Equal(t, 11250, getTokenRemainQuota(t, 801))
	// A stale caller carrying the original precharge still cannot refund twice.
	task.Quota = 1900
	require.NoError(t, settleReferenceVideoUsage(context.Background(), task, result))
	require.Equal(t, 650, task.Quota)
	require.Equal(t, 11250, getUserQuota(t, 801))
	var stored model.Task
	require.NoError(t, model.DB.First(&stored, task.ID).Error)
	require.Equal(t, model.TaskStatus(model.TaskStatusSuccess), stored.Status)
	require.Equal(t, 650, stored.Quota)
}

func TestReferenceUsageNeverSettlesAnEstimateOrUnrelatedTask(t *testing.T) {
	task := makeTask(1, 1, 1900, 1, "wallet", 0)
	task.PrivateData.BillingContext.ReferenceVideo = &dto.TaskReferenceBilling{HasReference: true, MaxInputSeconds: 300}
	seconds := 15.0
	result := &relaycommon.TaskInfo{Status: model.TaskStatusSuccess, TaskID: "wrong",
		BillingUsage: &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &seconds, InputVideoSecondsSource: "verified"}}
	_, _, valid := verifiedTaskInputSeconds(task, result)
	require.False(t, valid)
	awaitReferenceUsage(task, result, 1000)
	require.Equal(t, model.TaskStatusInProgress, result.Status)
	result.Status = model.TaskStatusSuccess
	awaitReferenceUsage(task, result, 1300)
	require.Equal(t, model.TaskStatusFailure, result.Status)
	result.TaskID, result.Status = task.GetUpstreamTaskID(), model.TaskStatusSuccess
	result.BillingUsage.InputVideoSecondsSource = "client"
	_, _, valid = verifiedTaskInputSeconds(task, result)
	require.False(t, valid)
	result.BillingUsage.InputVideoSecondsSource = "upstream"
	_, _, valid = verifiedTaskInputSeconds(task, result)
	require.True(t, valid)
}

func TestReferenceUnderestimateDebitsOnlyVerifiedDifference(t *testing.T) {
	truncate(t)
	require.NoError(t, model.DB.AutoMigrate(&model.TaskVideoSettlement{}))
	t.Cleanup(func() { model.DB.Exec("DELETE FROM task_video_settlements") })
	seedUser(t, 802, 10000)
	seedToken(t, 802, 802, "verified-extra", 10000)
	seedChannel(t, 802)
	task := makeTask(802, 802, 400, 802, "wallet", 0)
	task.TaskID = "verified-extra"
	task.PrivateData.UpstreamTaskID = "remote-extra"
	task.PrivateData.BillingContext.ReferenceVideo = &dto.TaskReferenceBilling{OutputSeconds: 4, HasReference: true, MaxInputSeconds: 300, QuotaPerSecond: 100}
	require.NoError(t, task.Insert())
	task.Status = model.TaskStatusSuccess
	seconds := 2.5
	result := &relaycommon.TaskInfo{TaskID: "remote-extra", Status: model.TaskStatusSuccess,
		BillingUsage: &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &seconds, InputVideoSecondsSource: "verified"}}
	require.NoError(t, settleReferenceVideoUsage(context.Background(), task, result))
	require.Equal(t, 9750, getUserQuota(t, 802))
	require.Equal(t, 9750, getTokenRemainQuota(t, 802))
	require.Equal(t, 650, task.Quota)
	var saved model.Task
	require.NoError(t, model.DB.First(&saved, task.ID).Error)
	require.Equal(t, 2.5, *saved.PrivateData.VerifiedVideoUsage.InputVideoSeconds)
	require.NoError(t, settleReferenceVideoUsage(context.Background(), task, result))
	require.Equal(t, 9750, getUserQuota(t, 802))
}

func TestReferenceSettlementFailureRollsBackAllBalances(t *testing.T) {
	truncate(t)
	require.NoError(t, model.DB.AutoMigrate(&model.TaskVideoSettlement{}))
	t.Cleanup(func() { model.DB.Exec("DELETE FROM task_video_settlements") })
	seedUser(t, 803, 10000)
	seedToken(t, 803, 803, "verified-subscription", 10000)
	seedChannel(t, 803)
	seedSubscription(t, 803, 803, 500, 400)
	task := makeTask(803, 803, 400, 803, "subscription", 803)
	task.TaskID = "verified-subscription"
	task.PrivateData.UpstreamTaskID = "remote-subscription"
	task.PrivateData.BillingContext.ReferenceVideo = &dto.TaskReferenceBilling{OutputSeconds: 4, HasReference: true, MaxInputSeconds: 300, QuotaPerSecond: 100}
	require.NoError(t, task.Insert())
	task.Status = model.TaskStatusSuccess
	seconds := 2.5
	result := &relaycommon.TaskInfo{TaskID: "remote-subscription", Status: model.TaskStatusSuccess,
		BillingUsage: &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &seconds, InputVideoSecondsSource: "verified"}}
	require.Error(t, settleReferenceVideoUsage(context.Background(), task, result))
	require.Equal(t, 400, task.Quota)
	require.Nil(t, task.PrivateData.VerifiedVideoUsage)
	require.Equal(t, 10000, getUserQuota(t, 803))
	require.Equal(t, 10000, getTokenRemainQuota(t, 803))
	var count int64
	require.NoError(t, model.DB.Model(&model.TaskVideoSettlement{}).Where("task_id = ?", task.ID).Count(&count).Error)
	require.Zero(t, count)
	var sub model.UserSubscription
	require.NoError(t, model.DB.First(&sub, 803).Error)
	require.Equal(t, int64(400), sub.AmountUsed)
}

func TestReferenceMinimumReservationDoesNotFloorTrustedSettlement(t *testing.T) {
	truncate(t)
	require.NoError(t, model.DB.AutoMigrate(&model.TaskVideoSettlement{}))
	t.Cleanup(func() { model.DB.Exec("DELETE FROM task_video_settlements") })
	seedUser(t, 804, 10000)
	seedToken(t, 804, 804, "reference-minimum", 10000)
	seedChannel(t, 804)
	task := makeTask(804, 804, 600, 804, "wallet", 0)
	task.TaskID = "reference-minimum"
	task.PrivateData.UpstreamTaskID = "remote-minimum"
	task.PrivateData.BillingContext.ReferenceVideo = &dto.TaskReferenceBilling{
		OutputSeconds: 4, HasReference: true, MaxInputSeconds: 15,
		EstimatedInputSeconds: 2, QuotaPerSecond: 100,
	}
	require.NoError(t, task.Insert())
	task.Status = model.TaskStatusSuccess
	seconds := 0.5
	result := &relaycommon.TaskInfo{TaskID: "remote-minimum", Status: model.TaskStatusSuccess,
		BillingUsage: &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &seconds, InputVideoSecondsSource: "verified"}}
	require.NoError(t, settleReferenceVideoUsage(context.Background(), task, result))
	require.Equal(t, 450, task.Quota)
	require.Equal(t, 10150, getUserQuota(t, 804))
	require.Equal(t, 10150, getTokenRemainQuota(t, 804))
	require.Equal(t, 0.5, *task.PrivateData.VerifiedVideoUsage.InputVideoSeconds)
	require.NoError(t, settleReferenceVideoUsage(context.Background(), task, result))
	require.Equal(t, 10150, getUserQuota(t, 804))
}
