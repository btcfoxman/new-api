package service

import (
	"context"
	"fmt"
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

func TestReferenceRoundedSettlementPreservesReceiptAndRequestIdentity(t *testing.T) {
	for _, tc := range []struct{ raw, billed float64 }{
		{0, 0}, {0.49, 0}, {0.5, 1}, {2.49, 2}, {2.5, 3},
		{5.49, 5}, {6.4, 6}, {6.5, 7}, {8.5, 9},
	} {
		t.Run(fmt.Sprint(tc.raw), func(t *testing.T) {
			truncate(t)
			require.NoError(t, model.DB.AutoMigrate(&model.TaskVideoSettlement{}))
			t.Cleanup(func() { model.DB.Exec("DELETE FROM task_video_settlements") })
			seedUser(t, 905, 10000)
			seedToken(t, 905, 905, "rounded-reference", 10000)
			seedChannel(t, 905)
			policy := &dto.TaskReferenceBilling{
				InputSecondsRounding: dto.ReferenceSecondsNearest, OutputSeconds: 6,
				EstimatedInputSeconds: 6, MaxInputSeconds: 8.5, HasReference: true, QuotaPerSecond: 100,
			}
			info := &relaycommon.RelayInfo{UserId: 905, TokenId: 905, UsingGroup: "default", RequestId: "rounding-original-request",
				OriginModelName: "reference-fixture", ChannelMeta: &relaycommon.ChannelMeta{ChannelId: 905},
				TaskRelayInfo: &relaycommon.TaskRelayInfo{PublicTaskID: "task_rounding", Action: "video"}, ReferenceVideoBilling: policy,
				PriceData: types.PriceData{ModelPrice: 100 / common.QuotaPerUnit, Quota: 1200, OtherRatios: map[string]float64{"seconds": 12}}}
			info.PriceData.GroupRatioInfo.GroupRatio = 1
			task := model.InitTask(constant.TaskPlatform("fixture"), info)
			task.Quota = 1200
			task.PrivateData.TokenId = 905
			task.PrivateData.UpstreamTaskID = "rounding-upstream"
			task.PrivateData.BillingContext = &model.TaskBillingContext{ReferenceVideo: policy, ModelPrice: info.PriceData.ModelPrice, GroupRatio: 1}
			require.NoError(t, task.Insert())
			c, _ := gin.CreateTestContext(httptest.NewRecorder())
			c.Request = httptest.NewRequest("POST", "/v1/videos", nil)
			c.Set(common.RequestIdKey, info.RequestId)
			LogTaskConsumption(c, info, task.TaskID)
			var loaded model.Task
			require.NoError(t, model.DB.First(&loaded, task.ID).Error)
			require.Equal(t, dto.ReferenceSecondsNearest, loaded.PrivateData.BillingContext.ReferenceVideo.InputSecondsRounding)
			loaded.Status = model.TaskStatusSuccess
			result := &relaycommon.TaskInfo{TaskID: "rounding-upstream", Status: model.TaskStatusSuccess,
				BillingUsage: &dto.VideoBillingUsage{Version: 1, InputVideoSeconds: &tc.raw, InputVideoSecondsSource: "verified"}}
			awaitReferenceUsage(&loaded, result, 1000)
			require.Equal(t, model.TaskStatusSuccess, result.Status, "a valid sub-second receipt must not wait at 99 percent")
			require.NoError(t, settleReferenceVideoUsage(context.Background(), &loaded, result))
			actual := int(100 * (6 + tc.billed))
			require.Equal(t, actual, loaded.Quota)
			require.Equal(t, 10000+1200-actual, getUserQuota(t, 905))
			require.Equal(t, 10000+1200-actual, getTokenRemainQuota(t, 905))
			require.Equal(t, tc.raw, *loaded.PrivateData.VerifiedVideoUsage.InputVideoSeconds)
			var receipt model.TaskVideoSettlement
			require.NoError(t, model.DB.First(&receipt, "task_id = ?", task.ID).Error)
			require.Equal(t, tc.raw, receipt.InputSeconds)
			log := getLastLog(t)
			require.Equal(t, info.RequestId, log.RequestId)
			var other map[string]interface{}
			require.NoError(t, common.UnmarshalJsonStr(log.Other, &other))
			require.Equal(t, task.TaskID, other["task_id"])
			require.Equal(t, "per_second", other["billing_mode"])
			require.Equal(t, dto.ReferenceSecondsNearest, other["input_seconds_rounding"])
			if actual != 1200 {
				require.Equal(t, tc.raw, other["verified_input_video_seconds"])
				require.Equal(t, tc.billed, other["input_video_seconds"])
				require.Equal(t, 6+tc.billed, other["seconds"])
				require.Equal(t, int64(2), countLogs(t))
			} else {
				require.Equal(t, int64(1), countLogs(t))
			}
			logs := countLogs(t)
			require.NoError(t, settleReferenceVideoUsage(context.Background(), &loaded, result))
			require.Equal(t, logs, countLogs(t))
			require.Equal(t, 10000+1200-actual, getUserQuota(t, 905))
		})
	}
}
