package dto

import (
	"fmt"
	"math"
)

// ReferenceVideoRule is opt-in. The reference rate is always the resolved
// output rate; it cannot be independently marked up or multiplied by duration.
type ReferenceVideoRule struct {
	Mode string `json:"mode"`
	// DefaultSeconds is retained for old rule JSON; missing estimates use output duration.
	DefaultSeconds float64 `json:"default_seconds"`
	MaxSeconds     float64 `json:"max_seconds"`
}

func (r ReferenceVideoRule) Validate() error {
	if r.Mode != "same_output" || !FiniteVideoSeconds(r.MaxSeconds, 3600) || r.MaxSeconds <= 0 || !FiniteVideoSeconds(r.DefaultSeconds, r.MaxSeconds) {
		return fmt.Errorf("reference_video requires same_output and 0 <= default_seconds <= max_seconds <= 3600")
	}
	return nil
}

func FiniteVideoSeconds(value, maximum float64) bool {
	return !math.IsNaN(value) && !math.IsInf(value, 0) && value >= 0 && value <= maximum
}

// TaskReferenceBilling freezes the selling rate and input policy at submission.
// QuotaPerSecond includes the chosen group/discount exactly once.
type TaskReferenceBilling struct {
	InputSecondsRounding    string  `json:"input_seconds_rounding,omitempty"`
	SettlementWaitStartedAt int64   `json:"settlement_wait_started_at,omitempty"`
	OutputSeconds           float64 `json:"output_seconds"`
	EstimatedInputSeconds   float64 `json:"estimated_input_seconds"`
	MaxInputSeconds         float64 `json:"max_input_seconds"`
	QuotaPerSecond          float64 `json:"quota_per_second"`
	HasReference            bool    `json:"has_reference"`
	UsageWaitStartedAt      int64   `json:"usage_wait_started_at,omitempty"`
}

const ReferenceSecondsNearest = "nearest_second"

// BillableInputSeconds rounds the aggregate, not each asset. The empty policy
// preserves the calculation frozen in tasks submitted before this rule existed.
func (p *TaskReferenceBilling) BillableInputSeconds(seconds float64) float64 {
	if p.InputSecondsRounding == ReferenceSecondsNearest {
		return math.Round(seconds)
	}
	return seconds
}

// Only authenticated terminal provider responses may populate VideoBillingUsage.
// Client input_video_seconds and response request/metadata are never receipts.
type VideoBillingUsage struct {
	Version                 int      `json:"version"`
	InputVideoSeconds       *float64 `json:"input_video_seconds,omitempty"`
	InputVideoSecondsSource string   `json:"input_video_seconds_source,omitempty"`
}
