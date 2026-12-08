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
