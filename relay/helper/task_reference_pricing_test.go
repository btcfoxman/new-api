package helper

import (
	"math"
	"testing"

	"github.com/QuantumNous/new-api/common"
	"github.com/QuantumNous/new-api/dto"
	"github.com/stretchr/testify/require"
)

func TestReferencePricingAddsSecondsAtOneResolvedRate(t *testing.T) {
	installTaskPricingRules(t, map[string]any{"reference-fixture": map[string]any{"default": map[string]any{
		"billing_mode": "per_second", "base_price": 0.2,
		"reference_video": map[string]any{"mode": "same_output", "default_seconds": 15, "max_seconds": 300},
	}}})
	for _, sample := range []struct{ requested, estimated float64 }{
		{0, 2}, {0.25, 2}, {1, 2}, {1.999, 2}, {2, 2}, {2.125, 2}, {2.499, 2}, {2.5, 3}, {6.4, 6}, {6.5, 7}, {30, 30},
	} {
		seconds := sample.requested
		info := taskPricingInfo("reference-fixture", "default", 0.2, 0.85)
		decision := ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 4, HasInputVideo: true, InputVideoSeconds: &seconds}, map[string]float64{"seconds": 4, "video_input": 0.75})
		require.NoError(t, decision.Error)
		ApplyTaskPricingDecision(info, decision)
		require.Equal(t, int((4+sample.estimated)*0.2*0.85*common.QuotaPerUnit), info.PriceData.Quota)
		require.Equal(t, map[string]float64{"seconds": 4 + sample.estimated}, info.PriceData.OtherRatios)
		require.Equal(t, sample.estimated, info.ReferenceVideoBilling.EstimatedInputSeconds)
		require.Equal(t, dto.ReferenceSecondsNearest, info.ReferenceVideoBilling.InputSecondsRounding)
		require.Equal(t, sample.requested, seconds, "Do not overwrite the caller's original request")
	}
	info := taskPricingInfo("reference-fixture", "default", 0.2, 1)
	decision := ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 4, HasInputVideo: true}, nil)
	require.Equal(t, 4.0, decision.ReferenceVideo.EstimatedInputSeconds)
	require.Equal(t, 8.0, decision.OtherRatios["seconds"])
	decision = ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 6, HasInputVideo: true}, nil)
	require.Equal(t, 6.0, decision.ReferenceVideo.EstimatedInputSeconds)
	require.Equal(t, 12.0, decision.OtherRatios["seconds"])
	decision = ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 4}, nil)
	require.Zero(t, decision.ReferenceVideo.EstimatedInputSeconds)
	zero := 0.0
	decision = ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 4, InputVideoSeconds: &zero}, nil)
	require.NoError(t, decision.Error)
	require.Zero(t, decision.ReferenceVideo.EstimatedInputSeconds)
	require.Equal(t, 4.0, decision.OtherRatios["seconds"])
	for _, invalid := range []float64{-1, 301, math.NaN(), math.Inf(1)} {
		decision := ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 4, HasInputVideo: true, InputVideoSeconds: &invalid}, nil)
		require.Error(t, decision.Error)
	}
}

func TestReferenceMinimumDoesNotEnableDisabledGroup(t *testing.T) {
	installTaskPricingRules(t, map[string]any{"reference-fixture": map[string]any{
		"default": map[string]any{"billing_mode": "per_second", "base_price": 0.2,
			"reference_video": map[string]any{"mode": "same_output", "max_seconds": 15}},
		"stable": map[string]any{"billing_mode": "per_second", "base_price": 0.2},
	}})
	seconds := 0.0
	info := taskPricingInfo("reference-fixture", "stable", 0.2, 1)
	decision := ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 4, HasInputVideo: true, InputVideoSeconds: &seconds}, map[string]float64{"seconds": 4})
	require.NoError(t, decision.Error)
	require.Nil(t, decision.ReferenceVideo)
	require.Equal(t, 4.0, decision.OtherRatios["seconds"])
}

func TestReferencePricingLegacyDoubaoKeepsOutputOnly(t *testing.T) {
	for _, name := range []string{"doubao-seedance-2-0-260128", "doubao-seedance-2-0-mini-260615-480p"} {
		installTaskPricingRules(t, map[string]any{name: map[string]any{"default": map[string]any{
			"billing_mode": "per_second", "base_price": 0.35,
			"reference_video": map[string]any{"mode": "same_output", "default_seconds": 15, "max_seconds": 300},
		}}})
		info := taskPricingInfo(name, "default", 0.35, 1)
		decision := ResolveTaskGroupPricing(info, TaskPricingInput{Duration: 4, HasInputVideo: true}, nil)
		require.NoError(t, decision.Error)
		require.Nil(t, decision.ReferenceVideo)
		require.Equal(t, 0.35, decision.Price)
		require.Equal(t, 4.0, decision.OtherRatios["seconds"])
	}
}
