package service

import relaycommon "github.com/QuantumNous/new-api/relay/common"

// ApplyImageRequestCount preserves the observed output count for logging while
// applying the dedicated MJ four-image bundle price once. Other image models
// retain their existing adaptor-provided count and token/price semantics.
func ApplyImageRequestCount(info *relaycommon.RelayInfo, requested uint) uint {
	if info.OriginModelName == "mj-v8.2" && info.PriceData.UsePrice {
		info.PriceData.AddOtherRatio("n", 1)
		return 4
	}
	if _, hasN := info.PriceData.OtherRatios["n"]; !hasN {
		info.PriceData.AddOtherRatio("n", float64(requested))
	}
	return requested
}
