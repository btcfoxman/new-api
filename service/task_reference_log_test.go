package service

import (
	"context"
	"net/http/httptest"
	"testing"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/constant"
	"github.com/QuantumNous/new-api/dto"
	"github.com/QuantumNous/new-api/model"
	relaycommon "github.com/QuantumNous/new-api/relay/common"
	"github.com/QuantumNous/new-api/types"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
)

func TestReferenceLogsKeepSubmissionIdentityAndSecondsAcrossReload(t *testing.T) {
	for _, tc := range []struct {
		name               string
		estimate, verified float64
		kind               int
	}{{"extra", 2, 6, model.LogTypeConsume}, {"refund", 15, 6, model.LogTypeRefund}, {"zero_difference", 6, 6, 0}} {
		t.Run(tc.name, func(t *testing.T) {
			truncate(t)
			require.NoError(t, model.DB.AutoMigrate(&model.TaskVideoSettlement{}))
			t.Cleanup(func() { model.DB.Exec("DELETE FROM task_video_settlements") })
			seedUser(t, 901, 10000)
			seedToken(t, 901, 901, "reference-log-fixture", 10000)
			seedChannel(t, 901)
			policy := &dto.TaskReferenceBilling{OutputSeconds: 4, EstimatedInputSeconds: tc.estimate, HasReference: true, MaxInputSeconds: 30, QuotaPerSecond: 80}
			pre := int(80 * (4 + tc.estimate))
			info := &relaycommon.RelayInfo{UserId: 901, TokenId: 901, UsingGroup: "default", RequestId: "original-request-901",
				OriginModelName: "reference-log-model", ChannelMeta: &relaycommon.ChannelMeta{ChannelId: 901},
				TaskRelayInfo:         &relaycommon.TaskRelayInfo{PublicTaskID: "task_reference_log", Action: "video"},
				ReferenceVideoBilling: policy,
				PriceData:             types.PriceData{ModelPrice: 100 / common.QuotaPerUnit, Quota: pre, OtherRatios: map[string]float64{"seconds": 4 + tc.estimate}}}
			info.PriceData.GroupRatioInfo.GroupRatio = 0.8
			task := model.InitTask(constant.TaskPlatform("fixture"), info)
			task.Quota = pre
			task.PrivateData.TokenId = 901
			task.PrivateData.UpstreamTaskID = "upstream-original"
			task.PrivateData.BillingContext = &model.TaskBillingContext{ModelPrice: info.PriceData.ModelPrice, GroupRatio: 0.8, ReferenceVideo: policy}
			require.NoError(t, task.Insert())
			c, _ := gin.CreateTestContext(httptest.NewRecorder())
			c.Request = httptest.NewRequest("POST", "/v1/videos", nil)
			c.Set(common.RequestIdKey, info.RequestId)
			LogTaskConsumption(c, info, task.TaskID)
			assertReferenceLog := func(log *model.Log, phase string, input float64) {
				require.NotNil(t, log)
				require.Equal(t, info.RequestId, log.RequestId)
				var other map[string]interface{}
				require.NoError(t, common.UnmarshalJsonStr(log.Other, &other))
				require.Equal(t, task.TaskID, other["task_id"])
				require.Equal(t, "per_second", other["billing_mode"])
				require.Equal(t, phase, other["billing_phase"])
				require.Equal(t, input, other["input_video_seconds"])
				require.Equal(t, 4+input, other["seconds"])
				require.Equal(t, 80.0, other["quota_per_second"])
			}
			assertReferenceLog(getLastLog(t), "precharge", tc.estimate)
			var loaded model.Task
			require.NoError(t, model.DB.First(&loaded, task.ID).Error)
			require.Equal(t, info.RequestId, loaded.PrivateData.RequestID)
			loaded.Status = model.TaskStatusSuccess
			result := &relaycommon.TaskInfo{TaskID: "upstream-original", Status: model.TaskStatusSuccess,
				BillingUsage: &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &tc.verified, InputVideoSecondsSource: "verified"}}
			poll, _ := gin.CreateTestContext(httptest.NewRecorder())
			poll.Set(common.RequestIdKey, "unrelated-poll-request")
			require.NoError(t, settleReferenceVideoUsage(poll, &loaded, result))
			if tc.kind != 0 {
				log := getLastLog(t)
				require.Equal(t, tc.kind, log.Type)
				assertReferenceLog(log, "settlement", tc.verified)
				require.Equal(t, int64(2), countLogs(t))
			} else {
				require.Equal(t, int64(1), countLogs(t))
			}
			count := countLogs(t)
			require.NoError(t, settleReferenceVideoUsage(context.Background(), &loaded, result))
			require.Equal(t, count, countLogs(t), "a repeated poll cannot create another billing log")
		})
	}
}

func TestReferenceFailureRefundAndOrdinaryAdjustmentKeepOriginalRequest(t *testing.T) {
	truncate(t)
	seedUser(t, 902, 10000)
	seedToken(t, 902, 902, "refund-log-fixture", 10000)
	seedChannel(t, 902)
	task := makeTask(902, 902, 600, 902, "wallet", 0)
	task.PrivateData.RequestID = "original-failure-request"
	task.PrivateData.BillingContext.ReferenceVideo = &dto.TaskReferenceBilling{OutputSeconds: 4, EstimatedInputSeconds: 2, QuotaPerSecond: 100}
	RefundTaskQuota(context.Background(), task, "fixture failure")
	log := getLastLog(t)
	require.Equal(t, task.PrivateData.RequestID, log.RequestId)
	var other map[string]interface{}
	require.NoError(t, common.UnmarshalJsonStr(log.Other, &other))
	require.Equal(t, task.TaskID, other["task_id"])
	require.Equal(t, "failure_refund", other["billing_phase"])
	ordinary := makeTask(902, 902, 600, 902, "wallet", 0)
	ordinary.PrivateData.RequestID = task.PrivateData.RequestID
	RecalculateTaskQuota(context.Background(), ordinary, 700, "ordinary adjustment")
	log = getLastLog(t)
	require.Equal(t, task.PrivateData.RequestID, log.RequestId)
	other = nil
	require.NoError(t, common.UnmarshalJsonStr(log.Other, &other))
	require.NotContains(t, other, "reference_video_billing")
}
