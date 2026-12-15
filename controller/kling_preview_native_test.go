package controller

import (
	"testing"

	"github.com/stretchr/testify/require"
)

func TestKlingNativeQueryIncludesOnlyApprovedFamilies(t *testing.T) {
	for _, name := range []string{"kling-4.0", "kling-4.0-1080p", "kling-pre-4.5-480p", "kling-pre-4.5-1080p"} {
		require.True(t, klingNativeSupportedModel(name))
	}
	for _, name := range []string{"kling-pre-4.5-720p", "kling-3.0", "pixverse-v7", "mj-v8.2"} {
		require.False(t, klingNativeSupportedModel(name))
	}
}
