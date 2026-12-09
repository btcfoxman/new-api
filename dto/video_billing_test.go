package dto

import (
	"testing"

	"github.com/stretchr/testify/require"
)

func TestReferenceSecondsRoundAggregateAndPreserveLegacySnapshot(t *testing.T) {
	current := &TaskReferenceBilling{InputSecondsRounding: ReferenceSecondsNearest}
	for _, tc := range []struct{ raw, billed float64 }{{0.49, 0}, {0.5, 1}, {6.4, 6}, {6.5, 7}} {
		require.Equal(t, tc.billed, current.BillableInputSeconds(tc.raw))
	}
	// Two 0.49-second references total 0.98 seconds: round once to one second.
	require.Equal(t, 1.0, current.BillableInputSeconds(0.49+0.49))
	legacy := &TaskReferenceBilling{}
	require.Equal(t, 2.125, legacy.BillableInputSeconds(2.125))
}
