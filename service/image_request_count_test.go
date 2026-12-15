package service

import (
	"net/http/httptest"
	"testing"
	"time"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/dto"
	relaycommon "github.com/QuantumNous/new-api/relay/common"
	"github.com/QuantumNous/new-api/types"
	"github.com/gin-gonic/gin"
	"github.com/stretchr/testify/require"
)

func TestMJBundleImageSettlementAndOtherModels(t *testing.T) {
	for _, tc := range []struct {
		model     string
		fixed     bool
		n         uint
		upstreamN float64
		wantRatio float64
		wantCount uint
	}{
		{"mj-v8.2", true, 1, 4, 1, 4}, {"mj-v8.2", true, 4, 4, 1, 4},
		{"mj-v8.2", false, 4, 4, 4, 4}, {"gpt-image-2", true, 4, 4, 4, 4},
		{"nano-banana-3", true, 1, 1, 1, 1}, {"mj-v8.2-other", true, 4, 4, 4, 4},
	} {
		t.Run(tc.model, func(t *testing.T) {
			info := &relaycommon.RelayInfo{OriginModelName: tc.model, StartTime: time.Now(), PriceData: types.PriceData{
				UsePrice: tc.fixed, ModelPrice: 0.36, GroupRatioInfo: types.GroupRatioInfo{GroupRatio: 1}, OtherRatios: map[string]float64{"n": tc.upstreamN},
			}}
			require.Equal(t, tc.wantCount, ApplyImageRequestCount(info, tc.n))
			require.Equal(t, tc.wantRatio, info.PriceData.OtherRatios["n"])
			if tc.fixed {
				ctx, _ := gin.CreateTestContext(httptest.NewRecorder())
				summary := calculateTextQuotaSummary(ctx, info, &dto.Usage{PromptTokens: 1, TotalTokens: 1})
				require.Equal(t, int(0.36*common.QuotaPerUnit*tc.wantRatio), summary.Quota)
			}
		})
	}
}

func TestMJImageResponsesClassification(t *testing.T) {
	require.True(t, IsLikelyImageResponsesTask("mj-v8.2", nil))
	require.False(t, IsLikelyImageResponsesTask("gpt-5", nil))
	require.False(t, IsLikelyImageResponsesTask("pixverse-v7", nil))
}
